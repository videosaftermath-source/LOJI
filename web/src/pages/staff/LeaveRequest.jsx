import { useState } from "react";
import { api } from "../../api.js";
import { day, left } from "./format.js";

const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const QUICK = [1, 3, 5, 7];
const REASON_MAX = 500;

// Your own leave: what you have now, or a form that asks exactly like /loa request (preview first, then confirm).
export default function LeaveRequest({ mine, canRequest, canCancel, onChange }) {
  const [form, setForm] = useState({ start: today(), days: 3, reason: "" });
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [sent, setSent] = useState(null);
  const [asking, setAsking] = useState(false); // "¿seguro que cancelas?"

  const body = () => ({ start: form.start === today() ? null : form.start, days: Number(form.days), reason: form.reason.trim() });
  const run = async (fn) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  if (sent) {
    return (
      <div className="sx-glass sx-leave done" role="status">
        <span className="sx-label">Petición enviada</span>
        <h3>Del {day(sent.start)} al {day(sent.end)}</h3>
        <p className="muted">El staff la revisará en el canal de ausencias, igual que si la hubieras pedido en Discord. Te avisaremos allí.</p>
        {sent.warnings.length > 0 && <p className="sx-warn">Se sale de los límites, así que decidirá el alto mando.</p>}
      </div>
    );
  }

  if (mine) {
    return (
      <div className="sx-glass sx-leave">
        <span className="sx-label">{mine.pending ? "Tu petición · esperando respuesta" : "Tu ausencia · activa"}</span>
        <h3>Del {day(mine.start)} al {day(mine.end)}</h3>
        <p className="muted">{mine.reason}{!mine.pending && ` · ${left(mine.end)}`}</p>
        {mine.pending && canCancel && (
          asking ? (
            <div className="sx-leave-actions">
              <span>¿Cancelar esta petición?</span>
              <button className="ghost" onClick={() => setAsking(false)} disabled={busy}>No</button>
              <button className="sx-danger" disabled={busy} onClick={() => run(async () => {
                await api("/staff/loa/cancel", { method: "POST" });
                onChange({ cancelled: true });
              })}>Sí, cancelar</button>
            </div>
          ) : <div className="sx-leave-actions"><button className="ghost" onClick={() => setAsking(true)}>Cancelar petición</button></div>
        )}
        {!mine.pending && <p className="muted small">Para terminarla antes o alargarla, usa <code>/loa manage</code> en Discord.</p>}
        {error && <p className="sx-error">{error}</p>}
      </div>
    );
  }

  if (!canRequest) return null;

  if (preview) {
    return (
      <div className="sx-glass sx-leave">
        <span className="sx-label">Revisa tu petición</span>
        <h3>Del {day(preview.start)} al {day(preview.end)} <small>· {preview.days} día{preview.days === 1 ? "" : "s"}</small></h3>
        <p className="sx-quote">“{preview.reason}”</p>
        <p className="muted small">Cada día de ausencia te quita 1/7 de la cuota de esa semana.</p>
        {preview.warnings.length > 0 && (
          <div className="sx-warn">
            <b>Se sale de los límites</b>, así que el alto mando decidirá si la acepta:
            <ul>{preview.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
          </div>
        )}
        <div className="sx-leave-actions">
          <button className="ghost" onClick={() => setPreview(null)} disabled={busy}>Cambiar</button>
          <button className="sx-gold" disabled={busy} onClick={() => run(async () => {
            const r = await api("/staff/loa", { method: "POST", body: { ...body(), confirm: true } });
            setSent(r);
            onChange({ sent: true });
          })}>{busy ? "Enviando…" : "Enviar petición"}</button>
        </div>
        {error && <p className="sx-error">{error}</p>}
      </div>
    );
  }

  return (
    <form className="sx-glass sx-leave" onSubmit={(e) => {
      e.preventDefault();
      run(async () => setPreview(await api("/staff/loa/preview", { method: "POST", body: body() })));
    }}>
      <span className="sx-label">Pedir una ausencia</span>
      <div className="sx-fields">
        <label>
          <span>Desde</span>
          <input type="date" value={form.start} min={today()} required onChange={(e) => setForm({ ...form, start: e.target.value })} />
        </label>
        <label>
          <span>Días</span>
          <div className="sx-days">
            {QUICK.map((n) => (
              <button type="button" key={n} aria-pressed={Number(form.days) === n} onClick={() => setForm({ ...form, days: n })}>{n}</button>
            ))}
            <input type="number" min="1" max="1000" value={form.days} required aria-label="Número de días" onChange={(e) => setForm({ ...form, days: e.target.value })} />
          </div>
        </label>
        <label className="wide">
          <span>Motivo <small className="num">{form.reason.length}/{REASON_MAX}</small></span>
          <textarea rows={3} maxLength={REASON_MAX} required value={form.reason} placeholder="Exámenes, viaje, trabajo…" onChange={(e) => setForm({ ...form, reason: e.target.value })} />
        </label>
      </div>
      <div className="sx-leave-actions">
        <span className="muted small">Más de 5 días o 3 semanas seguidas: se envía igual, pero decide el alto mando.</span>
        <button className="sx-gold" disabled={busy || !form.reason.trim()}>{busy ? "Comprobando…" : "Revisar"}</button>
      </div>
      {error && <p className="sx-error">{error}</p>}
    </form>
  );
}
