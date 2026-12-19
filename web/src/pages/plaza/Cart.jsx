import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";
import { BUZZ, buzz } from "../../buzz.js";
import { goReal, useImmersive } from "../../immersive.js";
import { cartSfx, rumble } from "../../sound.js";
import { MINI, sheetOf } from "./engine.js";
import { AIR, COMBO_GAP, MULT_MAX, POINTS, SECTION, SPIN, STAND, WAVE, section, speedOf } from "./track.js";
import { GameStart } from "./Loading.jsx";
import "../staff/staff.css";
import "../city/city.css";
import "./plaza.css";
import "./cart.css";

// Las vías del Sótano: a mine cart ride through the tunnels under the city. Lean into the curves, do tricks on the
// straights, and at each station decide: get off with your points, or keep going (and risk half of what comes next).

const W = 320;              // the canvas is drawn this wide and scaled up (pixel art)
const DRAW = 64;            // segments drawn ahead
const NEAR = 0.7;           // the nearest ring, in segments
const CAM_H = 1.15;         // the camera over the rails
const CURVE_K = 0.032;
// the tunnel's cross-section, in world units (y up from the rails), and the colour of each face
const SECTION_PTS = [[-1.3, 0], [1.3, 0], [1.75, 0.9], [1.65, 1.95], [0.95, 2.65], [-0.95, 2.65], [-1.65, 1.95], [-1.75, 0.9]];
// warm stone, like an old mine lit by lanterns: the floor is packed earth, the walls big stones, the ceiling darker
const FACE = [[84, 62, 46], [112, 84, 66], [120, 90, 71], [92, 71, 58], [72, 55, 47], [92, 71, 58], [120, 90, 71], [112, 84, 66]];
const GLOW = [255, 132, 56];
const STONES = 12;          // segments this near get their stones drawn (further away the wall is plain)
const BEVEL = 4;            // and this near, each stone a lighter middle too
const TIPS = { curve: "No te inclinaste en la curva.", wrong: "Te inclinaste hacia el lado contrario.", air: "La curva te pilló en el aire.",
  wave: "Soltaste la mano en plena curva.", beam: "Te diste con una viga baja.", spin: "Aterrizaste a medio giro." };

const fmt = (n) => Math.floor(n).toLocaleString("es-ES");

function newGame(seed, run, demo = false) {
  return { seed, run, demo, z: 0, v: demo ? 4 : speedOf(0), k: 0, start: 0, track: section(seed, 0), next: 1,
    score: 0, banked: 0, combo: 0, last: -99, t: 0, lean: 0, stand: false, duck: false, air: 0, spin: null, wave: 0,
    wheelie: 0, popups: [], dead: null, crashT: 0, stopped: false, stations: 0 };
}

