import { useMe } from "../App.jsx";
import { formatNumber } from "../api.js";
import Currency from "../Currency.jsx";

export default function Profile() {
  const { me } = useMe();
  const { coins, points } = me;
  const next = points.next;
  const span = next ? Math.max(1, next.at - next.from) : 1;
  const progress = next ? Math.max(0, Math.min(100, Math.round(((points.total - next.from) / span) * 100))) : 100;

  return (
    <section className="profile">
      <div className="card profile-head">
        {me.avatar && <img className="avatar" src={me.avatar} alt="" />}
        <div>
          <h1>{me.name}</h1>
          {points.role && (
            <span className="role" style={{ "--role": points.role.color || "var(--gold)" }}>
              {points.role.name}
            </span>
          )}
          {me.access.admin ? <span className="badge">Admin</span> : me.access.staff ? <span className="badge">Staff</span> : null}
          {me.bio && <p className="bio">“{me.bio}”</p>}
        </div>
      </div>

      <div className="grid">
        <div className="card stat">
          <span className="label">{coins.currency?.name || "Monedas"}</span>
          <span className="value">
            <Currency currency={coins.currency} /> {formatNumber(coins.balance)}
          </span>
          <span className="muted">{coins.rank ? `Puesto #${coins.rank} del servidor` : "Aún sin puesto"}</span>
        </div>
        <div className="card stat">
          <span className="label">Puntos</span>
          <span className="value">{formatNumber(points.total)}</span>
          <span className="muted">{points.rank ? `Puesto #${points.rank} del servidor` : "Aún sin puesto"}</span>
        </div>
      </div>

      <div className="card">
        <span className="label">Siguiente rango</span>
        {next ? (
          <>
            <p>
              <strong>{next.role.name}</strong> a los {formatNumber(next.at)} puntos · te faltan{" "}
              {formatNumber(Math.max(0, next.at - points.total))}
            </p>
            <div className="bar" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
              <div style={{ width: `${progress}%` }} />
            </div>
          </>
        ) : (
          <p>Ya tienes el rango más alto. 🏆</p>
        )}
        <p className="muted small">Ganas puntos chateando en los canales del servidor.</p>
      </div>
    </section>
  );
}
