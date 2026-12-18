import { useEffect, useRef, useState } from "react";
import { api } from "../../api.js";
import DiscordMessage from "./DiscordMessage.jsx";

const VARIABLES = ["{titulo}", "{descripcion}", "{fecha}", "{premios}", "{inscritos}", "{organiza}", "{server}", "{botones}"];
const BANNER_MAX = 8 * 1024 * 1024;

// the server's clock as "YYYY-MM-DDTHH:MM" for <input type="datetime-local"> (the date is server time, like in Discord)
function toLocal(iso, offset) {
  if (!iso) return "";
  const d = new Date(new Date(iso).getTime() + offset * 3600 * 1000);
  return d.toISOString().slice(0, 16);
}

function initial(draft, offset) {
  if (!draft) {
    return { title: "", description: "", start: "", prizes: "", signup: true, slots: "", native: false, voice: "", json: "" };
  }
  return {
    title: draft.title, description: draft.description, start: toLocal(draft.start, offset), prizes: draft.prizes_text,
    signup: draft.signup, slots: draft.slots ?? "", native: draft.native, voice: draft.voice ?? "", json: draft.json || "",
  };
}

export default function EventEditor({ draft, data, onClose }) {
  const offset = data.settings.utc_offset || 0;
  const [form, setForm] = useState(() => initial(draft, offset));
  const [id, setId] = useState(draft?.id || null);
  const [design, setDesign] = useState(draft?.json ? "json" : "loji");
  const [banner, setBanner] = useState(null); // {data, url} picked here, not saved yet
  const [hasBanner, setHasBanner] = useState(!!draft?.banner);
  const [preview, setPreview] = useState(null);
  const [state, setState] = useState({ saving: false, error: null, saved: !!draft });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const version = useRef(0);
  const bannerVersion = useRef(0);
  const fileRef = useRef(null);
  const jsonRef = useRef(null);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  const ready = form.title.trim() && form.description.trim() && form.start;

  // saves the draft a moment after you stop typing, then redraws the preview
  const pending = useRef({ banner: null, remove: false });
  useEffect(() => {
    if (!ready) return undefined;
    const mine = ++version.current;
    const t = setTimeout(async () => {
      setState((s) => ({ ...s, saving: true }));
      const body = { ...form, json: design === "json" ? form.json : "", id: id || undefined };
      if (pending.current.banner) body.banner = pending.current.banner;
      if (pending.current.remove) body.banner_remove = true;
      try {
        const saved = await api("/fun/events", { method: "POST", body });
        if (mine !== version.current) return;
        pending.current = { banner: null, remove: false };
        setId(saved.id);
        setHasBanner(saved.banner);
        bannerVersion.current += 1;
        const r = await api(`/fun/events/${saved.id}/render`);
        if (mine !== version.current) return;
        setPreview(r);
        setState({ saving: false, error: null, saved: true });
      } catch (e) {
        if (mine === version.current) setState({ saving: false, error: e.message, saved: false });
      }
    }, 800);
    return () => clearTimeout(t);
  }, [form, design, banner, ready]); // eslint-disable-line react-hooks/exhaustive-deps

  const pickBanner = (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!file.type.startsWith("image/") || file.size > BANNER_MAX) {
      setState((s) => ({ ...s, error: "El banner tiene que ser una imagen de menos de 8 MB." }));
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      pending.current = { banner: reader.result, remove: false };
      setBanner({ data: reader.result, url: URL.createObjectURL(file) });
    };
    reader.readAsDataURL(file);
  };
  const removeBanner = () => {
    pending.current = { banner: null, remove: true };
    setBanner({ data: null, url: null });
    setHasBanner(false);
  };

  const loadJson = (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    file.text().then((t) => setForm((f) => ({ ...f, json: t.replace(/^\uFEFF/, "") })));
  };

  const addRole = (e) => {
    const name = e.target.value;
    e.target.value = "";
    if (!name) return;
    setForm((f) => {
      const lines = f.prizes.split("\n");
      const last = lines.length - 1;
      if (!f.prizes.trim()) return { ...f, prizes: `1: @${name}` };
      lines[last] = `${lines[last].replace(/\s+$/, "")}${lines[last].trim() ? ", " : ""}@${name}`;
      return { ...f, prizes: lines.join("\n") };
    });
  };

  const act = async (action, done) => {
    if (!id) return;
    setBusy(true); setNote(null);
    try {
      const r = await api(`/fun/events/${id}/${action}`, { method: "POST" });
      if (done) done(r);
      else setNote({ ok: true, text: r.message });
    } catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };

  const bannerUrl = banner ? banner.url : hasBanner && id ? `/api/fun/events/${id}/banner?v=${bannerVersion.current}` : "";
  const ctx = { ...(preview || {}), attachment: bannerUrl };

  return (
    <div className="fx-editor">
      <div className="fx-editor-head">
        <button className="fx-btn ghost" onClick={() => onClose()}>← Volver</button>
        <h2 className="fx-h">{draft ? "Editar borrador" : "Nuevo evento"}</h2>
        <span className={`fx-save ${state.error ? "bad" : ""}`} aria-live="polite">
          {!ready ? "Rellena título, descripción y fecha" : state.saving ? "Guardando…" : state.error ? "Sin guardar" : state.saved ? "Borrador guardado" : ""}
        </span>
      </div>

      <div className="fx-editor-grid">
        <form className="fx-form sx-glass" onSubmit={(e) => e.preventDefault()}>
          <label className="fx-field">
            <span className="sx-label">Título</span>
            <input value={form.title} onChange={set("title")} maxLength={100} placeholder="Torneo de Among Us" />
          </label>
          <label className="fx-field">
            <span className="sx-label">Descripción</span>
            <textarea value={form.description} onChange={set("description")} maxLength={2000} rows={5}
              placeholder="Qué se hace, cómo participar… Admite **negrita**, *cursiva*, # títulos y enlaces." />
            <small className="sx-meta">{form.description.length}/2000</small>
          </label>
          <label className="fx-field">
            <span className="sx-label">Cuándo empieza <small>(hora del servidor{offset ? `, UTC${offset > 0 ? "+" : ""}${offset}` : ", UTC"})</small></span>
            <input type="datetime-local" value={form.start} onChange={set("start")} />
          </label>

          <label className="fx-field">
            <span className="sx-label">Premios <small>(un puesto por línea, opcional)</small></span>
            <textarea value={form.prizes} onChange={set("prizes")} rows={4} maxLength={1000}
              placeholder={"1: 5000 monedas, @Campeón, Nitro\n2: 2000 monedas\n3: 1000 monedas"} />
            <span className="fx-inline">
              <select onChange={addRole} defaultValue="" aria-label="Añadir un rol como premio">
                <option value="">＋ Añadir rol de premio…</option>
                {data.roles.map((r) => <option key={r.id} value={r.name}>@{r.name}</option>)}
              </select>
              <small className="sx-meta">Las monedas y los roles se dan solos al finalizar; lo demás (Nitro…) lo entrega el staff.</small>
            </span>
          </label>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Opciones</legend>
            <label className="fx-check"><input type="checkbox" checked={form.signup} onChange={set("signup")} /> Inscripción con ✋ Me apunto</label>
            <label className="fx-field small">
              <span>Plazas máximas</span>
              <input type="number" min="1" max="5000" value={form.slots} onChange={set("slots")} placeholder="sin límite" />
            </label>
            <label className="fx-check"><input type="checkbox" checked={form.native} onChange={set("native")} /> Crear también el evento de Discord</label>
            <label className="fx-field small">
              <span>Canal de voz o escenario</span>
              <select value={form.voice} onChange={set("voice")}>
                <option value="">Ninguno</option>
                {data.voice.map((c) => <option key={c.id} value={c.id}>{c.stage ? "🎙️" : "🔊"} {c.name}</option>)}
              </select>
            </label>
          </fieldset>

          <div className="fx-field">
            <span className="sx-label">Banner <small>(opcional, hasta 8 MB)</small></span>
            <span className="fx-inline">
              <button type="button" className="fx-btn" onClick={() => fileRef.current?.click()}>{bannerUrl ? "Cambiar imagen" : "Subir imagen"}</button>
              {bannerUrl && <button type="button" className="fx-btn ghost" onClick={removeBanner}>Quitar</button>}
              <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/gif,image/webp" hidden onChange={pickBanner} />
            </span>
            {design === "json" && <small className="sx-meta">Con tu JSON el banner no se adjunta: pon la imagen con un enlace dentro de tu diseño.</small>}
          </div>

          <fieldset className="fx-field">
            <legend className="sx-label">Diseño del anuncio</legend>
            <div className="sx-seg" role="tablist">
              <button type="button" role="tab" aria-selected={design === "loji"} onClick={() => setDesign("loji")}>Diseño de LOJI</button>
              <button type="button" role="tab" aria-selected={design === "json"} onClick={() => setDesign("json")}>Mi JSON</button>
            </div>
            {design === "json" && (
              <>
                <span className="fx-inline">
                  <button type="button" className="fx-btn" onClick={() => setForm((f) => ({ ...f, json: data.template }))}>Usar la plantilla</button>
                  <button type="button" className="fx-btn" onClick={() => jsonRef.current?.click()}>Subir .json</button>
                  <input ref={jsonRef} type="file" accept=".json,.txt,application/json" hidden onChange={loadJson} />
                </span>
                <textarea className="fx-code" value={form.json} onChange={set("json")} rows={14} spellCheck={false}
                  placeholder='{"components": [ … ]}  (Components V2, como los de Discohook)' />
                <small className="sx-meta">Variables: {VARIABLES.map((v) => <code key={v}>{v}</code>)} — <code>{"{botones}"}</code> sola en un texto marca dónde van los botones.</small>
              </>
            )}
          </fieldset>
        </form>

        <aside className="fx-preview">
          <span className="sx-label">Así se verá en Discord</span>
          <div className="fx-discord">
            {preview ? <DiscordMessage components={preview.components} ctx={ctx} />
              : <p className="sx-meta fx-wait">{ready ? "Preparando la vista previa…" : "Escribe el título, la descripción y la fecha para ver el anuncio."}</p>}
          </div>
          {state.error && <p className="alert">{state.error}</p>}
          {note && <p className={note.ok ? "fx-ok" : "alert"}>{note.text}</p>}
          <div className="fx-publish">
            <button className="fx-btn" disabled={!id || busy || state.saving || !!state.error} onClick={() => act("preview")}>Enviarme la vista previa por MD</button>
            <button className="fx-btn gold big" disabled={!id || busy || state.saving || !!state.error}
              onClick={() => act("publish", (r) => onClose(r.message))}>Publicar en {data.settings.channel || "Discord"}</button>
            {id && (
              <button className="fx-btn ghost danger" disabled={busy} onClick={() => act("discard", () => onClose("Borrador descartado."))}>Descartar borrador</button>
            )}
          </div>
          <small className="sx-meta">El borrador se guarda solo y lo puedes seguir aquí o en otro momento. Nadie más lo ve hasta que lo publiques.</small>
        </aside>
      </div>
    </div>
  );
}
