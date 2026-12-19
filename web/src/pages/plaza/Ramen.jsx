import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";
import { goReal, useImmersive } from "../../immersive.js";
import { ramenSfx } from "../../sound.js";
import { BOWL_MIN, BOWLS, BROTHS, ENDLESS_RATE, INGREDIENTS, MISTAKES, NAMES, SHORT, coins, count, crossTime, recipe, tipOf } from "./ramen.js";
import WeekRanking from "./WeekRanking.jsx";
import { GameStart } from "./Loading.jsx";
import "../staff/staff.css";
import "../city/city.css";
import "./plaza.css";
import "./cart.css";
import "./ramen.css";

// El puesto de ramen: bowls come along the belt, you put in what the order on the board asks for.
// The background and the sprites are drawn by core/city/ramen_art.py.

const W = 384, H = 240;
const CELL_W = 96, CELL_H = 80, ICON = 24;
const LAYERS = ["bowl", ...INGREDIENTS];
const BY = 188;                     // the bowl's rim on the belt
const START = -48, END = 410;       // where bowls come in, and where they fall off
const TRAYS = [[92, "fideos"], [133, "huevo"], [174, "chashu"], [215, "cebollino"], [256, "nori"], [297, "naruto"], [338, "chile"]];
const POTS = [[16, "blanco"], [44, "soja"], [72, "picante"]];
const TW = 40;
// where each ingredient is taken from (for the flying ones and the labels)
const SOURCE = Object.fromEntries([
  ...POTS.map(([x, n]) => [n, { x, y: 122 }]),
  ...TRAYS.map(([x, n]) => [n, { x: x + TW / 2 - 1, y: 132 }]),
]);
const fmt = (n) => Math.floor(n).toLocaleString("es-ES");

function newShift(seed, shift, endless = false) {
  const G = { seed, shift, endless, log: "", made: 0, miss: 0, streak: 0, t: 0, belt: 0, bowl: null, leaving: [], fly: [], popups: [],
    drag: null, over: false, overT: 0, sent: false };
  G.bowl = newBowl(G);
  return G;
}

function newBowl(G) {
  return { x: START, items: [], order: recipe(G.seed, G.made), born: G.t };
}

const done = (b) => b.order.items.every((i) => count(b.items, i) >= count(b.order.items, i));

function hitTest(x, y) {
  for (const [px, n] of POTS) if (x >= px - 13 && x <= px + 13 && y >= 90 && y <= 150) return n;
  for (const [tx, n] of TRAYS) if (x >= tx && x < tx + TW && y >= 112 && y <= 152) return n;
  return null;
}

