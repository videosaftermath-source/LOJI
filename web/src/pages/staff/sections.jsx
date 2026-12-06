import { useEffect, useState } from "react";
import { api, formatNumber } from "../../api.js";
import { day, left, short } from "./format.js";
import IssueInfraction, { ActionError } from "./IssueInfraction.jsx";
import LeaveRequest from "./LeaveRequest.jsx";
import PromoteMember from "./PromoteMember.jsx";

// Loads one section when its tab opens; shows a calm message instead of breaking.
export function useSection(path) {
  const [state, setState] = useState({ data: null, error: null });
  const [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    if (!round) setState({ data: null, error: null }); // reloads keep showing the old data meanwhile
    api(path).then((data) => live && setState({ data, error: null }))
      .catch((e) => live && setState({ data: null, error: e.message }));
    return () => { live = false; };
  }, [path, round]);
  return { ...state, reload: () => setRound((r) => r + 1) };
}

function Loading({ data, error, children }) {
  if (error) return <p className="sx-empty">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;
  return children;
}

export function Person({ p, onOpen, sub }) {
  const body = (
    <>
      {p.avatar ? <img className="avatar sm" src={p.avatar} alt="" loading="lazy" /> : <span className="avatar sm blank" />}
      <span className="sx-person-text">
        <b>{p.name}</b>
        {sub && <small>{sub}</small>}
      </span>
    </>
  );
  return onOpen && p.id ? (
    <button type="button" className="sx-person" onClick={() => onOpen(p.id)}>{body}</button>
  ) : <span className="sx-person">{body}</span>;
}

export function RankTag({ rank }) {
  if (!rank) return <span className="sx-rank">—</span>;
  return <span className="sx-rank" style={{ "--rc": rank.color || "var(--gold)" }}><i />{rank.name}</span>;
}

// ---------- Equipo ----------