// Opened inside the Plaza (Plaza.jsx), which stays connected behind it: onExit goes back to the square.
export default function Cart({ me: given = null, onExit }) {
  useImmersive({ auto: true }); // on a phone, opened straight (or reloaded), it fills the screen too
  const [me, setMe] = useState(given);
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [phase, setPhase] = useState("lobby"); // lobby, ride, station, end
  const [rules, setRules] = useState(false);
  const [hud, setHud] = useState(null);
  const [end, setEnd] = useState(null);
  const [busy, setBusy] = useState(false);
  const canvas = useRef(null), stage = useRef(null);
  const game = useRef(newGame(7, null, true));
  const held = useRef({ left: false, right: false, duck: false });
  if (typeof window !== "undefined") window.__cart = game; // for browser tests
  const phaseRef = useRef(phase);
  phaseRef.current = phase;

  useEffect(() => {
    let dead = false;
    // who you are comes from the Plaza: only the ride's own state is asked here
    Promise.all([given ? given : api("/plaza/me"), api("/plaza/cart")])
      .then(([m, s]) => { if (!dead) { setMe(m); setState(s); } })
      .catch((e) => !dead && setError(e.message));
    return () => { dead = true; };
  }, []);

  // ---------------- the loop ----------------
  useEffect(() => {
    const cv = canvas.current, st = stage.current;
    if (!cv || !st) return;
    const fit = () => {
      const r = st.getBoundingClientRect();
      // on a tall phone screen fewer, bigger pixels, so the cart isn't tiny
      const w = r.height > r.width ? 210 : W;
      cv.width = w;
      cv.height = Math.max(150, Math.min(640, Math.round((w * r.height) / Math.max(1, r.width))));
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(st);
    let raf, last = performance.now(), hudAt = 0;
    const loop = (now) => {
      const dt = document.hidden ? 0 : Math.min(0.05, (now - last) / 1000);
      last = now;
      const G = game.current;
      step(G, dt, held.current);
      if (G.stopped && phaseRef.current === "ride") setPhase("station");
      if (G.dead && G.crashT > 1.3 && !G.reported) { G.reported = true; finish(false); }
      draw(cv.getContext("2d"), cv.width, cv.height, G, me);
      rumble(G.demo || G.dead || G.stopped || phaseRef.current !== "ride" ? 0 : Math.min(1, G.v / 12));
      if (now - hudAt > 100 && !G.demo) { hudAt = now; setHud(hudOf(G)); }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); rumble(0); };
  }, [me]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------- keys ----------------
  useEffect(() => {
    const K = { ArrowLeft: "left", KeyA: "left", ArrowRight: "right", KeyD: "right", ArrowDown: "duck", KeyS: "duck",
      ArrowUp: "stand", KeyW: "stand", Space: "jump", KeyQ: "wave" };
    const down = (e) => {
      const a = K[e.code];
      if (!a || phaseRef.current !== "ride") return;
      if (e.target.closest?.("input, textarea")) return;
      e.preventDefault();
      if (e.repeat) return;
      act(a, true);
    };
    const up = (e) => { const a = K[e.code]; if (a) act(a, false); };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); };
  }, []);

  function act(a, on) {
    const G = game.current, H = held.current;
    if (a === "left" || a === "right") {
      H[a] = on;
      if (on && G.air > 0 && !G.spin && !G.dead) { G.spin = { dir: a === "left" ? -1 : 1, t: 0 }; cartSfx.spin(); } // a spin, in the air
      return;
    }
    if (a === "duck") { H.duck = on; if (on) G.stand = false; return; }
    if (!on || G.dead || G.stopped || G.demo) return;
    if (a === "jump" && G.air <= 0 && !H.duck) { G.air = AIR; G.spin = null; cartSfx.jump(); }
    if (a === "stand" && G.air <= 0) G.stand = !G.stand;
    if (a === "wave" && G.wave <= 0 && G.air <= 0) { G.wave = WAVE; cartSfx.wave(); trick(G, POINTS.wave, "¡Saludo!"); }
  }

  async function start() {
    goReal();
    if (busy) return;
    setBusy(true); setEnd(null);
    try {
      const r = await api("/plaza/cart/start", { method: "POST", body: {} });
      held.current = { left: false, right: false, duck: false };
      game.current = newGame(r.seed, r.run);
      setHud(hudOf(game.current));
      setPhase("ride");
      stage.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  function keepGoing() {
    const G = game.current;
    G.stopped = false; G.k += 1; G.start = G.stopAt; G.v = 2;
    setPhase("ride");
  }

  async function finish(getOff) {
    const G = game.current;
    if (G.sent) return;
    G.sent = true;
    const score = getOff ? Math.floor(G.score) : Math.floor(G.banked + (G.score - G.banked) / 2);
    try {
      const r = await api("/plaza/cart/finish", { method: "POST", body: { run: G.run, score, stations: G.stations } });
      setEnd({ ...r, why: G.dead, getOff, lost: Math.floor(G.score) - score });
      setState((s) => ({ ...s, best: r.best, earned_today: r.earned_today, ranking: r.ranking, balance: r.balance,
        week_best: Math.max(s?.week_best || 0, r.score) }));
    } catch (e) { setEnd({ error: e.message, why: G.dead }); }
    setPhase("end");
    game.current = newGame(G.seed + 1, null, true);
  }

  const pad = (a) => ({
    onPointerDown: (e) => { e.preventDefault(); e.currentTarget.setPointerCapture?.(e.pointerId); act(a, true); },
    onPointerUp: () => act(a, false), onPointerCancel: () => act(a, false), onLostPointerCapture: () => act(a, false),
    onContextMenu: (e) => e.preventDefault(),
  });

  if (error && !state) {
    return (
      <div className="sx ct pz">
        <section className="ct-card"><h2>No se pudieron abrir las vías</h2><p className="ct-muted">{error}</p></section>
      </div>
    );
  }

  const left = state ? Math.max(0, state.cap - state.earned_today) : 0;
  return (
    <div className="sx ct pz cv">
      <header className="ct-head">
        <div>
          <span className="eyebrow">Ciudad del Sótano</span>
          <h1>Las vías del <em>Sótano</em></h1>
        </div>
        {state && (
          <div className="ct-stats">
            <span className="sx-stat"><b>{fmt(state.best)}</b> tu récord</span>
            <span className="sx-stat"><b>{fmt(state.earned_today)}</b> / {fmt(state.cap)} monedas hoy</span>
          </div>
        )}
      </header>

      <div className="ct-stage pz-stage cv-stage" ref={stage}>
        <canvas ref={canvas} aria-label="El túnel de las vías" />
        <div className="cv-vignette" aria-hidden="true" />
        <div className="ct-tools">
          <button type="button" className="ct-back" onClick={onExit}>← Plaza</button>
        </div>

        {phase === "ride" && hud && (
          <div className="cv-hud" aria-live="off">
            <div><b>{fmt(hud.score)}</b><span>puntos</span></div>
            {hud.mult > 1 && <div className="cv-combo">x{hud.mult.toFixed(2).replace(/\.?0+$/, "")}</div>}
            <div className="cv-trip" title={`Hacia la estación ${hud.k + 1}`}>
              <span>Estación {hud.k + 1}</span>
              <i><i style={{ width: `${Math.round(hud.prog * 100)}%` }} /></i>
            </div>
          </div>
        )}

        {phase === "lobby" && state && (
          <GameStart title="Las vías del Sótano" poster="/plaza/portadas/vias.webp" back="Plaza" onBack={onExit} busy={busy}
            rules={rules} onRules={() => setRules((v) => !v)}
            spots={[["¡A jugar!", [70.31, 71.69, 20.39, 8.99], () => start()], ["Instrucciones", [70.31, 81.88, 20.39, 7.94], () => setRules((v) => !v)]]}
            ranking={state.ranking} unit="puntos" me={me}
            stats={[[fmt(state.best), "tu récord"], [fmt(state.week_best || 0), "esta semana"], [`${fmt(state.earned_today)}/${fmt(state.cap)}`, "monedas hoy"]]}
            left={left > 0 ? `Hoy aún puedes ganar ${fmt(left)} monedas (1 por cada 10 puntos).` : "Hoy ya ganaste el máximo de monedas, pero puedes seguir jugando por el récord."}
            how={[<><kbd>←</kbd><kbd>→</kbd> Inclínate en las curvas, hacia donde avisa el farol. En las rectas vas sobre una rueda.</>,
              <><kbd>Espacio</kbd> Salta. En el aire, <kbd>←</kbd> o <kbd>→</kbd> da un giro.</>,
              <><kbd>↑</kbd> Ponte de pie: todo vale más, y pillas las linternas.</>,
              <><kbd>↓</kbd> Agáchate (mantén) para pasar bajo las vigas.</>,
              <><kbd>Q</kbd> Saluda. Nunca en una curva.</>]}
            note="Encadena trucos para subir el combo. En cada estación eliges: bajarte con tus puntos o seguir. Si vuelcas, pierdes la mitad de lo ganado desde la última estación." />
        )}

        {phase === "station" && (
          <section className="cv-panel cv-station">
            <span className="cv-sign">Estación {game.current.stations}</span>
            <h2>{fmt(game.current.score)} puntos</h2>
            <p className="ct-muted">+{POINTS.station} por llegar. Si te bajas ahora, te los llevas todos.
              Si sigues, va más rápido, y si vuelcas pierdes la mitad de lo que ganes desde aquí.</p>
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={keepGoing}>Seguir</button>
              <button type="button" className="cv-off" onClick={() => finish(true)}>Bajarme</button>
            </div>
          </section>
        )}

        {phase === "end" && end && (
          <section className="cv-panel">
            {end.error ? (
              <><h2>Algo falló</h2><p className="ct-muted">{end.error}</p></>
            ) : (
              <>
                <span className="cv-sign">{end.getOff ? "Te bajaste" : "¡Volcaste!"}</span>
                <h2>{fmt(end.score)} puntos</h2>
                {!end.getOff && end.why && <p className="ct-muted">{TIPS[end.why]}{end.lost > 0 && ` Perdiste ${fmt(end.lost)} puntos.`}</p>}
                <p className="cv-coins">{end.coins > 0 ? `+${fmt(end.coins)} ${end.coins === 1 ? "moneda" : "monedas"}` : end.earned_today >= end.cap ? "Hoy ya llegaste al máximo de monedas." : "Sin monedas esta vez."}</p>
                {end.new_best && <p className="cv-best">¡Nuevo récord personal!</p>}
              </>
            )}
            <div className="cv-row">
              <button type="button" className="ct-buy" onClick={start} disabled={busy}>Otra vez</button>
              <button type="button" className="cv-off" onClick={() => { setEnd(null); setPhase("lobby"); }}>Menú</button>
              <button type="button" className="cv-off" onClick={onExit}>Volver a la Plaza</button>
            </div>
          </section>
        )}

        {phase === "ride" && (
          <div className="cv-pad">
            <button type="button" className="cv-key cv-lean" aria-label="Inclinarse a la izquierda" {...pad("left")}>◀</button>
            <div className="cv-mid">
              <button type="button" className="cv-key" {...pad("jump")}>Saltar</button>
              <button type="button" className="cv-key" {...pad("stand")}>De pie</button>
              <button type="button" className="cv-key" {...pad("duck")}>Agacharse</button>
              <button type="button" className="cv-key" aria-label="Saludar" {...pad("wave")}>👋</button>
            </div>
            <button type="button" className="cv-key cv-lean" aria-label="Inclinarse a la derecha" {...pad("right")}>▶</button>
          </div>
        )}
      </div>

      {state && (
        <section className="ct-card cv-rank">
          <header><h2>Ranking de la semana</h2><span className="ct-muted">Tu mejor marca: {fmt(state.week_best)}</span></header>
          {state.ranking.length ? (
            <ol>
              {state.ranking.map((r, i) => (
                <li key={r.id} className={me && r.id === me.id ? "me" : ""}>
                  <span className="cv-pos">{i + 1}</span>
                  {r.avatar ? <img src={r.avatar} alt="" referrerPolicy="no-referrer" /> : <span className="pz-noface" />}
                  <span className="cv-name">{r.name}</span>
                  <b>{fmt(r.score)}</b>
                </li>
              ))}
            </ol>
          ) : <p className="ct-muted">Nadie ha bajado esta semana todavía. ¡Sé el primero!</p>}
        </section>
      )}
    </div>
  );
}

function hudOf(G) {
  return { score: G.score, mult: multOf(G), k: G.k, prog: Math.max(0, Math.min(1, (G.z - G.start) / SECTION)) };
}

const multOf = (G) => 1 + 0.25 * Math.min(Math.max(0, G.combo - 1), (MULT_MAX - 1) * 4);

function trick(G, points, label) {
  G.combo = G.t - G.last <= COMBO_GAP ? G.combo + 1 : 1;
  G.last = G.t;
  const got = points * multOf(G) * (G.stand ? STAND : 1);
  G.score += got;
  G.popups.push({ text: `${label} +${Math.round(got)}`, t: 0 });
  if (!G.demo) cartSfx.trick(G.combo);
}

function crash(G, why) {
  if (G.dead || G.demo) return;
  G.dead = why;
  G.crashT = 0;
  cartSfx.crash();
  buzz(BUZZ.crash);
  G.crashDir = G.lean || (G.track[Math.floor(G.z)]?.turn ? -G.track[Math.floor(G.z)].turn : 1);
}

// ---------------- the ride ----------------
function step(G, dt, H) {
  if (!dt) return;
  // more tunnel ahead (the next section joins on after this one)
  while (G.track.length < G.z + DRAW + 4) G.track = G.track.concat(section(G.seed, G.next++));
  if (G.dead) { G.crashT += dt; G.v = Math.max(0, G.v - 14 * dt); G.z += G.v * dt; return; }
  if (G.stopped) return;
  G.t += dt;
  G.lean = G.demo ? Math.sign(G.track[Math.floor(G.z) + 2]?.turn || 0) : (H.right ? 1 : 0) - (H.left ? 1 : 0);
  G.duck = !G.demo && H.duck && G.air <= 0;
  if (G.duck) G.stand = false;

  // speed: the section's speed, a little faster as it goes, braking into the station
  const base = G.demo ? 4 : speedOf(G.k) + ((G.z - G.start) / SECTION) * 0.8;
  let stopAt = -1; // the next station stop
  for (let i = Math.max(Math.floor(G.z), (G.stopAt ?? -1) + 1); i < G.track.length; i++) if (G.track[i].stop) { stopAt = i; break; }
  let v = Math.min(base, G.v + 3 * dt);
  if (!G.demo && stopAt > G.z && stopAt - G.z < 14) {
    v = Math.min(v, Math.max(1.2, (stopAt - G.z) * 0.9));
    if (G.braked !== stopAt) { G.braked = stopAt; cartSfx.brake(); }
  }
  G.v = v;
  const z0 = G.z;
  G.z += G.v * dt;

  const stand = G.stand ? STAND : 1;
  if (!G.demo) G.score += POINTS.ride * dt * stand;
  G.popups = G.popups.filter((p) => (p.t += dt) < 1.1);

  // in the air
  if (G.air > 0) {
    if (G.spin) G.spin.t += dt;
    G.air -= dt;
    if (G.air <= 0) {
      G.air = 0;
      if (!G.demo) cartSfx.land();
      if (G.spin && G.spin.t < SPIN) return crash(G, "spin");
      if (!G.demo) trick(G, G.spin ? POINTS.spin : POINTS.jump, G.spin ? "¡Giro!" : "Salto");
      G.spin = null;
    }
  }
  if (G.wave > 0) G.wave = Math.max(0, G.wave - dt);

  // what you go past
  for (let i = Math.floor(z0) + 1; i <= Math.floor(G.z); i++) {
    const s = G.track[i];
    if (!s) continue;
    if (!G.demo) {
      if (i % 2 === 0) cartSfx.clack(G.v / 12);
      if (s.warn) cartSfx.warn();
    }
    if (s.lantern && !s.got && (G.air > 0 || G.stand)) { s.got = true; if (!G.demo) { cartSfx.lantern(); trick(G, POINTS.lantern, "Linterna"); } }
    if (s.beam && !G.demo) {
      if (!G.duck) return crash(G, "beam");
      cartSfx.duck();
      trick(G, POINTS.duck, "¡Por debajo!");
    }
  }
  const s = G.track[Math.floor(G.z)] || {};
  // the curves
  if (s.need && !G.demo) {
    if (G.air > 0) return crash(G, "air");
    if (G.wave > 0) return crash(G, "wave");
    if (G.lean !== s.turn) return crash(G, G.lean === -s.turn ? "wrong" : "curve");
  }
  // on one wheel along a straight
  if (G.lean && !s.turn && G.air <= 0 && !G.demo) {
    G.wheelie += dt;
    G.score += POINTS.wheelie * dt * multOf(G) * stand;
    if (G.wheelie >= 1 && !G.wheelieSaid) { G.wheelieSaid = true; trick(G, 0, "Sobre una rueda"); }
  } else { G.wheelie = 0; G.wheelieSaid = false; }
  if (G.t - G.last > COMBO_GAP) G.combo = 0;

  // the station
  if (!G.demo && stopAt >= 0 && G.z >= stopAt - 0.05) {
    G.z = stopAt; G.v = 0; G.stopped = true; G.stopAt = stopAt; G.stations += 1;
    G.score += POINTS.station; G.banked = G.score; G.combo = 0; G.stand = false;
    cartSfx.station();
  }
  if (G.demo && G.z > 4000) G.z = 0;
}

// ---------------- drawing ----------------
const clamp01 = (x) => Math.max(0, Math.min(1, x));
const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;

function lightAt(G, i, dz) {
  const s = G.track[i] || {};
  const fall = s.dark ? 0.34 : 0.11;
  const own = clamp01(0.92 / (1 + dz * fall)); // the near walls stay in the warm half-dark, lit by the lanterns
  const near = (i % 12 + 12) % 12, dist = Math.min(near, 12 - near); // the wall lanterns, one every 12
  const glow = s.dark ? 0 : clamp01(1 - dist / 4) * 0.55 * clamp01(1.6 / (1 + dz * 0.05));
  return { own, glow };
}

function shade(c, L, k = 1) {
  return [c[0] * L.own * k + GLOW[0] * L.glow * 0.45 * k, c[1] * L.own * k + GLOW[1] * L.glow * 0.45 * k, c[2] * L.own * k + GLOW[2] * L.glow * 0.45 * k];
}

function draw(ctx, w, h, G, me) {
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = "#050407";
  ctx.fillRect(0, 0, w, h);
  const hy = Math.round(h * 0.4), cx = w / 2, F = w * 0.62;
  const base = Math.floor(G.z), frac = G.z - base;
  const here = G.track[base] || { curve: 0 };

  // ring offsets: the tunnel bends with the curves
  const xs = [0];
  let dx = -here.curve * frac * CURVE_K;
  for (let i = 0; i <= DRAW; i++) { xs.push(xs[i] + dx); dx += (G.track[base + i]?.curve || 0) * CURVE_K; }
  // never at or behind the camera: the nearest ring would turn inside out and cover the screen
  const dzOf = (i) => Math.max(0.3, i - frac + NEAR);
  const xAt = (i) => { const a = Math.floor(i), t = i - a; return xs[a] + ((xs[a + 1] ?? xs[a]) - xs[a]) * t; };
  const P = (x, y, i) => { const s = F / dzOf(i); return [cx + (x + xAt(i) * 10) * s, hy + (CAM_H - y) * s]; };

  ctx.save();
  // the whole view leans a little into the curve
  ctx.translate(cx, h * 0.75); ctx.rotate(-(here.curve || 0) * 0.07 + (G.lean || 0) * 0.015); ctx.translate(-cx, -h * 0.75);

  for (let j = DRAW - 1; j >= 0; j--) {
    const idx = base + j, s = G.track[idx];
    if (!s) continue;
    const L = lightAt(G, idx, dzOf(j));
    const stripe = idx % 2 ? 0.92 : 1;
    const dz = dzOf(j);
    // the tunnel's faces: near ones as big stones in rows (the mortar is the face behind them), far ones plain
    for (let f = 0; f < SECTION_PTS.length; f++) {
      const p = SECTION_PTS[f], q = SECTION_PTS[(f + 1) % SECTION_PTS.length];
      if (f === 0 || f === 3 || f === 4 || f === 5 || dz > STONES || s.dark) { // the floor and the dark ceiling: plain
        quad(ctx, P(p[0], p[1], j), P(q[0], q[1], j), P(q[0], q[1], j + 1), P(p[0], p[1], j + 1), rgb(shade(FACE[f], L, stripe)));
        continue;
      }
      // the mortar (the face, dark), then all of a row's stones in one fill and their lit middles in another
      quad(ctx, P(p[0], p[1], j), P(q[0], q[1], j), P(q[0], q[1], j + 1), P(p[0], p[1], j + 1), rgb(shade(FACE[f], L, 0.42)));
      const at = (u, z) => P(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, z);
      const h0 = hash(idx * 13 + f), mid = (idx % 2 ? 0.34 : 0.62) + (h0 - 0.5) * 0.16; // uneven, and shifted every other row
      const cuts = [0, mid, 1], tone = 0.86 + hash(idx * 31 + f * 7) * 0.22;
      const zs = (k) => [j + 0.07 + hash(idx * 5 + f + k) * 0.06, j + 0.93 - hash(idx * 9 + f + k) * 0.06];
      ctx.fillStyle = rgb(shade(FACE[f], L, tone));
      ctx.beginPath();
      for (let k = 0; k < 2; k++) {
        const u0 = cuts[k] + 0.04, u1 = cuts[k + 1] - 0.04, [z0, z1] = zs(k);
        // a stone with its corners cut: rounder, like a cobble
        if (dz > 6) { path(ctx, [at(u0, z0), at(u1, z0), at(u1, z1), at(u0, z1)]); continue; } // too far to see its corners
        const um = (u1 - u0) * 0.14, zm = (z1 - z0) * 0.18;
        path(ctx, [at(u0 + um, z0), at(u1 - um, z0), at(u1, z0 + zm), at(u1, z1 - zm), at(u1 - um, z1), at(u0 + um, z1), at(u0, z1 - zm), at(u0, z0 + zm)]);
      }
      ctx.fill();
      if (dz < BEVEL) {
        ctx.fillStyle = rgb(shade(FACE[f], L, tone * 1.14));
        ctx.beginPath();
        for (let k = 0; k < 2; k++) {
          const u0 = cuts[k] + 0.04, u1 = cuts[k + 1] - 0.04, [z0, z1] = zs(k), du = (u1 - u0) * 0.22;
          path(ctx, [at(u0 + du, z0 + 0.14), at(u1 - du, z0 + 0.14), at(u1 - du * 1.4, z1 - 0.3), at(u0 + du * 1.4, z1 - 0.3)]);
        }
        ctx.fill();
      }
    }
    // the station platform, on the right
    if (s.station) { // the platform: its edge and its top
      quad(ctx, P(1.05, 0, j), P(1.05, 0.55, j), P(1.05, 0.55, j + 1), P(1.05, 0, j + 1), rgb(shade([96, 70, 52], L)));
      quad(ctx, P(1.05, 0.55, j), P(1.72, 0.55, j), P(1.72, 0.55, j + 1), P(1.05, 0.55, j + 1), rgb(shade([150, 118, 84], L, idx % 2 ? 0.92 : 1)));
      if (idx % 4 === 0) lantern(ctx, P(1.5, 1.75, j), F / dzOf(j), 0.9, true);
    }
    // sleepers (wide planks, a dark gap at their back) and iron rails
    quad(ctx, P(-0.98, 0.02, j + 0.42), P(0.98, 0.02, j + 0.42), P(0.98, 0.02, j + 0.5), P(-0.98, 0.02, j + 0.5), rgb(shade([46, 30, 22], L)));
    quad(ctx, P(-0.98, 0.03, j), P(0.98, 0.03, j), P(0.98, 0.03, j + 0.42), P(-0.98, 0.03, j + 0.42), rgb(shade([128, 86, 52], L, 0.9 + hash(idx) * 0.2)));
    for (const rx of [-0.45, 0.45]) {
      quad(ctx, P(rx - 0.05, 0.09, j), P(rx + 0.05, 0.09, j), P(rx + 0.05, 0.09, j + 1), P(rx - 0.05, 0.09, j + 1), rgb(shade([96, 96, 106], L)));
      if (dz < STONES) quad(ctx, P(rx - 0.015, 0.1, j), P(rx + 0.015, 0.1, j), P(rx + 0.015, 0.1, j + 1), P(rx - 0.015, 0.1, j + 1), rgb(shade([190, 186, 190], L)));
    }
    // a wooden frame every 5: two posts, a beam on top and braces in the corners, with a lit front and a darker side
    if (idx % 5 === 0) frame(ctx, P, j, L, dz);
    // a red lantern on the wall every 12
    if (idx % 12 === 0 && !s.dark) {
      const side = (idx / 12) % 2 ? 1 : -1;
      // hung from an iron arm on the wall
      const sc = F / dz, wall = P(side * 1.68, 2.0, j), tip = P(side * 1.42, 2.0, j);
      ctx.fillStyle = "#1c1614";
      ctx.fillRect(Math.min(wall[0], tip[0]), wall[1], Math.max(1, Math.abs(tip[0] - wall[0])), Math.max(1, sc * 0.03));
      ctx.fillRect(Math.min(wall[0], wall[0] + side), wall[1], Math.max(1, sc * 0.035), Math.max(1, sc * 0.22));
      lantern(ctx, P(side * 1.42, 1.62, j), sc, 1.5, true, G.t);
    }
    // the warning before a curve: a lantern with a chevron, on the side the curve goes
    if (s.warn) sign(ctx, P(s.warn * 1.45, 1.3, j), F / dzOf(j), s.warn, L);
    // a low beam: duck!
    if (s.beam) {
      rect(ctx, P(-1.7, 1.55, j), P(1.7, 1.28, j), rgb(shade([140, 84, 44], L)));
      for (let t = -1.4; t <= 1.4; t += 0.7) rect(ctx, P(t - 0.05, 1.28, j), P(t + 0.05, 1.12, j), rgb(shade([210, 40, 40], L)));
    }
    // a paper lantern over the track
    if (s.lantern && !s.got) lantern(ctx, P(0, 1.95, j), F / dzOf(j), 0.8, true);
    // the station sign
    if (s.stop) {
      const a = P(1.0, 2.1, j), b = P(1.6, 1.75, j), sc = F / dzOf(j);
      rect(ctx, a, b, rgb(shade([40, 24, 20], L)));
      if (sc > 18) {
        ctx.fillStyle = "#ffd88a"; ctx.font = `bold ${Math.max(5, Math.round(sc * 0.16))}px monospace`; ctx.textAlign = "center";
        ctx.fillText(`ESTACIÓN ${s.station}`, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + sc * 0.05);
      }
    }
  }
  ctx.restore();

  cart(ctx, w, h, G, me);

  // the warning at the edge of the screen: a curve is coming
  if (!G.dead && !G.demo) {
    const look = Math.ceil(G.v * 1.5) + 2;
    for (let i = 1; i < look; i++) {
      const s = G.track[base + i];
      if (s?.turn) {
        if (!(G.track[base]?.turn === s.turn)) edgeArrow(ctx, w, h, s.turn, G.t);
        break;
      }
    }
    for (let i = 1; i < Math.ceil(G.v * 1.2) + 2; i++) if (G.track[base + i]?.beam) { duckHint(ctx, w, h, G.t); break; }
  }
  // points popping up
  ctx.textAlign = "center";
  ctx.font = "bold 9px monospace";
  G.popups.forEach((p, i) => {
    ctx.globalAlpha = clamp01(1.2 - p.t);
    ctx.fillStyle = "#000"; ctx.fillText(p.text, cx + 1, h * 0.5 - p.t * 18 - i * 10 + 1);
    ctx.fillStyle = "#ffd34d"; ctx.fillText(p.text, cx, h * 0.5 - p.t * 18 - i * 10);
  });
  ctx.globalAlpha = 1;
}

// adds a closed shape to the path being built (many shapes, one fill)
function path(ctx, pts) {
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.closePath();
}

function quad(ctx, a, b, c, d, fill) {
  ctx.fillStyle = fill;
  ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.lineTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.closePath(); ctx.fill();
}
function rect(ctx, a, b, fill) {
  ctx.fillStyle = fill;
  ctx.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(1, Math.abs(b[0] - a[0])), Math.max(1, Math.abs(b[1] - a[1])));
}

