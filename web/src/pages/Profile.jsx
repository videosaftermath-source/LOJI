import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useMe } from "../App.jsx";
import { api, formatNumber } from "../api.js";
import Money from "../components/Money.jsx";
import Showcase from "../components/Medals.jsx";
import CardEditor from "../components/CardEditor.jsx";
import { ago } from "../where.js";
import { drawAvatar, loadAvatarSprites } from "./city/avatar.js";
import { drawPet, loadPets, petAtlas } from "./city/pets.js";

function Since(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });
}

export default function Profile() {
  const { id } = useParams();
  const { me, setMe } = useMe();
  const mine = !id || id === me.id;
  const [other, setOther] = useState(null);
  const [error, setError] = useState(null);
  const [bannerOk, setBannerOk] = useState(true);
  const [preview, setPreview] = useState(null); // a banner being tried on in the editor

  useEffect(() => {
    if (mine) return;
    setOther(null);
    setError(null);
    api(`/members/${id}`).then(setOther).catch((e) => setError(e.message));
  }, [id, mine]);

  const p = mine ? me : other;
  if (error) return <p className="alert">{error}</p>;
  if (!p) return <div className="loading"><span className="spinner" /></div>;

  const { coins, points } = p;
  const next = points.next;
  const span = next ? Math.max(1, next.at - next.from) : 1;
  const progress = next ? Math.max(0, Math.min(100, ((points.total - next.from) / span) * 100)) : 100;
  const accent = p.color || points.role?.color || "var(--red)";

  return (
    <section className="profile enter" style={{ "--accent": accent }}>
      <div className="banner">
        {mine && preview ? <img src={preview} alt="" /> : bannerOk && p.banner && <img src={p.banner} alt="" onError={() => setBannerOk(false)} />}
        <div className="banner-fade" />
        {p.figure?.shown && <Figure look={p.figure.look} pet={p.figure.pet} />}
      </div>

      <div className="profile-id">
        {p.avatar ? <img className="avatar xl" src={p.avatar} alt="" /> : <span className="avatar xl blank" />}
        <div className="who">
          <h1>{p.name}</h1>
          <div className="chips">
            {points.role && <span className="chip role">{points.role.name}</span>}
            {(p.badges || []).map((b) => (
              <span className="chip" key={b.name} style={{ "--c": b.color || "var(--muted)" }}>
                <i className="dot" />
                {b.name}
              </span>
            ))}
          </div>
          <Status s={p.status} mine={mine} />
        </div>
      </div>

      {p.bio && <p className="bio">“{p.bio}”</p>}

      <div className="stats">
        <div className="stat">
          <span className="label">{coins.currency?.name || "Monedas"}</span>
          <span className="value"><Money value={coins.balance} currency={coins.currency} /></span>
          <span className="muted small">{coins.rank ? `#${coins.rank} del servidor` : "Sin puesto aún"}</span>
        </div>
        <div className="stat">
          <span className="label">Puntos</span>
          <span className="value">{formatNumber(points.total)}</span>
          <span className="muted small">{points.rank ? `#${points.rank} del servidor` : "Sin puesto aún"}</span>
        </div>
        <div className="stat">
          <span className="label">Karma</span>
          <span className="value">✦ {formatNumber(p.karma ?? 0)}</span>
          <span className="muted small">Con /karma dar</span>
        </div>
        <div className="stat">
          <span className="label">Casa</span>
          {p.house ? (
            <Link className="value small-value" to={p.house.special ? `/ciudad/casa/${p.house.id}` : `/ciudad?parcela=${p.house.id}`}>{p.house.special ? "🏯" : "🏠"} {p.house.name}</Link>
          ) : (
            <span className="value small-value">Sin casa</span>
          )}
          <span className="muted small">{p.house ? "Ciudad del Sótano" : <Link to="/ciudad">Ver la ciudad</Link>}</span>
        </div>
        <div className="stat">
          <span className="label">En el servidor desde</span>
          <span className="value small-value">{Since(p.joined)}</span>
        </div>
      </div>

      <div className="card">
        <div className="row-between">
          <span className="label">Siguiente rango</span>
          {next && <span className="muted small">{formatNumber(points.total)} / {formatNumber(next.at)}</span>}
        </div>
        {next ? (
          <>
            <p className="next">
              <strong style={{ color: next.role.color || "var(--gold)" }}>{next.role.name}</strong>
              <span className="muted"> · faltan {formatNumber(Math.max(0, next.at - points.total))} puntos</span>
            </p>
            <div className="bar" role="progressbar" aria-valuenow={Math.round(progress)} aria-valuemin={0} aria-valuemax={100}>
              <div style={{ transform: `scaleX(${progress / 100})` }} />
            </div>
          </>
        ) : (
          <p className="next">Rango máximo alcanzado 🏆</p>
        )}
      </div>

      {(p.song || p.records?.length > 0) && (
        <div className="pf-extras">
          {p.song && <Song song={p.song} />}
          {p.records?.length > 0 && <Records list={p.records} />}
        </div>
      )}

      {p.medals && (
        <Showcase medals={p.medals} mine={mine}
          onSaved={(featured) => setMe?.((m) => ({ ...m, medals: { ...m.medals, featured, list: m.medals.list.map((x) => ({ ...x, featured: featured.includes(x.id) })) } }))} />
      )}

      {mine && p.figure && <FigureSwitch shown={p.figure.shown} onChange={(shown) => setMe?.((m) => ({ ...m, figure: { ...m.figure, shown } }))} />}

      {mine ? (
        <CardEditor me={p} onPreview={setPreview} onSaved={async () => { setBannerOk(true); setMe?.(await api("/me")); }} />
      ) : (
        <p className="small hint"><Link to="/ranking">← Volver al ranking</Link></p>
      )}
    </section>
  );
}

