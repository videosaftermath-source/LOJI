import { useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, play, reduceMotion } from "../../casino.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { sfx, resultSound } from "../../sound.js";
import { celebrate } from "../../effects.js";

export default function Coinflip() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const [side, setSide] = useState("cara");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const coin = useRef(null);
  const turn = useRef(0); // degrees the coin has turned so far

  const flip = async (amount) => {
    setBusy(true);
    setResult(null);
    let data;
    try {
      data = await play("coinflip", { amount, side });
    } catch (e) {
      setBusy(false);
      setResult({ tone: "lose", title: e.message });
      return false;
    }
    // Land showing the right face: cara = 0°, cruz = 180° (mod 360).
    const base = Math.ceil(turn.current / 360) * 360;
    const target = base + (reduceMotion() ? 360 : 360 * 6) + (data.landed === "cruz" ? 180 : 0);
    turn.current = target;
    sfx.flip();
    await new Promise((resolve) => {
      if (reduceMotion()) {
        gsap.to(coin.current, { rotationX: target, duration: 0.3, onComplete: resolve });
        return;
      }
      gsap.timeline({ onComplete: resolve })
        .to(coin.current, { rotationX: target, duration: 1.5, ease: "power2.out" }, 0)
        .to(coin.current, { y: -110, scale: 1.12, duration: 0.7, ease: "power2.out" }, 0)
        .to(coin.current, { y: 0, scale: 1, duration: 0.8, ease: "bounce.out" }, 0.7)
        .add(() => sfx.coinLand(), 0.98);
    });
    const outcome = Outcome(data.bet, data.payout);
    setResult({ ...outcome, title: `Salió ${data.landed} · ${outcome.title}` });
    resultSound(outcome.tone);
    if (outcome.tone === "win" || outcome.tone === "jackpot") celebrate(outcome.tone);
    setHistory((h) => [data.landed, ...h].slice(0, 12));
    setBalance(data.balance);
    setBusy(false);
    return true;
  };

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.coinflip;
  const pays = (2 * (1 - settings.edge)).toFixed(2);

  const stage = (
    <div className="coin-stage">
      <div className="coin" ref={coin}>
        <div className="face cara"><span className="glyph">龍</span><span className="word">CARA</span></div>
        <div className="face cruz"><span className="glyph">福</span><span className="word">CRUZ</span></div>
      </div>
      <div className="coin-shadow" aria-hidden="true" />
      {history.length > 0 && (
        <div className="history" aria-label="Últimos resultados">
          {history.map((h, i) => <span key={i} className={`hist ${h}`}>{h === "cara" ? "龍" : "福"}</span>)}
        </div>
      )}
    </div>
  );

  const panel = (
    <div className="side-col">
      <BetPanel game="coinflip" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy} onPlay={flip} playLabel="Lanzar">
        <span className="label">Tu lado</span>
        <div className="seg wide" role="radiogroup">
          {["cara", "cruz"].map((s) => (
            <button type="button" key={s} role="radio" aria-checked={side === s} onClick={() => setSide(s)} disabled={busy}>
              {s === "cara" ? "龍 Cara" : "福 Cruz"}
            </button>
          ))}
        </div>
      </BetPanel>
    </div>
  );

  return <GameLayout title="Moneda" subtitle={`Acierta el lado y cobras ×${pays} tu apuesta.`} stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
