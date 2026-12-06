import { Fragment, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api.js";
import SilkWaves from "../../components/SilkWaves.jsx";
import "../staff/staff.css";
import "./vip.css";

const SECTIONS = [["pago", "VIP de pago"], ["booster", "Booster"], ["tag", "Tag y vanity"]];

// "**bold** text" from the bot's settings -> React, without HTML.
function Rich({ text }) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <b key={i}>{part.slice(2, -2)}</b> : <Fragment key={i}>{part}</Fragment>
  );
}

const Spark = () => (
  <svg viewBox="0 0 24 24" className="sx-spark" aria-hidden="true">
    <path d="M12 2.6c.55 0 .88.55 1.08 2.1.62 4.7 1.52 5.6 6.22 6.22 1.55.2 2.1.53 2.1 1.08s-.55.88-2.1 1.08c-4.7.62-5.6 1.52-6.22 6.22-.2 1.55-.53 2.1-1.08 2.1s-.88-.55-1.08-2.1c-.62-4.7-1.52-5.6-6.22-6.22C3.15 12.88 2.6 12.55 2.6 12s.55-.88 2.1-1.08c4.7-.62 5.6-1.52 6.22-6.22.2-1.55.53-2.1 1.08-2.1Z" />
  </svg>
);

// Banners come in different shapes: show all of it, over a blurred copy that fills the frame.
const Banner = ({ src, wide }) => (
  <div className={`vp-banner ${wide ? "wide" : ""}`}>
    <img className="vp-banner-bg" src={src} alt="" aria-hidden="true" loading="lazy" />
    <img className="vp-banner-img" src={src} alt="" loading="lazy" />
  </div>
);

function Tier({ t, kofi, i }) {
  return (
    <article className={`vp-tier appear in-soft ${t.mine ? "mine" : ""}`} style={{ "--tc": t.color, "--d": `${0.1 + i * 0.12}s` }}>
      {t.banner && <Banner src={t.banner} />}
      <div className="vp-tier-body">
        <header>
          <h2>{t.name}</h2>
          {t.mine && <span className="vp-mine">Tu nivel</span>}
        </header>
        <p className="vp-price">{t.price}</p>
        {t.intro && <p className="vp-intro">{t.intro}</p>}
        {t.sections.map((s, k) => (
          <section key={k} className="vp-group">
            {s.title && <h3>{s.title}</h3>}
            <ul>{s.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ul>
          </section>
        ))}
        {kofi && (
          <a className={`vp-cta ${t.mine ? "ghost-cta" : ""}`} href={kofi} target="_blank" rel="noopener noreferrer">
            {t.mine ? "Gestionar en Ko-fi" : "Obtener en Ko-fi"}
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8" /></svg>
          </a>
        )}
      </div>
    </article>
  );
}

function Perks({ title, lede, perks, mine, mineText, how, banner }) {
  return (
    <div className="vp-perks sx-glass appear in-soft" style={{ "--d": "0.1s" }}>
      {banner && <Banner src={banner} wide />}
      <div className="vp-perks-body">
        <header>
          <h2>{title}</h2>
          {mine && <span className="vp-mine">{mineText}</span>}
        </header>
        <p className="vp-intro">{lede}</p>
        <ul className="vp-list">
          {perks.map((p, i) => (
            <li key={i}><span className="vp-ico" aria-hidden="true">{p.icon || "✦"}</span><span><Rich text={p.text} /></span></li>
          ))}
        </ul>
        {!mine && <p className="vp-how">{how}</p>}
      </div>
    </div>
  );
}

export default function Vip() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [params, setParams] = useSearchParams();
  const tab = SECTIONS.some(([k]) => k === params.get("s")) ? params.get("s") : "pago";

  useEffect(() => {
    api("/vip").then(setData).catch((e) => setError(
      e.status === 404 ? "La sección VIP se activa cuando el bot se actualice. ¡Ya casi!" : e.message
    ));
  }, []);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;

  return (
    <section className="sx vp">
      <div className="sx-hero vp-hero">
        <SilkWaves className="sx-waves" />
        <div className="sx-grain" aria-hidden="true" />
        <div className="sx-hero-copy">
          <span className="sx-badge appear in-pop" style={{ "--d": "0.1s" }}><Spark />VIP · {data.server}</span>
          <h1>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.25s" }}>Tres formas de <em>brillar</em></span></span>
            <span className="sx-line"><span className="appear in-mask" style={{ "--d": "0.4s" }}>en <em>el sótano.</em></span></span>
          </h1>
          <p className="sx-lede appear in-soft" style={{ "--d": "0.6s" }}>
            Con una suscripción, con un boost o simplemente llevando nuestro tag. Todo lo que ves aquí es lo mismo que da el bot en Discord.
          </p>
        </div>
        <div className="sx-stats">
          {SECTIONS.map(([k, label], i) => (
            <span key={k} className="sx-stat appear in-stat" style={{ "--d": `${0.75 + i * 0.12}s` }}>
              <b>{k === "pago" ? data.tiers.length : 1}</b>
              {label}{(k === "pago" ? data.tiers.some((t) => t.mine) : data[k].mine) ? " · el tuyo" : ""}
            </span>
          ))}
        </div>
      </div>

      <nav className="sx-tabs" role="tablist" aria-label="Tipos de VIP">
        {SECTIONS.map(([k, label], i) => (
          <button key={k} role="tab" aria-selected={tab === k} className="appear in-scale" style={{ "--d": `${0.9 + i * 0.06}s` }}
            onClick={() => setParams((p) => { p.set("s", k); return p; }, { replace: true })}>{label}</button>
        ))}
      </nav>

      <div className="sx-panel" key={tab}>
        {tab === "pago" && (
          <>
            <div className="vp-tiers">{data.tiers.map((t, i) => <Tier key={t.key} t={t} kofi={data.kofi} i={i} />)}</div>
            <p className="muted small vp-foot">
              {data.footer ? `${data.footer}.` : "Los roles se dan y se quitan solos con tu suscripción de Ko-fi."} El pago se hace en Ko-fi, nunca en esta web.
              {data.tiers[0]?.note && ` ${data.tiers[0].note}.`}
            </p>
          </>
        )}
        {tab === "booster" && (
          <Perks title="Booster" banner={data.booster.banner} mine={data.booster.mine} mineText="Estás boosteando"
            lede={`Boostea ${data.server} con Discord Nitro y desbloquea todo esto mientras mantengas el boost.`}
            perks={data.booster.perks}
            how="Para boostear: abre el servidor en Discord, pulsa su nombre arriba y elige «Mejorar el servidor»." />
        )}
        {tab === "tag" && (
          <Perks title="Tag y vanity" mine={data.tag.mine} mineText="Lo llevas puesto"
            lede={`Lleva el tag de ${data.server} junto a tu nombre${data.tag.vanity ? `, o pon ${data.tag.vanity} en tu estado` : ""}: tienes los mismos beneficios con cualquiera de las dos (no se suman).`}
            perks={data.tag.perks}
            how={`Para el tag: en Discord, Perfil → Etiqueta del servidor → elige ${data.server}.${data.tag.vanity ? ` Para la vanity: escribe ${data.tag.vanity} en tu estado personalizado.` : ""} El bot lo detecta solo en unos minutos.`} />
        )}
      </div>
    </section>
  );
}
