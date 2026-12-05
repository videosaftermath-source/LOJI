import { useEffect, useState } from "react";
import { formatNumber } from "../api.js";
import { CoinIcon } from "./Money.jsx";
import { sfx } from "../sound.js";
import ClickSpark from "./bits/ClickSpark.jsx";

// Amount input + quick buttons + play button, with the game's limits and cooldown.
export default function BetPanel({ game, settings, balance, currency, busy, onPlay, playLabel = "Jugar", edgeNote, children }) {
  const key = `loji-bet-${game}`;
  const [amount, setAmount] = useState(() => Number(localStorage.getItem(key)) || settings.min);
  const [wait, setWait] = useState(0);

  useEffect(() => localStorage.setItem(key, String(amount)), [key, amount]);
  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => Math.max(0, w - 1)), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const clamp = (n) => Math.max(settings.min, Math.min(settings.max, Math.floor(n) || 0));
  const valid = amount >= settings.min && amount <= settings.max && amount <= balance;
  const submit = async (e) => {
    e.preventDefault();
    if (!valid || busy || wait) return;
    sfx.bet();
    const ok = await onPlay(amount);
    if (ok) setWait(settings.cooldown);
  };

  return (
    <form className="bet card" onSubmit={submit}>
      {children}
      <label className="label" htmlFor={`${key}-in`}>Apuesta</label>
      <div className="amount">
        <CoinIcon currency={currency} />
        <input
          id={`${key}-in`}
          inputMode="numeric"
          value={amount}
          onChange={(e) => setAmount(Number(e.target.value.replace(/\D/g, "")) || 0)}
          onBlur={() => setAmount(clamp(amount))}
          disabled={busy}
        />
      </div>
      <div className="quick">
        <button type="button" className="ghost" onClick={() => { sfx.click(); setAmount(clamp(amount / 2)); }} disabled={busy}>½</button>
        <button type="button" className="ghost" onClick={() => { sfx.click(); setAmount(clamp(amount * 2)); }} disabled={busy}>×2</button>
        <button type="button" className="ghost" onClick={() => { sfx.click(); setAmount(settings.min); }} disabled={busy}>Mín</button>
        <button type="button" className="ghost" onClick={() => { sfx.click(); setAmount(clamp(Math.min(balance, settings.max))); }} disabled={busy}>Máx</button>
      </div>
      <p className="muted small limits">
        Entre {formatNumber(settings.min)} y {formatNumber(settings.max)}
        {amount > balance && <span className="warn"> · no te alcanza</span>}
      </p>
      <ClickSpark sparkColor={["#f2c14e", "#ff6a4d", "#fff1b0"]} sparkCount={10} sparkRadius={38} sparkSize={12} shape="star" style={{ height: "auto" }}>
        <button className="play" type="submit" disabled={!valid || busy || wait > 0}>
          {busy ? "Jugando…" : wait > 0 ? `Espera ${wait}s` : playLabel}
        </button>
      </ClickSpark>
      <p className="muted small edge">{edgeNote || `Ventaja de la casa: ${(settings.edge * 100).toFixed(1)}%`}</p>
    </form>
  );
}
