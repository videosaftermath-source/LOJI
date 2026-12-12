import { useEffect, useRef, useState } from "react";
import { api, formatNumber } from "../api.js";
import { ago } from "../where.js";

const SWATCHES = ["#c41e28", "#e8743b", "#f2c14e", "#3ba55d", "#1abc9c", "#3498db", "#5865f2", "#9b59b6", "#eb459e", "#bba896"];
const SONG_PRICE = 1000;

// Your own profile only: the phrase, the banner, your own banner, the color, your song and whether others see where you
// are; the same as /tarjeta in Discord (same data). Next to it, your /perfil as Discord shows it, with what you're trying.
// `onPreview(url | null)` shows a banner in the top of the page before or after saving; `onSaved()` reloads /me.
export default function CardEditor({ me, onPreview, onSaved }) {
  const [open, setOpen] = useState(false);
  const [card, setCard] = useState(null);
  const [bio, setBio] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const [error, setError] = useState(null);
  const [file, setFile] = useState(null);
  const [local, setLocal] = useState(null);
  const [color, setColor] = useState(null);      // the color being tried (null: your rank's)
  const [hover, setHover] = useState(null);      // a banner being looked at
  const [link, setLink] = useState("");

  useEffect(() => {
    if (!open || card) return;
    api("/me/card").then((c) => { setCard(c); setBio(c.bio || ""); setColor(c.color); }).catch((e) => setError(e.message));
  }, [open, card]);

  useEffect(() => () => { if (local) URL.revokeObjectURL(local); }, [local]);
  useEffect(() => () => onPreview?.(null), []); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (body) => {
    setBusy(true); setError(null); setNote(null);
    try {
      const c = await api("/me/card", { method: "POST", body });
      setCard(c); setBio(c.bio || ""); setColor(c.color);
      await onSaved?.();
      onPreview?.(null);
      setNote("Guardado. También se ve así en /perfil.");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const pick = (f) => {
    setError(null); setNote(null);
    if (local) URL.revokeObjectURL(local);
    if (!f) { setFile(null); setLocal(null); onPreview?.(null); return; }
    if (f.size > 8 * 1024 * 1024) { setError("La imagen pesa más de 8 MB."); return; }
    const url = URL.createObjectURL(f);
    setFile(f); setLocal(url); onPreview?.(url);
  };

  const upload = async () => {
    if (!file) return;
    setBusy(true); setError(null); setNote(null);
    try {
      const r = await fetch("/api/me/card/upload", { method: "POST", credentials: "same-origin", headers: { "content-type": file.type || "application/octet-stream" }, body: file });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.error || "No se pudo subir.");
      const { note: n, ...c } = data;
      setCard(c); pick(null); setNote(n);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  if (!open) {
    return (
      <div className="card-editor closed">
        <button className="ghost" onClick={() => setOpen(true)}>✎ Editar perfil</button>
        <span className="muted small">Frase, fondo, color, tu canción… y cómo se ve en Discord, en vivo (es lo mismo que <code>/tarjeta</code>).</span>
      </div>
    );
  }

  const setSong = async (value) => {
    setBusy(true); setError(null); setNote(null);
    try {
      await api("/me/song", { method: "POST", body: { link: value } });
      setLink("");
      await onSaved?.();
      setNote(value ? `Listo: tu canción ya suena en tu perfil. Pagaste ${formatNumber(SONG_PRICE)}.` : "Quitada tu canción.");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const hide = async (value) => {
    setBusy(true); setError(null);
    try { await api("/me/status", { method: "POST", body: { hide: value } }); setCard((c) => ({ ...c, hide_status: value })); await onSaved?.(); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const left = card ? card.bio_max - bio.length : 0;
  const roleColor = me?.points?.role?.color || null;
  return (
    <div className="card card-editor">
      <div className="row-between">
        <h2>Editar perfil</h2>
        <button className="link-btn" onClick={() => { setOpen(false); pick(null); setNote(null); setError(null); }}>Cerrar</button>
      </div>
      {error && <p className="alert">{error}</p>}
      {note && <p className="ok-note">{note}</p>}
      {!card ? (
        !error && <div className="loading"><span className="spinner" /></div>
      ) : (
        <>
          <div className="ce-layout">
          <div className="ce-controls">
          <span className="label">Color de tu perfil</span>
          <div className="ce-colors">
            <label className="ce-picker" style={{ "--c": color || roleColor || "#960c12" }} title="Elige cualquier color">
              <input type="color" value={color || roleColor || "#960c12"} onChange={(e) => setColor(e.target.value)} />
            </label>
            {SWATCHES.map((c) => (
              <button key={c} className={`ce-swatch ${color === c ? "on" : ""}`} style={{ "--c": c }} aria-label={c} onClick={() => setColor(c)} />
            ))}
            <button className={`ce-role ${!color ? "on" : ""}`} onClick={() => setColor(null)} style={{ "--c": roleColor || "var(--muted)" }}>
              <i />Color de mi rango
            </button>
          </div>
          <div className="bio-row">
            <span className="muted small ce-hex">{color ? color.toUpperCase() : roleColor ? `${roleColor.toUpperCase()} (tu rango)` : "El de tu rango"}</span>
            <button disabled={busy || (color || null) === (card.color || null)} onClick={() => save({ color: color || "" })}>Guardar color</button>
          </div>
          <span className="muted small">La barra del embed de <code>/perfil</code>, el brillo de tu tarjeta y el color de tu perfil aquí.</span>

          <label className="label" htmlFor="bio">Tu frase</label>
          <div className="bio-row">
            <input id="bio" value={bio} maxLength={card.bio_max} placeholder="Algo sobre ti (sin enlaces ni menciones)"
              onChange={(e) => setBio(e.target.value)} onKeyDown={(e) => e.key === "Enter" && save({ bio })} />
            <button disabled={busy || bio === (card.bio || "")} onClick={() => save({ bio })}>Guardar</button>
          </div>
          <span className={`muted small ${left < 10 ? "warn" : ""}`}>{left} caracteres libres</span>

          <span className="label">Fondo</span>
          <div className="banner-grid">
            {card.has_custom && card.can_custom && (
              <button className={`banner-pick custom ${card.banner === "custom" ? "on" : ""}`} disabled={busy}
                onMouseEnter={() => !local && onPreview?.(null)} onClick={() => card.banner !== "custom" && save({ banner: "custom" })}>
                <span>Mi banner propio</span>
              </button>
            )}
            {card.presets.map((p) => (
              <button key={p.id} className={`banner-pick ${card.banner === p.id ? "on" : ""}`} disabled={busy} title={p.name}
                onMouseEnter={() => { setHover(p.id); !local && onPreview?.(`/cards/${p.id}.jpg`); }} onMouseLeave={() => { setHover(null); !local && onPreview?.(null); }}
                onFocus={() => { setHover(p.id); !local && onPreview?.(`/cards/${p.id}.jpg`); }} onBlur={() => { setHover(null); !local && onPreview?.(null); }}
                onClick={() => card.banner !== p.id && save({ banner: p.id })}>
                <img src={`/cards/${p.id}.jpg`} alt="" loading="lazy" />
                <span>{p.name}</span>
              </button>
            ))}
          </div>

          <span className="label">Tu propio banner</span>
          {card.can_custom ? (
            <div className="upload">
              <p className="muted small">
                Lo ideal es 1500×600 (mínimo 600×240), hasta 8 MB. Lo revisa el staff y te avisamos por MD.
                {card.pending && " Ya tienes uno esperando: si subes otro, lo sustituye."}
              </p>
              <div className="bio-row">
                <label className="button ghost file-btn">
                  {file ? "Cambiar imagen" : "Elegir imagen"}
                  <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => pick(e.target.files?.[0])} />
                </label>
                {file && <button disabled={busy} onClick={upload}>{busy ? "Enviando…" : "Enviar al staff"}</button>}
                {file && <button className="link-btn" disabled={busy} onClick={() => pick(null)}>Quitar</button>}
              </div>
              {file && <p className="muted small">Así se vería arriba (recortado a 1500×600).</p>}
            </div>
          ) : (
            <p className="muted small">Subir tu propio banner es para {card.who}.</p>
          )}

          <span className="label">🎵 Tu canción</span>
          {me?.song ? (
            <div className="ce-song">
              <span>{me.song.title || me.song.url}</span>
              <button className="link-btn" disabled={busy} onClick={() => setSong(null)}>Quitar</button>
            </div>
          ) : (
            <p className="muted small">Suena en tu perfil y sale en tu <code>/perfil</code>. Un enlace de YouTube, Spotify o SoundCloud.</p>
          )}
          <div className="bio-row">
            <input value={link} placeholder="https://open.spotify.com/track/…" onChange={(e) => setLink(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && link.trim() && setSong(link.trim())} />
            <button disabled={busy || !link.trim()} onClick={() => setSong(link.trim())}>{me?.song ? "Cambiar" : "Poner"} · {formatNumber(SONG_PRICE)}</button>
          </div>
          <span className="muted small">Ponerla o cambiarla cuesta {formatNumber(SONG_PRICE)} monedas; quitarla es gratis. El staff puede quitar las que no sean apropiadas.</span>

          <span className="label">Tu estado</span>
          <label className="ce-check">
            <input type="checkbox" checked={!card.hide_status} disabled={busy} onChange={(e) => hide(!e.target.checked)} />
            Que se vea dónde estoy en la web («En la Plaza») y cuándo me vieron por última vez
          </label>
          </div>

          <DiscordPreview ver={`${card.banner}|${card.color}|${card.pending}`} me={me} bio={bio} banner={hover} color={color} roleColor={roleColor} hidden={card.hide_status} />
          </div>
        </>
      )}
    </div>
  );
}

// Your /perfil as Discord shows it: the embed's bar in your color, the lines under it, the card (drawn by the bot with
// what you're trying: GET /api/me/card/preview) and the buttons.
function DiscordPreview({ ver, me, bio, banner, color, roleColor, hidden }) {
  const [src, setSrc] = useState(null);
  const [loading, setLoading] = useState(true);
  const first = useRef(true);
  const q = new URLSearchParams({ bio, color: color || "" });
  if (banner) q.set("banner", banner);
  const want = `/api/me/card/preview?${q}`;
  useEffect(() => {
    const t = setTimeout(() => { setLoading(true); setSrc(`${want}&t=${Date.now()}`); first.current = false; }, first.current ? 0 : 450);
    return () => clearTimeout(t);
  }, [want, ver, me?.song?.url, me?.medals?.featured?.join()]); // eslint-disable-line react-hooks/exhaustive-deps

  const s = me?.status;
  const lines = [];
  if (s && !hidden) {
    if (s.now) lines.push(<span key="s">🟢 <b>{s.now}</b> ahora mismo</span>);
    else if (s.seen) lines.push(<span key="s">Visto por última vez {ago(s.seen)}</span>);
  }
  if (me?.song) lines.push(<span key="m">🎵 <a href={me.song.url} target="_blank" rel="noreferrer noopener">{me.song.title || "Tu canción"}</a></span>);
  if (me?.records?.length) lines.push(<span key="r">🏆 {me.records.map((r) => `${r.top ? "👑 " : ""}${r.name} ${formatNumber(r.value)} (#${r.rank})`).join(" · ")}</span>);
  return (
    <div className="ce-discord">
      <span className="label">Así se ve en Discord</span>
      <div className="dc-msg">
        <div className="dc-embed" style={{ "--bar": color || roleColor || "#96120c" }}>
          {lines.length > 0 && <div className="dc-lines">{lines}</div>}
          <div className={`dc-image ${loading ? "loading" : ""}`}>
            {src && <img src={src} alt="Tu /perfil" onLoad={() => setLoading(false)} onError={() => setLoading(false)} />}
            {loading && <span className="spinner" />}
          </div>
          <span className="dc-foot">Personalízalo: /tarjeta fondo · bio · color · canción · medallas · o en la web</span>
        </div>
        <div className="dc-buttons">
          <span>🌐 Ver en la web</span>
          {me?.house && <span>🏠 Visitar su casa</span>}
          {s?.now && !hidden && <span>🟢 Ir a donde está</span>}
        </div>
      </div>
    </div>
  );
}