const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

// a lantern's glow: a soft round light, drawn once and then only scaled
let GLOW_IMG = null;
function glowImg() {
  if (GLOW_IMG) return GLOW_IMG;
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,170,90,0.55)"); r.addColorStop(0.35, "rgba(255,110,50,0.22)"); r.addColorStop(1, "rgba(255,90,40,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  return (GLOW_IMG = c);
}

function frame(ctx, P, j, L, dz) {
  const front = rgb(shade([146, 96, 54], L)), side = rgb(shade([96, 62, 36], L)), edge = rgb(shade([186, 128, 72], L));
  for (const s of [-1, 1]) {
    // the post: its side (towards the middle), then its front
    quad(ctx, P(s * 1.38, 2.3, j), P(s * 1.38, 0, j), P(s * 1.38, 0, j + 0.22), P(s * 1.38, 2.3, j + 0.22), side);
    quad(ctx, P(s * 1.64, 2.3, j), P(s * 1.38, 2.3, j), P(s * 1.38, 0, j), P(s * 1.64, 0, j), front);
    if (dz < STONES) quad(ctx, P(s * 1.4, 2.3, j), P(s * 1.36, 2.3, j), P(s * 1.36, 0, j), P(s * 1.4, 0, j), edge);
    // a brace in the corner
    quad(ctx, P(s * 1.38, 1.85, j), P(s * 1.38, 1.7, j), P(s * 0.95, 2.16, j), P(s * 0.8, 2.16, j), side);
  }
  // the beam on top: its underside, then its front
  quad(ctx, P(-1.64, 2.16, j), P(1.64, 2.16, j), P(1.64, 2.16, j + 0.22), P(-1.64, 2.16, j + 0.22), side);
  quad(ctx, P(-1.7, 2.46, j), P(1.7, 2.46, j), P(1.7, 2.16, j), P(-1.7, 2.16, j), front);
  if (dz < STONES) quad(ctx, P(-1.7, 2.46, j), P(1.7, 2.46, j), P(1.7, 2.42, j), P(-1.7, 2.42, j), edge);
}

