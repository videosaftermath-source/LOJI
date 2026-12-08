// Paying in the city: everything is paid with the server's coins.
import Money from "../../components/Money.jsx";

// What the member has. wallet: {balance}
export const have = (wallet) => Number(wallet?.balance || 0);

// A price.
export function Price({ value, currency }) {
  return <Money value={value} currency={currency} />;
}

// «Tu saldo 🪙 1.200».
export function Balance({ wallet, currency }) {
  return <span className="sx-stat">Tu saldo <Money value={wallet?.balance || 0} currency={currency} /></span>;
}
