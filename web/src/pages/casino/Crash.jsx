import { useEffect, useRef, useState } from "react";
import { useMe } from "../../App.jsx";
import { play, useLobby, useLive, reduceMotion } from "../../casino.js";
import { formatNumber } from "../../api.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { CoinIcon } from "../../components/Money.jsx";
import { sfx } from "../../sound.js";
import { reward } from "../../effects.js";

const W = 600, H = 320, PAD = 36;
const value = (growth, t) => Math.floor(Math.exp(growth * Math.max(0, t)) * 100) / 100;

export default function Crash() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const { state, setState, busy, start, act } = useLive("crash");
  const [auto, setAuto] = useState(() => localStorage.getItem("loji-crash-auto") || "");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [phase, setPhase] = useState("idle"); // idle | flying | cashed | crashed
  const [shown, setShown] = useState(1);
  const clock = useRef(null); // performance.now() when the rocket took off, on the bot's clock
  const path = useRef(null), area = useRef(null), rocket = useRef(null), label = useRef(null);
  const finished = useRef(false);

  useEffect(() => localStorage.setItem("loji-crash-auto", auto), [auto]);

  // Draw the curve up to `t` seconds. The axes grow with it so the rocket stays in view.
  const draw = (t, growth) => {
    const m = value(growth, t);
    const tMax = Math.max(8, t * 1.15), mMax = Math.max(2, m * 1.2);
    const x = (s) => PAD + (s / tMax) * (W - PAD * 2);
    const y = (v) => H - PAD - ((v - 1) / (mMax - 1)) * (H - PAD * 2);
    let d = `M${x(0)} ${y(1)}`;
    const steps = 48;
    for (let i = 1; i <= steps; i++) {
      const s = (t * i) / steps;
      d += ` L${x(s).toFixed(1)} ${y(Math.exp(growth * s)).toFixed(1)}`;
    }
    path.current?.setAttribute("d", d);
    area.current?.setAttribute("d", `${d} L${x(t)} ${H - PAD} L${x(0)} ${H - PAD}Z`);
    if (rocket.current) {
      const ahead = Math.exp(growth * (t + tMax * 0.02));
      const angle = (Math.atan2(y(Math.exp(growth * t)) - y(ahead), x(t + tMax * 0.02) - x(t)) * 180) / Math.PI;
      rocket.current.setAttribute("transform", `translate(${x(t)} ${y(Math.exp(growth * t))}) rotate(${-angle})`);
    }
    if (label.current) label.current.textContent = `${m.toFixed(2)}x`;
    return m;
  };

  const end = (s) => {
    if (finished.current) return;
    finished.current = true;
    const crashed = s.cashed == null;
    setPhase(crashed ? "crashed" : "cashed");
    draw(Math.log(s.crash) / s.growth, s.growth);
    if (label.current) label.current.textContent = `${(crashed ? s.crash : s.cashed).toFixed(2)}x`;
    const outcome = Outcome(s.bet, s.payout);
    setResult({ ...outcome, title: crashed ? `Explotó en ${s.crash.toFixed(2)}x` : `Cobraste en ${s.cashed.toFixed(2)}x` });
    setHistory((h) => [s.crash, ...h].slice(0, 14));
    if (crashed) sfx.lose();
    else reward(outcome.tone);
    setBalance(s.balance);
  };

  // While the rocket flies: animate locally, and leave one request waiting at the bot ("wait"), which comes
  // back when the rocket explodes or pays the auto cash-out (or after 20 s, and then it waits again).
  useEffect(() => {
    if (!state) return;
    if (!state.active) {
      end(state);
      return;
    }
    finished.current = false;
    setPhase("flying");
    setResult(null);
    setBalance(state.balance);
    clock.current = performance.now() - state.elapsed * 1000;
    let raf;
    const frame = () => {
      const t = (performance.now() - clock.current) / 1000;
      const m = draw(t, state.growth);
      setShown(m);
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    let gone = false, retry = null;
    const wait = () => {
      if (gone) return;
      play("crash", { action: "wait" })
        .then((s) => { if (gone) return; if (s.active) wait(); else setState(s); })
        .catch(() => { if (!gone) retry = setTimeout(wait, 1500); }); // a blip: try again
    };
    wait();
    return () => {
      gone = true; // this round is over for us (a cash-out answered, or we left): its answer no longer counts
      cancelAnimationFrame(raf);
      clearTimeout(retry);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state?.active, state?.finished]);

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.crash;
  const flying = phase === "flying" && state?.active;

  const launch = async (amount) => {
    try {
      const s = await start({ amount, auto: auto || null });
      if (!reduceMotion()) sfx.lever();
      return !!s;
    } catch (e) {
      setResult({ tone: "lose", title: e.message });
      return false;
    }
  };

  const cashOut = () => act("cashout").catch((e) => setResult({ tone: "lose", title: e.message }));

  const stage = (
    <div className={`crash-stage ${phase}`}>
      <svg viewBox={`0 0 ${W} ${H}`} className="crash-graph" aria-hidden="true">
        <defs>
          <linearGradient id="crash-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#e0242f" stopOpacity=".45" />
            <stop offset="1" stopColor="#e0242f" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75].map((f) => <line key={f} x1={PAD} x2={W - PAD} y1={PAD + f * (H - PAD * 2)} y2={PAD + f * (H - PAD * 2)} className="grid" />)}
        <line x1={PAD} x2={W - PAD} y1={H - PAD} y2={H - PAD} className="axis" />
        <path ref={area} fill="url(#crash-fill)" />
        <path ref={path} className="curve" fill="none" />
        <g ref={rocket} className="rocket" transform={`translate(${PAD} ${H - PAD})`}>
          <g transform="rotate(90) translate(-11 -30)">
            <path d="M11 0c7 6 9 16 8 26l-8 6-8-6C2 16 4 6 11 0z" fill="url(#g-gold)" />
            <circle cx="11" cy="13" r="4" fill="#120d10" stroke="#fff1b0" strokeWidth="1.5" />
            <path d="M3 20l-5 9 6-1zM19 20l5 9-6-1z" fill="#c4161f" />
            <path className="flame" d="M6 32c1 6 3 9 5 12 2-3 4-6 5-12z" fill="#ff8a3d" />
          </g>
        </g>
      </svg>
      <div className="crash-readout">
        <span ref={label} className="crash-mult num">1.00x</span>
        {phase === "crashed" && <span className="crash-tag lose">¡BOOM!</span>}
        {phase === "cashed" && <span className="crash-tag win">Cobrado</span>}
      </div>
      {history.length > 0 && (
        <div className="history" aria-label="Últimos cohetes">
          {history.map((h, i) => <span key={i} className={`hist pill ${h >= 2 ? "hi" : "lo"}`}>{h.toFixed(2)}x</span>)}
        </div>
      )}
    </div>
  );

  const panel = (
    <div className="side-col">
      {flying ? (
        <div className="card live-panel">
          <span className="label">En vuelo · apostaste {formatNumber(state.bet)}</span>
          <button className="play cash" onClick={cashOut}>
            Retirarse · <CoinIcon currency={me.coins.currency} /> {formatNumber(Math.floor(state.bet * shown))}
          </button>
          {state.auto && <p className="muted small">Retiro automático en {state.auto.toFixed(2)}x</p>}
        </div>
      ) : (
        <BetPanel game="crash" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy} onPlay={launch} playLabel="Despegar">
          <label className="label" htmlFor="crash-auto">Retiro automático (opcional)</label>
          <div className="amount">
            <input id="crash-auto" inputMode="decimal" placeholder="Por ejemplo 2.00" value={auto} onChange={(e) => setAuto(e.target.value.replace(/[^\d.,]/g, "").replace(",", "."))} disabled={busy} />
            <span className="suffix">x</span>
          </div>
        </BetPanel>
      )}
      <div className="card rules">
        <span className="label">Cómo se juega</span>
        <p className="muted small">El cohete sube y el multiplicador crece. Retírate antes de que explote y cobras tu apuesta por ese multiplicador. Llega como mucho a {settings.max_multiplier}x.</p>
      </div>
    </div>
  );

  return <GameLayout title="Crash" subtitle="Retírate antes de que el cohete explote." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
