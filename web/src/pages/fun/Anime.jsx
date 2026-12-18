// Entretenimiento → Anime: the weekly schedule of /anime, from the website. Add, change and remove shows, mark how
// many episodes aired (the same buttons the streamer gets in Discord), see the schedule picture and publish it.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../../api.js";
import { ChannelSelect, Field, RoleSelect } from "./pieces.jsx";

const SHORT = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const EMPTY = { title: "", day: 4, time: "21:00", streamer: "", episode: 1, total: "" };
const ago = (iso) => new Date(iso).toLocaleString("es", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

function relative(iso) {
  const m = Math.round((new Date(iso) - Date.now()) / 60000);
  if (m < 60) return `en ${Math.max(1, m)} min`;
  const h = Math.round(m / 60);
  if (h < 36) return `en ${h} h`;
  return `en ${Math.round(h / 24)} días`;
}

// The UTC moment of the next airing of `day` (0 = Monday) at "HH:MM" server time (UTC + off hours).
function nextAiring(day, time, off) {
  const [h, m] = (time || "0:0").split(":").map(Number);
  const local = new Date(Date.now() + off * 3600e3); // server clock, read with getUTC*
  const wd = (local.getUTCDay() + 6) % 7;
  const at = Date.UTC(local.getUTCFullYear(), local.getUTCMonth(), local.getUTCDate() + ((day - wd + 7) % 7), h, m);
  return new Date((at <= local.getTime() - 60000 ? at + 7 * 864e5 : at) - off * 3600e3);
}

// The same airing in Spain, Colombia, Mexico and Argentina (Spain's summer time comes from the browser's zone data).
function clocksFor(when, off, zones) {
  const server = new Date(when.getTime() + off * 3600e3).getUTCDate();
  return zones.map((z) => {
    const parts = Object.fromEntries(new Intl.DateTimeFormat("es", { timeZone: z.zone, hour: "2-digit", minute: "2-digit", hourCycle: "h23", weekday: "short", day: "numeric" })
      .formatToParts(when).map((x) => [x.type, x.value]));
    return { ...z, time: `${parts.hour}:${parts.minute}`, day: parts.weekday.replace(".", ""), shift: Number(parts.day) !== server ? 1 : 0 };
  });
}

function Clocks({ clocks }) {
  return (
    <ul className="an-clocks" aria-label="La misma hora en cada país">
      {clocks.map((c) => (
        <li key={c.code} title={c.name}><span>{c.flag} {c.code}</span><b>{c.time}</b>{c.shift ? <em>{c.day}</em> : null}</li>
      ))}
    </ul>
  );
}

// A picture from the computer, made small in the browser before it's sent (the server crops it to a 5:7 poster).
function readCover(file) {
  return new Promise((resolve, reject) => {
    if (!file.type.startsWith("image/")) return reject(new Error("La portada tiene que ser una imagen."));
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 900 / img.height, 900 / img.width);
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(img.src);
      resolve(c.toDataURL("image/jpeg", 0.88));
    };
    img.onerror = () => reject(new Error("No pude leer esa imagen."));
    img.src = URL.createObjectURL(file);
  });
}

function CoverPicker({ value, onChange }) {
  const [error, setError] = useState(null);
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError(null);
    try { onChange(await readCover(file)); } catch (err) { setError(err.message); }
  };
  return (
    <div className="an-coverpick">
      <div className="an-cover big">{value ? <img src={value} alt="Portada elegida" /> : <span>Sin portada</span>}</div>
      <div className="an-coveracts">
        <label className="fx-btn ghost">
          {value ? "Cambiar portada" : "Subir portada"}
          <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={pick} hidden />
        </label>
        {value && <button type="button" className="fx-link an-del" onClick={() => onChange(null)}>Quitar portada</button>}
        <small className="sx-meta">Vertical queda mejor (se recorta a 5:7). Sale en la web, en el horario en imagen y en el aviso de Discord.</small>
        {error && <small className="alert">{error}</small>}
      </div>
    </div>
  );
}

function Person({ p }) {
  if (!p) return null;
  return (
    <span className="an-person">
      {p.avatar ? <img src={p.avatar} alt="" /> : <span className="an-noav" />}
      {p.name}
    </span>
  );
}

