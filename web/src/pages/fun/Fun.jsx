import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, formatNumber } from "../../api.js";
import SilkWaves from "../../components/SilkWaves.jsx";
import EventEditor from "./EventEditor.jsx";
import FinishEvent from "./FinishEvent.jsx";
import Giveaways from "./Giveaways.jsx";
import Drops from "./Drops.jsx";
import Anime from "./Anime.jsx";
import "../staff/staff.css";
import "./fun.css";

export const when = (iso, opts = { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) =>
  iso ? new Date(iso).toLocaleString("es", opts) : "—";

function Person({ p, small }) {
  if (!p) return null;
  return (
    <span className="sx-person fx-person">
      {p.avatar ? <img className="avatar xs" src={p.avatar} alt="" /> : <span className="avatar xs fx-noavatar" />}
      <span className="sx-person-text"><b>{p.name}</b>{small && <small>{small}</small>}</span>
    </span>
  );
}

function Confirm({ label, ask, onYes, className = "", busy }) {
  const [sure, setSure] = useState(false);
  if (!sure) return <button className={`fx-btn ${className}`} onClick={() => setSure(true)} disabled={busy}>{label}</button>;
  return (
    <span className="fx-confirm">
      <span>{ask}</span>
      <button className={`fx-btn ${className}`} onClick={() => { setSure(false); onYes(); }} disabled={busy}>Sí</button>
      <button className="fx-btn ghost" onClick={() => setSure(false)}>No</button>
    </span>
  );
}

function OpenEvent({ e, onFinish, onCancel, busy }) {
  const [people, setPeople] = useState(false);
  const soon = new Date(e.start) > Date.now();
  return (
    <li className="sx-glass fx-card">
      <div className="fx-card-head">
        <div>
          <span className={`sx-status ${soon ? "" : "ok"}`}>{soon ? "Programado" : "En curso"}</span>
          <h3>{e.title}</h3>
          <p className="sx-meta">{when(e.start)} · organiza {e.organizer.name}</p>
        </div>
        {e.link && <a className="fx-btn ghost" href={e.link} target="_blank" rel="noreferrer">Ver en Discord</a>}
      </div>
      {e.prizes.length > 0 && (
        <ol className="fx-prizes">{e.prizes.map((p) => <li key={p.place}><b>{p.place}º</b> {p.text}</li>)}</ol>
      )}
      <div className="fx-card-foot">
        {e.signup ? (
          <button className="fx-link" onClick={() => setPeople(!people)} aria-expanded={people}>
            👥 {formatNumber(e.count)}{e.slots ? ` / ${e.slots}` : ""} inscritos
          </button>
        ) : <span className="sx-meta">Evento abierto, sin inscripción</span>}
        <span className="fx-actions">
          <button className="fx-btn gold" onClick={() => onFinish(e)} disabled={busy}>Finalizar y premiar</button>
          <Confirm label="Cancelar" ask="¿Cancelar el evento?" className="danger" onYes={() => onCancel(e)} busy={busy} />
        </span>
      </div>
      {people && (
        <ul className="fx-people">
          {e.participants.length ? e.participants.map((p, i) => <li key={p.id}><span className="sx-pos">{i + 1}</span><Person p={p} /></li>)
            : <li className="sx-meta">Nadie todavía.</li>}
        </ul>
      )}
    </li>
  );
}

function Events({ data, reload }) {
  const [editing, setEditing] = useState(null); // null, "new" or a draft
  const [finishing, setFinishing] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  const cancel = async (e) => {
    setBusy(true); setMsg(null);
    try {
      await api(`/fun/events/${e.id}/cancel`, { method: "POST" });
      setMsg({ ok: true, text: `«${e.title}» cancelado.` });
      reload();
    } catch (err) { setMsg({ ok: false, text: err.message }); }
    setBusy(false);
  };

  if (editing) {
    return (
      <EventEditor
        key={editing === "new" ? "new" : editing.id}
        draft={editing === "new" ? null : editing}
        data={data}
        onClose={(text) => { setEditing(null); if (text) setMsg({ ok: true, text }); reload(); }}
      />
    );
  }

  return (
    <div className="fx-events">
      {!data.settings.channel && (
        <p className="alert">Falta el canal de eventos: ponlo en Discord con <code>/config</code> → Crecimiento y Entretenimiento → Eventos.</p>
      )}
      {msg && <p className={msg.ok ? "fx-ok" : "alert"}>{msg.text}</p>}

      <div className="fx-toolbar">
        <button className="fx-btn gold big" onClick={() => setEditing("new")}>＋ Nuevo evento</button>
        <span className="sx-meta">
          Se publica en {data.settings.channel || "—"}{data.settings.ping ? ` y avisa a ${data.settings.ping}` : ""} ·
          recordatorio {data.settings.remind_minutes} min antes
        </span>
      </div>

      {data.drafts.length > 0 && (
        <section className="fx-block">
          <h2 className="fx-h">Tus borradores <span className="sx-count">{data.drafts.length}</span></h2>
          <ul className="sx-list sx-glass">
            {data.drafts.map((d) => (
              <li key={d.id}>
                <span className="fx-grow"><b>{d.title}</b><br /><span className="sx-meta">{when(d.start)}</span></span>
                <button className="fx-btn" onClick={() => setEditing(d)}>Seguir editando</button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="fx-block">
        <h2 className="fx-h">Abiertos <span className="sx-count">{data.open.length}</span></h2>
        {data.open.length ? (
          <ul className="fx-cards">
            {data.open.map((e) => <OpenEvent key={e.id} e={e} busy={busy} onFinish={setFinishing} onCancel={cancel} />)}
          </ul>
        ) : <p className="sx-empty">No hay eventos abiertos. ¡Crea el primero!</p>}
      </section>

      <div className="fx-two">
        <section className="fx-block">
          <h2 className="fx-h">Historial</h2>
          {data.history.length ? (
            <ul className="sx-list sx-glass fx-history">
              {data.history.map((e) => (
                <li key={e.id}>
                  <span className={`sx-status ${e.status === "finished" ? "ok" : "bad"}`}>{e.status === "finished" ? "Finalizado" : "Cancelado"}</span>
                  <span className="fx-grow">
                    <b>{e.title}</b> <span className="sx-meta">· {when(e.start, { day: "numeric", month: "short" })} · {e.organizer.name} · 👥 {e.count}</span>
                    {e.results.length > 0 && <span className="fx-results">{e.results.map((r, i) => <span key={i}>{r}</span>)}</span>}
                  </span>
                  {e.link && <a className="fx-link" href={e.link} target="_blank" rel="noreferrer">Ver</a>}
                </li>
              ))}
            </ul>
          ) : <p className="sx-empty">Todavía no hay eventos terminados.</p>}
        </section>
        <section className="fx-block">
          <h2 className="fx-h">Quién organiza <span className="sx-count">30 días</span></h2>
          {data.organizers.length ? (
            <ul className="sx-list sx-glass">
              {data.organizers.map((o) => <li key={o.id}><Person p={o} /><b className="fx-num">{o.count}</b></li>)}
            </ul>
          ) : <p className="sx-empty">Nadie ha finalizado eventos este mes.</p>}
        </section>
      </div>

      {finishing && (
        <FinishEvent
          event={finishing}
          onClose={(done) => { setFinishing(null); if (done) reload(); }}
        />
      )}
    </div>
  );
}

function Soon({ title, text }) {
  return (
    <div className="sx-empty fx-soon">
      <b>{title}</b>
      <p>{text}</p>
    </div>
  );
}

export default function Fun() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [params, setParams] = useSearchParams();

  const load = useCallback(() => {
    api("/fun").then(setData).catch((e) => setError(
      e.status === 404 ? "Entretenimiento se activa cuando el bot se actualice. ¡Ya casi!" : e.message
    ));
  }, []);
  useEffect(load, [load]);

  const tabs = useMemo(() => [["eventos", "Eventos"], ["sorteos", "Sorteos"], ["drops", "Drops"], ["anime", "Anime"]], []);
  const tab = tabs.some((t) => t[0] === params.get("t")) ? params.get("t") : "eventos";
  const setTab = (t) => setParams((p) => { p.set("t", t); return p; }, { replace: true });

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;

  return (
    <section className="sx fx">
      <div className="sx-hero fx-hero">
        <SilkWaves className="sx-waves" />
        <div className="sx-grain" aria-hidden="true" />
        <div className="sx-hero-copy">
          <span className="sx-badge appear in-pop" style={{ "--d": "0.1s" }}>🎉 Entretenimiento · Crecimiento</span>
          <h1>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.25s" }}>Lo que hace <em>vivir</em></span></span>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.4s" }}>al servidor.</span></span>
          </h1>
          <p className="sx-lede appear in-soft" style={{ "--d": "0.6s" }}>
            Eventos, sorteos, drops y el horario de anime, con su mensaje, y míralos tal cual saldrán en Discord.
            Los publica el bot de LOJI, igual que <code>/evento</code>, <code>/sorteo</code> y <code>/anime</code>.
          </p>
        </div>
        <div className="sx-stats">
          {data.access.events && (
            <>
              <span className="sx-stat"><b className="num">{data.open.length}</b> abiertos</span>
              <span className="sx-stat"><b className="num">{data.open.reduce((n, e) => n + e.count, 0)}</b> inscritos ahora</span>
              <span className="sx-stat"><b className="num">{data.history.filter((e) => e.status === "finished").length}</b> finalizados</span>
            </>
          )}
        </div>
      </div>

      <nav className="sx-tabs" role="tablist" aria-label="Secciones de entretenimiento">
        {tabs.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>
            {label}
          </button>
        ))}
      </nav>

      <div className="sx-panel" key={tab}>
        {tab === "eventos" && (data.access.events ? <Events data={data} reload={load} />
          : <Soon title="Eventos" text="En Discord no tienes permiso para gestionar eventos: hace falta el rol del equipo de eventos (o ser admin), igual que para /evento." />)}
        {tab === "sorteos" && (data.access.giveaways ? <Giveaways offset={data.settings?.utc_offset ?? 0} />
          : <Soon title="Sorteos" text="En Discord no tienes permiso para sorteos: hace falta Gestionar eventos (o ser admin), igual que para /sorteo." />)}
        {tab === "drops" && (data.access.drops ? <Drops />
          : <Soon title="Drops" text="Para lanzar drops hace falta Gestionar eventos (o ser admin), igual que para /sorteo." />)}
        {tab === "anime" && (data.access.anime ? <Anime />
          : <Soon title="Anime" text="El horario lo gestiona el equipo de anime (o la administración), igual que /anime." />)}
      </div>
    </section>
  );
}
