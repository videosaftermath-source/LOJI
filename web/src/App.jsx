import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { NavLink, Route, Routes, useSearchParams } from "react-router-dom";
import { api, LOGIN_URL } from "./api.js";
import Home from "./pages/Home.jsx";
import Profile from "./pages/Profile.jsx";
import Leaderboard from "./pages/Leaderboard.jsx";
import Soon from "./pages/Soon.jsx";

const MeContext = createContext(null);
export const useMe = () => useContext(MeContext);

const ERRORS = {
  login: "No se pudo iniciar sesión con Discord. Inténtalo otra vez.",
  not_member: "Tienes que estar en el servidor de LOJI para entrar.",
};

export default function App() {
  const [me, setMe] = useState(undefined); // undefined = loading, null = logged out
  const [error, setError] = useState(null);
  const [params] = useSearchParams();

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
    load();
  }, [load]);

  const logout = async () => {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    setMe(null);
  };

  const urlError = ERRORS[params.get("error")];

  return (
    <MeContext.Provider value={{ me, reload: load }}>
      <header className="top">
        <NavLink to="/" className="brand">
          <img src="/icono.png" alt="" />
          <span>LOJI</span>
        </NavLink>
        {me && (
          <nav>
            <NavLink to="/" end>Perfil</NavLink>
            <NavLink to="/ranking">Ranking</NavLink>
            <NavLink to="/casino">Casino</NavLink>
            <NavLink to="/gacha">Gacha</NavLink>
            {me.access.staff && <NavLink to="/staff">Staff</NavLink>}
          </nav>
        )}
        <div className="session">
          {me ? (
            <>
              {me.avatar && <img className="avatar small" src={me.avatar} alt="" />}
              <button className="ghost" onClick={logout}>Salir</button>
            </>
          ) : me === null ? (
            <a className="button" href={LOGIN_URL}>Entrar con Discord</a>
          ) : null}
        </div>
      </header>

      <main>
        {(urlError || error) && <p className="alert">{urlError || error}</p>}
        {me === undefined ? (
          <p className="muted center">Cargando…</p>
        ) : me === null ? (
          <Home />
        ) : (
          <Routes>
            <Route path="/" element={<Profile />} />
            <Route path="/ranking" element={<Leaderboard />} />
            <Route path="/casino" element={<Soon title="Casino" text="Coinflip, tragamonedas, blackjack, ruleta, crash, minas y más — con tus monedas del servidor." />} />
            <Route path="/gacha" element={<Soon title="Gacha" text="Tira en los banners del servidor, revisa tu pity y tu historial." />} />
            <Route path="/staff" element={me.access.staff ? <Soon title="Panel de staff" text="Revisión del staff, sanciones, cuota de mensajes y más." /> : <Soon title="Solo staff" text="Esta sección es para el staff del servidor." />} />
            <Route path="*" element={<Soon title="No encontrado" text="Esta página no existe." />} />
          </Routes>
        )}
      </main>
      <footer className="muted">LOJI · hecho para el servidor</footer>
    </MeContext.Provider>
  );
}
