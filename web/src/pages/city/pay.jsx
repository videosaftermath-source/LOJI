// Paying in the city: everything is paid with the server's coins.
import Money from "../../components/Money.jsx";

// What the member has. wallet: {balance}
export const have = (wallet) => Number(wallet?.balance || 0);

// What LOJI gives for something you sell back: 90 % of what it cost, minus a 3 % tax on that (core/city/rules.py).
export const SELL_PERCENT = 90, SELL_TAX = 3;
export function sellBack(paid) {
  const base = Math.floor((Math.max(0, Number(paid) || 0) * SELL_PERCENT) / 100);
  return base - Math.ceil((base * SELL_TAX) / 100);
}

// A price.
export function Price({ value, currency }) {
  return <Money value={value} currency={currency} />;
}

// «Tu saldo 🪙 1.200».
export function Balance({ wallet, currency }) {
  return <span className="sx-stat">Tu saldo <Money value={wallet?.balance || 0} currency={currency} /></span>;
}
