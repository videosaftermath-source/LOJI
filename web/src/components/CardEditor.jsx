import { useEffect, useState } from "react";
import { api } from "../api.js";

// Your own profile only: the phrase, the banner and your own banner, the same as /tarjeta in Discord (same data).
// `onPreview(url | null)` shows a banner in the top of the page before or after saving; `onSaved()` reloads /me.
export default function CardEditor({ onPreview, onSaved }) {
  const [open, setOpen] = useState(false);
  const [card, setCard] = useState(null);
  const [bio, setBio] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const [error, setError] = useState(null);
  const [file, setFile] = useState(null);
  const [local, setLocal] = useState(null);

  useEffect(() => {
    if (!open || card) return;
    api("/me/card").then((c) => { setCard(c); setBio(c.bio || ""); }).catch((e) => setError(e.message));
  }, [open, card]);

  useEffect(() => () => { if (local) URL.revokeObjectURL(local); }, [local]);
  useEffect(() => () => onPreview?.(null), []); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (body) => {
    setBusy(true); setError(null); setNote(null);
    try {
      const c = await api("/me/card", { method: "POST", body });
      setCard(c); setBio(c.bio || "");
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
        <span className="muted small">Tu frase y tu fondo, aquí mismo (es lo mismo que <code>/tarjeta</code> en Discord).</span>
      </div>
    );
  }

  const left = card ? card.bio_max - bio.length : 0;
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
                onMouseEnter={() => !local && onPreview?.(`/cards/${p.id}.jpg`)} onMouseLeave={() => !local && onPreview?.(null)}
                onFocus={() => !local && onPreview?.(`/cards/${p.id}.jpg`)} onBlur={() => !local && onPreview?.(null)}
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
        </>
      )}
    </div>
  );
}