function lantern(ctx, p, sc, size, string, t = 0) {
  const r = Math.max(1, sc * 0.12 * size);
  if (r < 0.6) return;
  const gr = r * (7 + Math.sin(t * 9 + p[0]) * 0.4); // it flickers a little
  ctx.globalCompositeOperation = "lighter";
  ctx.drawImage(glowImg(), p[0] - gr, p[1] - gr, gr * 2, gr * 2);
  ctx.globalCompositeOperation = "source-over";
  // sparks floating up from the near ones
  if (t && r > 3) {
    ctx.fillStyle = "#ffc36a";
    for (let k = 0; k < 4; k++) {
      const u = (t * 0.6 + k * 0.27) % 1;
      ctx.globalAlpha = 1 - u;
      ctx.fillRect(Math.round(p[0] + Math.sin(k * 2.3 + t * 2) * r * 1.6), Math.round(p[1] - r * 1.6 - u * r * 6), 1, 1);
    }
    ctx.globalAlpha = 1;
  }
  if (string) { ctx.fillStyle = "#1a1210"; ctx.fillRect(p[0], p[1] - r * 4, Math.max(1, r * 0.15), r * 3); }
  ctx.fillStyle = "#d4352b";
  ctx.fillRect(p[0] - r, p[1] - r * 1.2, r * 2, r * 2.4);
  ctx.fillStyle = "#e8b04a";
  ctx.fillRect(p[0] - r * 0.8, p[1] - r * 1.5, r * 1.6, Math.max(1, r * 0.35));
  ctx.fillRect(p[0] - r * 0.8, p[1] + r * 1.15, r * 1.6, Math.max(1, r * 0.35));
  ctx.fillStyle = "#ff9a6a";
  ctx.fillRect(p[0] - r * 0.3, p[1] - r * 0.8, Math.max(1, r * 0.6), r * 1.6);
}

