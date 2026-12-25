import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ApiError } from "../../api.js";
import { ActionError } from "./IssueInfraction.jsx";
import { day } from "./format.js";
import { useSection } from "./sections.jsx";

const STATUS = { open: ["Pendiente", "calm"], claimed: ["Reclamada", "warn"], done: ["Hecha", "ok"] }; // as /tareas
const PRIORITY = { high: "Crítica", medium: "Moderada", low: "Leve" };
const LEVELS = [1, 2, 3, 4, 5];
const levelName = (n) => (n >= 99 ? "Omni" : `Nivel ${n}`);
const TITLE_MAX = 100, TEXT_MAX = 1500, PROC_MAX = 600, NOTE_MAX = 300;

// The bot's PNG routes: a blob for <img>, or the bot's message when it refuses.
async function png(path, body) {
  const res = await fetch(`/api${path}`, {
    method: body ? "POST" : "GET", credentials: "same-origin",
    headers: body ? { "content-type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let data = null;
    try { data = await res.json(); } catch { /* not JSON */ }
    throw new ApiError(res.status, data?.error || "No se pudo dibujar el expediente", data?.relogin === true);
  }
  return URL.createObjectURL(await res.blob());
}

const Lock = () => (
  <svg viewBox="0 0 24 24" className="sx-dx-lock" aria-hidden="true">
    <rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 018 0v3" />
  </svg>
);

// ---------- Expedientes ----------

export function Dossiers({ team }) {
  const { data, error, reload } = useSection("/staff/expedientes");
  const [filter, setFilter] = useState({ format: "", status: "", level: "" });
  const [open, setOpen] = useState(null);     // the expediente shown big
  const [creating, setCreating] = useState(false);

  const items = useMemo(() => (data?.items || []).filter((d) =>
    (!filter.format || d.format === filter.format)
    && (!filter.status || d.status === filter.status)
    && (!filter.level || String(d.level) === filter.level)), [data, filter]);

  if (error) return <p className="sx-empty">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;

  if (creating) {
    return <NewDossier data={data} team={team} onClose={() => setCreating(false)} onDone={reload} />;
  }

  const Chips = ({ k, options }) => (
    <div className="sx-days sx-wrap" role="group">
      <button type="button" aria-pressed={!filter[k]} onClick={() => setFilter({ ...filter, [k]: "" })}>Todos</button>
      {options.map(([v, label]) => (
        <button type="button" key={v} aria-pressed={filter[k] === v} onClick={() => setFilter({ ...filter, [k]: filter[k] === v ? "" : v })}>{label}</button>
      ))}
    </div>
  );

  return (
    <div className="sx-dx">
      <div className="sx-issue-bar">
        {data.can_create && <button className="sx-gold" onClick={() => setCreating(true)}>Nuevo expediente</button>}
        <span className="muted small">
          Tu tarjeta: <b>{levelName(data.level)}</b>. Los de un nivel más alto los ves censurados.
        </span>
      </div>

      <div className="sx-glass sx-dx-filters">
        <div><span className="sx-label">Formato</span>
          <Chips k="format" options={Object.entries(data.formats).map(([k, f]) => [k, `${f.emoji} ${f.name}`])} /></div>
        <div><span className="sx-label">Estado</span>
          <Chips k="status" options={Object.entries(STATUS).map(([k, [label]]) => [k, label])} /></div>
        <div><span className="sx-label">Nivel</span>
          <Chips k="level" options={LEVELS.map((n) => [String(n), String(n)])} /></div>
      </div>

      {!data.items.length ? (
        <p className="sx-empty">Todavía no hay expedientes. Se crean con <code>/tareas expediente</code>{data.can_create ? " o con el botón de arriba" : ""}.</p>
      ) : !items.length ? (
        <p className="sx-empty">Ningún expediente con estos filtros.</p>
      ) : (
        <div className="sx-dx-grid">
          {items.map((d) => {
            const f = data.formats[d.format] || { emoji: "📁", name: d.format };
            const [st, tone] = STATUS[d.status] || [d.status, "calm"];
            return (
              <button key={d.number} type="button" className={`sx-glass sx-dx-card ${d.readable ? "" : "locked"}`} onClick={() => setOpen(d)}>
                <span className="sx-dx-top">
                  <span className="sx-dx-id num">{d.id} · {day(d.created_at)}</span>
                  <span className="sx-dx-level">{d.readable ? null : <Lock />}N{d.level}</span>
                </span>
                <b className="sx-dx-title">{d.title}</b>
                <span className="sx-dx-fmt">{f.emoji} {f.name}</span>
                <span className="sx-dx-foot">
                  <span className={`sx-status ${tone}`}>{st}</span>
                  {d.priority && <span className={`sx-dx-prio ${d.priority}`}>{PRIORITY[d.priority]}</span>}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {open && <DossierView d={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

// One expediente, big: the bot decides whether it comes whole or censored.
function DossierView({ d, onClose }) {
  const [src, setSrc] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let url = null, live = true;
    png(`/staff/expedientes/${d.number}/imagen`).then((u) => { url = u; if (live) setSrc(u); else URL.revokeObjectURL(u); }).catch((e) => live && setError(e));
    const key = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    return () => { live = false; if (url) URL.revokeObjectURL(url); window.removeEventListener("keydown", key); };
  }, [d.number, onClose]);
  // on <body>: the panel's entrance animation would trap a fixed layer inside it
  return createPortal(
    <div className="sx sx-dx-view" role="dialog" aria-modal="true" aria-label={`Expediente ${d.id}`} onClick={onClose}>
      <div className="sx-dx-sheet" onClick={(e) => e.stopPropagation()}>
        <header>
          <span><b className="num">{d.id}</b> · {d.title}</span>
          <button className="ghost" onClick={onClose}>Cerrar</button>
        </header>
        {!d.readable && <p className="sx-warn">Tu tarjeta no llega al nivel {d.level}: lo ves censurado.</p>}
        {error ? <ActionError error={error} /> : src ? <img src={src} alt={`El expediente ${d.id}${d.readable ? "" : ", censurado"}`} /> : <div className="loading"><span className="spinner" /></div>}
      </div>
    </div>,
    document.body,
  );
}

// ---------- Nuevo expediente ----------

const FIRST = { format: "clasificado", title: "", text: "", level: 2, priority: "medium", procedure: "", note: "", assignees: [], deadline: "", department: "" };

function NewDossier({ data, team, onClose, onDone }) {
  const [form, setForm] = useState(FIRST);
  const [censored, setCensored] = useState(false);
  const [preview, setPreview] = useState({ src: null, error: null, busy: false });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);
  const text = useRef(null);
  const shown = useRef(null); // the preview's object URL, freed when replaced or when leaving

  const people = useMemo(() => {
    const seen = new Map();
    for (const g of team || []) for (const m of g.members) if (!seen.has(m.id)) seen.set(m.id, { ...m, rank: g.rank.name });
    return [...seen.values()];
  }, [team]);
  const dept = data.departments?.find((x) => x.id === form.department);
  const body = () => ({
    ...form, title: form.title.trim(), text: form.text.trim(), procedure: form.procedure.trim(), note: form.note.trim(),
    deadline: form.deadline.trim(), department: form.department || null, department_name: dept?.name,
  });
  const ready = form.title.trim() && form.text.trim();

  // The live preview: drawn by the bot ~600 ms after the last change.
  useEffect(() => {
    if (!ready) { setPreview((p) => ({ ...p, error: null, busy: false })); return undefined; }
    let live = true;
    setPreview((p) => ({ ...p, busy: true }));
    const t = setTimeout(() => {
      png("/staff/expedientes/preview", { ...body(), censored })
        .then((u) => {
          if (!live) return URL.revokeObjectURL(u);
          if (shown.current) URL.revokeObjectURL(shown.current);
          shown.current = u;
          setPreview({ src: u, error: null, busy: false });
        })
        .catch((e) => live && setPreview((p) => ({ ...p, error: e, busy: false })));
    }, 600);
    return () => { live = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form, censored]);
  useEffect(() => () => shown.current && URL.revokeObjectURL(shown.current), []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  // ||x|| and ==x== around the selected words of the description
  const wrap = (mark) => {
    const el = text.current; if (!el) return;
    const { selectionStart: a, selectionEnd: b, value } = el;
    const inner = value.slice(a, b) || "texto";
    const next = (value.slice(0, a) + mark + inner + mark + value.slice(b)).slice(0, TEXT_MAX);
    setForm({ ...form, text: next });
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(a + mark.length, a + mark.length + inner.length); });
  };
  const toggle = (id) => setForm((f) => ({
    ...f, assignees: f.assignees.includes(id) ? f.assignees.filter((x) => x !== id) : [...f.assignees, id].slice(0, 10),
  }));

  const send = async (e) => {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      const r = await fetch("/api/staff/expedientes", {
        method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(body()),
      });
      const d = await r.json().catch(() => null);
      if (!r.ok) throw new ApiError(r.status, d?.error || "No se pudo crear el expediente", d?.relogin === true);
      setDone(d); onDone?.();
    } catch (err) { setError(err); } finally { setBusy(false); }
  };

  if (done) {
    return (
      <div className="sx-glass sx-leave done" role="status">
        <span className="sx-label">Expediente creado · {done.id}</span>
        <h3>{form.title.trim()}</h3>
        <p className="muted">
          {done.posted ? `Publicado en Discord, en ${dept ? `el canal de ${dept.name}` : "Cosas por debatir"}.`
            : `Guardado, pero no se pudo publicar en Discord${done.problem ? `: ${done.problem}` : "."}`}
        </p>
        <div className="sx-leave-actions">
          <button className="ghost" onClick={onClose}>Volver al archivo</button>
          <button className="sx-gold" onClick={() => { setForm(FIRST); setDone(null); }}>Crear otro</button>
        </div>
      </div>
    );
  }

  return (
    <div className="sx-dx-new">
      <form className="sx-glass sx-leave" onSubmit={send}>
        <span className="sx-label">Nuevo expediente · se crea como /tareas expediente</span>
        <div className="sx-fields">
          <label className="wide">
            <span>Formato</span>
            <div className="sx-days sx-wrap">
              {Object.entries(data.formats).map(([k, f]) => (
                <button type="button" key={k} aria-pressed={form.format === k} onClick={() => setForm({ ...form, format: k })}>{f.emoji} {f.name}</button>
              ))}
            </div>
          </label>
          <label className="wide">
            <span>Título <small className="num">{form.title.length}/{TITLE_MAX}</small></span>
            <input required maxLength={TITLE_MAX} value={form.title} onChange={set("title")} placeholder="Operación Farol Rojo" />
          </label>
          <label className="wide">
            <span>
              Descripción <small className="num">{form.text.length}/{TEXT_MAX}</small>
            </span>
            <div className="sx-dx-marks">
              <button type="button" className="ghost" onClick={() => wrap("||")} title="Pon el texto elegido entre || ||">Censurar ▮▮</button>
              <button type="button" className="ghost" onClick={() => wrap("==")} title="Pon el texto elegido entre == ==">Subrayar</button>
              <small className="muted">Elige unas palabras y pulsa: <code>||así||</code> se tapa, <code>==así==</code> se subraya.</small>
            </div>
            <textarea ref={text} rows={6} required maxLength={TEXT_MAX} value={form.text} onChange={set("text")} />
          </label>
          <label>
            <span>Nivel de acceso</span>
            <div className="sx-days">
              {LEVELS.map((n) => (
                <button type="button" key={n} aria-pressed={form.level === n} onClick={() => setForm({ ...form, level: n })}>{n}</button>
              ))}
            </div>
          </label>
          <label>
            <span>Prioridad</span>
            <div className="sx-days">
              {Object.entries(PRIORITY).map(([k, label]) => (
                <button type="button" key={k} aria-pressed={form.priority === k} onClick={() => setForm({ ...form, priority: k })}>{label}</button>
              ))}
            </div>
          </label>
          <label>
            <span>Departamento</span>
            <select value={form.department} onChange={set("department")}>
              <option value="">Cosas por debatir</option>
              {(data.departments || []).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </select>
          </label>
          <label>
            <span>Fecha límite <small className="muted">opcional</small></span>
            <input value={form.deadline} onChange={set("deadline")} placeholder="3d · 12h · 05/12 18:00" />
          </label>
          <label className="wide">
            <span>Procedimiento <small className="muted">opcional · {form.procedure.length}/{PROC_MAX}</small></span>
            <textarea rows={3} maxLength={PROC_MAX} value={form.procedure} onChange={set("procedure")} />
          </label>
          <label className="wide">
            <span>Nota <small className="muted">opcional · {form.note.length}/{NOTE_MAX}</small></span>
            <input maxLength={NOTE_MAX} value={form.note} onChange={set("note")} />
          </label>
          {people.length > 0 && (
            <div className="wide sx-dx-people">
              <span className="sx-label">Asignar a <small>{form.assignees.length ? `${form.assignees.length}/10` : "nadie: lo reclama el departamento"}</small></span>
              <div className="sx-days sx-wrap">
                {people.map((p) => (
                  <button type="button" key={p.id} aria-pressed={form.assignees.includes(p.id)} onClick={() => toggle(p.id)}>{p.name}</button>
                ))}
              </div>
            </div>
          )}
        </div>
        <div className="sx-leave-actions">
          <button type="button" className="ghost" onClick={onClose}>Volver al archivo</button>
          <button className="sx-gold" disabled={busy || !ready}>{busy ? "Creando…" : "Crear y publicar"}</button>
        </div>
        <ActionError error={error} />
      </form>

      <aside className="sx-glass sx-dx-preview" aria-live="polite">
        <header>
          <span className="sx-label">Vista previa{preview.busy ? " · dibujando…" : ""}</span>
          <label className="sx-dx-switch">
            <input type="checkbox" role="switch" checked={censored} onChange={(e) => setCensored(e.target.checked)} />
            <span>Ver como censurado</span>
          </label>
        </header>
        {!ready ? <p className="sx-empty">Escribe un título y una descripción para ver el documento.</p>
          : preview.error ? <ActionError error={preview.error} />
            : preview.src ? <img className={preview.busy ? "stale" : ""} src={preview.src} alt="Vista previa del expediente" />
              : <div className="loading"><span className="spinner" /></div>}
      </aside>
    </div>
  );
}
