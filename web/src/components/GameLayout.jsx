import { Link } from "react-router-dom";
import { Icon } from "./Icons.jsx";
import Money from "./Money.jsx";

// Common frame for a casino game: header, the stage, the bet panel and the last result.
export function GameLayout({ title, subtitle, stage, panel, result, currency }) {
  return (
    <section className="game enter">
      <div className="game-head">
        <Link to="/casino" className="icon-btn" aria-label="Volver al casino"><Icon.back className="ico" /></Link>
        <div>
          <h1>{title}</h1>
          {subtitle && <p className="muted">{subtitle}</p>}
        </div>
      </div>
      <div className="game-body">
        <div className="stage card">
          {stage}
          <div className={`result ${result ? result.tone : ""}`} aria-live="polite">
            {result && (
              <>
                <strong>{result.title}</strong>
                {result.amount != null && <Money value={result.amount} currency={currency} />}
              </>
            )}
          </div>
        </div>
        {panel}
      </div>
    </section>
  );
}

export function Outcome(bet, payout) {
  if (payout > bet) return { tone: payout >= bet * 10 ? "jackpot" : "win", title: payout >= bet * 10 ? "¡Premio gordo!" : "¡Ganaste!", amount: payout };
  if (payout > 0) return { tone: "push", title: "Recuperas", amount: payout };
  return { tone: "lose", title: "Esta vez no", amount: -bet };
}