// who streams it: the anime team first, or search anyone in the server
function StreamerPicker({ team, value, onChange, initial }) {
  const [q, setQ] = useState("");
  const [found, setFound] = useState([]);
  const [chosen, setChosen] = useState(initial || null);
  useEffect(() => {
    if (!q.trim()) { setFound([]); return undefined; }
    const t = setTimeout(() => api(`/fun/anime/members?q=${encodeURIComponent(q)}`).then((r) => setFound(r.members)).catch(() => {}), 250);
    return () => clearTimeout(t);
  }, [q]);
  const pick = (p) => { setChosen(p); onChange(p.id); setQ(""); setFound([]); };
  return (
    <div className="an-picker">
      {team.length > 0 && (
        <div className="an-team">
          {team.map((p) => (
            <button type="button" key={p.id} className="an-chip" aria-pressed={value === p.id} onClick={() => pick(p)}>
              {p.avatar ? <img src={p.avatar} alt="" /> : <span className="an-noav" />}{p.name}
            </button>
          ))}
        </div>
      )}
      {chosen && !team.some((p) => p.id === chosen.id) && value === chosen.id && (
        <div className="an-team"><span className="an-chip" aria-pressed="true"><Person p={chosen} /></span></div>
      )}
      <div className="an-search">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={team.length ? "…u otra persona: busca por nombre" : "Busca por nombre"} aria-label="Buscar a quien transmite" />
        {found.length > 0 && (
          <ul className="an-found">
            {found.map((p) => <li key={p.id}><button type="button" onClick={() => pick(p)}><Person p={p} /></button></li>)}
          </ul>
        )}
      </div>
    </div>
  );
}

