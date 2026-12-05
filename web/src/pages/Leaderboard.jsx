import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatNumber } from "../api.js";
import { useMe } from "../App.jsx";
import { CoinIcon } from "../components/Money.jsx";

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
    <section className="enter">
      <div className="page-head">
        <h1>Ranking</h1>
        <div className="seg" role="tablist">
          <button role="tab" aria-selected={kind === "coins"} onClick={() => pick("coins")}>{me.coins.currency?.name || "Monedas"}</button>
          <button role="tab" aria-selected={kind === "points"} onClick={() => pick("points")}>Puntos</button>
        </div>
      </div>
      {error && <p className="alert">{error}</p>}
      <ol className="board card">
        {!data
          ? Array.from({ length: 10 }, (_, i) => <li key={i} className="skeleton" />)
          : data.rows.length === 0
            ? <li className="muted">Todavía no hay nadie aquí.</li>
            : data.rows.map((r) => (
                <li key={r.id} className={r.id === me.id ? "me" : ""}>
                  <span className={`pos p${r.position}`}>{r.position}</span>
                  {r.avatar ? <img className="avatar sm" src={r.avatar} alt="" /> : <span className="avatar sm blank" />}
                  <Link className="name" to={r.id === me.id ? "/" : `/perfil/${r.id}`}>{r.name}</Link>
                  <span className="val">
                    {kind === "coins" && <CoinIcon currency={me.coins.currency} />} {formatNumber(r.value)}
                  </span>
                </li>
              ))}
      </ol>
      {data && data.pages > 1 && (
        <div className="pager">
          <button className="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</button>
          <span className="muted">Página {data.page} de {data.pages}</span>
          <button className="ghost" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>Siguiente</button>
        </div>
      )}
    </section>
  );
}