function sign(ctx, p, sc, dir, L) {
  const r = Math.max(1, sc * 0.22);
  ctx.fillStyle = rgb(shade([200, 50, 40], { own: Math.max(L.own, 0.6), glow: 0 }));
  ctx.fillRect(p[0] - r, p[1] - r * 1.3, r * 2, r * 2.6);
  ctx.strokeStyle = "#ffd34d"; ctx.lineWidth = Math.max(1, r * 0.35);
  ctx.beginPath();
  ctx.moveTo(p[0] - dir * r * 0.4, p[1] - r * 0.7); ctx.lineTo(p[0] + dir * r * 0.45, p[1]); ctx.lineTo(p[0] - dir * r * 0.4, p[1] + r * 0.7);
  ctx.stroke();
}

function edgeArrow(ctx, w, h, dir, t) {
  if (Math.floor(t * 6) % 2) return;
  const x = dir > 0 ? w - 22 : 22, y = h * 0.42;
  ctx.fillStyle = "rgba(212,53,43,0.92)";
  ctx.fillRect(x - 10, y - 14, 20, 28);
  ctx.strokeStyle = "#ffd34d"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(x - dir * 4, y - 8); ctx.lineTo(x + dir * 5, y); ctx.lineTo(x - dir * 4, y + 8); ctx.stroke();
}

