import { useEffect, useLayoutEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import gsap from "gsap";
import { formatNumber } from "../../api.js";
import { reduceMotion } from "../../casino.js";
import { day, since, ago } from "./format.js";
import { InfractionRow, PromotionRow, QuotaBar, RankTag, useSection } from "./sections.jsx";

function Stars({ value }) {
  const full = Math.round((value || 0) / 2);
  return (
    <span className="sx-stars" aria-label={`${value} de 10`}>
      {Array.from({ length: 5 }, (_, i) => (
        <svg key={i} viewBox="0 0 24 24" className={i < full ? "on" : ""} aria-hidden="true"><path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.3l6-.7z" /></svg>
      ))}
    </span>
  );
}

// A staff member's profile in a side sheet (a bottom sheet on phones).
export default function MemberSheet({ id, onClose, onOpen }) {
  const { data, error } = useSection(`/staff/members/${id}`);
  const panel = useRef(null), shade = useRef(null);

  useLayoutEffect(() => {
    if (reduceMotion()) return;
    const phone = matchMedia("(max-width: 720px)").matches;
    gsap.fromTo(shade.current, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power2.out" });
    gsap.fromTo(panel.current, phone ? { yPercent: 100 } : { xPercent: 100 }, { xPercent: 0, yPercent: 0, duration: 0.5, ease: "expo.out" });
  }, []);

  useEffect(() => {
    const key = (e) => e.key === "Escape" && onClose();
    addEventListener("keydown", key);
    panel.current?.focus();
    return () => removeEventListener("keydown", key);
  }, [onClose]);

  const p = data;
  const q = p?.quota;
  const qStatus = q ? (q.quota <= 0 ? (q.reduction ? "loa" : "none") : q.messages >= q.quota ? "met" : "behind") : null;

  return createPortal(
    <div className="sx-sheet-wrap" data-lenis-prevent>
      <div className="sx-shade" ref={shade} onClick={onClose} />
      <aside className="sx-sheet" ref={panel} role="dialog" aria-modal="true" aria-label="Perfil de staff" tabIndex={-1}
        style={{ "--rc": p?.rank?.color || "var(--gold)" }}>
        <button className="sx-close" onClick={onClose} aria-label="Cerrar">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
        {error && <p className="sx-empty">{error}</p>}
        {!p && !error && <div className="loading"><span className="spinner" /></div>}
        {p && (
          <>
            <header className="sx-sheet-head">
              {p.avatar ? <img className="avatar" src={p.avatar} alt="" /> : <span className="avatar blank" />}
              <div>
                <h2>{p.name}{p.me && <small> · tú</small>}</h2>
                <RankTag rank={p.rank} />
                <p className="muted small">{p.since ? `En el cargo desde hace ${since(p.since)} (${day(p.since)})` : "Fecha de cargo sin registrar"}</p>
              </div>
            </header>

            <div className="sx-facts">
              <div><span className="sx-label">Especialización</span><p>{p.specialty || <em className="muted">Sin especificar</em>}</p></div>
              {p.departments.length > 0 && (
                <div><span className="sx-label">Departamento</span><p>{p.departments.map((d) => d.name + (d.group ? ` (${d.group})` : "")).join(" · ")}</p></div>
              )}
              {p.description && <div className="wide"><span className="sx-label">Descripción</span><p>{p.description}</p></div>}
            </div>

            <section className="sx-block">
              <h3>Valoración</h3>
              {p.rating.average == null ? <p className="muted small">Sin valoraciones todavía.</p> : (
                <>
                  <p className="sx-rating"><Stars value={p.rating.average} /><b className="num">{String(p.rating.average).replace(".", ",")}</b><span className="muted">/10 · {p.rating.count} valoraci{p.rating.count === 1 ? "ón" : "ones"}</span></p>
                  <ul className="sx-comments">
                    {p.rating.recent.filter((r) => r.comment).map((r, i) => (
                      <li key={i}><span className="num">{r.rating}/10</span> “{r.comment}” <small className="muted">{ago(r.date)}</small></li>
                    ))}
                  </ul>
                </>
              )}
            </section>

            {p.medals.total > 0 && (
              <section className="sx-block">
                <h3>Medallas <span className="sx-count num">{p.medals.have.length}/{p.medals.total}</span></h3>
                {p.medals.have.length ? (
                  <div className="sx-medals">
                    {p.medals.have.map((m) => (
                      <span key={m.name} className="sx-medal" style={{ "--mc": m.color || "var(--gold)" }}>
                        {m.icon?.startsWith("http") ? <img src={m.icon} alt="" /> : <span aria-hidden="true">{m.icon}</span>}
                        {m.name}
                      </span>
                    ))}
                  </div>
                ) : <p className="muted small">Todavía ninguna.</p>}
              </section>
            )}

            {q && (
              <section className="sx-block">
                <h3>Cuota de esta semana</h3>
                <div className="sx-quota-mini">
                  <QuotaBar {...q} status={qStatus} />
                  <span className="num">{formatNumber(q.messages)}{q.quota ? ` / ${formatNumber(q.quota)}` : ""} mensajes</span>
                </div>
                {q.reduction > 0 && <p className="muted small">La ausencia le quita {q.reduction} mensajes esta semana.</p>}
              </section>
            )}

            {p.promotions && p.promotions.length > 0 && (
              <section className="sx-block">
                <h3>Ascensos</h3>
                <ul className="sx-list sx-timeline flat">{p.promotions.map((r) => <PromotionRow key={r.id} r={r} compact />)}</ul>
              </section>
            )}

            {p.infractions && (
              <section className="sx-block">
                <h3>Sanciones</h3>
                {p.infractions.length ? (
                  <ul className="sx-list flat">{p.infractions.map((r) => <InfractionRow key={r.id} r={r} compact onOpen={onOpen} />)}</ul>
                ) : <p className="muted small">Ninguna.</p>}
              </section>
            )}

            <Link className="sx-link" to={`/perfil/${p.id}`} onClick={onClose}>Ver su perfil del servidor</Link>
          </>
        )}
      </aside>
    </div>,
    document.body
  );
}
