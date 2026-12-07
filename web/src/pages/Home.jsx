import { login, LOGIN_URL } from "../api.js";

export default function Home() {
  return (
    <section className="hero enter">
      <div className="hero-text">
        <span className="eyebrow">El servidor, ahora en la web</span>
        <h1>
          Bienvenido a <span className="accent">LOJI</span>
        </h1>
        <p>Tu perfil, tus monedas, el casino y el ranking del servidor. Entra con tu cuenta de Discord.</p>
        <a className="button big" href={LOGIN_URL} onClick={login}>Entrar con Discord</a>
        <p className="muted small">Solo pedimos tu nombre y tu avatar de Discord. Nunca vemos tu correo ni tus mensajes.</p>
      </div>
    </section>
  );
}
