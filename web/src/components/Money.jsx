import { formatNumber } from "../api.js";

// Shows the server's coin emoji: a normal emoji, or a Discord custom one like <:moneda:123>.
export function CoinIcon({ currency }) {
  const emoji = currency?.emoji || "🪙";
  const m = /^<(a?):(\w+):(\d+)>$/.exec(emoji);
  if (m) return <img className="emoji" src={`https://cdn.discordapp.com/emojis/${m[3]}.${m[1] ? "gif" : "webp"}?size=48`} alt={m[2]} />;
  return <span className="emoji" aria-hidden="true">{emoji}</span>;
}

export default function Money({ value, currency }) {
  return (
    <span className="money">
      <CoinIcon currency={currency} />
      <span className="num">{formatNumber(value)}</span>
    </span>
  );
}