// Opened inside the Plaza (Plaza.jsx), which stays connected behind it: onExit goes back to the square.
export default function Ramen({ me = null, onExit }) {
  useImmersive({ auto: true }); // on a phone, opened straight (or reloaded), it fills the screen too
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [phase, setPhase] = useState("lobby"); // lobby, play, end
  const [hud, setHud] = useState(null);
  const [end, setEnd] = useState(null);
  const [busy, setBusy] = useState(false);
  const canvas = useRef(null), stage = useRef(null);
  const game = useRef(null);
  const art = useRef(null);
  if (typeof window !== "undefined") window.__ramen = game; // for browser tests
  const finishRef = useRef(null);

  useEffect(() => {
    let dead = false;
    api("/plaza/ramen").then((s) => !dead && setState(s)).catch((e) => !dead && setError(e.message));
    // the pictures, and the belt drawn once as a strip that slides
    const bg = new Image(), sp = new Image();
    let left = 2;
    const ready = () => { if (--left === 0 && !dead) art.current = { bg, sp, belt: beltStrip() }; };
    bg.onload = ready; sp.onload = ready;
    bg.src = "/plaza/ramen_bg.png"; sp.src = "/plaza/ramen_sprites.png";
    return () => { dead = true; };
  }, []);

  // ---------------- the loop ----------------
  useEffect(() => {
    const cv = canvas.current;
    if (!cv) return;
    cv.width = W; cv.height = H;
    let raf, last = performance.now(), hudAt = 0;
    const loop = (now) => {
      const dt = document.hidden ? 0 : Math.min(0.05, (now - last) / 1000);
      last = now;
      const G = game.current;
      if (G) {
        step(G, dt);
        if (G.over && G.overT > 1 && !G.sent) finishRef.current?.();
        if (now - hudAt > 100) { hudAt = now; setHud(hudOf(G)); }
      }
      if (art.current) draw(cv.getContext("2d"), art.current, G, now / 1000);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  // keys 1-0: the ten ingredients
  useEffect(() => {
    const down = (e) => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
      const k = "1234567890".indexOf(e.key);
      if (k >= 0 && game.current) { e.preventDefault(); add(game.current, INGREDIENTS[k], true); }
    };
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, []);

  // ---------------- tap or drag from the trays ----------------
  const at = (e) => {
    const r = canvas.current.getBoundingClientRect();
    return { x: ((e.clientX - r.left) * W) / r.width, y: ((e.clientY - r.top) * H) / r.height };
  };
  const onDown = (e) => {
    const G = game.current;
    if (!G || G.over) return;
    const p = at(e), name = hitTest(p.x, p.y);
    if (!name) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture?.(e.pointerId);
    G.drag = { name, x: p.x, y: p.y, sx: p.x, sy: p.y, moved: false };
  };
  const onMove = (e) => {
    const G = game.current, p = at(e);
    if (G?.drag) {
      G.drag.x = p.x; G.drag.y = p.y;
      if (Math.hypot(p.x - G.drag.sx, p.y - G.drag.sy) > 6) G.drag.moved = true;
    }
    canvas.current.style.cursor = G && !G.over && hitTest(p.x, p.y) ? "pointer" : "default";
  };
  const onUp = () => {
    const G = game.current, D = G?.drag;
    if (!D) return;
    G.drag = null;
    if (!D.moved) add(G, D.name, true);                                        // a tap: it flies to the bowl
    else if (Math.abs(D.x - G.bowl.x) < 46 && Math.abs(D.y - BY) < 36) add(G, D.name, false); // dropped on the bowl
  };

  async function start(mode = "normal") {
    goReal();
    if (busy) return;
    setBusy(true); setEnd(null);
    try {
      const r = await api("/plaza/ramen/start", { method: "POST", body: { mode } });
      game.current = newShift(r.seed, r.shift, r.mode === "infinito");
      ramenSfx.start();
      setHud(hudOf(game.current));
      setPhase("play");
      // on a phone the kitchen, the order and the buttons together; on a big screen the kitchen in the middle
      const narrow = window.matchMedia("(max-width: 700px)").matches;
      (narrow ? stage.current : canvas.current)?.scrollIntoView({ behavior: "smooth", block: narrow ? "end" : "center" });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function finish() {
    const G = game.current;
    if (!G || G.sent) return;
    G.sent = true; G.over = true;
    try {
      const r = await api("/plaza/ramen/finish", { method: "POST", body: { shift: G.shift, log: G.log } });
      setEnd(r);
      setState((s) => ({ ...s, best: r.best, endless_best: r.endless_best, earned_today: r.earned_today, balance: r.balance,
        ...(r.ranking ? { ranking: r.ranking, week_best: r.week_best ? r.bowls : s.week_best } : {}) }));
    } catch (e) { setEnd({ error: e.message }); }
    setPhase("end");
    game.current = null;
  }
  finishRef.current = finish;

  if (error && !state) {
    return (
      <div className="sx ct pz">
        <section className="ct-card"><h2>No se pudo abrir el puesto</h2><p className="ct-muted">{error}</p></section>
      </div>
    );
  }

  const left = state ? Math.max(0, state.cap - state.earned_today) : 0;
  const rate = state?.endless_rate ?? ENDLESS_RATE;
  const tap = (name) => game.current && add(game.current, name, true);
  return (
    <div className="sx ct pz cv rm">
      <header className="ct-head">
        <div>
          <span className="eyebrow">Ciudad del Sótano</span>
          <h1>Puesto de <em>ramen</em></h1>
        </div>
        {state && (
          <div className="ct-stats">
            <span className="sx-stat"><b>{fmt(state.best)}</b> tu mejor turno</span>
            <span className="sx-stat"><b>{fmt(state.endless_best || 0)}</b> cuencos en infinito</span>
            <span className="sx-stat"><b>{fmt(state.earned_today)}</b> / {fmt(state.cap)} monedas hoy</span>
          </div>
        )}
      </header>

      <div className="rm-stage" ref={stage}>
        <div className="rm-wrap">
          <canvas ref={canvas} aria-label="La cocina del puesto de ramen" onPointerDown={onDown} onPointerMove={onMove}
            onPointerUp={onUp} onPointerCancel={() => game.current && (game.current.drag = null)} />
          <div className="rm-tools">
            <button type="button" className="ct-back" onClick={onExit}>← Plaza</button>
            {phase === "play" && <button type="button" className="ct-back" onClick={finish}>Terminar turno</button>}
          </div>
          {phase === "play" && hud && <Order hud={hud} className="rm-board" />}
          <div className="rm-labels" aria-hidden="true">
            {INGREDIENTS.map((n, i) => (
              <span key={n} style={{ left: `${(SOURCE[n].x / W) * 100}%` }}><kbd>{(i + 1) % 10}</kbd>{SHORT[n] || NAMES[n]}</span>
            ))}
          </div>
          {phase === "play" && hud?.streak > 0 && (
            <div className="rm-streak">Racha x{hud.streak}{hud.tip > 0 && <> · propina +{hud.tip}</>}</div>
          )}
        </div>

        {phase === "play" && hud && (
          <div className="rm-mobile">
            <Order hud={hud} className="rm-order" />
            <div className="rm-pad">
              {INGREDIENTS.map((n, i) => (
                <button key={n} type="button" onPointerDown={(e) => { e.preventDefault(); tap(n); }} aria-label={NAMES[n]}>
                  <i style={{ backgroundPosition: `${-i * 40}px -${(CELL_H * 40) / ICON}px` }} />
                  <span>{SHORT[n] || NAMES[n]}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {phase === "lobby" && state && (
          <GameStart title="Puesto de ramen" poster="/plaza/portadas/ramen.webp" back="Plaza" onBack={onExit}
            busy={busy} spots={[["¡A jugar!", [4.76, 71.43, 19.94, 7.94], () => start("normal")], ["Modo infinito", [4.76, 81.75, 19.94, 8.33], () => start("infinito")]]} ranking={state.ranking} unit="cuencos" me={me}
            stats={[[fmt(state.best), "tu mejor turno"], [fmt(state.endless_best || 0), "cuencos en infinito"], [`${fmt(state.earned_today)}/${fmt(state.cap)}`, "monedas hoy"]]}
            left={left > 0 ? `Hoy aún puedes ganar ${fmt(left)} monedas en el puesto.` : "Hoy ya ganaste el máximo de monedas en el puesto, pero puedes seguir cocinando por tu récord."}
            how={["Los cuencos llegan por la cinta. Mira el pedido en la pizarra.",
              "Toca (o arrastra) el caldo de las ollas y los ingredientes de las bandejas para echarlos al cuenco. Con teclado: 1…0.",
              "Cuando el cuenco está completo, sale solo. Un ingrediente de más, o un cuenco que llega al final de la cinta, es un fallo."]}
            note={`${BOWLS} cuencos por turno, o hasta ${MISTAKES} fallos. Cada cuenco paga 5 monedas, y la racha suma propina: +2 desde el 6.º seguido, hasta +10. Con racha, la cinta va más rápido.`}
            endless={`sin límite de cuencos, solo acaba con ${MISTAKES} fallos. Paga un ${Math.round((1 - rate) * 100)} % menos, y tus cuencos entran en el ranking de la semana.`} />
        )}

        {phase === "end" && end && (
          <section className="cv-panel rm-panel">
            {end.error ? (
              <><h2>Algo falló</h2><p className="ct-muted">{end.error}</p></>
            ) : (
              <>
                <span className="cv-sign">{end.mode === "infinito" ? "Modo infinito" : end.bowls >= BOWLS ? "¡Turno completo!" : end.mistakes >= MISTAKES ? "Demasiados fallos" : "Turno terminado"}</span>
                <h2>{end.bowls} {end.bowls === 1 ? "cuenco servido" : "cuencos servidos"}</h2>
                <p className="ct-muted">{end.mistakes} {end.mistakes === 1 ? "fallo" : "fallos"} · {fmt(end.earned)} monedas ganadas en el turno</p>
                <p className="cv-coins">{end.coins > 0 ? `+${fmt(end.coins)} ${end.coins === 1 ? "moneda" : "monedas"}` : end.earned_today >= end.cap ? "Hoy ya llegaste al máximo de monedas del puesto." : "Sin monedas esta vez."}</p>
                {end.mode === "infinito"
                  ? (end.top_of_week ? <p className="cv-best">¡Vas primero esta semana!</p> : end.new_best && end.bowls > 0 && <p className="cv-best">¡Tu récord en infinito!</p>)
                  : end.new_best && end.earned > 0 && <p className="cv-best">¡Tu mejor turno!</p>}
              </>
            )}
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={() => start(end.mode || "normal")} disabled={busy}>Otro turno</button>
              {end.mode !== "infinito" && <button type="button" className="ct-buy rm-endless" onClick={() => start("infinito")} disabled={busy}>Modo infinito</button>}
              <button type="button" className="cv-off" onClick={() => { setEnd(null); setPhase("lobby"); }}>Menú</button>
              <button type="button" className="cv-off" onClick={onExit}>Volver a la Plaza</button>
            </div>
          </section>
        )}
      </div>

      {phase === "end" && <WeekRanking state={state} me={me} unit="cuencos" empty="Nadie ha jugado al modo infinito esta semana. ¡Sé el primero!" />}
    </div>
  );
}

// the order: on the board on a big screen, under the kitchen on a phone
function Order({ hud, className }) {
  const need = [...new Set(hud.order.items)];
  return (
    <div className={className} aria-live="polite">
      <b className="rm-title">{hud.order.name}</b>
      <ul>
        {need.map((n) => {
          const want = count(hud.order.items, n), have = count(hud.items, n);
          return <li key={n} className={have >= want ? "ok" : ""}>{have >= want ? "✔ " : ""}{NAMES[n]}{want > 1 && ` x${want}`}</li>;
        })}
      </ul>
      <div className="rm-stats">
        <span><b>{hud.endless ? hud.made : `${hud.made}/${BOWLS}`}</b>Cuencos</span>
        <span><b>{hud.miss}/{MISTAKES}</b>Fallos</span>
        <span><b className="rm-coins">{hud.coins}</b>Monedas</span>
      </div>
    </div>
  );
}

function hudOf(G) {
  return { made: G.made, miss: G.miss, endless: G.endless, coins: G.endless ? Math.floor(coins(G.log) * ENDLESS_RATE) : coins(G.log), streak: G.streak, tip: tipOf(G.streak), order: G.bowl.order,
    items: [...G.bowl.items] };
}

// ---------------- the rules ----------------
function add(G, name, fly) {
  if (G.over) return;
  const B = G.bowl;
  if (B.x < 18 || G.t - B.born < BOWL_MIN) { popup(G, "Espera al cuenco", B.x < 18 ? 40 : B.x, BY - 40, "#ffd88a"); return; }
  if (fly) G.fly.push({ name, ...SOURCE[name], t: 0 });
  (BROTHS.includes(name) ? ramenSfx.pour : ramenSfx.drop)();
  if (count(B.items, name) >= count(B.order.items, name)) {
    const extra = count(B.order.items, name) > 0;
    B.items.push(name);
    miss(G, extra ? `¡Sobra ${NAMES[name].toLowerCase()}!` : `¡Este no lleva ${NAMES[name].toLowerCase()}!`);
    return;
  }
  B.items.push(name);
  if (done(B)) serve(G);
}

function serve(G) {
  const got = 5 + tipOf(G.streak);
  G.log += "O"; G.made += 1; G.streak += 1;
  ramenSfx.serve(got - 5);
  const shown = G.endless ? String(Math.round(got * ENDLESS_RATE * 10) / 10).replace(".", ",") : got;
  popup(G, got > 5 ? `+${shown} (propina)` : `+${shown}`, G.bowl.x, BY - 30, "#ffd34d");
  G.leaving.push({ ...G.bowl, how: "served", t: 0 });
  next(G);
}

function miss(G, why, fell = false) {
  G.log += "X"; G.miss += 1; G.streak = 0;
  (fell ? ramenSfx.spill : ramenSfx.miss)();
  popup(G, why, Math.max(60, Math.min(W - 60, G.bowl.x)), BY - 30, "#ff6b5b");
  G.leaving.push({ ...G.bowl, how: "spill", t: 0 });
  next(G);
}

function next(G) {
  if ((!G.endless && G.made >= BOWLS) || G.miss >= MISTAKES) { G.over = true; G.bowl = { ...newBowl(G), x: -999 }; return; }
  G.bowl = newBowl(G);
}

function popup(G, text, x, y, color) { G.popups.push({ text, x, y, color, t: 0 }); }

function step(G, dt) {
  if (!dt) return;
  G.t += dt;
  if (G.over) { G.overT += dt; }
  const v = (END - START) / crossTime(G.streak, G.made);
  if (!G.over) {
    G.belt += v * dt;
    G.bowl.x += v * dt;
    if (G.bowl.x > END) miss(G, "¡Se te pasó el cuenco!", true);
  }
  for (const L of G.leaving) { L.t += dt; if (L.how === "served") L.x += 300 * dt; }
  G.leaving = G.leaving.filter((L) => (L.how === "served" ? L.x < W + 60 : L.t < 0.7));
  G.fly = G.fly.filter((f) => (f.t += dt) < 0.22);
  G.popups = G.popups.filter((p) => (p.t += dt) < 1.2);
}

// ---------------- drawing ----------------
function beltStrip() {
  const c = document.createElement("canvas");
  c.width = W + 52; c.height = 64;
  const g = c.getContext("2d");
  g.fillStyle = "rgb(70,72,82)"; g.fillRect(0, 0, c.width, 64);
  for (let x = -26; x < c.width + 26; x += 26) {
    for (let y = 0; y < 64; y++) {
      const xx = x + Math.floor(y / 6);
      g.fillStyle = "rgb(46,48,58)"; g.fillRect(xx, y, 1, 1);
      g.fillStyle = "rgb(96,98,110)"; g.fillRect(xx + 1, y, 1, 1);
    }
  }
  g.fillStyle = "rgb(120,122,136)"; g.fillRect(0, 0, c.width, 2);
  g.fillStyle = "rgb(200,170,60)";
  for (let x = 20; x < c.width; x += 52) for (let k = 0; k < 5; k++) g.fillRect(x + k, 58 - (4 - k), 1, 2 * (4 - k) + 1);
  return c;
}

function drawBowl(ctx, sp, x, y, items) {
  const cell = (name, dx = 0, dy = 0) => {
    const i = LAYERS.indexOf(name);
    ctx.drawImage(sp, i * CELL_W, 0, CELL_W, CELL_H, Math.round(x - 48 + dx), Math.round(y - 26 + dy), CELL_W, CELL_H);
  };
  cell("bowl");
  // broth first, then noodles, then the toppings; a second one of something goes next to the first
  const sorted = [...items].sort((a, b) => INGREDIENTS.indexOf(a) - INGREDIENTS.indexOf(b));
  const seen = {};
  for (const n of sorted) {
    const k = (seen[n] = (seen[n] || 0) + 1) - 1;
    if (BROTHS.includes(n) && k > 0) continue;
    cell(n, k === 0 ? 0 : k % 2 ? 9 : -9, k === 0 ? 0 : 2);
  }
}

function drawIcon(ctx, sp, name, x, y, s = 1) {
  const i = INGREDIENTS.indexOf(name);
  ctx.drawImage(sp, i * ICON, CELL_H, ICON, ICON, Math.round(x - (ICON * s) / 2), Math.round(y - (ICON * s) / 2), ICON * s, ICON * s);
}

function draw(ctx, A, G, now) {
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(A.bg, 0, 0);
  const off = ((G?.belt || now * 30) % 52 + 52) % 52;
  ctx.drawImage(A.belt, Math.round(off) - 52, 164);
  if (!G) {
    // between shifts: a bowl of the house special waiting on the counter
    drawBowl(ctx, A.sp, 192, BY, ["picante", "fideos", "huevo", "chashu", "nori", "chile"]);
    return;
  }
  // the order's picture on the board
  ctx.save();
  ctx.translate(263, 58); ctx.scale(0.56, 0.56);
  drawBowl(ctx, A.sp, 0, 0, G.bowl.order.items);
  ctx.restore();

  for (const L of G.leaving) {
    ctx.save();
    if (L.how === "spill") {
      ctx.globalAlpha = Math.max(0, 1 - L.t / 0.7);
      ctx.translate(L.x, BY + 20); ctx.rotate(Math.min(0.9, L.t * 3)); ctx.translate(-L.x, -BY - 20);
    }
    drawBowl(ctx, A.sp, L.x, BY, L.items);
    ctx.restore();
  }
  const B = G.bowl;
  if (B.x > -60) {
    drawBowl(ctx, A.sp, B.x, BY, B.items);
    // steam
    ctx.fillStyle = "rgba(240,230,230,0.16)";
    for (let k = 0; k < 3; k++) {
      const p = (now * 0.6 + k / 3) % 1;
      ctx.beginPath();
      ctx.arc(B.x - 12 + k * 12 + Math.sin(now * 2 + k) * 3, BY - 12 - p * 26, 3 + p * 4, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  // ingredients on their way to the bowl
  for (const f of G.fly) {
    const k = f.t / 0.22;
    drawIcon(ctx, A.sp, f.name, f.x + (B.x - f.x) * k, f.y + (BY - 4 - f.y) * k - Math.sin(k * Math.PI) * 24);
  }
  if (G.drag?.moved) drawIcon(ctx, A.sp, G.drag.name, G.drag.x, G.drag.y, 1.5);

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
}