// Their city avatar with its pet, standing on the right of the banner (the /perfil card in Discord has it too).
function Figure({ look, pet }) {
  const ref = useRef(null);
  useEffect(() => {
    let raf, dead = false;
    Promise.all([loadAvatarSprites(), pet ? loadPets().catch(() => null) : null]).then(([av]) => {
      const c = ref.current;
      if (dead || !c) return;
      const g = c.getContext("2d");
      const P = pet && petAtlas()?.pets?.[pet];
      const start = performance.now();
      const frame = (now) => {
        g.clearRect(0, 0, c.width, c.height);
        g.imageSmoothingEnabled = false;
        drawAvatar(g, av, look, 30, c.height - 2, 1);
        if (P) {
          const [, , w, h] = P.big.idle[0];
          const k = Math.min(1, 40 / h, 56 / w);
          drawPet(g, pet, "big", 78, c.height - 2, { t: (now - start) / 1000, flip: true, scale: k });
        }
        if (P && P.big.idle.length > 1) raf = requestAnimationFrame(frame); // only the ones that move
      };
      raf = requestAnimationFrame(frame);
    }).catch(() => {});
    return () => { dead = true; cancelAnimationFrame(raf); };
  }, [look, pet]);
  return <canvas ref={ref} className="profile-figure" width={110} height={88} aria-label="Su avatar de la ciudad" />;
}

// Only on your own profile, and only here: whether your avatar shows (here and in /perfil).
function FigureSwitch({ shown, onChange }) {
  const [busy, setBusy] = useState(false);
  const flip = async () => {
    setBusy(true);
    try { const r = await api("/city/avatar/profile", { method: "POST", body: { show: !shown } }); onChange(r.shown); } catch { /* stays as it was */ } finally { setBusy(false); }
  };
  return (
    <p className="muted small hint figure-switch">
      {shown ? "Tu avatar de la ciudad y tu mascota salen en tu perfil (aquí y en /perfil)." : "Tu avatar de la ciudad no sale en tu perfil."}{" "}
      <button className="link-btn" disabled={busy} onClick={flip}>{shown ? "Ocultarlo" : "Mostrarlo"}</button>
    </p>
  );
}

// Where they are right now (a link to go there), or when they were last seen, on the website or in Discord.
function Status({ s, mine }) {
  if (!s || (s.hidden && !mine)) return null;
  return (
    <p className={`pf-status ${s.now ? "live" : ""}`}>
      {s.now ? (
        <><i className="pf-dot" />{s.now}{!mine && s.go && <> · <Link to={s.go}>Ir allí</Link></>}</>
      ) : s.seen ? (
        <>Visto por última vez {ago(s.seen)}</>
      ) : null}
      {mine && s.hidden && <span className="muted"> · solo lo ves tú</span>}
    </p>
  );
}

const SONG_H = { youtube: 200, spotify: 152, soundcloud: 166 };
const SONG_FROM = { youtube: "YouTube", spotify: "Spotify", soundcloud: "SoundCloud" };

// Their song: the platform's own player (it plays when you press it: browsers don't let a page start music alone).
export function Song({ song }) {
  return (
    <div className="card pf-song">
      <div className="row-between">
        <span className="label">🎵 Su canción</span>
        <a className="muted small" href={song.url} target="_blank" rel="noreferrer noopener">Abrir en {SONG_FROM[song.platform]}</a>
      </div>
      {song.title && <p className="pf-song-title">{song.title}</p>}
      <iframe title={song.title || "Su canción"} src={song.embed} height={SONG_H[song.platform] || 160} loading="lazy"
        allow="autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" />
    </div>
  );
}

const GAME_ICON = { sacos: "🧺", vias: "⛏️", ramen: "🍜", pesca: "🎣" };

// Their best marks in the Plaza's games, with their place in the server (a crown for the first).
function Records({ list }) {
  return (
    <div className="card pf-records">
      <span className="label">🏆 Récords</span>
      <ul>
        {list.map((r) => (
          <li key={r.game} className={r.top ? "top" : ""}>
            <span className="pf-rec-icon" aria-hidden>{r.top ? "👑" : GAME_ICON[r.game]}</span>
            <span className="pf-rec-name">{r.name}<small className="muted">{r.unit}</small></span>
            <strong>{formatNumber(r.value)}</strong>
            <span className="pf-rec-rank">#{r.rank}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
