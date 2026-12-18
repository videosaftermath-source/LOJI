import { useEffect, useState } from "react";
import { api } from "../../api.js";

// /evento finalizar: the winners in order (1º, 2º, 3º…). Tap the people who signed up, or paste IDs.
export default function FinishEvent({ event, onClose }) {
  const [winners, setWinners] = useState([]); // [{id, name, avatar}]
  const [extra, setExtra] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);

  useEffect(() => {
    const esc = (e) => e.key === "Escape" && !busy && onClose(!!done);
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [busy, done, onClose]);

  const places = Math.max(event.prizes.length, 1);
  const toggle = (p) => setWinners((w) => (w.some((x) => x.id === p.id) ? w.filter((x) => x.id !== p.id) : w.length >= 10 ? w : [...w, p]));
  const addIds = () => {
    const ids = extra.match(/\d{15,21}/g) || [];
    setWinners((w) => [...w, ...ids.filter((id) => !w.some((x) => x.id === id)).map((id) => ({ id, name: `ID ${id}` }))].slice(0, 10));
    setExtra("");
  };
  const prizeOf = (i) => event.prizes.find((p) => p.place === i + 1);

  const finish = async () => {
    setBusy(true); setError(null);
    try {
      setDone(await api(`/fun/events/${event.id}/finish`, { method: "POST", body: { winners: winners.map((w) => w.id) } }));
    } catch (e) { setError(e.message); }
    setBusy(false);
  };

  return (
    <div className="fx-modal" role="dialog" aria-modal="true" aria-labelledby="fx-finish-title" onClick={(e) => e.target === e.currentTarget && !busy && onClose(!!done)}>
      <div className="fx-modal-card sx-glass">
        <h2 id="fx-finish-title" className="fx-h">🏁 Finalizar «{event.title}»</h2>
        {done ? (
          <>
            <p className="fx-ok">Evento finalizado. Los resultados ya están en Discord.</p>
            <ul className="fx-results big">{done.results.length ? done.results.map((r, i) => <li key={i}>{r}</li>) : <li>Sin ganadores.</li>}</ul>
            {done.manual.length > 0 && (
              <>
                <h3 className="sx-label">Premios para entregar a mano</h3>
                <ul className="fx-results">{done.manual.map((r, i) => <li key={i}>🎁 {r}</li>)}</ul>
              </>
            )}
            <div className="fx-publish"><button className="fx-btn gold" onClick={() => onClose(true)}>Hecho</button></div>
          </>
        ) : (
          <>
            <p className="sx-meta">Elige a los ganadores en orden: el primero que toques es el 1º. Las monedas y los roles se dan solos.</p>
            <ol className="fx-podium">
              {Array.from({ length: Math.max(places, winners.length) }, (_, i) => (
                <li key={i} className={winners[i] ? "fx-on" : ""}>
                  <b>{i + 1}º</b>
                  <span className="fx-grow">
                    {winners[i] ? winners[i].name : <span className="sx-meta">—</span>}
                    {prizeOf(i) && <small className="sx-meta"> · {prizeOf(i).text}</small>}
                  </span>
                  {winners[i] && <button className="fx-link" onClick={() => toggle(winners[i])} aria-label={`Quitar a ${winners[i].name}`}>✕</button>}
                </li>
              ))}
            </ol>
            {event.participants.length > 0 && (
              <>
                <span className="sx-label">Inscritos</span>
                <div className="fx-pick">
                  {event.participants.map((p) => {
                    const pos = winners.findIndex((w) => w.id === p.id);
                    return (
                      <button key={p.id} className={pos >= 0 ? "fx-on" : ""} onClick={() => toggle(p)} aria-pressed={pos >= 0}>
                        {p.avatar && <img className="avatar xs" src={p.avatar} alt="" />}
                        <span>{p.name}</span>
                        {pos >= 0 && <b>{pos + 1}º</b>}
                      </button>
                    );
                  })}
                </div>
              </>
            )}
            <span className="fx-inline">
              <input value={extra} onChange={(e) => setExtra(e.target.value)} placeholder="O pega IDs de Discord…" onKeyDown={(e) => e.key === "Enter" && addIds()} />
              <button className="fx-btn" onClick={addIds} disabled={!extra.trim()}>Añadir</button>
            </span>
            {error && <p className="alert">{error}</p>}
            <div className="fx-publish">
              <button className="fx-btn ghost" onClick={() => onClose(false)} disabled={busy}>Cancelar</button>
              <button className="fx-btn gold big" onClick={finish} disabled={busy}>
                {winners.length ? `Finalizar y premiar a ${winners.length}` : "Finalizar sin ganadores"}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
