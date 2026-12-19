import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";
import { goReal, useImmersive } from "../../immersive.js";
import { sacksSfx } from "../../sound.js";
import { sheetOf } from "./engine.js";
import { CARRY, CART_BONUS, CARTS, ENDLESS_RATE, GOALS, LANDS, LEVELS, LIVES, NAMES, PER_SACK, RUSH, coins, hasPeach, lv, rng } from "./sacks.js";
import WeekRanking from "./WeekRanking.jsx";
import "../staff/staff.css";
import "../city/city.css";
import "./plaza.css";
import "./cart.css";
import "./sacks.css";

// Atrapabolsas, in the Casa de té: the tea cart throws sacks, you catch them (up to five on your head), carry them to
// the shelf and dodge what else comes flying. You play it with your own mini avatar. The yard and the sprites are drawn
// by core/city/sacks_art.py; the rules are in sacks.js and core/city/sacks.py.

const W = 320, H = 200;             // the game's grid: one of its pixels is 4 of the picture (sacos_bg.png, 1280x800)
const GROUND = 184;                 // feet
const XMIN = 82, XMAX = 230;        // where you can walk: from the shelf to the cart
const AT_SHELF = 88;                // standing here, you put sacks on the shelf
const SHELF = { x: 34, y: 128 };    // the top of the pile on the shelf
const FROM = { x: 292, y: 82 };     // where things come out of the cart
const RUN = 260;                    // px a second at most: you go towards the mouse or finger fast, and ease in
const KEYS = 200;                   // px a second with the arrows
const GRIP = 16;                    // how fast you reach that speed (higher: snappier)
const CELL = 40;
const goalOf = (G) => (G.goals ?? GOALS)[Math.min(G.cart, CARTS - 1)];
const fmtPer = (n) => String(n).replace(".", ",");
const ARC = 70;                     // how high a throw goes
const SPRITE = { sack: 0, sack_turn: 1, sack_flat: 2, tetera: 3, jarron: 4, maceta: 5, melocoton: 6 };
const HEAD = GROUND - 48;           // the top of the head (your mini avatar, drawn twice its size)
const SACK_H = 9;                   // each sack carried adds this much
const STUN = 1.5;
const S = 4;                        // the canvas is drawn 4x: the picture at its size, and readable text
const fmt = (n) => Math.floor(n).toLocaleString("es-ES");

function newGame(seed, id) {
  return { id, rand: rng(seed), log: "", t: 0, x: 150, vx: 0, target: null, keys: { l: false, r: false }, dir: "down", walk: 0,
    fx: [], shake: 0, flash: 0, bounce: 0, lean: 0,
    stack: 0, shelf: 0, cart: 0, lives: LIVES, items: [], next: 1.0, peach: false, stun: 0, hurt: null,
    popups: [], flying: [], banner: { text: "Carreta 1", t: 0 }, pause: 1.6, over: false, overT: 0, sent: false, unload: 0, thrown: 0 };
}

