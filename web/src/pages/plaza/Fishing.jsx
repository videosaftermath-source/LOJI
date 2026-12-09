import { useEffect, useRef, useState } from "react";
import { api, formatNumber } from "../../api.js";
import { BUZZ, buzz } from "../../buzz.js";

// Fishing at the end of a pier (core/city/fishing.py decides the fish; this only plays it).
//   idle -> hold to charge the cast -> waiting (float in the water) -> bite (tap!) -> fight (hold to lift your zone
//   and keep the fish inside) -> result (the fish goes to your basket).
// The page tells the others what you're doing (send {t: "fish"}), so they see your rod and your catch.

// Common, uncommon and rare fish are cozy; epic and legendary ones keep half of the old bite (0 = cozy, 1 = the old fight).
const HARD = { epico: 0.5, legendario: 0.5 };
const mix = (F, cozy, hard) => cozy + F.hard * (hard - cozy);
const FIGHT_MIN_OLD = { 1: 2.0, 2: 3.0, 3: 4.0, 4: 5.0, 5: 6.5 };
const FIGHT_MIN = { 1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0, 5: 3.5 }; // same as the server: a perfect fight lasts a bit more
const FISH_W = 32, FISH_H = 16;
const RARITY_COLOR = { comun: "#c9c2bb", poco: "#7fd88a", raro: "#6cb8ff", epico: "#c08bff", legendario: "#ffc94d" };

function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export function FishSprite({ index, scale = 3 }) {
  return (
    <span className="pz-fish-sprite" aria-hidden
      style={{ width: FISH_W * scale, height: FISH_H * scale, backgroundSize: `${20 * FISH_W * scale}px ${FISH_H * scale}px`, backgroundPosition: `-${index * FISH_W * scale}px 0` }} />
  );
}

