// Shows the server's coin emoji: a normal emoji, or a Discord custom one like <:moneda:123>.
export default function Currency({ currency }) {
  const emoji = currency?.emoji || "🪙";
  const m = /^<(a?):(\w+):(\d+)>$/.exec(emoji);
  if (m) {
    const ext = m[1] ? "gif" : "webp";
    return <img className="emoji" src={`https://cdn.discordapp.com/emojis/${m[3]}.${ext}?size=48`} alt={m[2]} />;
  }
  return <span className="emoji">{emoji}</span>;
}
