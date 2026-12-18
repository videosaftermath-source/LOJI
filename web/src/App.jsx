import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { setWhere } from "./where.js";
import { NavLink, Route, Routes, useSearchParams, Link, useLocation, useNavigate, Navigate } from "react-router-dom";
import { api, login, LOGIN_URL } from "./api.js";
import { musicFor } from "./music.js";
import { Icon } from "./components/Icons.jsx";
import { SymbolDefs } from "./components/Symbols.jsx";
import Disclosure from "./components/Disclosure.jsx";
import Money from "./components/Money.jsx";
import SoundToggle from "./components/SoundToggle.jsx";
import Petals from "./components/Petals.jsx";
import Guide from "./components/Guide.jsx";
import { GUIDES } from "./components/guides.js";
import { useSmoothScroll } from "./smooth.js";
import Home from "./pages/Home.jsx";
import Profile from "./pages/Profile.jsx";
import Leaderboard from "./pages/Leaderboard.jsx";
import Soon from "./pages/Soon.jsx";
import Lobby from "./pages/casino/Lobby.jsx";
import Slots from "./pages/casino/Slots.jsx";
import Coinflip from "./pages/casino/Coinflip.jsx";
import Roulette from "./pages/casino/Roulette.jsx";
import Crash from "./pages/casino/Crash.jsx";
import Blackjack from "./pages/casino/Blackjack.jsx";
import Mines from "./pages/casino/Mines.jsx";
import HiLo from "./pages/casino/HiLo.jsx";
import Race from "./pages/casino/Race.jsx";
import Gacha from "./pages/Gacha.jsx";
import Staff from "./pages/staff/Staff.jsx";
import Fun from "./pages/fun/Fun.jsx";
import Arbolito from "./pages/xmas/Arbolito.jsx";
import Vip from "./pages/vip/Vip.jsx";
import City from "./pages/city/City.jsx";
import CityHome from "./pages/city/Home.jsx";
import CityAvatar from "./pages/city/Avatar.jsx";
import PetsTab from "./pages/pets/Pets.jsx";
import Plaza from "./pages/plaza/Plaza.jsx";
import { leaveOutside } from "./immersive.js";

const MeContext = createContext(null);
export const useMe = () => useContext(MeContext);

const ERRORS = {
  login: "No se pudo iniciar sesión con Discord. Inténtalo otra vez.",
  not_member: "Tienes que estar en el servidor de LOJI para entrar.",
};

