// Paying in the city: coins or jade (1 jade = 1 coin). The choice is remembered on this device for every shop.
import { useState } from "react";
import { formatNumber } from "../../api.js";
import Money from "../../components/Money.jsx";

const KEY = "loji.pay";

export function usePay() {
  const [pay, setPay] = useState(() => {
    try { return localStorage.getItem(KEY) === "jade" ? "jade" : "monedas"; } catch { return "monedas"; }
  });
  const choose = (p) => {
    try { localStorage.setItem(KEY, p); } catch { /* private mode */ }
    setPay(p);
  };
  return [pay, choose];
}

// What the member has in the chosen currency. wallet: {balance, jade}
export const have = (wallet, pay) => Number((pay === "jade" ? wallet?.jade : wallet?.balance) || 0);

export function Jade({ value }) {
  return (
    <span className="money jade">
      <img className="emoji jade-icon" src="/jade.png" alt="Jade" />
      <span className="num">{formatNumber(value)}</span>
    </span>
  );
}

// A price in the chosen currency.
export function Price({ value, pay, currency }) {
  return pay === "jade" ? <Jade value={value} /> : <Money value={value} currency={currency} />;
}

// The switch: «Pagar con  [🪙 1.200]  [💎 300 Jade]».
export function PayWith({ pay, setPay, wallet, currency }) {
  if (wallet?.jade == null) return <span className="sx-stat">Tu saldo <Money value={wallet?.balance || 0} currency={currency} /></span>;
  return (
    <div className="paywith" role="radiogroup" aria-label="Pagar con">
      <span className="paywith-label">Pagar con</span>
      <button type="button" role="radio" aria-checked={pay !== "jade"} className={pay !== "jade" ? "on" : ""} onClick={() => setPay("monedas")}
        title={currency?.name || "Monedas"}>
        <Money value={wallet?.balance || 0} currency={currency} />
      </button>
      <button type="button" role="radio" aria-checked={pay === "jade"} className={pay === "jade" ? "on is-jade" : "is-jade"} onClick={() => setPay("jade")}
        title="Jade: se compra con dinero real y solo sirve en la ciudad. 1 Jade = 1 moneda.">
        <Jade value={wallet?.jade || 0} /> <span className="paywith-name">Jade</span>
      </button>
    </div>
  );
}
