// Small pieces shared by the giveaway and drop editors.
import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";

export function Field({ label, hint, children, small }) {
  return (
    <label className={`fx-field${small ? " small" : ""}`}>
      <span className="sx-label">{label}{hint && <small> ({hint})</small>}</span>
      {children}
    </label>
  );
}

// several roles, picked from a list and shown as chips
export function RolePicker({ roles, value, onChange, max = 5, placeholder = "＋ Añadir rol…" }) {
  const byId = Object.fromEntries(roles.map((r) => [r.id, r]));
  return (
    <span className="fx-chips">
      {value.map((id) => (
        <button type="button" key={id} className="fx-chip" onClick={() => onChange(value.filter((v) => v !== id))} aria-label={`Quitar @${byId[id]?.name || "rol"}`}>
          @{byId[id]?.name || "rol"} <b aria-hidden="true">✕</b>
        </button>
      ))}
      {value.length < max && (
        <select value="" onChange={(e) => e.target.value && onChange([...value, e.target.value])} aria-label={placeholder}>
          <option value="">{placeholder}</option>
          {roles.filter((r) => !value.includes(r.id)).map((r) => <option key={r.id} value={r.id}>@{r.name}</option>)}
        </select>
      )}
    </span>
  );
}

export function RoleSelect({ roles, value, onChange, none = "Ninguno", everyone }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{none}</option>
      {everyone && <option value="everyone">@everyone</option>}
      {roles.map((r) => <option key={r.id} value={r.id}>@{r.name}</option>)}
    </select>
  );
}

export function ChannelSelect({ channels, value, onChange, none = "Elige un canal…" }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{none}</option>
      {channels.map((c) => <option key={c.id} value={c.id}>#{c.name}</option>)}
    </select>
  );
}

// LOJI's design, the growth team's template, or your own JSON
export function DesignPicker({ mode, setMode, json, setJson, template, variables }) {
  const file = useRef(null);
  const load = (e) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (f) f.text().then((t) => { setJson(t.replace(/^\uFEFF/, "")); setMode("json"); });
  };
  return (
    <fieldset className="fx-field">
      <legend className="sx-label">Diseño del mensaje</legend>
      <div className="sx-seg" role="tablist">
        <button type="button" role="tab" aria-selected={mode === "loji"} onClick={() => setMode("loji")}>Diseño de LOJI</button>
        <button type="button" role="tab" aria-selected={mode === "team"} onClick={() => setMode("team")}>Plantilla del equipo</button>
        <button type="button" role="tab" aria-selected={mode === "json"} onClick={() => { if (!json) setJson(template); setMode("json"); }}>Mi JSON</button>
      </div>
      {mode === "team" && <small className="sx-meta">La plantilla de Crecimiento: LOJI rellena el premio, las fechas, los requisitos y el banner.</small>}
      {mode === "json" && (
        <>
          <span className="fx-inline">
            <button type="button" className="fx-btn" onClick={() => setJson(template)}>Empezar desde la plantilla</button>
            <button type="button" className="fx-btn" onClick={() => file.current?.click()}>Subir .json</button>
            <input ref={file} type="file" accept=".json,.txt,application/json" hidden onChange={load} />
          </span>
          <textarea className="fx-code" value={json} onChange={(e) => setJson(e.target.value)} rows={14} spellCheck={false} />
          <small className="sx-meta">Variables: {variables.map((v) => <code key={v}>{`{${v}}`}</code>)}</small>
        </>
      )}
    </fieldset>
  );
}

// asks the bot to draw the message a moment after the form stops changing
export function usePreview(path, body, ready) {
  const [state, setState] = useState({ data: null, error: null, loading: false });
  const key = JSON.stringify(body);
  useEffect(() => {
    if (!ready) { setState({ data: null, error: null, loading: false }); return undefined; }
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    const t = setTimeout(() => {
      api(path, { method: "POST", body })
        .then((data) => alive && setState({ data, error: null, loading: false }))
        .catch((e) => alive && setState((s) => ({ data: s.data, error: e.message, loading: false })));
    }, 600);
    return () => { alive = false; clearTimeout(t); };
  }, [key, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  return state;
}

// the server's clock as "YYYY-MM-DDTHH:MM" for <input type="datetime-local">
export function localIn(minutes, offset) {
  return new Date(Date.now() + minutes * 60000 + offset * 3600000).toISOString().slice(0, 16);
}
