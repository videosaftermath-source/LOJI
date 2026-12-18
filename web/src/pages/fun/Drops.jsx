import { useCallback, useEffect, useState } from "react";
import { api, formatNumber } from "../../api.js";
import DiscordMessage from "./DiscordMessage.jsx";
import { ChannelSelect, DesignPicker, Field, RoleSelect, usePreview } from "./pieces.jsx";

const VARIABLES = ["premio", "canal", "unix", "cuando", "palabra", "ganadores", "anfitrion", "banner", "modo", "lema", "intro", "como_ganar", "premios_auto"];
const MODE_HELP = {
  palabra: "LOJI avisa y gana el primero que escriba la palabra. Un intento por persona.",
  boton: "Sale un botón «¡Mío!» y gana el primero que lo pulse.",
  sorteo: "Sale un botón «Participar» unos minutos y luego LOJI elige al azar.",
};
const STATUS = { scheduled: ["Programado", ""], live: ["En marcha", "ok"], finished: ["Terminado", ""], cancelled: ["Cancelado", "bad"] };
const when = (iso) => (iso ? new Date(iso).toLocaleString("es", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

function Editor({ info, onClose }) {
  const [f, setF] = useState({
    mode: "palabra", prize: "", keyword: "", winners: 1, coins: 0, role: "", window: info.windows.palabra,
    channel: "", now: true, when: "", announce: true, announce_channel: "", ping: "", banner: "",
  });
  const [design, setDesign] = useState("team");
  const [json, setJson] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const set = (k) => (e) => setF((o) => ({ ...o, [k]: e?.target ? (e.target.type === "checkbox" ? e.target.checked : e.target.value) : e }));
  const setMode = (m) => setF((o) => ({ ...o, mode: m, window: info.windows[m] }));

  const body = { ...f, when: f.now ? "" : f.when, json: design === "team" ? info.template : design === "json" ? json : "" };
  const ready = f.prize.trim() && f.channel && (f.mode !== "palabra" || f.keyword.trim()) && (f.now || f.when);
  const preview = usePreview("/fun/drops/render", body, ready);

  const act = async (path, done) => {
    setBusy(true); setNote(null);
    try {
      const r = await api(path, { method: "POST", body });
      if (done) done(r); else setNote({ ok: true, text: r.message });
    } catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };

  return (
    <div className="fx-editor">
      <div className="fx-editor-head">
        <button className="fx-btn ghost" onClick={() => onClose()}>← Volver</button>
        <h2 className="fx-h">Nuevo drop</h2>
        <span className={`fx-save ${preview.error ? "bad" : ""}`}>{!ready ? "Rellena premio y canal" : preview.loading ? "Dibujando…" : preview.error ? "Revisa el formulario" : "Listo"}</span>
      </div>
      <div className="fx-editor-grid">
        <form className="fx-form sx-glass" onSubmit={(e) => e.preventDefault()}>
          <fieldset className="fx-field">
            <legend className="sx-label">Cómo se gana</legend>
            <div className="sx-seg" role="tablist">
              {Object.entries(info.modes).map(([k, label]) => (
                <button type="button" role="tab" key={k} aria-selected={f.mode === k} onClick={() => setMode(k)}>{label}</button>
              ))}
            </div>
            <small className="sx-meta">{MODE_HELP[f.mode]}</small>
          </fieldset>
          <Field label="Premio"><input value={f.prize} onChange={set("prize")} maxLength={150} placeholder="Nitro Basic" /></Field>
          {f.mode === "palabra" && (
            <Field label="Palabra clave" hint="sin mayúsculas ni tildes al comprobar"><input value={f.keyword} onChange={set("keyword")} maxLength={40} placeholder="loji" /></Field>
          )}
          <div className="fx-row">
            <Field label="Ganadores"><input type="number" min="1" max="20" value={f.winners} onChange={set("winners")} /></Field>
            <Field label={f.mode === "sorteo" ? "Minutos para participar" : "Minutos abierto"}><input type="number" min="1" max="60" value={f.window} onChange={set("window")} /></Field>
          </div>
          <div className="fx-row">
            <Field label="Monedas para cada ganador" hint="0 = ninguna"><input type="number" min="0" value={f.coins} onChange={set("coins")} /></Field>
            <Field label="Rol de premio" hint="opcional"><RoleSelect roles={info.roles} value={f.role} onChange={set("role")} /></Field>
          </div>
          <Field label="Canal del drop"><ChannelSelect channels={info.channels} value={f.channel} onChange={set("channel")} /></Field>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Cuándo</legend>
            <div className="sx-seg" role="tablist">
              <button type="button" role="tab" aria-selected={f.now} onClick={() => setF((o) => ({ ...o, now: true }))}>Ahora mismo</button>
              <button type="button" role="tab" aria-selected={!f.now} onClick={() => setF((o) => ({ ...o, now: false }))}>A una hora</button>
            </div>
            {!f.now && <small className="sx-meta">Hora del servidor.</small>}
            {!f.now && <input type="datetime-local" value={f.when} onChange={set("when")} />}
          </fieldset>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Anuncio</legend>
            <label className="fx-check"><input type="checkbox" checked={f.announce} onChange={set("announce")} /> Publicar un anuncio antes (con la plantilla)</label>
            {f.announce && <Field label="Canal del anuncio" hint="vacío = el del drop" small><ChannelSelect channels={info.channels} value={f.announce_channel} onChange={set("announce_channel")} none="El mismo del drop" /></Field>}
            <Field label="Avisar" small><RoleSelect roles={info.roles} value={f.ping} onChange={set("ping")} none="Sin aviso" everyone /></Field>
            {f.announce && <Field label="Banner" hint="enlace https"><input value={f.banner} onChange={set("banner")} placeholder="https://…png" /></Field>}
          </fieldset>
          {f.announce && <DesignPicker mode={design} setMode={setDesign} json={json} setJson={setJson} template={info.template} variables={VARIABLES} />}
        </form>

        <aside className="fx-preview">
          {f.announce && (
            <>
              <span className="sx-label">El anuncio</span>
              <div className="fx-discord">
                {preview.data ? <DiscordMessage components={preview.data.announcement} ctx={preview.data} />
                  : <p className="sx-meta fx-wait">{ready ? "Dibujando…" : "Pon el premio y el canal para verlo."}</p>}
              </div>
            </>
          )}
          <span className="sx-label">La señal del drop</span>
          <div className="fx-discord">
            {preview.data ? <DiscordMessage components={preview.data.signal} ctx={preview.data} />
              : <p className="sx-meta fx-wait">{ready ? "Dibujando…" : "Pon el premio y el canal para verla."}</p>}
          </div>
          {preview.error && <p className="alert">{preview.error}</p>}
          {note && <p className={note.ok ? "fx-ok" : "alert"}>{note.text}</p>}
          <div className="fx-publish">
            {f.announce && <button className="fx-btn" disabled={!ready || busy || !!preview.error} onClick={() => act("/fun/drops/preview")}>Enviarme el anuncio por MD</button>}
            <button className="fx-btn gold big" disabled={!ready || busy || !!preview.error} onClick={() => act("/fun/drops", (r) => onClose(r.message))}>
              {f.now ? "Lanzar drop" : "Programar drop"}
            </button>
          </div>
          <small className="sx-meta">Lo envía el bot de LOJI. Las monedas y el rol se dan solos al ganar.</small>
        </aside>
      </div>
    </div>
  );
}

function Row({ d, onAct, busy }) {
  const [label, tone] = STATUS[d.status] || [d.status, ""];
  return (
    <li className="sx-glass fx-card">
      <div className="fx-card-head">
        <div>
          <span className={`sx-status ${tone}`}>{label}</span>
          <h3>{d.prize}</h3>
          <p className="sx-meta">
            {d.mode_name}{d.keyword ? ` · «${d.keyword}»` : ""} · {d.status === "scheduled" ? `sale ${when(d.at)}` : when(d.at)}
            {d.ends ? ` · cierra ${when(d.ends)}` : ""} · {d.channel || "—"} · {d.host.name}
          </p>
        </div>
        {d.link && <a className="fx-btn ghost" href={d.link} target="_blank" rel="noreferrer">Ver en Discord</a>}
      </div>
      <div className="fx-card-foot">
        <span className="sx-meta">
          {d.winners_count} ganador{d.winners_count === 1 ? "" : "es"}{d.coins ? ` · ${formatNumber(d.coins)} monedas` : ""}
          {d.mode === "sorteo" ? ` · ${d.entries} participan` : d.mode === "palabra" ? ` · ${d.tries} intentos` : ""}
        </span>
        <span className="fx-actions">
          {d.status === "live" && <button className="fx-btn gold" disabled={busy} onClick={() => onAct(d, "close")}>{d.mode === "sorteo" ? "Sortear ya" : "Cerrar"}</button>}
          {(d.status === "live" || d.status === "scheduled") && <button className="fx-btn danger" disabled={busy} onClick={() => onAct(d, "cancel")}>Cancelar</button>}
        </span>
      </div>
      {d.winners.length > 0 && <p className="fx-results">🏆 {d.winners.map((w) => w.name).join(", ")}</p>}
    </li>
  );
}

export default function Drops() {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);
  const [editing, setEditing] = useState(false);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api("/fun/drops").then(setInfo).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (editing || !info?.open.length) return undefined;
    const t = setInterval(load, 10000); // live drops change fast
    return () => clearInterval(t);
  }, [editing, info, load]);

  const onAct = async (d, action) => {
    if (action === "cancel" && !window.confirm(`¿Cancelar el drop «${d.prize}»?`)) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api(`/fun/drops/${d.id}/${action}`, { method: "POST", body: {} });
      setMsg({ ok: true, text: r.message });
      load();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  };

  if (error) return <p className="alert">{error}</p>;
  if (!info) return <div className="loading"><span className="spinner" /></div>;
  if (editing) return <Editor info={info} onClose={(text) => { setEditing(false); if (text) setMsg({ ok: true, text }); load(); }} />;

  return (
    <div className="fx-events">
      {msg && <p className={msg.ok ? "fx-ok" : "alert"}>{msg.text}</p>}
      <div className="fx-toolbar">
        <button className="fx-btn gold big" onClick={() => setEditing(true)}>＋ Nuevo drop</button>
        <span className="sx-meta">Premios sorpresa: palabra clave, el primero en pulsar o sorteo rápido.</span>
      </div>
      <section className="fx-block">
        <h2 className="fx-h">Programados y en marcha <span className="sx-count">{info.open.length}</span></h2>
        {info.open.length ? <ul className="fx-cards">{info.open.map((d) => <Row key={d.id} d={d} onAct={onAct} busy={busy} />)}</ul>
          : <p className="sx-empty">No hay drops ahora mismo.</p>}
      </section>
      <section className="fx-block">
        <h2 className="fx-h">Últimos</h2>
        {info.recent.length ? <ul className="fx-cards">{info.recent.map((d) => <Row key={d.id} d={d} onAct={onAct} busy={busy} />)}</ul>
          : <p className="sx-empty">Todavía no hay drops terminados.</p>}
      </section>
    </div>
  );
}
