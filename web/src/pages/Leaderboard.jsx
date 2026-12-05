import { useEffect, useState } from "react";
import { api, formatNumber } from "../api.js";
import { useMe } from "../App.jsx";
import Currency from "../Currency.jsx";

export default function Leaderboard() {
  const { me } = useMe();
  const [kind, setKind] = useState("coins");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let alive = true;
    setData(null);
    api(`/leaderboard?kind=${kind}&page=${page}`)
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [kind, page]);

  const pick = (k) => {
    setKind(k);
    setPage(1);
  };

  return (
    <section>
      <h1>Ranking</h1>
      <div className="tabs">
        <button className={kind === "coins" ? "active" : ""} onClick={() => pick("coins")}>
          {me.coins.currency?.name || "Monedas"}
        </button>
        <button className={kind === "points" ? "active" : ""} onClick={() => pick("points")}>Puntos</button>
      </div>
      {error && <p className="alert">{error}</p>}
      {!data ? (
        <p className="muted">Cargando…</p>
      ) : data.rows.length === 0 ? (
        <p className="muted">Todavía no hay nadie aquí.</p>
      ) : (
        <ol className="board card">
          {data.rows.map((r) => (
            <li key={r.id} className={r.id === me.id ? "me" : ""}>
              <span className="pos">#{r.position}</span>
              {r.avatar ? <img className="avatar small" src={r.avatar} alt="" /> : <span className="avatar small blank" />}
              <span className="name">{r.name}</span>
              <span className="val">
                {kind === "coins" && <Currency currency={me.coins.currency} />} {formatNumber(r.value)}
              </span>
            </li>
          ))}
        </ol>
      )}
      {data && data.pages > 1 && (
        <div className="pager">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</button>
          <span className="muted">
            Página {data.page} de {data.pages}
          </span>
          <button disabled={page >= data.pages} onClick={() => setPage(page + 1)}>Siguiente</button>
        </div>
      )}
    </section>
  );
}