export function Team({ team, onOpen }) {
  if (!team.length) return <p className="sx-empty">Todavía no hay roles de staff elegidos para los perfiles (en Discord: /config → Mando Central).</p>;
  return (
    <div className="sx-team">
      {team.map((g) => (
        <section key={g.rank.id} className="sx-rank-group" style={{ "--rc": g.rank.color || "var(--gold)" }}>
          <header>
            <h3><i />{g.rank.name}</h3>
            <span className="sx-count">{g.members.length} {g.members.length === 1 ? "persona" : "personas"}</span>
          </header>
          <div className="sx-members">
            {g.members.map((m) => (
              <button key={m.id} type="button" className={`sx-member ${m.loa ? "" : "solo"}`} onClick={() => onOpen(m.id)}>
                {m.avatar ? <img className="avatar" src={m.avatar} alt="" loading="lazy" /> : <span className="avatar blank" />}
                <span className="sx-member-name">{m.name}</span>
                {m.loa && <span className="sx-flag">De ausencia</span>}
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

// ---------- Cuota ----------

const STATUS = {
  met: ["Cumplida", "ok"],
  behind: [null, "bad"],
  loa: ["De ausencia", "calm"],
  none: ["Sin cuota", "calm"],
};

export function QuotaBar({ messages, quota, status }) {
  const pct = quota > 0 ? Math.min(1, messages / quota) : status === "loa" ? 1 : 0;
  return <span className={`sx-bar ${STATUS[status]?.[1] || ""}`}><i style={{ transform: `scaleX(${pct})` }} /></span>;
}

function StatusChip({ r }) {
  const [label, tone] = STATUS[r.status] || ["", ""];
  return <span className={`sx-status ${tone}`}>{label || `Le faltan ${formatNumber(r.quota - r.messages)}`}</span>;
}

export function Quota({ onOpen }) {
  const s = useSection("/staff/quota");
  return (
    <Loading {...s}>
      {s.data && (
        <>
          {s.data.me && (
            <div className="sx-glass sx-quota-me">
              <div>
                <span className="sx-label">Tu semana · {short(s.data.start)} – {short(s.data.end)}</span>
                <p className="sx-big num">{formatNumber(s.data.me.messages)}<span> / {s.data.me.quota ? formatNumber(s.data.me.quota) : "—"}</span></p>
                <span className="muted small">
                  Puesto {s.data.me.position} de {s.data.rows.length}
                  {s.data.me.reduction > 0 && ` · tu ausencia te quita ${s.data.me.reduction} mensajes`}
                </span>
              </div>
              <div className="sx-quota-me-bar">
                <QuotaBar {...s.data.me} />
                <StatusChip r={s.data.me} />
              </div>
            </div>
          )}
          {!s.data.me && <p className="muted small sx-note">Semana del {short(s.data.start)} al {short(s.data.end)}.</p>}
          <ol className="sx-glass sx-list sx-quota">
            {s.data.rows.map((r) => (
              <li key={r.id} className={r.id === s.data.me?.id ? "me" : ""}>
                <span className="sx-pos num">{r.position}</span>
                <Person p={r} onOpen={onOpen} />
                <span className="sx-quota-bar">
                  <QuotaBar {...r} />
                  <small className="num">{formatNumber(r.messages)}{r.quota ? ` / ${formatNumber(r.quota)}` : ""}</small>
                </span>
                <StatusChip r={r} />
              </li>
            ))}
          </ol>
        </>
      )}
    </Loading>
  );
}

// ---------- Sanciones ----------

function VoidButton({ id, onVoided }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  if (!asking) return <button className="ghost sx-mini" onClick={() => setAsking(true)}>Anular</button>;
  return (
    <div className="sx-void">
      <span>¿Anular la sanción {id}? Deja de contar, como el botón Void de Discord.</span>
      <button className="ghost sx-mini" disabled={busy} onClick={() => { setAsking(false); setError(null); }}>No</button>
      <button className="sx-danger sx-mini" disabled={busy} onClick={async () => {
        setBusy(true); setError(null);
        try { await api("/staff/infractions/void", { method: "POST", body: { id, confirm: true } }); onVoided(); }
        catch (e) { setError(e); } finally { setBusy(false); }
      }}>{busy ? "Anulando…" : "Sí, anular"}</button>
      <ActionError error={error} />
    </div>
  );
}

export function InfractionRow({ r, onOpen, compact, onVoided, me }) {
  const state = r.voided ? "Anulada" : r.expired ? "Caducada" : null;
  return (
    <li className={`sx-inf ${state ? "off" : ""}`}>
      <span className="sx-id num">{r.id}</span>
      <div className="sx-inf-body">
        <div className="sx-inf-head">
          <span className="sx-action">{r.action}</span>
          {state && <span className="sx-status calm">{state}</span>}
          {!compact && <Person p={r.staff} onOpen={onOpen} />}
        </div>
        <p>{r.reason || "Sin motivo"}</p>
        {r.notes && !["N/A", "`N/A`", "None"].includes(r.notes) && <p className="sx-notes">Notas: {r.notes}</p>}
        <span className="sx-meta">
          {day(r.date)}
          {r.by ? ` · por ${r.by.name}` : " · anónima"}
          {r.expires && !r.expired && ` · caduca el ${day(r.expires)}`}
          {r.escalated_from && ` · subió desde ${r.escalated_from}`}
        </span>
        {onVoided && !r.voided && r.staff?.id !== me && <VoidButton id={r.id} onVoided={onVoided} />}
      </div>
    </li>
  );
}

const SCOPES = [["active", "Activas"], ["voided", "Anuladas"], ["expired", "Caducadas"], ["all", "Todas"]];

export function Infractions({ all, me, onOpen, canIssue, canVoid }) {
  const [scope, setScope] = useState("active");
  const s = useSection(all ? `/staff/infractions?scope=${scope}` : `/staff/infractions?scope=all&staff=${me}`);
  return (
    <>
      {canIssue && <IssueInfraction onDone={s.reload} />}
      {all ? (
        <div className="sx-seg" role="tablist" aria-label="Qué sanciones">
          {SCOPES.map(([k, l]) => <button key={k} role="tab" aria-selected={scope === k} onClick={() => setScope(k)}>{l}</button>)}
        </div>
      ) : <p className="muted small sx-note">Solo tus sanciones. Las de los demás las ve la administración, igual que en Discord.</p>}
      <Loading {...s}>
        {s.data && (s.data.rows.length ? (
          <ul className="sx-glass sx-list">{s.data.rows.map((r) => <InfractionRow key={r.id} r={r} onOpen={onOpen} compact={!all} onVoided={canVoid && all ? s.reload : null} me={me} />)}</ul>
        ) : <p className="sx-empty">{all ? "Nada por aquí." : "No tienes sanciones. ¡Así se hace!"}</p>)}
      </Loading>
    </>
  );
}

// ---------- Ausencias ----------

function LOAList({ title, rows, empty, onOpen, pending }) {
  if (rows === null) return null;
  return (
    <section className="sx-glass sx-col">
      <h3>{title} <span className="sx-count num">{rows.length}</span></h3>
      {rows.length ? (
        <ul>
          {rows.map((l) => (
            <li key={l.id}>
              <Person p={l.staff} onOpen={onOpen} sub={`${short(l.start)} – ${short(l.end)}`} />
              <p>{l.reason || "Sin motivo"}</p>
              <span className="sx-meta num">#{l.id}{!pending && l.end && new Date(l.end) > Date.now() ? ` · ${left(l.end)}` : ""}</span>
            </li>
          ))}
        </ul>
      ) : <p className="muted small">{empty}</p>}
    </section>
  );
}

export function LOAs({ onOpen }) {
  const s = useSection("/staff/loa");
  // The bot posts (or removes) the request in its channel a moment later, so look again after that.
  const changed = () => setTimeout(s.reload, 1500);
  const hasLists = s.data && (s.data.active || s.data.pending || s.data.history);
  return (
    <Loading {...s}>
      {s.data && (
        <>
        <LeaveRequest key={s.data.mine?.id || "none"} mine={s.data.mine} canRequest={s.data.can_request} canCancel={s.data.can_cancel} onChange={changed} />
        {hasLists && <div className="sx-cols">
          <LOAList title="Ahora de ausencia" rows={s.data.active} empty="Todo el staff está disponible." onOpen={onOpen} />
          <LOAList title="Esperando respuesta" rows={s.data.pending} empty="No hay peticiones pendientes." onOpen={onOpen} pending />
          <LOAList title="Tus ausencias pasadas" rows={s.data.history} empty="Aún no has pedido ninguna." onOpen={onOpen} />
        </div>}
        </>
      )}
    </Loading>
  );
}

// ---------- Ascensos ----------

export function PromotionRow({ r, onOpen, compact }) {
  return (
    <li className={`sx-promo ${r.voided ? "off" : ""}`}>
      <span className="sx-date num">{short(r.date)}</span>
      <div className="sx-promo-body">
        {!compact && <Person p={r.staff} onOpen={onOpen} />}
        <span className="sx-path">
          {r.previous && <><RankTag rank={r.previous} /><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg></>}
          <RankTag rank={r.new} />
          {r.voided && <span className="sx-status calm">Anulado</span>}
        </span>
        {r.reason && <p>{r.reason}</p>}
        <span className="sx-meta">{r.by ? `por ${r.by.name} · ` : ""}#{r.id}</span>
      </div>
    </li>
  );
}

export function Promotions({ onOpen, canPromote }) {
  const s = useSection("/staff/promotions");
  return (
    <>
    {canPromote && <PromoteMember onDone={() => setTimeout(s.reload, 1500)} />}
    <Loading {...s}>
      {s.data && (s.data.rows.length ? (
        <ul className="sx-glass sx-list sx-timeline">{s.data.rows.map((r) => <PromotionRow key={r.id} r={r} onOpen={onOpen} />)}</ul>
      ) : <p className="sx-empty">Aún no hay ascensos registrados.</p>)}
    </Loading>
    </>
  );
}

// ---------- Suspensiones ----------

export function Suspensions({ onOpen }) {
  const s = useSection("/staff/suspensions");
  return (
    <Loading {...s}>
      {s.data && (s.data.rows.length ? (
        <ul className="sx-glass sx-list">
          {s.data.rows.map((r, i) => (
            <li key={i} className="sx-susp">
              <Person p={r.staff} onOpen={onOpen} sub={`${day(r.start)} – ${day(r.end)}`} />
              <p>{r.reason}</p>
              <span className="sx-status bad">{left(r.end)}</span>
            </li>
          ))}
        </ul>
      ) : <p className="sx-empty">No hay nadie suspendido.</p>)}
    </Loading>
  );
}

