import { useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, play, reduceMotion } from "../../casino.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { sfx } from "../../sound.js";
import { reward } from "../../effects.js";

const SILKS = ["#e0242f", "#f2c14e", "#3fa7ff", "#2fbf71", "#b06cff"];

// A runner: a jockey's silk with the horse's number, galloping along the lane.
function Runner({ i }) {
  return (
    <svg viewBox="0 0 48 32" className="runner" aria-hidden="true">
      <ellipse cx="24" cy="29" rx="16" ry="2.5" fill="#000" opacity=".35" />
      <path d="M8 20c2-7 9-10 18-9l8-6 3 2-3 5c3 2 5 5 5 9l-4 1-2-4-12 1-3 5-4-1 1-5z" fill="#a8683c" stroke="#3a2010" strokeWidth="1" />
      <circle cx="26" cy="9" r="7.5" fill={SILKS[i]} stroke="#120d10" strokeWidth="1.5" />
      <text x="26" y="12.5" textAnchor="middle" fontSize="10" fontWeight="800" fill={i === 1 ? "#120d10" : "#fff"}>{i + 1}</text>
    </svg>
  );
}

export default function Race() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const [horse, setHorse] = useState(() => Number(localStorage.getItem("loji-horse")) || 0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [winner, setWinner] = useState(null);
  const lanes = useRef([]);

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.race;
  const horses = settings.horses;

  const run = async (amount) => {
    setBusy(true);
    setResult(null);
    setWinner(null);
    localStorage.setItem("loji-horse", horse);
    let data;
    try {
      data = await play("race", { amount, horse });
    } catch (e) {
      setBusy(false);
      setResult({ tone: "lose", title: e.message });
      return false;
    }
    const length = Math.max(...data.frames.flat());
    const at = (p) => `${(p / length) * 100}%`;
    gsap.set(lanes.current, { left: "0%", xPercent: 0 });
    sfx.lever();
    await new Promise((resolve) => {
      const tl = gsap.timeline({ onComplete: resolve });
      const step = reduceMotion() ? 0.15 : 0.85;
      data.frames.forEach((row, f) => {
        row.forEach((p, h) => {
          tl.to(lanes.current[h], { left: at(p), xPercent: -(p / length) * 100, duration: step, ease: f === data.frames.length - 1 ? "power2.out" : "sine.inOut" }, f * step);
        });
        if (!reduceMotion()) tl.add(() => sfx.reelTick(f % 3), f * step);
      });
    });
    setWinner(data.winner);
    const outcome = Outcome(data.bet, data.payout);
    setResult({ ...outcome, title: data.winner === horse ? `¡Ganó ${horses[data.winner].name}!` : `Ganó ${horses[data.winner].name}` });
    reward(outcome.tone);
    setBalance(data.balance);
    setBusy(false);
    return true;
  };

  const stage = (
    <div className="race-stage">
      <div className="track">
        {horses.map((h, i) => (
          <div key={i} className={`lane ${i === horse ? "mine" : ""} ${winner === i ? "won" : ""}`}>
            <span className="lane-name">{h.name}</span>
            <div className="lane-run" ref={(el) => (lanes.current[i] = el)}><Runner i={i} /></div>
          </div>
        ))}
        <div className="finish" aria-hidden="true" />
      </div>
    </div>
  );

  const panel = (
    <div className="side-col">
      <BetPanel game="race" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy} onPlay={run} playLabel="¡Arrancan!">
        <span className="label">Tu caballo</span>
        <div className="horses" role="radiogroup">
          {horses.map((h, i) => (
            <button type="button" key={i} role="radio" aria-checked={horse === i} onClick={() => setHorse(i)} disabled={busy} className="horse-opt">
              <span className="silk" style={{ background: SILKS[i] }}>{i + 1}</span>
              <span className="h-name">{h.name}</span>
              <span className="h-meta num">{Math.round(h.chance * 100)}% · ×{h.multiplier.toFixed(2)}</span>
            </button>
          ))}
        </div>
      </BetPanel>
    </div>
  );

  return <GameLayout title="Carrera" subtitle="El favorito paga poco; el tapado, mucho." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
