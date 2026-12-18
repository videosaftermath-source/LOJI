// Draws a Components V2 message the way Discord shows it (close enough to judge a design): containers with their
// accent bar, text with Discord's markdown, separators, galleries, sections with a thumbnail and buttons.
// Everything is built as React elements: nothing from the JSON is ever put in the page as HTML.

const FORMATS = {
  t: { hour: "2-digit", minute: "2-digit" },
  T: { hour: "2-digit", minute: "2-digit", second: "2-digit" },
  d: { day: "2-digit", month: "2-digit", year: "numeric" },
  D: { day: "numeric", month: "long", year: "numeric" },
  f: { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" },
  F: { weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" },
};

function relative(date) {
  const s = Math.round((date - Date.now()) / 1000);
  const units = [["year", 31536000], ["month", 2592000], ["day", 86400], ["hour", 3600], ["minute", 60], ["second", 1]];
  const [u, n] = units.find(([, n]) => Math.abs(s) >= n) || ["second", 1];
  return new Intl.RelativeTimeFormat("es", { numeric: "auto" }).format(Math.round(s / n), u);
}

function stamp(unix, style = "f") {
  const d = new Date(Number(unix) * 1000);
  if (style === "R") return relative(d);
  return d.toLocaleString("es", FORMATS[style] || FORMATS.f);
}

// inline markdown: the tokens Discord understands, in order of priority
const INLINE = /(<t:(\d+)(?::([tTdDfFR]))?>)|(<@!?(\d+)>)|(<@&(\d+)>)|(<#(\d+)>)|(<(a?):(\w+):(\d+)>)|(\*\*([\s\S]+?)\*\*)|(__([\s\S]+?)__)|(\*([^*\n]+?)\*)|(_([^_\n]+?)_)|(~~([\s\S]+?)~~)|(`([^`\n]+?)`)|(\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\))|(https?:\/\/[^\s<]+)/;

function inline(text, ctx, key = "i") {
  const out = [];
  let rest = text, n = 0;
  while (rest) {
    const m = rest.match(INLINE);
    if (!m) { out.push(rest); break; }
    if (m.index) out.push(rest.slice(0, m.index));
    const k = `${key}-${n++}`;
    if (m[1]) out.push(<span key={k} className="dm-time">{stamp(m[2], m[3])}</span>);
    else if (m[4]) out.push(<span key={k} className="dm-mention">@{ctx.users?.[m[5]] || "usuario"}</span>);
    else if (m[6]) {
      const r = ctx.roles?.[m[7]];
      out.push(<span key={k} className="dm-mention" style={r?.color ? { "--mc": r.color } : undefined}>@{r?.name || "rol"}</span>);
    } else if (m[8]) out.push(<span key={k} className="dm-mention">#{ctx.channels?.[m[9]] || "canal"}</span>);
    else if (m[10]) out.push(<img key={k} className="dm-emoji" alt={`:${m[12]}:`} src={`https://cdn.discordapp.com/emojis/${m[13]}.${m[11] ? "gif" : "webp"}?size=48`} />);
    else if (m[14]) out.push(<strong key={k}>{inline(m[15], ctx, k)}</strong>);
    else if (m[16]) out.push(<u key={k}>{inline(m[17], ctx, k)}</u>);
    else if (m[18]) out.push(<em key={k}>{inline(m[19], ctx, k)}</em>);
    else if (m[20]) out.push(<em key={k}>{inline(m[21], ctx, k)}</em>);
    else if (m[22]) out.push(<s key={k}>{inline(m[23], ctx, k)}</s>);
    else if (m[24]) out.push(<code key={k}>{m[25]}</code>);
    else if (m[26]) out.push(<a key={k} href={m[28]} target="_blank" rel="noreferrer noopener">{inline(m[27], ctx, k)}</a>);
    else if (m[29]) out.push(<a key={k} href={m[29]} target="_blank" rel="noreferrer noopener">{m[29]}</a>);
    rest = rest.slice(m.index + m[0].length);
  }
  return out;
}

export function Markdown({ text, ctx }) {
  const lines = String(text ?? "").split("\n");
  const blocks = [];
  let quote = [];
  const flush = () => {
    if (quote.length) blocks.push(<blockquote key={`q${blocks.length}`}>{quote.map((l, i) => <div key={i}>{l || "\u00a0"}</div>)}</blockquote>);
    quote = [];
  };
  lines.forEach((line, i) => {
    const q = line.match(/^>\s?(.*)$/);
    if (q) { quote.push(inline(q[1], ctx, `q${i}`)); return; }
    flush();
    const h = line.match(/^(#{1,3})\s+(.*)$/);
    const sub = line.match(/^-#\s+(.*)$/);
    const li = line.match(/^\s*[-*]\s+(.*)$/);
    if (h) {
      const H = `h${h[1].length}`;
      blocks.push(<H key={i} className="dm-h">{inline(h[2], ctx, `h${i}`)}</H>);
    } else if (sub) blocks.push(<small key={i} className="dm-sub">{inline(sub[1], ctx, `s${i}`)}</small>);
    else if (li) blocks.push(<div key={i} className="dm-li">{inline(li[1], ctx, `l${i}`)}</div>);
    else blocks.push(<div key={i} className="dm-p">{line ? inline(line, ctx, `p${i}`) : "\u00a0"}</div>);
  });
  flush();
  return <div className="dm-md">{blocks}</div>;
}

const STYLES = { 1: "primary", 2: "secondary", 3: "success", 4: "danger", 5: "link", 6: "premium" };

function Button({ c, ctx }) {
  const emoji = c.emoji?.id
    ? <img className="dm-emoji" alt="" src={`https://cdn.discordapp.com/emojis/${c.emoji.id}.webp?size=48`} />
    : c.emoji?.name;
  return (
    <span className={`dm-btn ${STYLES[c.style] || "secondary"}${c.disabled ? " off" : ""}`}>
      {emoji && <span className="dm-btn-emoji">{emoji}</span>}
      {c.label && <span>{inline(String(c.label), ctx, "b")}</span>}
      {c.style === 5 && <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5" /></svg>}
    </span>
  );
}

function media(url, ctx) {
  if (!url) return "";
  return url.startsWith("attachment://") ? ctx.attachment || "" : url;
}

function Component({ c, ctx }) {
  switch (c?.type) {
    case 1:
      return <div className="dm-row">{(c.components || []).map((b, i) => b.type === 2 ? <Button key={i} c={b} ctx={ctx} /> : <span key={i} className="dm-select">{b.placeholder || "Elige una opción"}</span>)}</div>;
    case 9:
      return (
        <div className="dm-section">
          <div className="dm-section-text">{(c.components || []).map((t, i) => <Component key={i} c={t} ctx={ctx} />)}</div>
          {c.accessory?.type === 11 && <img className="dm-thumb" alt="" src={media(c.accessory.media?.url, ctx)} />}
          {c.accessory?.type === 2 && <Button c={c.accessory} ctx={ctx} />}
        </div>
      );
    case 10:
      return <Markdown text={c.content} ctx={ctx} />;
    case 11:
      return <img className="dm-thumb" alt="" src={media(c.media?.url, ctx)} />;
    case 12: {
      const items = (c.items || []).slice(0, 10);
      return (
        <div className={`dm-gallery n${Math.min(items.length, 4)}`}>
          {items.map((it, i) => <img key={i} alt={it.description || ""} src={media(it.media?.url, ctx)} />)}
        </div>
      );
    }
    case 13:
      return <div className="dm-file">📄 {(c.file?.url || "archivo").replace("attachment://", "")}</div>;
    case 14:
      return <hr className={`dm-sep${c.divider === false ? " blank" : ""}${c.spacing === 2 ? " big" : ""}`} />;
    case 17: {
      const accent = typeof c.accent_color === "number" ? `#${c.accent_color.toString(16).padStart(6, "0")}` : null;
      return (
        <div className={`dm-container${accent ? " dm-accent" : ""}${c.spoiler ? " spoiler" : ""}`} style={accent ? { "--accent": accent } : undefined}>
          {(c.components || []).map((x, i) => <Component key={i} c={x} ctx={ctx} />)}
        </div>
      );
    }
    default:
      return null;
  }
}

// ctx: {users: {id: name}, roles: {id: {name, color}}, channels: {id: name}, attachment: url for attachment://}
export default function DiscordMessage({ components, ctx = {}, author = "LOJI", avatar = "/icono.png" }) {
  return (
    <div className="dm">
      <img className="dm-avatar" src={avatar} alt="" />
      <div className="dm-body">
        <div className="dm-author"><b>{author}</b><span className="dm-bot">APP</span><time>hoy</time></div>
        <div className="dm-content">{(components || []).map((c, i) => <Component key={i} c={c} ctx={ctx} />)}</div>
      </div>
    </div>
  );
}
