import { useEffect, useState } from "react";
import { api, login, LOGIN_URL } from "../../api.js";
import { day } from "./format.js";

const REASON_MAX = 500;
const NOTES_MAX = 1024;
const EXP_LABEL = { "": "No caduca", "1d": "1 día", "3d": "3 días", "7d": "1 semana", "14d": "2 semanas", "30d": "1 mes", "60d": "2 meses", "90d": "3 meses" };

// An action that failed: its message, and a way back in when the login is too old for admin actions.
export function ActionError({ error }) {
  if (!error) return null;
  return (
    <div className="sx-error" role="alert">
      {error.message}
      {error.relogin && <a className="sx-relogin" href={LOGIN_URL} onClick={login}>Volver a iniciar sesión</a>}
    </div>
  );
}

// "Poner una sanción": the same steps as /infraction issue, with the preview always shown before anything happens.
export default function IssueInfraction({ onDone }) {
  const [open, setOpen] = useState(false);
  const [opts, setOpts] = useState(null);
  const [form, setForm] = useState({ staff: "", action: "", reason: "", notes: "", expiration: "", anonymous: false });
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);

  useEffect(() => {
    if (!open || opts) return;
    api("/staff/infractions/options").then((o) => {
      setOpts(o);
      setForm((f) => ({ ...f, action: f.action || o.types.find((t) => !t.demote)?.name || "" }));
    }).catch(setError);
  }, [open, opts]);

  const run = async (fn) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const body = () => ({ ...form, reason: form.reason.trim(), notes: form.notes.trim() });
  const reset = () => { setPreview(null); setDone(null); setError(null); setForm((f) => ({ ...f, staff: "", reason: "", notes: "" })); };

  if (!open) {
    return (
      <div className="sx-issue-bar">
        <button className="sx-gold" onClick={() => setOpen(true)}>Poner una sanción</button>
        <span className="muted small">Se registra igual que con /infraction issue y avisa en el canal de sanciones.</span>
      </div>
    );
  }

  if (done) {
    return (
      <div className="sx-glass sx-leave done" role="status">
        <span className="sx-label">{done.approval ? "Enviada a aprobación" : "Sanción registrada"} · #{done.id}</span>
        <h3>{done.action} para {done.staff.name}</h3>
        <p className="muted">{done.approval ? "El alto mando la revisará en su canal antes de que cuente." : "El bot ya la está publicando en el canal de sanciones."}</p>
        <div className="sx-leave-actions">
          <button className="ghost" onClick={() => { reset(); setOpen(false); }}>Cerrar</button>
          <button className="sx-gold" onClick={reset}>Poner otra</button>
        </div>
      </div>
    );
  }

  if (preview) {
    const send = (skip) => run(async () => {
      const r = await api("/staff/infractions", { method: "POST", body: { ...body(), confirm: true, skip_escalation: skip } });
      setDone(r);
      onDone?.();
    });
    return (
      <div className="sx-glass sx-leave sx-preview">
        <span className="sx-label">Vista previa · aún no se ha guardado nada</span>
        <h3>{preview.action} <small>para</small> {preview.staff.name}</h3>
        {preview.asked && (
          <div className="sx-warn">
            <b>Sube de nivel automáticamente:</b> {preview.chain.map((c) => `${c.count} ${c.action}`).join(" y ")} → {preview.action}.
            {preview.can_skip_escalation && " Puedes ignorar el escalado y dejarla como " + preview.asked + "."}
          </div>
        )}
        <p className="sx-quote">“{preview.reason}”</p>
        <dl className="sx-facts">
          <div><dt>Caduca</dt><dd>{preview.expires ? day(preview.expires) : "Nunca"}</dd></div>
          <div><dt>Quién firma</dt><dd>{preview.anonymous ? "Anónima" : "Tú"}</dd></div>
          {preview.notes && <div><dt>Notas internas</dt><dd>{preview.notes}</dd></div>}
          {preview.approval && <div><dt>Aprobación</dt><dd>Pasa antes por el alto mando</dd></div>}
        </dl>
        <div className="sx-leave-actions">
          <button className="ghost" onClick={() => setPreview(null)} disabled={busy}>Cambiar</button>
          {preview.can_skip_escalation && <button className="ghost" disabled={busy} onClick={() => send(true)}>Sí, pero sin escalar</button>}
          <button className="sx-danger" disabled={busy} onClick={() => send(false)}>{busy ? "Guardando…" : "Confirmar sanción"}</button>
        </div>
        <ActionError error={error} />
      </div>
    );
  }

  return (
    <form className="sx-glass sx-leave" onSubmit={(e) => {
      e.preventDefault();
      run(async () => setPreview(await api("/staff/infractions/preview", { method: "POST", body: body() })));
    }}>
      <span className="sx-label">Poner una sanción</span>
      {!opts ? (error ? null : <div className="loading"><span className="spinner" /></div>) : (
        <>
          <div className="sx-fields">
            <label>
              <span>A quién</span>
              <select required value={form.staff} onChange={(e) => setForm({ ...form, staff: e.target.value })}>
                <option value="" disabled>Elige a alguien</option>
                {opts.people.map((p) => <option key={p.id} value={p.id}>{p.name}{p.rank ? ` · ${p.rank.name}` : ""}</option>)}
              </select>
            </label>
            <label>
              <span>Tipo</span>
              <select required value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })}>
                {opts.types.map((t) => <option key={t.name} value={t.name} disabled={t.demote}>{t.name}{t.demote ? " (solo en Discord)" : ""}</option>)}
              </select>
            </label>
            <label className="wide">
              <span>Motivo <small className="num">{form.reason.length}/{REASON_MAX}</small></span>
              <textarea rows={3} maxLength={REASON_MAX} required value={form.reason} placeholder="Lo que pasó, en una frase clara" onChange={(e) => setForm({ ...form, reason: e.target.value })} />
            </label>
            <label className="wide">
              <span>Notas internas <small className="muted">opcional · solo las ve la administración</small></span>
              <textarea rows={2} maxLength={NOTES_MAX} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </label>
            <label className="wide">
              <span>Caduca</span>
              <div className="sx-days sx-wrap">
                {["", ...opts.expirations].map((x) => (
                  <button type="button" key={x || "never"} aria-pressed={form.expiration === x} onClick={() => setForm({ ...form, expiration: x })}>{EXP_LABEL[x] || x}</button>
                ))}
              </div>
            </label>
            <label className="sx-check wide">
              <input type="checkbox" checked={form.anonymous} onChange={(e) => setForm({ ...form, anonymous: e.target.checked })} />
              <span>Anónima: la persona no verá quién la puso</span>
            </label>
          </div>
          {opts.people.length === 0 && <p className="muted small">No hay nadie por debajo de tu rango a quien sancionar.</p>}
        </>
      )}
      <div className="sx-leave-actions">
        <button type="button" className="ghost" onClick={() => setOpen(false)}>Cerrar</button>
        <button className="sx-gold" disabled={busy || !opts || !form.staff || !form.reason.trim()}>{busy ? "Comprobando…" : "Ver vista previa"}</button>
      </div>
      <ActionError error={error} />
    </form>
  );
}