// Opened inside the Plaza (Plaza.jsx), from the Casa de té: onExit goes back to the tea room.
export default function Sacks({ me, onExit }) {
  useImmersive({ auto: true });
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [phase, setPhase] = useState("lobby"); // lobby, play, end
  const [hud, setHud] = useState(null);
  const [end, setEnd] = useState(null);
  const [busy, setBusy] = useState(false);
  const canvas = useRef(null), stage = useRef(null);
  const game = useRef(null);
  const art = useRef(null);
  const finishRef = useRef(null);
  const payRef = useRef(null);
  payRef.current = state;
  if (typeof window !== "undefined") window.__sacks = game; // for browser tests

  useEffect(() => {
    let dead = false;
    api("/plaza/sacks").then((s) => !dead && setState(s)).catch((e) => !dead && setError(e.message));
    sacksSfx.load(); // the recorded sounds, ready before the first sack
    const bg = new Image(), sp = new Image();
    let left = 2;
    const ready = () => { if (--left === 0 && !dead) art.current = { bg, sp }; };
    bg.onload = ready; sp.onload = ready;
    bg.src = "/plaza/sacos_bg.png"; sp.src = "/plaza/sacos_sprites.png";
    return () => { dead = true; };
  }, []);

  // ---------------- the loop ----------------
  useEffect(() => {
    const cv = canvas.current;
    if (!cv) return;
    cv.width = W * S; cv.height = H * S;
    let raf, last = performance.now(), hudAt = 0;
    const loop = (now) => {
      const dt = document.hidden ? 0 : Math.min(0.05, (now - last) / 1000);
      last = now;
      const G = game.current;
      if (G) {
        step(G, dt);
        if (G.over && G.overT > 1.4 && !G.sent) finishRef.current?.();
        if (now - hudAt > 100) { hudAt = now; setHud(hudOf(G, payRef.current)); }
      }
      const sheet = me ? sheetOf(me.id, me.v) : null;
      if (art.current) draw(cv.getContext("2d"), art.current, G, sheet?.ready ? sheet.day : null, now / 1000);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [me]);

  // arrows or A / D to walk
  useEffect(() => {
    const set = (e, on) => {
      const G = game.current;
      if (!G || e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "arrowleft" || k === "a") { G.keys.l = on; G.target = null; e.preventDefault(); }
      if (k === "arrowright" || k === "d") { G.keys.r = on; G.target = null; e.preventDefault(); }
    };
    const down = (e) => set(e, true), up = (e) => set(e, false);
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); };
  }, []);

  // the mouse, or a finger held on the yard: you walk towards it
  const aim = (e) => {
    const G = game.current;
    if (!G || G.over) return;
    const r = canvas.current.getBoundingClientRect();
    G.target = ((e.clientX - r.left) * W) / r.width;
  };
  const onDown = (e) => { if (!game.current) return; e.preventDefault(); e.currentTarget.setPointerCapture?.(e.pointerId); aim(e); };
  const onMove = (e) => { if (e.pointerType === "mouse" || e.buttons) aim(e); };
  const onUp = (e) => { if (e.pointerType !== "mouse" && game.current) game.current.target = null; };

  async function start(mode = "normal") {
    goReal();
    if (busy) return;
    setBusy(true); setEnd(null);
    try {
      const r = await api("/plaza/sacks/start", { method: "POST", body: { mode } });
      game.current = newGame(r.seed, r.game);
      game.current.endless = r.mode === "infinito";
      game.current.per = state?.per_sack ?? PER_SACK;
      game.current.bonus = state?.cart_bonus ?? CART_BONUS;
      game.current.goals = state?.goals ?? GOALS;
      sacksSfx.start();
      setHud(hudOf(game.current, state));
      setPhase("play");
      stage.current?.scrollIntoView({ behavior: "smooth", block: window.innerWidth <= 700 ? "start" : "center" });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function finish() {
    const G = game.current;
    if (!G || G.sent) return;
    G.sent = true; G.over = true;
    try {
      const r = await api("/plaza/sacks/finish", { method: "POST", body: { game: G.id, log: G.log } });
      setEnd(r);
      setState((s) => ({ ...s, best: r.best, endless_best: r.endless_best, earned_today: r.earned_today, balance: r.balance,
        ...(r.ranking ? { ranking: r.ranking, week_best: r.week_best ? r.sacks : s.week_best } : {}) }));
    } catch (e) { setEnd({ error: e.message }); }
    setPhase("end");
    game.current = null;
  }
  finishRef.current = finish;

  if (error && !state) {
    return (
      <div className="sx ct pz">
        <section className="ct-card"><h2>No se pudo abrir Atrapabolsas</h2><p className="ct-muted">{error}</p>
          <button type="button" className="ct-back" onClick={onExit}>← Casa de té</button></section>
      </div>
    );
  }

  const left = state ? Math.max(0, state.cap - state.earned_today) : 0;
  const per = state?.per_sack ?? PER_SACK, bonus = state?.cart_bonus ?? CART_BONUS, goals = state?.goals ?? GOALS;
  const full = Math.floor(goals.reduce((a, b) => a + b, 0) * per) + bonus.reduce((a, b) => a + b, 0);
  return (
    <div className="sx ct pz cv sk">
      <header className="ct-head">
        <div>
          <span className="eyebrow">Casa de té</span>
          <h1>Atrapa<em>bolsas</em></h1>
        </div>
        {state && (
          <div className="ct-stats">
            <span className="sx-stat"><b>{fmt(state.best)}</b> tu mejor partida</span>
            <span className="sx-stat"><b>{fmt(state.endless_best || 0)}</b> sacos en infinito</span>
            <span className="sx-stat"><b>{fmt(state.earned_today)}</b> / {fmt(state.cap)} monedas hoy</span>
          </div>
        )}
      </header>

      <div className="sk-stage" ref={stage}>
        <div className="sk-wrap">
          <canvas ref={canvas} aria-label="El patio de la Casa de té, con la carreta de té" onPointerDown={onDown}
            onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} />
          <div className="sk-tools">
            <button type="button" className="ct-back" onClick={onExit}>← Casa de té</button>
            {phase === "play" && <button type="button" className="ct-back" onClick={finish}>Terminar</button>}
          </div>
          {phase === "play" && hud && <Hud hud={hud} />}
        </div>

        {phase === "play" && (
          <div className="sk-pad">
            {hud && <Hud hud={hud} />}
            {[["l", "◀"], ["r", "▶"]].map(([k, label]) => (
              <button key={k} type="button" aria-label={k === "l" ? "Izquierda" : "Derecha"}
                onPointerDown={(e) => { e.preventDefault(); const G = game.current; if (G) { G.keys[k] = true; G.target = null; } }}
                onPointerUp={() => game.current && (game.current.keys[k] = false)}
                onPointerLeave={() => game.current && (game.current.keys[k] = false)}
                onPointerCancel={() => game.current && (game.current.keys[k] = false)}>{label}</button>
            ))}
          </div>
        )}

        {phase === "lobby" && state && (
          <section className="cv-panel sk-panel">
            <h2>Descarga la carreta de té</h2>
            <ul className="cv-how">
              <li>La carreta lanza sacos de té. Ponte debajo para atraparlos: los llevas en la cabeza, <b>hasta {CARRY}</b>. Con uno más, te caes.</li>
              <li>Llévalos a la estantería de la izquierda. Con la estantería llena, llega la siguiente carreta: <b>{goals.join(", ")} sacos</b>, carreta a carreta.</li>
              <li>Esquiva lo demás: teteras de hierro, jarrones y bonsáis caen por todo el patio. Cada carreta lanza más rápido, a veces dos cosas a la vez: con 5 sacos encima, esquiva también los sacos. En la tercera carreta sale un melocotón que te devuelve una vida (solo uno por partida).</li>
              <li>Muévete con <kbd>←</kbd> <kbd>→</kbd>, el ratón o el dedo.</li>
            </ul>
            <p className="ct-muted">{CARTS} carretas y {LIVES} vidas. Cada saco paga {fmtPer(per)} {per === 1 ? "moneda" : "monedas"} (redondeado hacia abajo), y cada carreta descargada suma un premio que crece: {bonus.join(", ")}. Una partida completa paga <b>{fmt(full)} monedas</b>.</p>
            <p className="ct-muted"><b>Modo infinito:</b> después de la quinta carreta siguen llegando, cada una como la quinta, con un melocotón cada tres. Solo acaba sin vidas. Paga un {Math.round((1 - (state.endless_rate ?? ENDLESS_RATE)) * 100)} % menos, y tus sacos entran en el ranking de la semana.</p>
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={() => start("normal")} disabled={busy}>Empezar</button>
              <button type="button" className="ct-buy rm-endless" onClick={() => start("infinito")} disabled={busy}>Modo infinito</button>
            </div>
            <small className="ct-muted">{left > 0 ? `Hoy aún puedes ganar ${fmt(left)} monedas aquí.` : "Hoy ya ganaste el máximo de monedas aquí, pero puedes seguir jugando por tu récord."}</small>
          </section>
        )}

        {phase === "end" && end && (
          <section className="cv-panel sk-panel">
            {end.error ? (
              <><h2>Algo falló</h2><p className="ct-muted">{end.error}</p></>
            ) : (
              <>
                <span className="cv-sign">{end.mode === "infinito" ? "Modo infinito" : end.won ? "¡Todas las carretas!" : "Fin de la partida"}</span>
                <h2>{end.sacks} {end.sacks === 1 ? "saco" : "sacos"} en la estantería</h2>
                <p className="ct-muted">{end.carts} {end.carts === 1 ? "carreta descargada" : "carretas descargadas"} · {fmt(end.earned)} monedas ganadas</p>
                <p className="cv-coins">{end.coins > 0 ? `+${fmt(end.coins)} ${end.coins === 1 ? "moneda" : "monedas"}` : end.earned_today >= end.cap ? "Hoy ya llegaste al máximo de monedas aquí." : "Sin monedas esta vez."}</p>
                {end.mode === "infinito"
                  ? (end.top_of_week ? <p className="cv-best">¡Vas primero esta semana!</p> : end.new_best && end.sacks > 0 && <p className="cv-best">¡Tu récord en infinito!</p>)
                  : end.new_best && end.earned > 0 && <p className="cv-best">¡Tu mejor partida!</p>}
              </>
            )}
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={() => start(end.mode || "normal")} disabled={busy}>Otra partida</button>
              {end.mode !== "infinito" && <button type="button" className="ct-buy rm-endless" onClick={() => start("infinito")} disabled={busy}>Modo infinito</button>}
              <button type="button" className="cv-off" onClick={onExit}>Volver a la Casa de té</button>
            </div>
          </section>
        )}
      </div>

      {phase !== "play" && <WeekRanking state={state} me={me} unit="sacos" empty="Nadie ha jugado al modo infinito esta semana. ¡Sé el primero!" />}
    </div>
  );
}

// lives, cart, sacks and coins: on the yard on a big screen, over the arrows on a phone
function Hud({ hud }) {
  return (
    <div className="sk-hud" aria-live="polite">
      <span className="sk-lives" title="Vidas">{"♥".repeat(Math.max(0, hud.lives))}</span>
      {hud.endless ? <span>carreta <b>{hud.cart + 1}</b></span> : <span><b>{Math.min(hud.cart + 1, CARTS)}</b>/{CARTS} carreta</span>}
      <span><b>{hud.shelf}</b>/{hud.goal} sacos</span>
      <span className="sk-coins"><b>{hud.coins}</b> monedas</span>
    </div>
  );
}

function hudOf(G, pay) {
  return { lives: G.lives, cart: G.cart, endless: G.endless, shelf: G.shelf, goal: goalOf(G), stack: G.stack, coins: coins(G.log, pay, G.endless) };
}

// ---------------- the rules ----------------
function popup(G, text, x, y, color) { G.popups.push({ text, x, y, color, t: 0 }); }

// little bits flying: dust, sparkles, burlap fluff (all drawn as small squares)
function burst(G, x, y, n, color, { up = 30, spread = 40, life = 0.5, size = 2, fall = 120 } = {}) {
  for (let i = 0; i < n; i++) {
    G.fx.push({ x, y, vx: (G.rand() - 0.5) * spread * 2, vy: -up * (0.4 + G.rand() * 0.8), t: 0, life: life * (0.6 + G.rand() * 0.6),
      color: Array.isArray(color) ? color[i % color.length] : color, size, fall });
  }
}
const DUST = ["rgba(200,190,180,0.8)", "rgba(150,140,140,0.7)"];
const FLUFF = ["#d8bb86", "#b38f5a", "#efd9a6"];
const SPARK = ["#ffd34d", "#fff1b0", "#ff9f6b"];

// how wide each thing is, from its middle: what counts as touching it
const HALF = { sack: 11, melocoton: 10, tetera: 10, jarron: 8, maceta: 11 };
const BODY = 8;                                     // your body, from its middle (the avatar, twice its size)
const reach = (G) => (G.stack ? 15 : 10);           // your head or your stack: catching is a little generous

function throwOne(G, delay = 0) {
  const L = LEVELS[lv(G.cart)];
  let kind = "sack";
  if (hasPeach(G.cart, G.endless) && !G.peach && G.shelf >= 8) { kind = "melocoton"; G.peach = true; }
  else if (L.dodge.length && G.rand() < L.odds && G.thrown > 1) kind = L.dodge[Math.floor(G.rand() * L.dodge.length)];
  const [a, b] = LANDS[kind];
  const tx = a + G.rand() * (b - a);
  // a little faster or slower each time, so two throws don't come down in step
  G.items.push({ kind, x: FROM.x, y: FROM.y, sx: FROM.x, tx, t: -delay, fly: L.fly * (0.9 + G.rand() * 0.2), done: false, landed: 0, spin: G.rand() * 6, k: 0 });
  G.thrown += 1;
  burst(G, FROM.x - 4, FROM.y + 4, 4, FLUFF, { up: 20, spread: 18, life: 0.4 });
}

// the top of your stack (or your head): where sacks land on you
const topOf = (G) => HEAD + 2 - G.stack * SACK_H;

function hurt(G, how) {
  G.log += "X"; G.lives -= 1; G.stun = STUN; G.hurt = { how, stack: G.stack }; G.stack = 0; G.target = null; G.vx = 0;
  G.shake = 0.35; G.flash = 1;
  sacksSfx.hurt(how);
  burst(G, G.x, GROUND - 14, 14, how === "sacks" ? FLUFF : DUST, { up: 50, spread: 50, life: 0.6 });
  popup(G, how === "sacks" ? "¡Demasiados sacos!" : `¡Te dio ${NAMES[how]}!`, Math.max(70, Math.min(W - 70, G.x)), HEAD - 14, "#ff6b5b");
  if (G.lives <= 0) G.over = true;
}

function step(G, dt) {
  if (!dt) return;
  G.t += dt;
  G.popups = G.popups.filter((p) => (p.t += dt) < 1.2);
  G.flying = G.flying.filter((f) => {
    f.t += dt;
    if (f.t >= 0.3) { burst(G, SHELF.x, SHELF.y + 2, 5, FLUFF, { up: 26, spread: 22, life: 0.4 }); G.pileBump = 1; return false; }
    return true;
  });
  for (const f of G.fx) { f.t += dt; f.x += f.vx * dt; f.y += f.vy * dt; f.vy += f.fall * dt; }
  G.fx = G.fx.filter((f) => f.t < f.life);
  G.shake = Math.max(0, G.shake - dt); G.flash = Math.max(0, G.flash - dt * 3);
  G.bounce = Math.max(0, G.bounce - dt * 4); G.pileBump = Math.max(0, (G.pileBump || 0) - dt * 5);
  if (G.banner) { G.banner.t += dt; if (G.banner.t > 2) G.banner = null; }
  if (G.over) { G.overT += dt; G.stun = Math.max(0, G.stun - dt); G.vx = 0; return; }

  // walking: towards where you point, easing in and out (so it follows the mouse without lag, and without jerks)
  if (G.stun > 0) { G.stun -= dt; if (G.stun <= 0) G.hurt = null; G.vx = 0; }
  else {
    let want = 0;
    if (G.keys.l && !G.keys.r) want = -KEYS; else if (G.keys.r && !G.keys.l) want = KEYS;
    else if (G.target != null) want = Math.max(-RUN, Math.min(RUN, (G.target - G.x) * 12));
    G.vx += (want - G.vx) * Math.min(1, dt * GRIP);
    if (Math.abs(G.vx) < 2 && !want) G.vx = 0;
    const nx = Math.max(XMIN, Math.min(XMAX, G.x + G.vx * dt));
    if (nx === G.x) G.vx = 0;
    G.x = nx;
    G.dir = G.vx < -20 ? "left" : G.vx > 20 ? "right" : "down";
    G.walk = Math.abs(G.vx) > 20 ? G.walk + dt * Math.min(1.6, Math.abs(G.vx) / 120) : 0;
    if (Math.abs(G.vx) > 180 && G.rand() < dt * 10) burst(G, G.x - Math.sign(G.vx) * 8, GROUND - 1, 1, DUST, { up: 12, spread: 10, life: 0.35, fall: 20 });
  }
  // the stack leans against the way you walk, and comes back
  G.lean += (-G.vx * 0.03 - G.lean) * Math.min(1, dt * 8);

  // at the shelf: one sack at a time
  if (G.x <= AT_SHELF && G.stack > 0 && G.stun <= 0) {
    G.unload -= dt;
    if (G.unload <= 0) {
      G.unload = 0.16; G.stack -= 1; G.shelf += 1; G.log += "B";
      sacksSfx.shelve();
      G.flying.push({ x: G.x, y: HEAD + 8 - G.stack * SACK_H, t: 0 });
      popup(G, `+${fmtPer(G.per ?? PER_SACK)}`, SHELF.x + 6, SHELF.y - 10, "#ffd34d");
      if (G.shelf >= goalOf(G)) {
        const bonus = (G.bonus ?? CART_BONUS)[lv(G.cart)];
        G.log += "C"; G.cart += 1; G.shelf = 0; G.stack = 0; G.items = []; G.peach = false;
        sacksSfx.cart();
        burst(G, SHELF.x + 10, SHELF.y, 26, SPARK, { up: 90, spread: 70, life: 1.1 });
        popup(G, `+${bonus}`, SHELF.x + 20, SHELF.y - 24, "#ffd34d");
        if (G.cart >= CARTS && !G.endless) { G.over = true; G.banner = { text: "¡Todas las carretas!", t: 0 }; return; }
        G.banner = { text: `¡Carreta descargada! +${bonus}`, sub: `Carreta ${G.cart + 1}: premio +${(G.bonus ?? CART_BONUS)[lv(G.cart)]}`, t: 0 };
        G.pause = 2.2; G.next = 0.6;
      }
    }
  } else G.unload = 0.12;

  // the cart throws
  if (G.pause > 0) G.pause -= dt;
  else {
    G.next -= dt;
    if (G.next <= 0) {
      const L = LEVELS[lv(G.cart)];
      throwOne(G);
      if (G.thrown > 3 && G.rand() < L.double) throwOne(G, 0.18 + G.rand() * 0.2); // two at once, one just after the other
      G.next = L.every * (1 - RUSH * (G.shelf / goalOf(G))) * (0.8 + G.rand() * 0.4);
    }
  }

  // things in the air: checked every frame while they're at your height, not only when they cross a line
  for (const it of G.items) {
    if (it.landed) { it.landed += dt; continue; }
    it.t += dt;
    if (it.t < 0) continue; // still in the cart
    const k = (it.k = it.t / it.fly);
    it.x = it.sx + (it.tx - it.sx) * (1 - (1 - Math.min(1, k)) ** 3); // over its landing spot well before it lands
    // up out of the cart, then down: at k = 1 it's at the height of a head, and goes on to the ground
    it.y = FROM.y + (HEAD - FROM.y) * k - ARC * Math.sin(Math.min(1, k) * Math.PI) + (k > 1 ? (k - 1) * 170 : 0);
    if (it.y >= GROUND - 10) {
      it.y = GROUND - 10; it.landed = 0.001; it.done = true;
      if (it.kind === "sack") { sacksSfx.thud(); burst(G, it.x, GROUND - 2, 6, DUST, { up: 22, spread: 26, life: 0.45, fall: 60 }); }
      else if (it.kind !== "melocoton") { sacksSfx.fall(it.kind); burst(G, it.x, GROUND - 2, 10, DUST, { up: 34, spread: 34, life: 0.5, fall: 60 }); }
      continue;
    }
    if (it.done || G.stun > 0 || k < 0.6) continue;
    const dx = Math.abs(it.x - G.x), top = topOf(G);
    const bottom = it.y + HALF[it.kind] * 0.7;          // the underside of the thing
    if (it.kind === "sack" || it.kind === "melocoton") {
      // caught when its underside reaches the top of your stack, anywhere over your head
      if (bottom >= top - 2 && bottom <= top + 12 && dx <= HALF[it.kind] + reach(G)) {
        it.done = true; it.gone = true;
        if (it.kind === "melocoton") {
          G.log += "+"; G.lives += 1; sacksSfx.peach();
          burst(G, G.x, top - 6, 16, ["#ffb7c5", "#8fe39a", "#fff1b0"], { up: 60, spread: 40, life: 0.9, fall: 30 });
          popup(G, "+1 vida", G.x, top - 10, "#8fe39a");
        } else if (G.stack >= CARRY) hurt(G, "sacks");
        else {
          G.stack += 1; G.bounce = 1; sacksSfx.catch();
          burst(G, G.x, topOf(G) + 4, 5, FLUFF, { up: 24, spread: 24, life: 0.35 });
        }
      } else if (bottom > top + 12) it.done = true;   // went past you: it'll fall to the ground
    } else if (bottom >= top && it.y - HALF[it.kind] * 0.5 <= GROUND - 4 && dx <= HALF[it.kind] * 0.7 + BODY) {
      // the things to dodge hit you anywhere from the top of your stack to your feet
      it.done = true; it.gone = true;
      hurt(G, it.kind);
    }
  }
  G.items = G.items.filter((it) => !it.gone && it.landed < 0.6 && it.x > -20);
}

// ---------------- drawing ----------------
function star(ctx, x, y) {
  ctx.fillStyle = "#ffd34d";
  ctx.fillRect(Math.round(x) - 1, Math.round(y) - 3, 2, 6);
  ctx.fillRect(Math.round(x) - 3, Math.round(y) - 1, 6, 2);
}

function sprite(ctx, sp, name, x, y, rot = 0, sx = 1, sy = 1) {
  const i = SPRITE[name], h = CELL / 2;
  if (!rot && sx === 1 && sy === 1) { ctx.drawImage(sp, i * CELL, 0, CELL, CELL, Math.round(x - h), Math.round(y - h), CELL, CELL); return; }
  ctx.save(); ctx.translate(Math.round(x), Math.round(y)); ctx.rotate(rot); ctx.scale(sx, sy);
  ctx.drawImage(sp, i * CELL, 0, CELL, CELL, -h, -h, CELL, CELL);
  ctx.restore();
}

// a sack lying flat, with its underside at y
const flatAt = (ctx, sp, x, y, rot = 0, sx = 1, sy = 1) => sprite(ctx, sp, "sack_flat", x, y - 17, rot, sx, sy);

function draw(ctx, A, G, sheet, now) {
  const shake = G?.shake ? (Math.random() - 0.5) * 6 * (G.shake / 0.35) : 0;
  ctx.setTransform(S, 0, 0, S, Math.round(shake * S), Math.round(shake * S * 0.5));
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(A.bg, 0, 0, W, H);

  const x = G ? G.x : 150;
  // shadows of what's coming down: they grow and darken as it gets close
  if (G) for (const it of G.items) if (!it.landed && !it.gone && it.t >= 0) {
    const k = Math.min(1, it.k || 0), w = 6 + k * 12;
    ctx.fillStyle = `rgba(0,0,0,${0.12 + k * 0.22})`;
    ctx.beginPath(); ctx.ellipse(Math.round(it.tx), GROUND, w / 2, 1.5 + k, 0, 0, Math.PI * 2); ctx.fill();
  }
  // your own shadow
  ctx.fillStyle = "rgba(0,0,0,0.3)";
  ctx.beginPath(); ctx.ellipse(Math.round(x), GROUND, 12, 2.5, 0, 0, Math.PI * 2); ctx.fill();

  // you
  if (sheet) {
    const hurtNow = G?.hurt && G.stun > STUN - 1.1;
    if (hurtNow) {
      // flattened under what fell on you: the avatar squashed, the thing (or the sacks) on top, stars going round
      const p = Math.min(1, (STUN - G.stun) / 0.12);              // squashes in a blink
      const hgt = 56 - 36 * p;
      ctx.drawImage(sheet, 0, 0, 16, 28, Math.round(x - 16 - 4 * p), Math.round(GROUND - hgt + 4), Math.round(32 + 8 * p), Math.round(hgt));
      if (G.hurt.how === "sacks") for (let i = 0; i < 6; i++) flatAt(ctx, A.sp, x - 14 + (i % 3) * 14, GROUND - 6 - Math.floor(i / 3) * 8, (i % 2 ? 0.1 : -0.1));
      else sprite(ctx, A.sp, G.hurt.how, x, GROUND - 24 + (1 - p) * -30, Math.sin(now * 20) * 0.05 * (1 - p));
      for (let k = 0; k < 3; k++) {
        const a = now * 5 + (k * Math.PI * 2) / 3;
        star(ctx, x + Math.cos(a) * 16, GROUND - 40 + Math.sin(a) * 5);
      }
    } else {
      const blink = G?.stun > 0 && Math.floor(now * 12) % 2;
      if (!blink) {
        const row = { down: 0, left: 1, right: 2 }[G?.dir || "down"];
        const col = G?.walk ? 1 + (Math.floor(G.walk * 8) % 2) : 0;
        const stack = G?.stack || 0;
        const bob = G?.walk ? Math.abs(Math.sin(G.walk * 8 * Math.PI)) * 1.5 : 0;
        // a little squash when a sack lands on you
        const squash = G?.bounce ? Math.sin(G.bounce * Math.PI) * 0.08 : 0;
        const bh = Math.round(56 * (1 - squash)), bw = Math.round(32 * (1 + squash));
        ctx.drawImage(sheet, col * 16, row * 28, 16, 28, Math.round(x - bw / 2), Math.round(GROUND + 4 - bh - bob), bw, bh);
        // the sacks on your head: they lean the other way when you walk, and sway when it's heavy
        const sway = stack >= 4 ? Math.sin(now * 7) * (stack - 3) * 1.5 : 0;
        const lift = (56 - bh) + bob;
        for (let i = 0; i < stack; i++) {
          const f = (i + 1) / Math.max(1, stack);
          const off = (G.lean + sway) * f * (0.5 + i * 0.25);
          flatAt(ctx, A.sp, x + off, HEAD + 8 + lift - i * SACK_H, off * 0.012);
        }
        if (stack >= 4) { // sweat
          ctx.fillStyle = "#9fd6ff";
          const p = (now * 2) % 1;
          ctx.fillRect(Math.round(x - 13), Math.round(HEAD + 8 + p * 10), 2, 3);
          ctx.fillRect(Math.round(x + 12), Math.round(HEAD + 12 + ((p + 0.5) % 1) * 10), 2, 3);
        }
      }
    }
  }
  if (!G) return;
  // a sack on its way from your head to the pile on the shelf
  for (const f of G.flying) {
    const k = f.t / 0.3;
    flatAt(ctx, A.sp, f.x + (SHELF.x - f.x) * k, f.y + (SHELF.y - f.y) * k - Math.sin(k * Math.PI) * 24, -k * 0.4);
  }
  for (const it of G.items) {
    if (it.gone || it.t < 0) continue;
    let rot = 0, sx = 1, sy = 1, name = it.kind;
    if (it.landed) {
      // a bump on the stones, then gone
      const p = Math.min(1, it.landed / 0.12);
      sy = 1 - 0.25 * Math.sin(p * Math.PI); sx = 1 + 0.2 * Math.sin(p * Math.PI);
      ctx.globalAlpha = Math.max(0, 1 - Math.max(0, it.landed - 0.25) / 0.35);
    } else if (it.kind === "sack") {
      // it turns over as it flies, and stretches a little as it falls
      name = Math.floor(it.t * 7 + it.spin) % 2 ? "sack_turn" : "sack";
      if (it.k > 0.6) { sy = 1.06; sx = 0.95; }
    } else rot = it.t * (it.kind === "tetera" ? 5 : 3) * (it.spin > 3 ? 1 : -1);
    sprite(ctx, A.sp, name, it.x, it.y, rot, sx, sy);
    ctx.globalAlpha = 1;
  }
  // dust, fluff and sparkles
  for (const f of G.fx) {
    ctx.globalAlpha = Math.max(0, 1 - f.t / f.life);
    ctx.fillStyle = f.color;
    ctx.fillRect(Math.round(f.x), Math.round(f.y), f.size, f.size);
  }
  ctx.globalAlpha = 1;
  if (G.flash) { ctx.fillStyle = `rgba(255,60,60,${G.flash * 0.25})`; ctx.fillRect(-4, -4, W + 8, H + 8); }

  ctx.font = "bold 11px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(14,9,10,0.9)";
  for (const p of G.popups) {
    ctx.globalAlpha = Math.min(1, 2 * (1.2 - p.t));
    const y = p.y - p.t * 18, s = p.t < 0.12 ? 0.6 + (p.t / 0.12) * 0.5 : 1.1 - Math.min(0.1, (p.t - 0.12));
    ctx.save(); ctx.translate(p.x, y); ctx.scale(s, s);
    ctx.strokeText(p.text, 0, 0);
    ctx.fillStyle = p.color;
    ctx.fillText(p.text, 0, 0);
    ctx.restore();
  }
  ctx.globalAlpha = 1;
  if (G.banner) {
    // pops in, stays, fades
    const t = G.banner.t, s = t < 0.2 ? 0.5 + (t / 0.2) * 0.6 : t < 0.3 ? 1.1 - (t - 0.2) : 1;
    ctx.globalAlpha = Math.min(1, 3 * (2 - t));
    ctx.save(); ctx.translate(W / 2, 62); ctx.scale(s, s);
    ctx.font = "bold 15px system-ui, sans-serif";
    ctx.lineWidth = 4;
    ctx.strokeText(G.banner.text, 0, 0);
    ctx.fillStyle = "#ffd34d";
    ctx.fillText(G.banner.text, 0, 0);
    if (G.banner.sub) {
      ctx.font = "bold 10px system-ui, sans-serif";
      ctx.lineWidth = 3;
      ctx.strokeText(G.banner.sub, 0, 16);
      ctx.fillStyle = "#f3e6d8";
      ctx.fillText(G.banner.sub, 0, 16);
    }
    ctx.restore();
    ctx.globalAlpha = 1;
  }
}