function duckHint(ctx, w, h, t) {
  if (Math.floor(t * 6) % 2) return;
  ctx.fillStyle = "rgba(14,9,10,0.85)";
  ctx.fillRect(w / 2 - 30, 26, 60, 14);
  ctx.fillStyle = "#ffd34d"; ctx.font = "bold 9px monospace"; ctx.textAlign = "center";
  ctx.fillText("¡AGÁCHATE!", w / 2, 36);
}

// ---------------- the cart and you in it ----------------
function cart(ctx, w, h, G, me) {
  const bottom = Math.round(h * 0.9) - 10;
  let x = w / 2, y = bottom, rot = (G.lean || 0) * (G.track[Math.floor(G.z)]?.turn ? 0.16 : 0.24);
  if (G.air > 0) y -= Math.sin((1 - G.air / AIR) * Math.PI) * 30;
  let sx = 1;
  if (G.spin) sx = Math.cos(Math.min(1, G.spin.t / SPIN) * Math.PI * 2);
  if (G.dead) {
    const t = G.crashT;
    x += G.crashDir * t * 140; y -= Math.sin(Math.min(t, 1) * Math.PI) * 30 - t * t * 40; rot = G.crashDir * t * 4;
  }
  // its light on the floor
  ctx.globalAlpha = 0.12;
  ctx.fillStyle = "#ffb070";
  ctx.beginPath(); ctx.ellipse(w / 2, bottom - 6, 60, 12, 0, 0, Math.PI * 2); ctx.fill();
  ctx.globalAlpha = 1;

  ctx.save();
  ctx.translate(Math.round(x), Math.round(y));
  ctx.rotate(rot);
  ctx.scale(Math.abs(sx) < 0.12 ? 0.12 * Math.sign(sx || 1) : sx, 1);
  // the rider: from behind (or from the front, half way round a spin)
  const sheet = me ? sheetOf(me.id, me.v) : null;
  const top = -34; // the cart's rim
  const lift = G.stand ? -14 : G.duck ? 30 : 10; // the sprite's feet: on the rim, deep in, or sitting
  if (sheet?.ready) {
    const row = sx < 0 ? 0 : 3;
    ctx.drawImage(sheet.night, 0, row * MINI.h, MINI.w, MINI.h, -MINI.w, top + lift - MINI.h * 2 + 4, MINI.w * 2, MINI.h * 2);
    if (G.wave > 0) { // one arm up, waving
      const k = Math.sin(G.wave * 18) * 3;
      ctx.fillStyle = "#e9c3a0";
      ctx.fillRect(11 + k, top + lift - 52, 5, 6);
      ctx.fillStyle = "#3a2d4a";
      ctx.fillRect(11 + k / 2, top + lift - 46, 4, 14);
    }
  } else {
    ctx.fillStyle = "#2a2230";
    ctx.fillRect(-12, top + lift - 40, 24, 44);
  }
  // the cart, from behind: wooden planks, iron bands, gold rivets
  const tw = 34, bw = 28, hh = 34;
  quad(ctx, [-tw, top], [tw, top], [bw, 0], [-bw, 0], "#7a4a2a");
  ctx.fillStyle = "#5a341c";
  for (let yy = top + 7; yy < 0; yy += 7) {
    const k = (yy - top) / hh, half = tw + (bw - tw) * k;
    ctx.fillRect(-half, yy, half * 2, 1);
  }
  ctx.fillStyle = "#2b2b30";
  ctx.fillRect(-tw - 1, top - 2, tw * 2 + 2, 4);
  ctx.fillRect(-bw - 1, -4, bw * 2 + 2, 4);
  ctx.fillStyle = "#e0b04a";
  for (const rx of [-tw + 3, tw - 5]) ctx.fillRect(rx, top - 1, 2, 2);
  for (const rx of [-bw + 3, bw - 5]) ctx.fillRect(rx, -3, 2, 2);
  // the wheels (one lifted on a wheelie)
  const lifted = G.lean && !G.track[Math.floor(G.z)]?.turn && G.air <= 0 ? G.lean : 0;
  ctx.fillStyle = "#16151a";
  ctx.fillRect(-bw - 2, lifted < 0 ? -6 : -2, 9, 8);
  ctx.fillRect(bw - 7, lifted > 0 ? -6 : -2, 9, 8);
  // its lantern, on a pole
  ctx.fillStyle = "#2b2b30"; ctx.fillRect(tw - 4, top - 22, 2, 22);
  lantern(ctx, [tw - 3, top - 22], 18, 0.9);
  ctx.restore();
}
