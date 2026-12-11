import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";
import { goReal, useImmersive } from "../../immersive.js";
import { sacksSfx } from "../../sound.js";
import { sheetOf } from "./engine.js";
import { CARRY, CARTS, GOAL, LANDS, LEVELS, LIVES, NAMES, PEACH_CARTS, coins, rng } from "./sacks.js";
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
const SPEED = 150;                  // px a second
const CELL = 40;
const ARC = 70;                     // how high a throw goes
const SPRITE = { sack: 0, sack_turn: 1, sack_flat: 2, tetera: 3, jarron: 4, maceta: 5, melocoton: 6 };
const HEAD = GROUND - 48;           // the top of the head (your mini avatar, drawn twice its size)
const SACK_H = 9;                   // each sack carried adds this much
const STUN = 1.5;
const S = 4;                        // the canvas is drawn 4x: the picture at its size, and readable text
const fmt = (n) => Math.floor(n).toLocaleString("es-ES");

function newGame(seed, id) {
  return { id, rand: rng(seed), log: "", t: 0, x: 90, target: null, keys: { l: false, r: false }, dir: "down", walk: 0,
    stack: 0, shelf: 0, cart: 0, lives: LIVES, items: [], next: 1.2, peach: false, stun: 0, hurt: null,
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
  if (typeof window !== "undefined") window.__sacks = game; // for browser tests

  useEffect(() => {
    let dead = false;
    api("/plaza/sacks").then((s) => !dead && setState(s)).catch((e) => !dead && setError(e.message));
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
        if (now - hudAt > 100) { hudAt = now; setHud(hudOf(G)); }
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

  async function start() {
    goReal();
    if (busy) return;
    setBusy(true); setEnd(null);
    try {
      const r = await api("/plaza/sacks/start", { method: "POST", body: {} });
      game.current = newGame(r.seed, r.game);
      sacksSfx.start();
      setHud(hudOf(game.current));
      setPhase("play");
      stage.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function finish() {
    const G = game.current;
    if (!G || G.sent) return;
    G.sent = true; G.over = true;
    try {
      const r = await api("/plaza/sacks/finish", { method: "POST", body: { game: G.id, log: G.log } });
      setEnd(r);
      setState((s) => ({ ...s, best: r.best, earned_today: r.earned_today, balance: r.balance }));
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
              <li>Llévalos a la estantería de la izquierda. Con <b>{GOAL} sacos</b> en la estantería, llega la siguiente carreta.</li>
              <li>Esquiva lo demás: una tetera de hierro (cae cerca de la carreta), un jarrón (lejos) y un bonsái (en medio). Un melocotón te devuelve una vida.</li>
              <li>Muévete con <kbd>←</kbd> <kbd>→</kbd>, el ratón o el dedo.</li>
            </ul>
            <p className="ct-muted">{CARTS} carretas y {LIVES} vidas. Cada saco paga 2 monedas, cada carreta 20, y descargar las {CARTS} suma 60 más.</p>
            <button type="button" className="ct-buy" onClick={start} disabled={busy}>Empezar</button>
            <small className="ct-muted">{left > 0 ? `Hoy aún puedes ganar ${fmt(left)} monedas aquí.` : "Hoy ya ganaste el máximo de monedas aquí, pero puedes seguir jugando por tu récord."}</small>
          </section>
        )}

        {phase === "end" && end && (
          <section className="cv-panel sk-panel">
            {end.error ? (
              <><h2>Algo falló</h2><p className="ct-muted">{end.error}</p></>
            ) : (
              <>
                <span className="cv-sign">{end.won ? "¡Todas las carretas!" : "Fin de la partida"}</span>
                <h2>{end.sacks} {end.sacks === 1 ? "saco" : "sacos"} en la estantería</h2>
                <p className="ct-muted">{end.carts} {end.carts === 1 ? "carreta descargada" : "carretas descargadas"} · {fmt(end.earned)} monedas ganadas</p>
                <p className="cv-coins">{end.coins > 0 ? `+${fmt(end.coins)} ${end.coins === 1 ? "moneda" : "monedas"}` : end.earned_today >= end.cap ? "Hoy ya llegaste al máximo de monedas aquí." : "Sin monedas esta vez."}</p>
                {end.new_best && end.earned > 0 && <p className="cv-best">¡Tu mejor partida!</p>}
              </>
            )}
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={start} disabled={busy}>Otra partida</button>
              <button type="button" className="cv-off" onClick={onExit}>Volver a la Casa de té</button>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

// lives, cart, sacks and coins: on the yard on a big screen, over the arrows on a phone
function Hud({ hud }) {
  return (
    <div className="sk-hud" aria-live="polite">
      <span className="sk-lives" title="Vidas">{"♥".repeat(Math.max(0, hud.lives))}</span>
      <span><b>{Math.min(hud.cart + 1, CARTS)}</b>/{CARTS} carreta</span>
      <span><b>{hud.shelf}</b>/{GOAL} sacos</span>
      <span className="sk-coins"><b>{hud.coins}</b> monedas</span>
    </div>
  );
}

function hudOf(G) {
  return { lives: G.lives, cart: G.cart, shelf: G.shelf, stack: G.stack, coins: coins(G.log) };
}

// ---------------- the rules ----------------
function popup(G, text, x, y, color) { G.popups.push({ text, x, y, color, t: 0 }); }

function throwOne(G) {
  const L = LEVELS[G.cart];
  let kind = "sack";
  if (PEACH_CARTS.includes(G.cart) && !G.peach && G.shelf >= 8) { kind = "melocoton"; G.peach = true; }
  else if (L.dodge.length && G.rand() < L.odds && G.thrown > 1) kind = L.dodge[Math.floor(G.rand() * L.dodge.length)];
  const [a, b] = LANDS[kind];
  const tx = a + G.rand() * (b - a);
  G.items.push({ kind, x: FROM.x, y: FROM.y, sx: FROM.x, tx, t: 0, fly: L.fly, done: false, landed: 0, spin: G.rand() * 6 });
  G.thrown += 1;
}

// the height a falling thing is caught at, or hits you: the top of your stack
const topOf = (G) => HEAD - G.stack * SACK_H;

function hurt(G, how) {
  G.log += "X"; G.lives -= 1; G.stun = STUN; G.hurt = { how, stack: G.stack }; G.stack = 0; G.target = null;
  sacksSfx.hurt();
  popup(G, how === "sacks" ? "¡Demasiados sacos!" : `¡Te dio ${NAMES[how]}!`, G.x, HEAD - 10, "#ff6b5b");
  if (G.lives <= 0) G.over = true;
}

function step(G, dt) {
  if (!dt) return;
  G.t += dt;
  G.popups = G.popups.filter((p) => (p.t += dt) < 1.2);
  G.flying = G.flying.filter((f) => (f.t += dt) < 0.3);
  if (G.banner) { G.banner.t += dt; if (G.banner.t > 1.8) G.banner = null; }
  if (G.over) { G.overT += dt; G.stun = Math.max(0, G.stun - dt); return; }

  // walking
  if (G.stun > 0) { G.stun -= dt; if (G.stun <= 0) G.hurt = null; }
  else {
    let v = 0;
    if (G.keys.l && !G.keys.r) v = -1; else if (G.keys.r && !G.keys.l) v = 1;
    else if (G.target != null && Math.abs(G.target - G.x) > 2) v = Math.sign(G.target - G.x);
    G.x = Math.max(XMIN, Math.min(XMAX, G.x + v * SPEED * dt));
    G.dir = v < 0 ? "left" : v > 0 ? "right" : "down";
    G.walk = v ? G.walk + dt : 0;
  }

  // at the shelf: one sack at a time
  if (G.x <= AT_SHELF && G.stack > 0 && G.stun <= 0) {
    G.unload -= dt;
    if (G.unload <= 0) {
      G.unload = 0.16; G.stack -= 1; G.shelf += 1; G.log += "B";
      sacksSfx.shelve();
      G.flying.push({ x: G.x, y: HEAD - G.stack * SACK_H, t: 0 });
      popup(G, "+2", SHELF.x, SHELF.y - 8, "#ffd34d");
      if (G.shelf >= GOAL) {
        G.log += "C"; G.cart += 1; G.shelf = 0; G.stack = 0; G.items = []; G.peach = false;
        sacksSfx.cart();
        if (G.cart >= CARTS) { G.over = true; G.banner = { text: "¡Todas las carretas!", t: 0 }; return; }
        G.banner = { text: `¡Carreta descargada! +20 · Carreta ${G.cart + 1}`, t: 0 }; G.pause = 2.2; G.next = 0.6;
      }
    }
  } else G.unload = 0.12;

  // the cart throws
  if (G.pause > 0) G.pause -= dt;
  else {
    G.next -= dt;
    if (G.next <= 0) { throwOne(G); G.next = LEVELS[G.cart].every * (0.85 + G.rand() * 0.3); }
  }

  // things in the air
  for (const it of G.items) {
    if (it.landed) { it.landed += dt; continue; }
    it.t += dt;
    const k = it.t / it.fly;
    const prevY = it.y;
    it.x = it.sx + (it.tx - it.sx) * (1 - (1 - Math.min(1, k)) ** 3); // over its landing spot well before it lands
    // up out of the cart, then down: at k = 1 it's at the height of a head, and goes on to the ground
    it.y = FROM.y + (HEAD - FROM.y) * k - ARC * Math.sin(Math.min(1, k) * Math.PI) + (k > 1 ? (k - 1) * 160 : 0);
    if (it.done) { if (it.y >= GROUND - 10) { it.y = GROUND - 10; it.landed = 0.001; if (it.kind === "sack") sacksSfx.thud(); } continue; }
    const top = topOf(G);
    if (prevY < top && it.y >= top) {
      const near = Math.abs(it.x - G.x) < (it.kind === "sack" || it.kind === "melocoton" ? 18 : 13);
      if (near && G.stun <= 0) {
        it.done = true; it.gone = true;
        if (it.kind === "sack") {
          if (G.stack >= CARRY) hurt(G, "sacks");
          else { G.stack += 1; sacksSfx.catch(); }
        } else if (it.kind === "melocoton") {
          G.log += "+"; G.lives += 1; sacksSfx.peach(); popup(G, "+1 vida", G.x, top - 6, "#8fe39a");
        } else hurt(G, it.kind);
      } else if (it.y > top + 2) it.done = true;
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

function sprite(ctx, sp, name, x, y, rot = 0) {
  const i = SPRITE[name];
  if (!rot) { ctx.drawImage(sp, i * CELL, 0, CELL, CELL, Math.round(x - 12), Math.round(y - 12), CELL, CELL); return; }
  ctx.save(); ctx.translate(Math.round(x), Math.round(y)); ctx.rotate(rot);
  ctx.drawImage(sp, i * CELL, 0, CELL, CELL, -12, -12, CELL, CELL);
  ctx.restore();
}

function draw(ctx, A, G, sheet, now) {
  ctx.setTransform(S, 0, 0, S, 0, 0);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(A.bg, 0, 0, W, H);

  const x = G ? G.x : 150;
  // shadows of what's coming down
  if (G) for (const it of G.items) if (!it.landed) { ctx.fillStyle = "rgba(0,0,0,0.28)"; ctx.fillRect(Math.round(it.tx - 7), GROUND - 1, 15, 3); }

  // you
  if (sheet) {
    const hurtNow = G?.hurt && G.stun > STUN - 1.1;
    if (hurtNow) {
      // flattened under what fell on you: the avatar squashed, the thing (or the sacks) on top, stars going round
      ctx.drawImage(sheet, 0, 0, 16, 28, Math.round(x - 20), GROUND - 18, 40, 20);
      if (G.hurt.how === "sacks") for (let i = 0; i < 6; i++) sprite(ctx, A.sp, "sack_flat", x - 14 + (i % 3) * 14, GROUND - 26 - Math.floor(i / 3) * 8);
      else sprite(ctx, A.sp, G.hurt.how, x, GROUND - 30);
      for (let k = 0; k < 3; k++) {
        const a = now * 5 + (k * Math.PI * 2) / 3;
        star(ctx, x + Math.cos(a) * 16, GROUND - 44 + Math.sin(a) * 5);
      }
    } else {
      const blink = G?.stun > 0 && Math.floor(now * 12) % 2;
      if (!blink) {
        const row = { down: 0, left: 1, right: 2 }[G?.dir || "down"];
        const col = G?.walk ? 1 + (Math.floor(G.walk * 8) % 2) : 0;
        const stack = G?.stack || 0;
        const sway = stack >= 4 ? Math.sin(now * 8) * (stack - 2) : 0;
        ctx.drawImage(sheet, col * 16, row * 28, 16, 28, Math.round(x - 16), GROUND - 52, 32, 56);
        // the sacks on your head, each a little more off to the side when it's heavy
        for (let i = 0; i < stack; i++) sprite(ctx, A.sp, "sack_flat", Math.round(x + sway * (i / stack)), HEAD + 2 - i * SACK_H - 17);
        if (stack >= 4) { // sweat
          ctx.fillStyle = "#9fd6ff";
          const p = (now * 2) % 1;
          ctx.fillRect(Math.round(x - 13), Math.round(HEAD + 8 + p * 10), 2, 3);
          ctx.fillRect(Math.round(x + 12), Math.round(HEAD + 12 + ((p + 0.5) % 1) * 10), 2, 3);
        }
      }
    }
  }
  // a sack on its way from your head to the pile on the shelf
  if (G) for (const f of G.flying) {
    const k = f.t / 0.3;
    sprite(ctx, A.sp, "sack_flat", f.x + (SHELF.x - f.x) * k, f.y + (SHELF.y - f.y) * k - Math.sin(k * Math.PI) * 20 - 17);
  }

  if (!G) return;
  for (const it of G.items) {
    const rot = it.landed ? 0 : it.kind === "sack" ? 0 : Math.sin(it.t * 6 + it.spin) * 0.4;
    const name = it.kind === "sack" && !it.landed && Math.floor(it.t * 8 + it.spin) % 2 ? "sack_turn" : it.kind;
    if (it.landed) ctx.globalAlpha = Math.max(0, 1 - it.landed / 0.6);
    sprite(ctx, A.sp, name, it.x, it.y, rot);
    ctx.globalAlpha = 1;
  }

  ctx.font = "bold 11px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(14,9,10,0.9)";
  for (const p of G.popups) {
    ctx.globalAlpha = Math.min(1, 2 * (1.2 - p.t));
    const y = p.y - p.t * 18;
    ctx.strokeText(p.text, p.x, y);
    ctx.fillStyle = p.color;
    ctx.fillText(p.text, p.x, y);
  }
  ctx.globalAlpha = 1;
  if (G.banner) {
    ctx.globalAlpha = Math.min(1, 3 * (1.8 - G.banner.t));
    ctx.font = "bold 15px system-ui, sans-serif";
    ctx.lineWidth = 4;
    ctx.strokeText(G.banner.text, W / 2, 62);
    ctx.fillStyle = "#ffd34d";
    ctx.fillText(G.banner.text, W / 2, 62);
    ctx.globalAlpha = 1;
  }
}
