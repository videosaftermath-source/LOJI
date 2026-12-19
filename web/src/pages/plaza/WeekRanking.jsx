// The weekly ranking of a Plaza game's endless mode (core/city/endless.py): the ten best marks of the week.

const fmt = (n) => Math.floor(n).toLocaleString("es-ES");

export default function WeekRanking({ state, me, unit, empty }) {
  if (!state?.ranking) return null;
  return (
    <section className="ct-card cv-rank">
      <header>
        <h2>Ranking de la semana · modo infinito</h2>
        <span className="ct-muted">Tu mejor marca: {fmt(state.week_best || 0)} {unit}</span>
      </header>
      {state.ranking.length ? (
        <ol>
          {state.ranking.map((r, i) => (
            <li key={r.id} className={me && String(r.id) === String(me.id) ? "me" : ""}>
              <span className="cv-pos">{i + 1}</span>
              {r.avatar ? <img src={r.avatar} alt="" referrerPolicy="no-referrer" /> : <span className="pz-noface" />}
              <span className="cv-name">{r.name}</span>
              <b>{fmt(r.score)}</b>
            </li>
          ))}
        </ol>
      ) : <p className="ct-muted">{empty}</p>}
    </section>
  );
}
