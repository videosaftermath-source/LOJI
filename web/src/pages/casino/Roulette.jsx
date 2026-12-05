import { useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, play, reduceMotion } from "../../casino.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { sfx, resultSound } from "../../sound.js";
import { celebrate } from "../../effects.js";

// European wheel order, clockwise from 0.
const WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26];
const STEP = 360 / WHEEL.length;
const OUTSIDE = [
  ["rojo", "Rojo"], ["negro", "Negro"], ["par", "Par"], ["impar", "Impar"],
  ["1-18", "1–18"], ["19-36", "19–36"], ["docena1", "1ª docena"], ["docena2", "2ª docena"], ["docena3", "3ª docena"],
];

function Wheel({ red }) {
  const R = 150, r = 98, C = 160;
  const pt = (deg, rad) => {
    const a = ((deg - 90) * Math.PI) / 180;
    return [C + rad * Math.cos(a), C + rad * Math.sin(a)];
  };
  return (
    <svg viewBox="0 0 320 320" className="wheel-svg">
      <circle cx={C} cy={C} r="158" fill="url(#g-gold)" />
      <circle cx={C} cy={C} r="152" fill="#1a100e" />
      {WHEEL.map((n, i) => {
        const a0 = i * STEP - STEP / 2, a1 = a0 + STEP;
        const [x0, y0] = pt(a0, R), [x1, y1] = pt(a1, R), [x2, y2] = pt(a1, r), [x3, y3] = pt(a0, r);
        const fill = n === 0 ? "#1f9d55" : red.has(n) ? "#c4161f" : "#141016";
        const [tx, ty] = pt(i * STEP, (R + r) / 2 + 14);
        return (
          <g key={n}>
            <path d={`M${x0} ${y0}A${R} ${R} 0 0 1 ${x1} ${y1}L${x2} ${y2}A${r} ${r} 0 0 0 ${x3} ${y3}Z`} fill={fill} stroke="#3a2a1a" strokeWidth=".6" />
            <text x={tx} y={ty} transform={`rotate(${i * STEP} ${tx} ${ty})`} textAnchor="middle" dominantBaseline="middle" fontSize="11" fontWeight="700" fill="#f3e9e6">{n}</text>
          </g>
        );
      })}
      <circle cx={C} cy={C} r={r} fill="#2a1a14" />
      <circle cx={C} cy={C} r="80" fill="url(#g-gold)" />
      <circle cx={C} cy={C} r="66" fill="#3a2410" />
      {[0, 45, 90, 135].map((a) => <rect key={a} x={C - 4} y={C - 60} width="8" height="120" rx="4" fill="url(#g-gold)" transform={`rotate(${a} ${C} ${C})`} />)}
      <circle cx={C} cy={C} r="14" fill="url(#g-gold)" stroke="#7a4a06" strokeWidth="2" />
    </svg>
  );
}

export default function Roulette() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const [bet, setBet] = useState("rojo");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [last, setLast] = useState([]);
  const wheel = useRef(null);
  const angle = useRef(0);

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.roulette;
  const red = new Set(settings.red);
  const winningCount = /^\d+$/.test(bet) ? 1 : bet.startsWith("docena") ? 12 : 18;
  const pays = ((1 - settings.edge) * 37 / winningCount).toFixed(2);

  const spin = async (amount) => {
    setBusy(true);
    setResult(null);
    let data;
    try {
      data = await play("roulette", { amount, bet });
    } catch (e) {
      setBusy(false);
      setResult({ tone: "lose", title: e.message });
      return false;
    }
    // Rotate so the winning pocket stops under the pointer at the top.
    const pocket = WHEEL.indexOf(data.number) * STEP;
    const current = angle.current % 360;
    const turns = reduceMotion() ? 1 : 6;
    const target = angle.current - current + 360 * turns + (360 - pocket);
    angle.current = target;
    sfx.ball(reduceMotion() ? 0.4 : 4.2);
    await new Promise((resolve) =>
      gsap.to(wheel.current, { rotation: target, duration: reduceMotion() ? 0.4 : 4.2, ease: "power3.out", onComplete: resolve })
    );
    const outcome = Outcome(data.bet, data.payout);
    setResult({ ...outcome, title: `${data.number} ${data.color === "red" ? "rojo" : data.color === "black" ? "negro" : "verde"} · ${outcome.title}` });
    resultSound(outcome.tone);
    if (outcome.tone === "win" || outcome.tone === "jackpot") celebrate(outcome.tone);
    setLast((l) => [{ n: data.number, c: data.color }, ...l].slice(0, 14));
    setBalance(data.balance);
    setBusy(false);
    return true;
  };

  const stage = (
    <div className="roulette-stage">
      <div className="wheel-wrap">
        <div className="pointer" aria-hidden="true" />
        <div className="wheel" ref={wheel}><Wheel red={red} /></div>
      </div>
      {last.length > 0 && (
        <div className="history" aria-label="Últimos números">
          {last.map((x, i) => <span key={i} className={`hist ${x.c}`}>{x.n}</span>)}
        </div>
      )}
    </div>
  );

  const panel = (
    <div className="side-col">
      <BetPanel game="roulette" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy} onPlay={spin} playLabel="Girar">
        <span className="label">Tu apuesta · paga ×{pays}</span>
        <div className="outside">
          {OUTSIDE.map(([k, label]) => (
            <button type="button" key={k} className={`opt o-${k}`} aria-pressed={bet === k} onClick={() => setBet(k)} disabled={busy}>{label}</button>
          ))}
        </div>
        <div className="numbers">
          <button type="button" className="num-btn green" aria-pressed={bet === "0"} onClick={() => setBet("0")} disabled={busy}>0</button>
          {Array.from({ length: 36 }, (_, i) => i + 1).map((n) => (
            <button type="button" key={n} className={`num-btn ${red.has(n) ? "red" : "black"}`} aria-pressed={bet === String(n)} onClick={() => setBet(String(n))} disabled={busy}>{n}</button>
          ))}
        </div>
      </BetPanel>
    </div>
  );

  return <GameLayout title="Ruleta" subtitle="Ruleta europea de un solo cero. Elige tu apuesta y gira." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
