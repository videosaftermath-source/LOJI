import { LOGIN_URL } from "../api.js";

export default function Home() {
  return (
    <section className="hero">
      <div className="hero-text">
        <h1>
          Bienvenido a <span className="accent">LOJI</span>
        </h1>
        <p>
          Tu perfil, tus monedas y el ranking del servidor, ahora también en la web. Muy pronto: casino, gacha y el
          panel del staff.
        </p>
        <a className="button big" href={LOGIN_URL}>Entrar con Discord</a>
        <p className="muted small">Solo pedimos tu nombre de usuario de Discord. Nunca vemos tu correo ni tus mensajes.</p>
      </div>
    </section>
  );
}