function Nav({ me }) {
  const items = [
    ["/", "Perfil", Icon.profile, true],
    ["/casino", "Casino", Icon.casino],
    ["/gacha", "Gacha", Icon.gacha],
    ["/mascotas", "Mascotas", Icon.pets],
    ["/ranking", "Ranking", Icon.ranking],
    ["/ciudad", "Ciudad", Icon.city],
    ["/plaza", "Plaza", Icon.plaza],
    ["/vip", "VIP", Icon.vip],
  ];
  // the Christmas tree: right below Perfil, only while the season is open (December to Jan 6)
  if (me.access.xmas) items.splice(1, 0, ["/arbolito", "Arbolito", Icon.tree]);
  if (me.access.fun) items.push(["/entretenimiento", "Entretenimiento", Icon.fun]);
  if (me.access.staff) items.push(["/staff", "Staff", Icon.staff]);
  // on a narrow phone the bar at the bottom doesn't fit: it slides sideways, fades at the edge that has more, and
  // brings the section you're in into view
  const nav = useRef(null);
  const [edge, setEdge] = useState("");
  const { pathname } = useLocation();
  useEffect(() => {
    const el = nav.current;
    if (!el) return;
    const look = () => {
      const more = el.scrollWidth - el.clientWidth;
      setEdge(more < 2 ? "" : `${el.scrollLeft > 2 ? " fade-l" : ""}${el.scrollLeft < more - 2 ? " fade-r" : ""}`);
    };
    look();
    el.addEventListener("scroll", look, { passive: true });
    window.addEventListener("resize", look);
    return () => { el.removeEventListener("scroll", look); window.removeEventListener("resize", look); };
  }, [items.length]);
  useEffect(() => {
    const el = nav.current, a = el?.querySelector("a.active");
    if (!a || el.scrollWidth <= el.clientWidth) return;
    el.scrollTo({ left: a.offsetLeft - (el.clientWidth - a.offsetWidth) / 2, behavior: "smooth" });
  }, [pathname]);
  return (
    <nav className={`side${edge}`} aria-label="Secciones" ref={nav}>
      {items.map(([to, label, I, end]) => (
        <NavLink key={to} to={to} end={end}>
          <I className="ico" />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}

export default function App() {
  const [me, setMe] = useState(undefined); // undefined = loading, null = logged out
  const [error, setError] = useState(null);
  const [params] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const inCasino = location.pathname.startsWith("/casino");
  // Background music for each section (src/music.js)
  useEffect(() => { if (me !== undefined) musicFor(location.pathname, me === null); }, [location.pathname, me === null, me === undefined]); // eslint-disable-line react-hooks/exhaustive-deps
  useSmoothScroll();
  useEffect(() => { leaveOutside(location.pathname); }, [location.pathname]); // the immersive mode ends outside the Plaza
  // where you are, for your profile (the Plaza says it itself, room by room)
  useEffect(() => {
    if (!me) return;
    const p = location.pathname;
    if (p.startsWith("/plaza")) return;
    setWhere(p.startsWith("/casino") ? "casino" : p.startsWith("/ciudad") ? "casa" : null);
  }, [location.pathname, !me]); // eslint-disable-line react-hooks/exhaustive-deps

  const load = useCallback(async () => {
    try {
      setMe(await api("/me"));
      setError(null);
    } catch (e) {
      setMe(null);
      if (e.status !== 401) setError(e.message);
    }
  }, []);

  useEffect(() => {
    // Back from Discord (/entrar?code=...): hand the code to the bot, take it off the address bar and come in.
    const q = new URLSearchParams(window.location.search);
    if (window.location.pathname === "/entrar" && (q.get("code") || q.get("error"))) {
      navigate("/ciudad", { replace: true }); // logged in, you start in the city (through the router, or it would still think it's on /entrar)
      api("/auth/finish", { method: "POST", body: { code: q.get("code"), state: q.get("state"), error: q.get("error") } })
        .then(() => load())
        .catch((e) => { setMe(null); setError(ERRORS[e.message] || ERRORS.login); });
      return;
    }
    load();
  }, [load]); // eslint-disable-line react-hooks/exhaustive-deps

  // Avatars that fail to load (deleted or expired) become a plain circle instead of a broken image.
  useEffect(() => {
    const onError = (e) => {
      if (e.target?.classList?.contains("avatar")) e.target.style.visibility = "hidden";
    };
    document.addEventListener("error", onError, true);
    return () => document.removeEventListener("error", onError, true);
  }, []);

  const setBalance = useCallback((balance) => {
    setMe((m) => (m ? { ...m, coins: { ...m.coins, balance } } : m));
  }, []);

  // Xiao Yue's guides: the web's the first time you come in, the city's the first time you open /ciudad; «?» calls her back
  const [guide, setGuide] = useState(null);
  const seen = me?.tutorials || [];
  useEffect(() => {
    if (!me || guide) return;
    if (!seen.includes("web")) setGuide("web");
    else if (location.pathname === "/ciudad" && !seen.includes("ciudad")) setGuide("ciudad");
  }, [me, guide, location.pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  const guideDone = useCallback((name) => {
    setGuide(null);
    setMe((m) => (m && !(m.tutorials || []).includes(name) ? { ...m, tutorials: [...(m.tutorials || []), name] } : m));
    api("/me/tutorial", { method: "POST", body: { name } }).catch(() => {});
  }, []);

  const logout = async () => {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    setMe(null);
  };

  const urlError = ERRORS[params.get("error")];

  return (
    <MeContext.Provider value={{ me, reload: load, setBalance, setMe }}>
      <SymbolDefs />
      <Petals />
      <header className="top">
        <Link to="/" className="brand">
          <img src="/icono.png" alt="" />
          <span>LOJI</span>
        </Link>
        <div className="session">
          {me ? (
            <>
              <Link to="/casino" className="balance" title="Tu saldo">
                <Money value={me.coins.balance} currency={me.coins.currency} />
              </Link>
              <Link to="/" className="me-chip">
                {me.avatar && <img className="avatar xs" src={me.avatar} alt="" />}
                <span className="me-name">{me.name}</span>
              </Link>
              <button className="icon-btn guide-help" onClick={() => setGuide(location.pathname === "/ciudad" ? "ciudad" : "web")} title="Ayuda de Xiao Yue" aria-label="Ayuda">?</button>
              <SoundToggle />
              <button className="icon-btn" onClick={logout} title="Salir" aria-label="Salir">
                <Icon.logout className="ico" />
              </button>
            </>
          ) : me === null ? (
            <a className="button" href={LOGIN_URL} onClick={login}>Entrar con Discord</a>
          ) : null}
        </div>
      </header>

      <div className={me ? "shell" : "shell guest"}>
        {me && <Nav me={me} />}
        <main>
          {(urlError || error) && <p className="alert">{urlError || error}</p>}
          {me === undefined ? (
            <div className="loading" aria-busy="true"><span className="spinner" /></div>
          ) : me === null ? (
            <Home />
          ) : (
            <Routes>
              <Route path="/" element={<Profile />} />
              <Route path="/entrar" element={<Navigate to="/ciudad" replace />} />
              <Route path="/perfil/:id" element={<Profile />} />
              <Route path="/ranking" element={<Leaderboard />} />
              <Route path="/casino" element={<Lobby />} />
              <Route path="/casino/tragamonedas" element={<Slots />} />
              <Route path="/casino/moneda" element={<Coinflip />} />
              <Route path="/casino/ruleta" element={<Roulette />} />
              <Route path="/casino/crash" element={<Crash />} />
              <Route path="/casino/blackjack" element={<Blackjack />} />
              <Route path="/casino/minas" element={<Mines />} />
              <Route path="/casino/mayor-o-menor" element={<HiLo />} />
              <Route path="/casino/carrera" element={<Race />} />
              <Route path="/gacha" element={<Gacha />} />
              <Route path="/vip" element={<Vip />} />
              <Route path="/ciudad" element={<City />} />
              <Route path="/ciudad/casa/:home" element={<CityHome />} />
              <Route path="/ciudad/avatar" element={<CityAvatar />} />
              <Route path="/ciudad/mascotas" element={<Navigate to="/mascotas?ver=companeros" replace />} />
              <Route path="/mascotas" element={<PetsTab />} />
              <Route path="/plaza" element={<Plaza />} />
              {/* old links: these open inside the Plaza now, at the one address */}
              <Route path="/plaza/vias" element={<Navigate to="/plaza" replace state={{ sala: "vias" }} />} />
              <Route path="/plaza/ramen" element={<Navigate to="/plaza" replace state={{ sala: "ramen" }} />} />
              <Route path="/plaza/te" element={<Navigate to="/plaza" replace state={{ sala: "te" }} />} />
              <Route path="/arbolito" element={me.access.xmas ? <Arbolito /> : <Soon title="El Arbolito vuelve en diciembre" text="Decora tu árbol y deja regalos a los demás cada Navidad." />} />
              <Route path="/entretenimiento" element={me.access.fun ? <Fun /> : <Soon title="Solo Crecimiento" text="Esta sección es para el equipo de Crecimiento del servidor." />} />
              <Route path="/staff" element={me.access.staff ? <Staff /> : <Soon title="Solo staff" text="Esta sección es para el staff del servidor." />} />
              <Route path="*" element={<Soon title="No encontrado" text="Esta página no existe." />} />
            </Routes>
          )}
          <footer className="foot">
            {me && inCasino && <Disclosure />}
            <p className="muted small">LOJI · hecho con cariño para el servidor</p>
          </footer>
        </main>
      </div>
      {me && guide && <Guide key={guide} steps={GUIDES[guide](me)} onDone={() => guideDone(guide)} />}
    </MeContext.Provider>
  );
}
