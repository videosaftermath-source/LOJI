import { useLayoutEffect, useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, useLive, reduceMotion } from "../../casino.js";
import { formatNumber } from "../../api.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { CoinIcon } from "../../components/Money.jsx";
import PlayingCard from "../../components/PlayingCard.jsx";
import { sfx } from "../../sound.js";
import { reward } from "../../effects.js";

export default function HiLo() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const { state, busy, start, act } = useLive("hilo");
  const [result, setResult] = useState(null);
  const [trail, setTrail] = useState([]);
  const cardEl = useRef(null);
  const key = state ? `${state.card.rank}${state.card.suit}${state.streak}${state.lost}` : "none";

  // The new card flips in.
  useLayoutEffect(() => {
    if (!cardEl.current || reduceMotion()) return;
    gsap.fromTo(cardEl.current, { rotationY: 90, scale: 0.92 }, { rotationY: 0, scale: 1, duration: 0.4, ease: "power3.out" });
  }, [key]);

  const after = (s) => {
    setBalance(s.balance);
    if (s.previous) setTrail((t) => [s.previous, ...t].slice(0, 10));
    if (s.finished) {
      const outcome = Outcome(s.bet, s.payout);
      setResult(s.lost ? { ...outcome, title: "Fallaste" } : { ...outcome, title: s.streak ? `Cobraste ×${s.multiplier.toFixed(2)}` : "Recuperas tu apuesta" });
      if (s.lost) sfx.lose();
      else reward(outcome.tone);
    } else if (s.streak) sfx.push();
  };
  const run = async (f) => {
    try {
      const s = await f();
      after(s);
      return true;
    } catch (e) {
      setResult({ tone: "lose", title: e.message });
      return false;
    }
  };

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.hilo;
  const playing = state?.active;

  const stage = (
    <div className="hilo-stage">
      <div className="hilo-table">
        <div className="deck" aria-hidden="true"><PlayingCard card={null} /><PlayingCard card={null} /></div>
        <div ref={cardEl} className="hilo-card">
          <PlayingCard card={state ? state.card : null} className={state?.lost ? "lost" : ""} />
        </div>
        {state && <div className="streak"><span className="label">Racha</span><b className="num">{state.streak}</b></div>}
      </div>
      {trail.length > 0 && (
        <div className="history" aria-label="Cartas anteriores">
          {trail.map((c, i) => <span key={i} className={`hist pill ${c.red ? "redc" : ""}`}>{c.rank}{c.suit}</span>)}
        </div>
      )}
    </div>
  );

  const Guess = ({ dir, label }) => {
    const g = state[dir];
    return (
      <button className={`guess ${dir}`} onClick={() => run(() => act(dir))} disabled={busy || !g.chance}>
        <span className="g-label">{label}</span>
        <span className="g-meta num">{Math.round(g.chance * 100)}% · ×{g.multiplier.toFixed(2)}</span>
      </button>
    );
  };

  const panel = (
    <div className="side-col">
      {playing ? (
        <div className="card live-panel">
          <span className="label">¿La siguiente es mayor o menor?</span>
          <div className="guesses">
            <Guess dir="higher" label="▲ Mayor" />
            <Guess dir="lower" label="▼ Menor" />
          </div>
          <button className="play cash" onClick={() => run(() => act("cashout"))} disabled={busy}>
            Cobrar · <CoinIcon currency={me.coins.currency} /> {formatNumber(Math.floor(state.bet * state.multiplier))}
          </button>
          <p className="muted small">Si sale la misma carta, pierdes. El as es la más baja y la K la más alta.</p>
        </div>
      ) : (
        <BetPanel game="hilo" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy}
          onPlay={(amount) => { setResult(null); setTrail([]); return run(() => start({ amount })); }} playLabel="Sacar carta" />
      )}
      <div className="card rules">
        <span className="label">Cómo se juega</span>
        <p className="muted small">Adivina si la siguiente carta será mayor o menor. Cada acierto multiplica el premio; cobra cuando quieras, como mucho ×{settings.max_multiplier}.</p>
      </div>
    </div>
  );

  return <GameLayout title="Mayor o menor" subtitle="Encadena aciertos y cobra antes de fallar." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