function ShowForm({ data, show, onClose }) {
  const [f, setF] = useState(show ? { title: show.title, day: show.day, time: show.time, episode: show.episode, streamer: show.streamer?.id || "", total: show.total ?? "" } : EMPTY);
  const [cover, setCover] = useState(show?.cover || null); // a URL (kept), a data URL (new) or null (none)
  const off = data.settings.utc_offset;
  const clocks = useMemo(() => (f.time ? clocksFor(nextAiring(Number(f.day), f.time, off), off, data.zones || []) : []), [f.day, f.time, off, data.zones]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (k) => (e) => setF((o) => ({ ...o, [k]: e?.target ? e.target.value : e }));
  const ready = f.title.trim() && f.streamer && f.time;
  const save = async () => {
    setBusy(true); setError(null);
    try {
      const body = { ...f, id: show?.id, day: Number(f.day), episode: Number(f.episode), total: f.total === "" ? 0 : Number(f.total) };
      if (cover?.startsWith("data:")) body.cover = cover;
      else if (!cover && show?.cover) body.cover = false;
      const r = await api("/fun/anime", { method: "POST", body });
      onClose(r.message);
    } catch (e) { setError(e.message); }
    setBusy(false);
  };
  return (
    <div className="fx-editor">
      <div className="fx-editor-head">
        <button className="fx-btn ghost" onClick={() => onClose()}>← Volver</button>
        <h2 className="fx-h">{show ? `Editar ${show.title}` : "Añadir anime"}</h2>
      </div>
      <form className="fx-form sx-glass an-form" onSubmit={(e) => { e.preventDefault(); if (ready) save(); }}>
        <div className="an-formtop">
          <CoverPicker value={cover} onChange={setCover} />
          <Field label="Título"><input value={f.title} onChange={set("title")} maxLength={80} placeholder="Frieren" autoFocus /></Field>
        </div>
        <fieldset className="fx-field">
          <legend className="sx-label">Día</legend>
          <div className="sx-seg an-days" role="tablist">
            {data.days.map((d, i) => (
              <button type="button" role="tab" key={d} aria-selected={Number(f.day) === i} onClick={() => setF((o) => ({ ...o, day: i }))}>
                <span className="an-long">{d}</span><span className="an-short">{SHORT[i]}</span>
              </button>
            ))}
          </div>
        </fieldset>
        <div className="fx-row">
          <Field label="Hora" hint="del servidor"><input type="time" value={f.time} onChange={set("time")} /></Field>
          <Field label="Próximo episodio"><input type="number" min="1" max="5000" value={f.episode} onChange={set("episode")} /></Field>
          <Field label="Episodios en total" hint="opcional"><input type="number" min="0" max="5000" value={f.total} onChange={set("total")} placeholder="—" /></Field>
        </div>
        {clocks.length > 0 && (
          <div className="an-zones">
            <span className="sx-label">En cada país</span>
            <Clocks clocks={clocks} />
            <small className="sx-meta">Lo calcula tu navegador con las zonas horarias reales (el cambio de hora de España incluido). En Discord, cada persona ve la hora en la suya.</small>
          </div>
        )}
        <fieldset className="fx-field">
          <legend className="sx-label">Quién lo transmite</legend>
          <StreamerPicker team={data.team} value={f.streamer} onChange={set("streamer")} initial={show?.streamer} />
        </fieldset>
        {error && <p className="alert">{error}</p>}
        <div className="fx-publish">
          <button type="submit" className="fx-btn gold big" disabled={!ready || busy}>{show ? "Guardar cambios" : "Añadir al horario"}</button>
        </div>
        <small className="sx-meta">LOJI avisa al encargado {data.settings.staff_minutes} min antes, al público {data.settings.remind_minutes} min antes y anuncia el inicio, igual que con <code>/anime añadir</code>.</small>
      </form>
    </div>
  );
}

function Settings({ data, onSaved }) {
  const s = data.settings;
  const [f, setF] = useState({
    team_role: s.team_role?.id || "", stage: s.stage?.id || "", channel: s.channel?.id || "", ping_role: s.ping_role?.id || "",
    staff_channel: s.staff_channel?.id || "", remind_minutes: s.remind_minutes, staff_minutes: s.staff_minutes,
  });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const set = (k) => (v) => setF((o) => ({ ...o, [k]: v?.target ? v.target.value : v }));
  const save = async () => {
    setBusy(true); setNote(null);
    try { const r = await api("/fun/anime/settings", { method: "POST", body: f }); setNote({ ok: true, text: r.message }); onSaved(); }
    catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };
  return (
    <div className="fx-form sx-glass an-settings">
      <Field label="Equipo de anime"><RoleSelect roles={data.roles} value={f.team_role} onChange={set("team_role")} none="Elige un rol…" /></Field>
      <Field label="Auditorio"><ChannelSelect channels={data.voice} value={f.stage} onChange={set("stage")} none="Sin elegir" /></Field>
      <Field label="Avisos al público"><ChannelSelect channels={data.channels} value={f.channel} onChange={set("channel")} none="Sin elegir" /></Field>
      <Field label="Rol a avisar" hint="opcional"><RoleSelect roles={data.roles} value={f.ping_role} onChange={set("ping_role")} none="Nadie" /></Field>
      <Field label="Avisos al encargado" hint="vacío = por MD"><ChannelSelect channels={data.channels} value={f.staff_channel} onChange={set("staff_channel")} none="Por MD" /></Field>
      <div className="fx-row">
        <Field label="Público: min antes"><input type="number" min="1" max="720" value={f.remind_minutes} onChange={set("remind_minutes")} /></Field>
        <Field label="Encargado: min antes"><input type="number" min="1" max="1440" value={f.staff_minutes} onChange={set("staff_minutes")} /></Field>
      </div>
      {note && <p className={note.ok ? "fx-ok" : "alert"}>{note.text}</p>}
      <div className="fx-publish"><button className="fx-btn gold" disabled={busy} onClick={save}>Guardar ajustes</button></div>
    </div>
  );
}

export default function Anime() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [editing, setEditing] = useState(null); // null, "new" or a show
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  const [stamp, setStamp] = useState(Date.now());
  const [settings, setSettings] = useState(false);

  const load = useCallback(() => {
    api("/fun/anime").then((d) => { setData(d); setStamp(Date.now()); }).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  const byDay = useMemo(() => {
    const out = Array.from({ length: 7 }, () => []);
    (data?.shows || []).forEach((s) => out[s.day].push(s));
    return out;
  }, [data]);

  const act = async (path, body, confirmText) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true); setNote(null);
    try { const r = await api(path, { method: "POST", body: body || {} }); setNote({ ok: true, text: r.message }); load(); }
    catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading small"><span className="spinner" /></div>;
  if (editing) return <ShowForm data={data} show={editing === "new" ? null : editing} onClose={(msg) => { setEditing(null); if (msg) { setNote({ ok: true, text: msg }); load(); } }} />;

  const weekend = byDay[5].length || byDay[6].length;
  const days = weekend ? [0, 1, 2, 3, 4, 5, 6] : [0, 1, 2, 3, 4];
  const s = data.settings;

  return (
    <div className="an">
      <div className="fx-toolbar">
        <button className="fx-btn gold big" onClick={() => setEditing("new")} disabled={data.shows.length >= data.max_shows}>＋ Añadir anime</button>
        <span className="sx-meta">
          {data.shows.length} en el horario · hora del servidor (UTC{s.utc_offset >= 0 ? "+" : ""}{s.utc_offset})
          {s.stage && <> · 🎭 {s.stage.name}</>}
        </span>
      </div>
      {note && <p className={note.ok ? "fx-ok" : "alert"}>{note.text}</p>}

      {data.pending.length > 0 && (
        <section className="fx-block">
          <h2 className="fx-h">Por marcar <span className="sx-count">{data.pending.length}</span></h2>
          <ul className="fx-cards">
            {data.pending.map((p) => (
              <li key={`${p.show}-${p.key}`} className="sx-glass fx-card an-pending">
                <div>
                  <span className="sx-status">Terminó</span>
                  <h3>{p.title}</h3>
                  <p className="sx-meta">{ago(p.at)} · ¿cuántos episodios se emitieron?</p>
                </div>
                <div className="fx-actions">
                  {[1, 2, 3].map((n) => (
                    <button key={n} className="fx-btn gold" disabled={busy} onClick={() => act(`/fun/anime/${p.show}/aired`, { key: p.key, n })}>✅ {n}</button>
                  ))}
                  <button className="fx-btn ghost" disabled={busy} onClick={() => act(`/fun/anime/${p.show}/aired`, { key: p.key, n: 0 })}>❌ No se emitió</button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="fx-block">
        <h2 className="fx-h">La semana</h2>
        {data.shows.length === 0 ? (
          <div className="sx-empty fx-soon"><b>Sin animes todavía</b><p>Añade el primero y LOJI se encarga de los avisos.</p></div>
        ) : (
          <div className={`an-week${weekend ? " seven" : ""}`}>
            {days.map((d) => (
              <div key={d} className="an-day">
                <h3><span className="an-long">{data.days[d]}</span><span className="an-short">{SHORT[d]}</span></h3>
                {byDay[d].length === 0 ? <p className="an-free">Libre</p> : byDay[d].map((sh) => (
                  <article key={sh.id} className={`sx-glass an-show${sh.finished ? " done" : ""}`}>
                    {sh.cover && <div className="an-cover"><img src={sh.cover} alt={`Portada de ${sh.title}`} loading="lazy" /></div>}
                    <span className="an-time">{sh.time}</span>
                    <h4>{sh.title}</h4>
                    <Person p={sh.streamer} />
                    <span className="an-ep">{sh.finished ? "🎉 Terminado" : sh.episode_text}</span>
                    {sh.total ? <span className="an-bar" aria-hidden="true"><i style={{ width: `${Math.min(100, ((sh.episode - 1) / sh.total) * 100)}%` }} /></span> : null}
                    {!sh.finished && <small className="sx-meta">{relative(sh.next)}</small>}
                    {!sh.finished && <Clocks clocks={clocksFor(new Date(sh.next), s.utc_offset, data.zones || [])} />}
                    <span className="an-acts">
                      <button className="fx-link" onClick={() => setEditing(sh)}>Editar</button>
                      <button className="fx-link an-del" disabled={busy} onClick={() => act(`/fun/anime/${sh.id}/remove`, null, `¿Quitar ${sh.title} del horario?`)}>Quitar</button>
                    </span>
                  </article>
                ))}
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="fx-two an-bottom">
        <section className="fx-block">
          <h2 className="fx-h">Horario en imagen</h2>
          <div className="sx-glass an-image">
            {data.shows.length ? <img src={`/api/fun/anime/schedule.png?v=${stamp}`} alt="El horario de anime de la semana, como lo dibuja /horario anime" loading="lazy" />
              : <p className="sx-meta fx-wait">Aparecerá cuando haya animes.</p>}
          </div>
          <div className="fx-publish an-pub">
            <span className="sx-meta">{s.posted ? <>Publicado en #{s.posted.name}: se actualiza solo.</> : s.channel ? <>Se publica en #{s.channel.name}.</> : "Falta elegir el canal de avisos."}</span>
            <button className="fx-btn gold" disabled={busy || !s.channel || !data.shows.length} onClick={() => act("/fun/anime/publish", null, s.posted ? "¿Publicarlo otra vez? El anterior se borra." : null)}>
              📤 {s.posted ? "Volver a publicar" : "Publicar horario"}
            </button>
          </div>
        </section>
        <section className="fx-block">
          <h2 className="fx-h">Ajustes</h2>
          {settings && data.admin ? <Settings data={data} onSaved={() => { load(); setSettings(false); }} /> : (
            <ul className="sx-list sx-glass an-summary">
              <li><span>👥 Equipo</span><b>{s.team_role ? `@${s.team_role.name}` : "—"}</b></li>
              <li><span>🎭 Auditorio</span><b>{s.stage?.name || "—"}</b></li>
              <li><span>📣 Avisos</span><b>{s.channel ? `#${s.channel.name}` : "—"}{s.ping_role ? ` · @${s.ping_role.name}` : ""}</b></li>
              <li><span>⏰ Público</span><b>{s.remind_minutes} min antes</b></li>
              <li><span>🎙️ Encargado</span><b>{s.staff_channel ? `#${s.staff_channel.name}` : "por MD"} · {s.staff_minutes} min antes</b></li>
              {data.admin ? <li><button className="fx-link" onClick={() => setSettings(true)}>Cambiar ajustes</button></li>
                : <li className="sx-meta">Los ajustes los cambia la administración (también en /config).</li>}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
