import { useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, useLive, reduceMotion } from "../../casino.js";
import { formatNumber } from "../../api.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import { CoinIcon } from "../../components/Money.jsx";
import SlotSymbol from "../../components/Symbols.jsx";
import { sfx } from "../../sound.js";
import { reward } from "../../effects.js";

const PRESETS = [1, 3, 5, 10, 15];

function Bomb() {
  return (
    <svg viewBox="0 0 64 64" className="bomb" aria-hidden="true">
      <circle cx="28" cy="38" r="20" fill="#1a1216" stroke="#3a2a30" strokeWidth="2" />
      <circle cx="21" cy="31" r="6" fill="#fff" opacity=".18" />
      <rect x="34" y="12" width="10" height="10" rx="2" transform="rotate(40 39 17)" fill="#4a3a40" />
      <path d="M42 12c4-6 10-6 12-2" stroke="#f2c14e" strokeWidth="3" fill="none" strokeLinecap="round" />
      <circle cx="55" cy="9" r="4" fill="#ff6a3d" />
    </svg>
  );
}

export default function Mines() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const { state, busy, start, act } = useLive("mines");
  const [mines, setMines] = useState(() => Number(localStorage.getItem("loji-mines")) || 3);
  const [result, setResult] = useState(null);

  const after = (s) => {
    setBalance(s.balance);
    if (s.finished) {
      const outcome = Outcome(s.bet, s.payout);
      setResult(s.exploded != null ? { ...outcome, title: "¡Boom! Pisaste una mina" } : { ...outcome, title: `Cobraste ×${s.multiplier.toFixed(2)}` });
      if (s.exploded != null) {
        sfx.lose();
        if (!reduceMotion()) gsap.fromTo(".mines-grid", { x: -6 }, { x: 0, duration: 0.4, ease: "elastic.out(1, 0.3)" });
      } else reward(outcome.tone);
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
  const settings = lobby.games.mines;
  const tiles = settings.tiles;
  const playing = state?.active;
  const revealed = new Set(state?.revealed || []);
  const bombs = new Set(state?.bombs || []);

  const reveal = (i) => {
    if (!playing || busy || revealed.has(i)) return;
    run(async () => {
      const s = await act("reveal", { tile: i });
      if (!s.finished || s.exploded == null) sfx.reelStop(1);
      return s;
    });
  };

  const stage = (
    <div className="mines-stage">
      <div className="mines-grid" role="grid" aria-label="Casillas">
        {Array.from({ length: tiles }, (_, i) => {
          const open = revealed.has(i);
          const bomb = state?.finished && bombs.has(i);
          const boom = state?.exploded === i;
          return (
            <button key={i} data-tile={i} type="button" className={`mine-tile ${open ? "gem" : ""} ${bomb ? "bomb-tile" : ""} ${boom ? "boom" : ""} ${state?.finished && !open && !bomb ? "dim" : ""}`}
              onClick={() => reveal(i)} disabled={!playing || busy || open} aria-label={open ? "Diamante" : bomb ? "Mina" : `Casilla ${i + 1}`}>
              {open ? <SlotSymbol id="diamond" /> : bomb ? <Bomb /> : null}
            </button>
          );
        })}
      </div>
      {state && (
        <div className="mines-info">
          <span><span className="label">Ahora</span><b className="num">×{state.multiplier.toFixed(2)}</b></span>
          {state.next && !state.finished && <span><span className="label">Siguiente</span><b className="num">×{state.next.toFixed(2)}</b></span>}
          {!state.finished && <span><span className="label">Acierto</span><b className="num">{Math.round(state.chance * 100)}%</b></span>}
        </div>
      )}
    </div>
  );

  const panel = (
    <div className="side-col">
      {playing ? (
        <div className="card live-panel">
          <span className="label">{state.mines} minas · apostaste {formatNumber(state.bet)}</span>
          <button className="play cash" onClick={() => run(() => act("cashout"))} disabled={busy || revealed.size === 0}>
            Cobrar · <CoinIcon currency={me.coins.currency} /> {formatNumber(Math.floor(state.bet * state.multiplier))}
          </button>
          <p className="muted small">Cada diamante sube el premio. Si pisas una mina, lo pierdes todo.</p>
        </div>
      ) : (
        <BetPanel game="mines" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy}
          onPlay={(amount) => { setResult(null); localStorage.setItem("loji-mines", mines); return run(() => start({ amount, mines })); }} playLabel="Empezar">
          <span className="label">Minas · {mines}</span>
          <div className="seg wide" role="radiogroup">
            {PRESETS.map((n) => (
              <button type="button" key={n} role="radio" aria-checked={mines === n} onClick={() => setMines(n)} disabled={busy}>{n}</button>
            ))}
          </div>
          <input type="range" min="1" max={tiles - 1} value={mines} onChange={(e) => setMines(Number(e.target.value))} disabled={busy} aria-label="Número de minas" className="range" />
        </BetPanel>
      )}
      <div className="card rules">
        <span className="label">Cómo se juega</span>
        <p className="muted small">Hay {tiles} casillas. Con más minas, cada diamante paga más. Cobra cuando quieras; como mucho ×{settings.max_multiplier}.</p>
      </div>
    </div>
  );

  return <GameLayout title="Minas" subtitle="Abre casillas, evita las minas y cobra a tiempo." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
