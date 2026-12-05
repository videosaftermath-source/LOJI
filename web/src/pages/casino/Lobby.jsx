import { Link } from "react-router-dom";
import { useLobby, GAME_ROUTES, GAME_NAMES } from "../../casino.js";
import { formatNumber } from "../../api.js";
import GameArt from "../../components/GameArt.jsx";
import Money, { CoinIcon } from "../../components/Money.jsx";
import { Icon } from "../../components/Icons.jsx";
import SlotSymbol from "../../components/Symbols.jsx";

const BLURB = {
  slots: "Tres rodillos, siete símbolos. ¿Saldrá el 777?",
  coinflip: "Cara o cruz. Doblas tu apuesta.",
  roulette: "Ruleta europea: color, docenas o tu número.",
  crash: "El cohete sube. Retírate antes de que explote.",
  blackjack: "Llega a 21 sin pasarte y gánale a la banca.",
  mines: "Abre casillas, evita las minas, cobra a tiempo.",
  hilo: "¿La siguiente carta es mayor o menor?",
  race: "Elige caballo. El tapado paga mucho.",
};

function Ago(iso) {
  const s = Math.max(1, Math.round((Date.now() - new Date(iso)) / 1000));
  if (s < 60) return `hace ${s}s`;
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return `hace ${Math.round(s / 86400)} d`;
}

export default function Lobby() {
  const { lobby, error } = useLobby();
  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const { games, currency, stats, recent } = lobby;
  const net = stats.won - stats.wagered;

  return (
    <section className="lobby enter">
      {!lobby.enabled && <p className="alert">La economía está desactivada en el servidor ahora mismo.</p>}

      <div className="casino-hero">
        <div className="casino-hero-text">
          <span className="eyebrow">LOJI Casino</span>
          <h1>Juega con las monedas<br />de tu perfil</h1>
          <p className="muted">Las mismas reglas que en Discord. Tu saldo es el mismo en los dos sitios.</p>
          <Link className="button big" to="/casino/tragamonedas">Jugar tragamonedas</Link>
        </div>
        <div className="casino-hero-art" aria-hidden="true">
          <div className="orb" />
          {["seven", "diamond", "cherry", "star", "bell"].map((s, i) => (
            <SlotSymbol key={s} id={s} className={`float f${i}`} />
          ))}
        </div>
      </div>

      <div className="tiles">
        {Object.entries(games).map(([id, g]) => (
          <Link key={id} to={`/casino/${GAME_ROUTES[id]}`} className={`tile t-${id}`}>
            <div className="tile-text">
              <h3>{GAME_NAMES[id]}</h3>
              <p>{BLURB[id]}</p>
              <span className="tile-meta">
                {lobby.live?.includes(id) ? <span className="live-badge">Partida en curso</span> : <>Desde <CoinIcon currency={currency} /> {formatNumber(g.min)}</>}
              </span>
            </div>
            <GameArt game={id} />
          </Link>
        ))}
        {lobby.soon.map((g) => (
          <div key={g.id} className={`tile soon-tile t-${g.id}`} aria-disabled="true">
            <div className="tile-text">
              <h3>{g.name}</h3>
              <p>Muy pronto en la web. Ya puedes jugarlo en Discord.</p>
              <span className="tile-meta">Próximamente</span>
            </div>
            <GameArt game={g.id} />
          </div>
        ))}
      </div>

      <div className="fair card">
        <Icon.shield className="fair-ico" />
        <div>
          <h3>Juego limpio</h3>
          <p className="muted">
            Cada resultado lo decide el bot en el servidor, no tu navegador, con las mismas probabilidades que en Discord. La ventaja de la casa de cada juego se ve antes de apostar.
          </p>
        </div>
      </div>

      <h2>Tus números</h2>
      <div className="stats">
        <div className="stat"><span className="label">Saldo</span><span className="value"><Money value={lobby.balance} currency={currency} /></span></div>
        <div className="stat"><span className="label">Partidas</span><span className="value">{formatNumber(stats.games)}</span></div>
        <div className="stat"><span className="label">Apostado</span><span className="value">{formatNumber(stats.wagered)}</span></div>
        <div className="stat"><span className="label">Balance</span><span className={`value ${net >= 0 ? "pos-txt" : "neg-txt"}`}>{net >= 0 ? "+" : ""}{formatNumber(net)}</span></div>
      </div>

      <h2>Partidas recientes</h2>
      <div className="card table-card">
        {recent.length === 0 ? (
          <p className="muted">Aún no se ha jugado nada desde la web. ¡Sé el primero!</p>
        ) : (
          <table className="recent">
            <thead>
              <tr><th>Jugador</th><th>Juego</th><th className="r">Apuesta</th><th className="r">Resultado</th><th className="r hide-sm">Cuándo</th></tr>
            </thead>
            <tbody>
              {recent.map((r, i) => {
                const profit = r.payout - r.bet;
                return (
                  <tr key={i}>
                    <td><span className="player">{r.avatar ? <img className="avatar xs" src={r.avatar} alt="" /> : <span className="avatar xs blank" />}{r.user}</span></td>
                    <td>{GAME_NAMES[r.game] || r.game}</td>
                    <td className="r num">{formatNumber(r.bet)}</td>
                    <td className={`r num ${profit > 0 ? "pos-txt" : profit < 0 ? "neg-txt" : ""}`}>{profit > 0 ? "▲ +" : profit < 0 ? "▼ " : ""}{formatNumber(profit)}</td>
                    <td className="r muted hide-sm">{Ago(r.ts)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
