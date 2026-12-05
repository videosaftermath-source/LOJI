import { useLayoutEffect, useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, useLive, reduceMotion } from "../../casino.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import PlayingCard from "../../components/PlayingCard.jsx";
import { sfx } from "../../sound.js";
import { reward } from "../../effects.js";

const TITLES = { blackjack: "¡Blackjack!", win: "Ganaste la mano", push: "Empate", lose: "Gana la banca", bust: "Te pasaste de 21" };

// Cards fly in from the shoe as they're dealt.
function Hand({ cards, total, label, hidden }) {
  const box = useRef(null);
  const seen = useRef(0);
  useLayoutEffect(() => {
    const els = box.current ? [...box.current.children] : [];
    const fresh = els.slice(seen.current);
    if (seen.current > els.length) seen.current = 0;
    if (fresh.length && !reduceMotion()) {
      gsap.fromTo(fresh, { y: -60, x: 40, rotation: 8, opacity: 0 }, { y: 0, x: 0, rotation: 0, opacity: 1, duration: 0.35, ease: "power3.out", stagger: 0.12 });
      fresh.forEach((_, i) => setTimeout(() => sfx.click(), i * 120));
    }
    seen.current = els.length;
  }, [cards.length, cards]);
  return (
    <div className="hand">
      <div className="hand-head"><span className="label">{label}</span>{cards.length > 0 && <span className="total num">{total}{hidden ? " + ?" : ""}</span>}</div>
      <div className="cards" ref={box}>
        {cards.map((c, i) => <PlayingCard key={`${i}-${c ? c.rank + c.suit : "x"}`} card={c} />)}
      </div>
    </div>
  );
}

export default function Blackjack() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const { state, busy, start, act } = useLive("blackjack");
  const [result, setResult] = useState(null);

  const after = (s) => {
    setBalance(s.balance);
    if (s.finished) {
      const outcome = Outcome(s.bet, s.payout);
      const tone = s.result === "blackjack" ? "jackpot" : outcome.tone;
      setResult({ ...outcome, tone, title: TITLES[s.result] || outcome.title });
      setTimeout(() => reward(tone), reduceMotion() ? 0 : 400);
    }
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
  const settings = lobby.games.blackjack;
  const playing = state?.active;

  const stage = (
    <div className="felt">
      <div className="felt-arc" aria-hidden="true">BLACKJACK PAGA 3 A 2 · LA BANCA SE PLANTA EN 17</div>
      {state ? (
        <>
          <Hand label="Banca" cards={state.dealer} total={state.dealer_total} hidden={!state.finished} />
          <Hand label="Tú" cards={state.player} total={state.player_total} />
        </>
      ) : (
        <div className="felt-empty">
          <PlayingCard card={null} className="tilt-l" />
          <PlayingCard card={{ rank: "A", suit: "♠", red: false }} className="tilt-r" />
          <p className="muted">Haz tu apuesta para repartir.</p>
        </div>
      )}
    </div>
  );

  const panel = (
    <div className="side-col">
      {playing ? (
        <div className="card live-panel">
          <span className="label">Tu jugada</span>
          <div className="actions">
            <button className="play" onClick={() => run(() => act("hit"))} disabled={busy}>Pedir carta</button>
            <button className="play alt" onClick={() => run(() => act("stand"))} disabled={busy}>Plantarse</button>
            <button className="ghost" onClick={() => { sfx.bet(); run(() => act("double")); }} disabled={busy || !state.can_double}>Doblar apuesta</button>
          </div>
          <p className="muted small">Doblar: pones otra vez lo mismo, recibes una sola carta y te plantas.</p>
        </div>
      ) : (
        <BetPanel game="blackjack" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy}
          onPlay={(amount) => { setResult(null); return run(() => start({ amount })); }} playLabel="Repartir"
          edgeNote={settings.edge > 0
            ? `Ventaja de la casa: ~1,4% por las reglas + ${(settings.edge * 100).toFixed(1)}% de cada premio`
            : "Ventaja de la casa: ~1,4%, solo por las reglas (si juegas bien)"} />
      )}
      <div className="card rules">
        <span className="label">Reglas</span>
        <p className="muted small">Acércate a 21 sin pasarte. Las figuras valen 10 y el as 1 u 11. Ganar paga ×2 y el blackjack ×2,5.</p>
      </div>
    </div>
  );

  return <GameLayout title="Blackjack" subtitle="Gánale a la banca sin pasarte de 21." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
