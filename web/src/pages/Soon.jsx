export default function Soon({ title, text }) {
  return (
    <section className="card soon enter">
      <span className="lantern" aria-hidden="true">🏮</span>
      <h1>{title}</h1>
      <p>{text}</p>
      <p className="muted">Próximamente</p>
    </section>
  );
}
