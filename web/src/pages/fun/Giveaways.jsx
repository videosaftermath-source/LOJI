import { useCallback, useEffect, useState } from "react";
import { api, formatNumber } from "../../api.js";
import DiscordMessage from "./DiscordMessage.jsx";
import { ChannelSelect, DesignPicker, Field, RolePicker, RoleSelect, localIn, usePreview } from "./pieces.jsx";

const VARIABLES = ["premio", "descripcion", "ganadores", "ganadores_lista", "fin", "fin_fecha", "unix", "anfitrion", "participantes",
  "costo", "entrada_frase", "como_participar", "requisitos", "bloqueados", "bonus", "antiguedad", "reclamo", "premios_auto",
  "condiciones", "banner", "estado", "frase", "botones", "premio_mano"];
const QUICK = [["1 h", 60], ["1 día", 1440], ["3 días", 4320], ["1 semana", 10080]];
const when = (iso) => (iso ? new Date(iso).toLocaleString("es", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

function Editor({ info, offset, onClose }) {
  const [f, setF] = useState(() => ({
    prize: "", description: "", ends: localIn(1440, offset), winners: 1, channel: "", cost: 0, ping: "",
    required: [], required_any: false, blocked: [], bonuses: info.defaults.bonuses, conditions: ["", "", ""], min_account_days: 0, min_member_days: 0,
    claim_hours: 0, auto_coins: 0, auto_role: "", auto_role_days: 0, auto_vip: "", auto_vip_days: 7,
    manual_prize: "", secret_prizes: "", banner: info.defaults.banner, color: info.defaults.color,
  }));
  const [design, setDesign] = useState("team");
  const [json, setJson] = useState("");
  const [bonus, setBonus] = useState({ role: "", x: "1.2" });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const set = (k) => (e) => setF((o) => ({ ...o, [k]: e?.target ? e.target.value : e }));

  const body = { ...f, conditions: f.conditions.filter((c) => c.trim()), json: design === "team" ? info.template : design === "json" ? json : "" };
  const ready = f.prize.trim() && f.channel && f.ends;
  const preview = usePreview("/fun/giveaways/render", body, ready);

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
        <h2 className="fx-h">Nuevo sorteo</h2>
        <span className={`fx-save ${preview.error ? "bad" : ""}`}>{!ready ? "Rellena premio, canal y final" : preview.loading ? "Dibujando…" : preview.error ? "Revisa el formulario" : "Listo para publicar"}</span>
      </div>
      <div className="fx-editor-grid">
        <form className="fx-form sx-glass" onSubmit={(e) => e.preventDefault()}>
          <Field label="Premio"><input value={f.prize} onChange={set("prize")} maxLength={150} placeholder="Nitro Basic" /></Field>
          <Field label="Descripción" hint="opcional"><textarea value={f.description} onChange={set("description")} rows={3} maxLength={800} /></Field>
          <Field label="Termina" hint="hora del servidor">
            <input type="datetime-local" value={f.ends} onChange={set("ends")} />
            <span className="fx-inline">{QUICK.map(([l, m]) => <button type="button" key={l} className="fx-btn ghost" onClick={() => setF((o) => ({ ...o, ends: localIn(m, offset) }))}>{l}</button>)}</span>
          </Field>
          <div className="fx-row">
            <Field label="Ganadores"><input type="number" min="1" max="20" value={f.winners} onChange={set("winners")} /></Field>
            <Field label="Entrada" hint="monedas, 0 = gratis"><input type="number" min="0" value={f.cost} onChange={set("cost")} /></Field>
          </div>
          <div className="fx-row">
            <Field label="Canal"><ChannelSelect channels={info.channels} value={f.channel} onChange={set("channel")} /></Field>
            <Field label="Avisar al publicar"><RoleSelect roles={info.roles} value={f.ping} onChange={set("ping")} none="Sin aviso" everyone /></Field>
          </div>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Requisitos</legend>
            <Field label={f.required_any ? "Necesitan (uno de ellos)" : "Necesitan (todos)"}><RolePicker roles={info.roles} value={f.required} onChange={set("required")} /></Field>
            {f.required.length > 1 && (
              <div className="fx-seg" role="radiogroup" aria-label="Cómo cuentan los roles que necesitan">
                <button type="button" role="radio" aria-checked={!f.required_any} className={f.required_any ? "" : "on"}
                  onClick={() => setF((o) => ({ ...o, required_any: false }))}>Todos los roles</button>
                <button type="button" role="radio" aria-checked={f.required_any} className={f.required_any ? "on" : ""}
                  onClick={() => setF((o) => ({ ...o, required_any: true }))}>Basta con uno</button>
              </div>
            )}
            <Field label="No pueden"><RolePicker roles={info.roles} value={f.blocked} onChange={set("blocked")} /></Field>
            <span className="sx-label">Requisitos de texto <small>(salen en «Cómo participar»)</small></span>
            {f.conditions.map((c, i) => (
              <input key={i} value={c} maxLength={120} placeholder={i === 0 ? "Seguir a LOJI en Instagram" : "Otro requisito (opcional)"}
                onChange={(e) => setF((o) => ({ ...o, conditions: o.conditions.map((x, j) => (j === i ? e.target.value : x)) }))} />
            ))}
            <div className="fx-row">
              <Field label="Días de cuenta"><input type="number" min="0" value={f.min_account_days} onChange={set("min_account_days")} /></Field>
              <Field label="Días en el servidor"><input type="number" min="0" value={f.min_member_days} onChange={set("min_member_days")} /></Field>
            </div>
          </fieldset>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Más suerte</legend>
            <span className="fx-chips">
              {f.bonuses.map((b) => (
                <button type="button" key={b.role} className="fx-chip" onClick={() => setF((o) => ({ ...o, bonuses: o.bonuses.filter((x) => x.role !== b.role) }))}>
                  @{info.roles.find((r) => r.id === b.role)?.name || "rol"} x{b.x} <b aria-hidden="true">✕</b>
                </button>
              ))}
            </span>
            <span className="fx-inline">
              <RoleSelect roles={info.roles} value={bonus.role} onChange={(v) => setBonus((b) => ({ ...b, role: v }))} none="Rol…" />
              <input className="fx-narrow" value={bonus.x} onChange={(e) => setBonus((b) => ({ ...b, x: e.target.value }))} aria-label="Multiplicador" />
              <button type="button" className="fx-btn" disabled={!bonus.role}
                onClick={() => { setF((o) => ({ ...o, bonuses: [...o.bonuses.filter((x) => x.role !== bonus.role), { role: bonus.role, x: bonus.x }] })); setBonus({ role: "", x: "1.2" }); }}>Añadir</button>
            </span>
          </fieldset>

          <fieldset className="fx-field fx-opts">
            <legend className="sx-label">Al ganar</legend>
            <div className="fx-row">
              <Field label="Monedas para cada ganador"><input type="number" min="0" value={f.auto_coins} onChange={set("auto_coins")} /></Field>
              <Field label="Horas para reclamar" hint="0 = no"><input type="number" min="0" max="168" value={f.claim_hours} onChange={set("claim_hours")} /></Field>
            </div>
            <div className="fx-row">
              <Field label="Rol de premio"><RoleSelect roles={info.roles} value={f.auto_role} onChange={set("auto_role")} /></Field>
              <Field label="Días con el rol" hint="0 = siempre"><input type="number" min="0" value={f.auto_role_days} onChange={set("auto_role_days")} /></Field>
            </div>
            <div className="fx-row">
              <Field label="Tier VIP de regalo">
                <select value={f.auto_vip} onChange={set("auto_vip")}>
                  <option value="">Ninguno</option>
                  {(info.vip_tiers || []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </Field>
              <Field label="Días de VIP" hint="1–365"><input type="number" min="1" max="365" value={f.auto_vip_days} onChange={set("auto_vip_days")} disabled={!f.auto_vip} /></Field>
            </div>
            <Field label="Premio que entregas tú" hint="opcional">
              <input value={f.manual_prize} onChange={set("manual_prize")} maxLength={150} placeholder="Nitro Basic, un dibujo, un rol hecho a medida…" />
            </Field>
            <Field label="Códigos o enlaces por MD" hint="opcional · uno por línea">
              <textarea rows={3} value={f.secret_prizes} onChange={set("secret_prizes")} placeholder={"XXXX-XXXX-XXXX\nhttps://discord.gift/…"} spellCheck={false} />
            </Field>
            <small className="sx-meta">
              Los códigos le llegan en privado a cada ganador (uno por ganador, en orden; si pones uno solo, a todos el mismo). Nadie más los ve.
              {(() => { const n = f.secret_prizes.split("\n").filter((l) => l.trim()).length; return n > 1 && n < Number(f.winners) ? ` Ojo: ${n} códigos para ${f.winners} ganadores; te aviso por MD de los que falten.` : ""; })()}
            </small>
          </fieldset>

          <div className="fx-row">
            <Field label="Banner" hint="enlace https"><input value={f.banner} onChange={set("banner")} placeholder="https://cdn.imgchest.com/…png" /></Field>
            <Field label="Color"><input type="color" value={f.color} onChange={set("color")} /></Field>
          </div>
          <DesignPicker mode={design} setMode={setDesign} json={json} setJson={setJson} template={info.template} variables={VARIABLES} />
        </form>

        <aside className="fx-preview">
          <span className="sx-label">Así se verá en Discord</span>
          <div className="fx-discord">
            {preview.data ? <DiscordMessage components={preview.data.components} ctx={preview.data} />
              : <p className="sx-meta fx-wait">{ready ? "Dibujando el sorteo…" : "Pon el premio, el canal y cuándo termina para verlo."}</p>}
          </div>
          {preview.error && <p className="alert">{preview.error}</p>}
          {note && <p className={note.ok ? "fx-ok" : "alert"}>{note.text}</p>}
          <div className="fx-publish">
            <button className="fx-btn" disabled={!ready || busy || !!preview.error} onClick={() => act("/fun/giveaways/preview")}>Enviarme la vista previa por MD</button>
            <button className="fx-btn gold big" disabled={!ready || busy || !!preview.error} onClick={() => act("/fun/giveaways", (r) => onClose(r.message))}>Publicar sorteo</button>
          </div>
          <small className="sx-meta">Lo publica el bot de LOJI, igual que <code>/sorteo crear</code>.</small>
        </aside>
      </div>
    </div>
  );
}

function Row({ g, onAct, busy }) {
  const [count, setCount] = useState(1);
  return (
    <li className="sx-glass fx-card">
      <div className="fx-card-head">
        <div>
          <span className={`sx-status ${g.status === "active" ? "ok" : g.status === "cancelled" ? "bad" : ""}`}>
            {g.status === "active" ? "En curso" : g.status === "ended" ? "Terminado" : "Cancelado"}
          </span>
          <h3>{g.prize}</h3>
          <p className="sx-meta">{g.status === "active" ? "Termina" : "Terminó"} {when(g.ends)} · {g.channel || "—"} · organiza {g.host.name}</p>
        </div>
        {g.link && <a className="fx-btn ghost" href={g.link} target="_blank" rel="noreferrer">Ver en Discord</a>}
      </div>
      <div className="fx-card-foot">
        <span className="sx-meta">🎟️ {formatNumber(g.count)} participantes · {g.winners_count} ganador{g.winners_count === 1 ? "" : "es"}{g.cost ? ` · entrada ${formatNumber(g.cost)}` : ""}</span>
        <span className="fx-actions">
          {g.status === "active" && <button className="fx-btn gold" disabled={busy} onClick={() => onAct(g, "end")}>Terminar ya</button>}
          {g.status === "active" && <button className="fx-btn danger" disabled={busy} onClick={() => onAct(g, "cancel")}>Cancelar</button>}
          {g.status === "ended" && (
            <span className="fx-inline">
              <input className="fx-narrow" type="number" min="1" max="20" value={count} onChange={(e) => setCount(e.target.value)} aria-label="Cuántos ganadores nuevos" />
              <button className="fx-btn" disabled={busy} onClick={() => onAct(g, "reroll", { count: Number(count) })}>Repetir</button>
            </span>
          )}
        </span>
      </div>
      {g.winners.length > 0 && <p className="fx-results">🏆 {g.winners.map((w) => w.name).join(", ")}</p>}
    </li>
  );
}

export default function Giveaways({ offset }) {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);
  const [editing, setEditing] = useState(false);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api("/fun/giveaways").then(setInfo).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  const onAct = async (g, action, body) => {
    if (action === "cancel" && !window.confirm(`¿Cancelar «${g.prize}»? Se devuelven las entradas pagadas.`)) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api(`/fun/giveaways/${g.id}/${action}`, { method: "POST", body: body || {} });
      setMsg({ ok: true, text: r.message });
      load();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  };

  if (error) return <p className="alert">{error}</p>;
  if (!info) return <div className="loading"><span className="spinner" /></div>;
  if (editing) return <Editor info={info} offset={offset} onClose={(text) => { setEditing(false); if (text) setMsg({ ok: true, text }); load(); }} />;

  return (
    <div className="fx-events">
      {msg && <p className={msg.ok ? "fx-ok" : "alert"}>{msg.text}</p>}
      <div className="fx-toolbar">
        <button className="fx-btn gold big" onClick={() => setEditing(true)}>＋ Nuevo sorteo</button>
        <span className="sx-meta">Con la plantilla del equipo o tu propio JSON. Lo envía el bot de LOJI.</span>
      </div>
      <section className="fx-block">
        <h2 className="fx-h">En curso <span className="sx-count">{info.active.length}</span></h2>
        {info.active.length ? <ul className="fx-cards">{info.active.map((g) => <Row key={g.id} g={g} onAct={onAct} busy={busy} />)}</ul>
          : <p className="sx-empty">No hay sorteos en curso.</p>}
      </section>
      <section className="fx-block">
        <h2 className="fx-h">Últimos</h2>
        {info.recent.length ? <ul className="fx-cards">{info.recent.map((g) => <Row key={g.id} g={g} onAct={onAct} busy={busy} />)}</ul>
          : <p className="sx-empty">Todavía no hay sorteos terminados.</p>}
      </section>
    </div>
  );
}
