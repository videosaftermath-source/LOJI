import { useEffect, useState } from "react";
import { api } from "../../api.js";
import { ActionError } from "./IssueInfraction.jsx";
import { RankTag } from "./sections.jsx";

const REASON_MAX = 500;

// "Ascender a alguien": the same steps as /promote, with a preview before anything is saved.
export default function PromoteMember({ onDone }) {
  const [open, setOpen] = useState(false);
  const [opts, setOpts] = useState(null);
  const [form, setForm] = useState({ staff: "", department: "", rank: "", reason: "" });
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);

  useEffect(() => {
    if (!open || opts) return;
    api("/staff/promotions/options").then((o) => {
      setOpts(o);
      if (o.system === "multi" && o.ladders[0]) setForm((f) => ({ ...f, department: o.ladders[0].name }));
    }).catch(setError);
  }, [open, opts]);

  const run = async (fn) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const body = () => ({ ...form, reason: form.reason.trim(), department: form.department || null, rank: form.rank || null });
  const reset = () => { setPreview(null); setDone(null); setError(null); setForm((f) => ({ ...f, staff: "", rank: "", reason: "" })); };
  const ladder = opts && (opts.system === "multi" ? opts.ladders.find((l) => l.name === form.department) : opts.ladders[0]);
  const og = opts?.system === "og";

  if (!open) {
    return (
      <div className="sx-issue-bar">
        <button className="sx-gold" onClick={() => setOpen(true)}>Ascender a alguien</button>
        <span className="muted small">Igual que /promote: el bot da el rango y lo anuncia en el canal de ascensos.</span>
      </div>
    );
  }

  if (done) {
    return (
      <div className="sx-glass sx-leave done" role="status">
        <span className="sx-label">Ascenso registrado · #{done.id}</span>
        <h3>{done.staff.name} <small>ahora es</small> {done.new.name}</h3>
        <p className="muted">El bot ya le está dando el rango y lo anuncia en el canal de ascensos.</p>
        <div className="sx-leave-actions">
          <button className="ghost" onClick={() => { reset(); setOpen(false); }}>Cerrar</button>
          <button className="sx-gold" onClick={reset}>Ascender a otra persona</button>
        </div>
      </div>
    );
  }

  if (preview) {
    return (
      <div className="sx-glass sx-leave sx-preview">
        <span className="sx-label">Vista previa · aún no se ha guardado nada</span>
        <h3>{preview.staff.name}</h3>
        <div className="sx-promo-step">
          {preview.previous ? <RankTag rank={preview.previous} /> : <span className="muted">Sin rango</span>}
          <span aria-hidden="true">→</span>
          <RankTag rank={preview.new} />
          {preview.department && <span className="muted small">· {preview.department}</span>}
        </div>
        <p className="sx-quote">“{preview.reason}”</p>
        <div className="sx-leave-actions">
          <button className="ghost" onClick={() => setPreview(null)} disabled={busy}>Cambiar</button>
          <button className="sx-gold" disabled={busy} onClick={() => run(async () => {
            const r = await api("/staff/promotions", { method: "POST", body: { ...body(), confirm: true } });
            setDone(r);
            onDone?.();
          })}>{busy ? "Guardando…" : "Confirmar ascenso"}</button>
        </div>
        <ActionError error={error} />
      </div>
    );
  }

  return (
    <form className="sx-glass sx-leave" onSubmit={(e) => {
      e.preventDefault();
      run(async () => setPreview(await api("/staff/promotions/preview", { method: "POST", body: body() })));
    }}>
      <span className="sx-label">Ascender a alguien</span>
      {!opts ? (error ? null : <div className="loading"><span className="spinner" /></div>) : (
        <div className="sx-fields">
          <label>
            <span>A quién</span>
            <select required value={form.staff} onChange={(e) => setForm({ ...form, staff: e.target.value })}>
              <option value="" disabled>Elige a alguien</option>
              {opts.people.map((p) => <option key={p.id} value={p.id}>{p.name}{p.rank ? ` · ${p.rank.name}` : ""}</option>)}
            </select>
          </label>
          {opts.system === "multi" && (
            <label>
              <span>Departamento</span>
              <select required value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value, rank: "" })}>
                {opts.ladders.map((l) => <option key={l.name} value={l.name}>{l.name}</option>)}
              </select>
            </label>
          )}
          <label>
            <span>Rango nuevo</span>
            <select required={og} value={form.rank} onChange={(e) => setForm({ ...form, rank: e.target.value })}>
              {og ? <option value="" disabled>Elige el rango</option> : <option value="">El siguiente de la escalera</option>}
              {(ladder?.ranks || []).map((r) => <option key={r.id} value={r.id} disabled={!r.allowed}>{og ? "" : "Saltar a "}{r.name}{r.allowed ? "" : " (por encima de ti)"}</option>)}
            </select>
          </label>
          <label className="wide">
            <span>Motivo <small className="num">{form.reason.length}/{REASON_MAX}</small></span>
            <textarea rows={3} maxLength={REASON_MAX} required value={form.reason} placeholder="Qué ha hecho para merecerlo" onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          </label>
        </div>
      )}
      <div className="sx-leave-actions">
        <button type="button" className="ghost" onClick={() => setOpen(false)}>Cerrar</button>
        <button className="sx-gold" disabled={busy || !opts || !form.staff || !form.reason.trim()}>{busy ? "Comprobando…" : "Ver vista previa"}</button>
      </div>
      <ActionError error={error} />
    </form>
  );
}