export default function Fishing({ me, spot, night, send, onExit, onBalance }) {
  const [state, setState] = useState(null); // the rod, the basket, today's sales (GET /api/plaza/fish)
  const [phase, setPhase] = useState("idle");
  const [power, setPower] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [panel, setPanel] = useState(null); // "basket" | "rod"
  const [busy, setBusy] = useState(false);
  const [side, setSide] = useState(spot.side);
  const cast = useRef(null);
  const timers = useRef([]);
  const charge = useRef(null);
  const fight = useRef(null);
  const fightCanvas = useRef(null);

  const later = (fn, ms) => timers.current.push(setTimeout(fn, ms));
  const clear = () => { timers.current.forEach(clearTimeout); timers.current = []; };

  useEffect(() => {
    api("/plaza/fish").then(setState).catch((e) => setError(e.message));
    return () => { clear(); cancelAnimationFrame(charge.current?.raf); cancelAnimationFrame(fight.current?.raf); };
  }, []);

  // stand at the end of the pier, facing the water
  useEffect(() => {
    me.dir = side; me.path = []; me.walking = false;
    me.fish = { s: "idle", side, fx: null, fy: null };
    send({ t: "fish", s: "idle", side });
    return () => { me.fish = null; send({ t: "fish", s: "off" }); };
  }, [side]);

  function show(s, extra = {}) {
    me.fish = { ...me.fish, s, side, ...extra };
    send({ t: "fish", s, side, fx: me.fish.fx, fy: me.fish.fy });
  }

  // ---------------- cast: hold to charge, let go to throw ----------------
  function startCharge(ev) {
    if ((phase !== "idle" && phase !== "result") || busy) return;
    ev.preventDefault();
    setError(null); setResult(null); setPanel(null);
    const t0 = performance.now();
    const tick = (now) => {
      const t = ((now - t0) / 1100) % 2;
      const p = t < 1 ? t : 2 - t; // goes up and down until you let go
      charge.current.p = p; setPower(p);
      charge.current.raf = requestAnimationFrame(tick);
    };
    charge.current = { p: 0, raf: requestAnimationFrame(tick) };
    setPhase("charge");
  }

  async function release() {
    if (phase !== "charge" || !charge.current) return;
    cancelAnimationFrame(charge.current.raf);
    const p = charge.current.p;
    charge.current = null;
    setPower(0);
    const dist = 22 + p * 70;
    const fx = Math.round(me.x + (side === "left" ? -dist : dist)), fy = Math.round(me.y + 2);
    setPhase("waiting");
    show("wait", { fx, fy });
    try {
      const c = await api("/plaza/fish/cast", { method: "POST", body: { power: p, night } });
      cast.current = c;
      later(() => { setPhase("bite"); show("bite"); buzz(BUZZ.bite); later(() => miss("Tarde: el pez se llevó el cebo."), c.window * 1000 + 300); }, c.bite_in * 1000);
    } catch (e) { setError(e.message); setPhase("idle"); show("idle", { fx: null, fy: null }); }
  }

  function miss(why) {
    clear();
    setPhase("idle"); setError(why); show("idle", { fx: null, fy: null });
    cast.current = null;
  }

  function reelIn() { // give up before it bites
    clear(); cast.current = null; setPhase("idle"); show("idle", { fx: null, fy: null });
  }

  // ---------------- bite: tap in time ----------------
  async function hook() {
    if (!cast.current || busy) return;
    if (phase !== "bite") return; // tapping while you wait does nothing: no rush
    clear(); setBusy(true);
    try {
      const h = await api("/plaza/fish/hook", { method: "POST", body: { cast: cast.current.cast } });
      if (!h.hooked) return miss(h.why);
      startFight(h);
    } catch (e) { miss(e.message); } finally { setBusy(false); }
  }

  // ---------------- fight ----------------
  function startFight(h) {
    const zone = state?.rod?.zone || 0.26;
    const R = rng(h.seed);
    const d = h.difficulty;
    const H = { hard: HARD[h.rarity] || 0 };
    const fill = mix(H, 0.65 / (FIGHT_MIN[d] + 1.0), 0.7 / (FIGHT_MIN_OLD[d] + 1.2));
    const F = { hard: H.hard, zone: zone - mix(H, 0, 0.06), pos: 0.1, vel: 0, fish: 0.5, target: 0.5, nextMove: mix(H, 0.8, 0), progress: mix(H, 0.35, 0.3), hold: false, t: 0, d, moves: h.moves, R, rarity: h.rarity, fill, done: false };
    fight.current = F;
    setPhase("fight"); show("reel");
    let last = performance.now();
    const loop = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      stepFight(F, dt);
      drawFight(fightCanvas.current, F);
      if (F.progress >= 1) return land(true);
      if (F.progress <= 0) return land(false);
      F.raf = requestAnimationFrame(loop);
    };
    F.raf = requestAnimationFrame(loop);
  }

  async function land(ok) {
    const F = fight.current;
    if (!F || F.done) return;
    F.done = true;
    cancelAnimationFrame(F.raf);
    setBusy(true);
    try {
      const r = await api("/plaza/fish/land", { method: "POST", body: { cast: cast.current?.cast, ok } });
      if (r.landed) {
        setResult(r);
        buzz(BUZZ.catch);
        setState((s) => s && { ...s, basket: [...s.basket, { fish: r.fish.id, size: r.size, price: r.fish.price }] });
        me.fish = { ...me.fish, s: "idle", fx: null, fy: null };
        send({ t: "catch", f: `${r.fish.name} · ${r.size} cm` }); // the others put my rod back up when they see the catch
        setPhase("result");
      } else miss(r.why);
    } catch (e) { miss(e.message); } finally { setBusy(false); cast.current = null; fight.current = null; }
  }

  // ---------------- basket and rod ----------------
  async function sell() {
    setBusy(true); setError(null);
    try {
      const r = await api("/plaza/fish/sell", { method: "POST", body: {} });
      onBalance?.(r.balance);
      const s = await api("/plaza/fish");
      setState(s);
      setError(`Vendiste ${r.sold} ${r.sold === 1 ? "pez" : "peces"} por ${formatNumber(r.coins)} monedas.${r.kept ? ` ${r.kept} se quedan en la cesta para mañana.` : ""}`);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function upgrade() {
    setBusy(true); setError(null);
    try {
      const s = await api("/plaza/fish/upgrade", { method: "POST", body: {} });
      setState(s); onBalance?.(s.balance);
      setError(`¡Ahora tienes la ${s.rod.name}!`);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  const fishById = Object.fromEntries((state?.fish || []).map((f) => [f.id, f]));
  const basketValue = (state?.basket || []).reduce((a, f) => a + f.price, 0);
  const left = state ? state.cap - state.sold_today : 0;
  const holdProps = {
    onPointerDown: (e) => { if (fight.current) { fight.current.hold = true; e.preventDefault(); } },
    onPointerUp: () => { if (fight.current) fight.current.hold = false; },
    onPointerLeave: () => { if (fight.current) fight.current.hold = false; },
    onPointerCancel: () => { if (fight.current) fight.current.hold = false; },
  };

  useEffect(() => { // space bar: charge, hook and reel
    const down = (e) => {
      if (e.code !== "Space" || e.target.closest?.("input, textarea")) return;
      e.preventDefault();
      if (e.repeat) return;
      if (phase === "idle" || phase === "result") startCharge(e);
      else if (phase === "waiting" || phase === "bite") hook();
      else if (fight.current) fight.current.hold = true;
    };
    const up = (e) => {
      if (e.code !== "Space") return;
      if (phase === "charge") release();
      if (fight.current) fight.current.hold = false;
    };
    addEventListener("keydown", down); addEventListener("keyup", up);
    return () => { removeEventListener("keydown", down); removeEventListener("keyup", up); };
  });

  return (
    <div className="pz-fishing">
      {phase === "fight" && (
        <div className="pz-fight" {...holdProps}>
          <canvas ref={fightCanvas} width={84} height={300} />
          <p>Mantén pulsado para subir · suelta para bajar</p>
        </div>
      )}

      {result && phase === "result" && (
        <div className="pz-catch" style={{ "--rc": RARITY_COLOR[result.fish.rarity] }}>
          <FishSprite index={result.fish.sprite} scale={4} />
          <div>
            <span className="pz-rarity">{result.fish.rarity_name}</span>
            <b>{result.fish.name}</b>
            <span>{result.size} cm · vale {formatNumber(result.fish.price)} monedas</span>
          </div>
        </div>
      )}

      {panel === "basket" && state && (
        <div className="pz-fish-panel">
          <header><b>Tu cesta</b><span>{state.basket.length}/{state.basket_max}</span></header>
          {state.basket.length === 0 ? <p className="ct-muted">Vacía. ¡A pescar!</p> : (
            <ul>
              {Object.entries(state.basket.reduce((m, f) => ((m[f.fish] = m[f.fish] || { n: 0, coins: 0 }), m[f.fish].n++, m[f.fish].coins += f.price, m), {})).map(([id, g]) => (
                <li key={id}><FishSprite index={fishById[id]?.sprite ?? 0} scale={1.5} /><span>{fishById[id]?.name || id}{g.n > 1 && ` ×${g.n}`}</span><b>{formatNumber(g.coins)}</b></li>
              ))}
            </ul>
          )}
          <p className="ct-muted">Hoy has vendido {formatNumber(state.sold_today)} de {formatNumber(state.cap)} monedas.</p>
          <button type="button" className="ct-buy" disabled={busy || !state.basket.length || left <= 0} onClick={sell}>
            {left <= 0 ? "Límite de hoy alcanzado" : `Vender (${formatNumber(Math.min(basketValue, left))} monedas)`}
          </button>
        </div>
      )}

      {panel === "rod" && state && (
        <div className="pz-fish-panel">
          <header><b>{state.rod.name}</b><span>Nivel {state.rod.level}</span></header>
          <p className="ct-muted">Puedes vender hasta {formatNumber(state.rod.cap)} monedas de pescado al día.</p>
          {state.next ? (
            <>
              <p className="ct-muted">
                <b>{state.next.name}</b> (nivel {state.next.level}): zona más grande, pican antes y hasta {formatNumber(state.next.cap)} monedas al día.
              </p>
              <button type="button" className="ct-buy" disabled={busy} onClick={upgrade}>Mejorar por {formatNumber(state.next.price)} monedas</button>
            </>
          ) : <p className="ct-muted">Tu caña ya está al máximo.</p>}
        </div>
      )}

      {error && <p className="pz-fish-msg">{error}</p>}

      <div className="pz-fish-bar" hidden={phase === "fight"}>
        {(phase === "idle" || phase === "result" || phase === "charge") && (
          <button type="button" className={`pz-cast${phase === "charge" ? " on" : ""}`}
            onPointerDown={startCharge} onPointerUp={release} onPointerLeave={release} onPointerCancel={release}>
            <span className="pz-power" style={{ "--p": power }} />
            {phase === "charge" ? "¡Suelta para lanzar!" : "Mantén pulsado para lanzar"}
          </button>
        )}
        {phase === "waiting" && <div className="pz-cast pz-waiting" role="status">Esperando a que pique…</div>}
        {phase === "bite" && <button type="button" className="pz-cast pz-bite" onPointerDown={hook}>❗ ¡Pica! ¡Toca ya!</button>}
        {phase === "waiting" && <button type="button" className="pz-tool" onClick={reelIn} title="Recoger el sedal">↩</button>}
        {(phase === "idle" || phase === "result") && (
          <>
            <button type="button" className="pz-tool" onClick={() => setSide((s) => (s === "left" ? "right" : "left"))} title="Pescar al otro lado">⇄</button>
            <button type="button" className={`pz-tool${panel === "basket" ? " on" : ""}`} onClick={() => setPanel((p) => (p === "basket" ? null : "basket"))} title="Tu cesta">
              🧺<small>{state?.basket.length ?? 0}</small>
            </button>
            <button type="button" className={`pz-tool${panel === "rod" ? " on" : ""}`} onClick={() => setPanel((p) => (p === "rod" ? null : "rod"))} title="Tu caña">🎣</button>
            <button type="button" className="pz-tool" onClick={onExit} title="Dejar de pescar">✕</button>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------- the fight, frame by frame ----------------
function stepFight(F, dt) {
  F.t += dt;
  // your zone: lifted while you hold, falls when you let go, bounces off the ends
  F.vel += (F.hold ? mix(F, 2.0, 2.9) : -mix(F, 1.6, 2.4)) * dt;
  const top = mix(F, 0.9, 1.3);
  F.vel = Math.max(-top, Math.min(top, F.vel));
  F.pos += F.vel * dt;
  if (F.pos < 0) { F.pos = 0; F.vel = Math.abs(F.vel) * 0.35; }
  if (F.pos > 1 - F.zone) { F.pos = 1 - F.zone; F.vel = -Math.abs(F.vel) * 0.25; }
  // the fish: picks a new place to go now and then, each kind in its own way
  if (F.t >= F.nextMove) {
    const r = F.R();
    const bias = F.moves === "flota" ? 0.25 : F.moves === "hunde" ? -0.25 : 0;
    F.target = Math.max(0.03, Math.min(0.97, F.R() * 0.9 + 0.05 + bias * r));
    const k = F.moves === "nerviosa" ? 0 : F.moves === "saltos" ? 1 : 2;
    const calm = mix(F, [0.7, 0.9, 1.3][k], [0.35, 0.6, 0.9][k]);
    F.nextMove = F.t + calm * mix(F, 1.0 + F.R() * 1.6, 0.6 + F.R() * 1.2) / mix(F, 0.7 + F.d * 0.1, 0.6 + F.d * 0.15);
    F.jump = F.moves === "saltos" && F.R() < 0.5;
  }
  const speed = mix(F, (F.jump ? 0.9 : 0.22) + F.d * 0.06, (F.jump ? 2.6 : 0.5) + F.d * 0.16); // calm fish: this is meant to be cozy
  const dx = F.target - F.fish;
  F.fish += Math.sign(dx) * Math.min(Math.abs(dx), speed * dt);
  const inside = F.fish >= F.pos && F.fish <= F.pos + F.zone;
  F.inside = inside;
  F.progress += inside ? F.fill * dt : -mix(F, 0.06 + F.d * 0.012, 0.11 + F.d * 0.025) * dt;
  F.progress = Math.min(1, F.progress);
}

function drawFight(cv, F) {
  if (!cv) return;
  const g = cv.getContext("2d"), W = cv.width, H = cv.height;
  const bx = 8, bw = 44, by = 8, bh = H - 16;
  g.clearRect(0, 0, W, H);
  // the water column
  const grad = g.createLinearGradient(0, by, 0, by + bh);
  grad.addColorStop(0, "#2d6f9e"); grad.addColorStop(1, "#0f2a4a");
  g.fillStyle = "#1a1113"; g.fillRect(bx - 4, by - 4, bw + 8, bh + 8);
  g.fillStyle = grad; g.fillRect(bx, by, bw, bh);
  // your zone
  const zy = by + bh * (1 - F.pos - F.zone), zh = bh * F.zone;
  g.fillStyle = F.inside ? "rgba(140, 255, 150, 0.55)" : "rgba(140, 255, 150, 0.32)";
  g.fillRect(bx + 2, zy, bw - 4, zh);
  g.fillStyle = "#b7ffbf"; g.fillRect(bx + 2, zy, bw - 4, 2); g.fillRect(bx + 2, zy + zh - 2, bw - 4, 2);
  // the fish (you don't know which one yet: a shadow)
  const fy = by + bh * (1 - F.fish);
  g.fillStyle = "#0a0a12";
  g.beginPath(); g.ellipse(bx + bw / 2, fy, 11, 6, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.moveTo(bx + bw / 2 + 9, fy); g.lineTo(bx + bw / 2 + 17, fy - 6); g.lineTo(bx + bw / 2 + 17, fy + 6); g.fill();
  g.fillStyle = "#fff"; g.fillRect(bx + bw / 2 - 6, fy - 2, 2, 2);
  // how close you are to landing it
  const px = bx + bw + 10, pw = 12;
  g.fillStyle = "#1a1113"; g.fillRect(px - 2, by - 2, pw + 4, bh + 4);
  const ph = bh * Math.max(0, F.progress);
  g.fillStyle = F.progress > 0.66 ? "#7fe07f" : F.progress > 0.33 ? "#f2c14e" : "#e0513b";
  g.fillRect(px, by + bh - ph, pw, ph);
}
