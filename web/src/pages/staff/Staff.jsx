import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, formatNumber } from "../../api.js";
import SilkWaves from "../../components/SilkWaves.jsx";
import { Dossiers } from "./Dossiers.jsx";
import MemberSheet from "./MemberSheet.jsx";
import { Infractions, LOAs, Promotions, Quota, Suspensions, Team } from "./sections.jsx";
import "./staff.css";

const Spark = () => (
  <svg viewBox="0 0 24 24" className="sx-spark" aria-hidden="true">
    <path d="M12 2.6c.55 0 .88.55 1.08 2.1.62 4.7 1.52 5.6 6.22 6.22 1.55.2 2.1.53 2.1 1.08s-.55.88-2.1 1.08c-4.7.62-5.6 1.52-6.22 6.22-.2 1.55-.53 2.1-1.08 2.1s-.88-.55-1.08-2.1c-.62-4.7-1.52-5.6-6.22-6.22C3.15 12.88 2.6 12.55 2.6 12s.55-.88 2.1-1.08c4.7-.62 5.6-1.52 6.22-6.22.2-1.55.53-2.1 1.08-2.1Z" />
  </svg>
);

function Stat({ value, label, d, children }) {
  return (
    <div className="sx-stat appear in-stat" style={{ "--d": d }}>
      {children}
      <b className="num">{formatNumber(value)}</b>
      <span>{label}</span>
    </div>
  );
}

export default function Staff() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [params, setParams] = useSearchParams();
  const open = params.get("m");

  useEffect(() => {
    api("/staff").then(setData).catch((e) => setError(
      e.status === 404 ? "El panel de staff se activa cuando el bot se actualice. ¡Ya casi!" : e.message
    ));
  }, []);

  const tabs = useMemo(() => {
    if (!data) return [];
    const c = data.can;
    return [
      ["equipo", "Equipo", true],
      ["cuota", "Cuota", c.quota],
      ["sanciones", c.infractions ? "Sanciones" : "Mis sanciones", true],
      ["ausencias", "Ausencias", c.loa_active || c.loa_pending || c.loa_history || c.loa_request],
      ["ascensos", "Ascensos", c.promotions],
      ["suspensiones", "Suspensiones", c.suspensions],
      ["expedientes", "Expedientes", true],
    ].filter((t) => t[2]);
  }, [data]);
  const tab = tabs.some((t) => t[0] === params.get("t")) ? params.get("t") : "equipo";

  const setTab = (t) => setParams((p) => { p.set("t", t); p.delete("m"); return p; }, { replace: true });
  const openMember = useCallback((id) => setParams((p) => { p.set("m", id); return p; }), [setParams]);
  const closeMember = useCallback(() => setParams((p) => { p.delete("m"); return p; }), [setParams]);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;
  const s = data.stats;

  return (
    <section className="sx">
      <div className="sx-hero">
        <SilkWaves className="sx-waves" />
        <div className="sx-grain" aria-hidden="true" />
        <div className="sx-hero-copy">
          <span className="sx-badge appear in-pop" style={{ "--d": "0.1s" }}><Spark />Mando Central · solo staff</span>
          <h1>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.25s" }}>Quién <em>cuida</em> LOJI</span></span>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.4s" }}>y cómo va <em>la semana.</em></span></span>
          </h1>
          <p className="sx-lede appear in-soft" style={{ "--d": "0.6s" }}>
            El equipo, la cuota, las ausencias y el historial, con los mismos permisos que tienes en Discord.
            {data.can.infraction_issue
              ? "Desde aquí puedes pedir ausencias, poner o anular sanciones y ascender, con los mismos permisos que en Discord."
              : "Desde aquí también puedes pedir tus ausencias."}
          </p>
        </div>
        <div className="sx-stats">
          <Stat value={s.staff} label="en el staff" d="0.75s">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" /></svg>
          </Stat>
          {s.loa != null && (
            <Stat value={s.loa} label="de ausencia" d="0.88s">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 15.5A8 8 0 118.5 4a6.5 6.5 0 0011.5 11.5z" /></svg>
            </Stat>
          )}
          {s.infractions != null && (
            <Stat value={s.infractions} label="sanciones en 30 días" d="1s">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4l9 16H3zM12 10v4M12 17h.01" /></svg>
            </Stat>
          )}
          {s.suspended != null && (
            <Stat value={s.suspended} label={s.suspended === 1 ? "suspendido" : "suspendidos"} d="1.12s">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" /><path d="M10 9v6M14 9v6" /></svg>
            </Stat>
          )}
        </div>
      </div>

      <nav className="sx-tabs" role="tablist" aria-label="Secciones del staff">
        {tabs.map(([k, label], i) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className="appear in-scale" style={{ "--d": `${0.9 + i * 0.06}s` }}>
            {label}
          </button>
        ))}
      </nav>

      <div className="sx-panel" key={tab}>
        {tab === "equipo" && <Team team={data.team} onOpen={openMember} />}
        {tab === "cuota" && <Quota onOpen={openMember} />}
        {tab === "sanciones" && <Infractions all={data.can.infractions} me={data.viewer.id} onOpen={openMember}
          canIssue={data.can.infraction_issue} canVoid={data.can.infraction_void} />}
        {tab === "ausencias" && <LOAs onOpen={openMember} />}
        {tab === "ascensos" && <Promotions onOpen={openMember} canPromote={data.can.promote} />}
        {tab === "suspensiones" && <Suspensions onOpen={openMember} />}
        {tab === "expedientes" && <Dossiers team={data.team} />}
      </div>

      {open && <MemberSheet key={open} id={open} onClose={closeMember} onOpen={openMember} />}
    </section>
  );
}
