import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api, formatNumber } from "../../api.js";
import Money from "../../components/Money.jsx";
import CityPets from "../city/Pets.jsx";
import "./pets.css";

const TABS = [["mias", "Mis mascotas"], ["cartas", "Cartas"], ["companeros", "Compañeros"]];
const RARITY = { common: "Común", rare: "Rara", epic: "Épica", legendary: "Legendaria" };
const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// The "Mascotas" tab: your gacha pets (care, cards, selling) and the companions shop.
export default function PetsPage() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([k]) => k === params.get("ver")) ? params.get("ver") : "mias";
  return (
    <section className="pz enter">
      <header className="pz-head">
        <h1>Mascotas</h1>
        <nav className="pz-tabs" role="tablist" aria-label="Mascotas">
          {TABS.map(([k, label]) => (
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""}
              onClick={() => setParams(k === "mias" ? {} : { ver: k }, { replace: true })}>{label}</button>
          ))}
        </nav>
      </header>
      {tab === "companeros" ? <CityPets embedded /> : <Mine tab={tab} />}
    </section>
  );
}

function Mine({ tab }) {
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [picked, setPicked] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const stage = useRef(null);

  const load = useCallback(async () => {
    try { setData(await api("/pets")); setError(null); } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  // Does an action; `show` plays its animation once the server said yes.
  const act = async (action, body, show, text) => {
    setBusy(true); setNotice(null);
    try {
      const r = await api(`/pets/${action}`, { method: "POST", body });
      if (show) await show();
      setData(r);
      if (r.balance != null) setBalance?.(r.balance);
      const t = typeof text === "function" ? text(r.done || {}) : text;
      if (t) setNotice({ ok: true, text: t });
    } catch (e) { setNotice({ ok: false, text: e.message }); } finally { setBusy(false); }
  };

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading" aria-busy="true"><span className="spinner" /></div>;
  if (!data.enabled) return <p className="alert">La economía está apagada en el servidor.</p>;

  if (tab === "cartas") return <Cards data={data} busy={busy} act={act} notice={notice} />;

  if (!data.pets.length) {
    return (
      <div className="pz-empty card">
        <p>Aún no tienes mascotas. Te salen en el <Link to="/gacha">Gacha</Link>.</p>
      </div>
    );
  }
  const pet = data.pets.find((p) => p.id === picked) || data.pets[0];
  const extra = (d) => d.level_up ? ` ¡Subió al nivel ${d.level}!` : "";
  return (
    <div className="pz-main">
      <div className="pz-left">
        <Stage ref={stage} pet={pet} />
        <Care pet={pet} data={data} busy={busy}
          feed={(food) => act("food", { pet: pet.id, food }, () => stage.current?.feed(food), (d) => `¡Ñam! ${pet.name} se lo comió.${extra(d)}`)}
          play={() => act("play", { pet: pet.id }, () => stage.current?.pet(), (d) => `${pet.name} está encantada.${extra(d)}`)} />
        {notice && <p className={`pz-notice${notice.ok ? "" : " bad"}`} role="status">{notice.text}</p>}
      </div>
      <div className="pz-right">
        <Info pet={pet} data={data} busy={busy} act={act} />
        <div className="card pz-list">
          <h2>Tus mascotas <small className="muted">{data.pets.length}</small></h2>
          <ul>
            {data.pets.map((p) => (
              <li key={p.id}>
                <button className={`pz-chip r-${p.rarity}${p.id === pet.id ? " on" : ""}`} onClick={() => { setPicked(p.id); setNotice(null); }}>
                  <PetImg pet={p} />
                  <b>{p.name}</b>
                  <span>Nv. {p.level}{p.active ? " · activa" : ""}</span>
                  <i className="pz-mini"><i style={{ width: `${p.hunger}%` }} /><i style={{ width: `${p.happiness}%` }} /></i>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function PetImg({ pet, happy, className = "" }) {
  return <img className={`pz-img ${pet.pixel ? "px" : ""} ${className}`} src={happy && pet.happy ? pet.happy : pet.art} alt="" draggable="false" />;
}

// The pet in its little room, with the feeding and petting animations.
const Stage = forwardRef(function Stage({ pet }, ref) {
  const box = useRef(null), img = useRef(null), fx = useRef(null);
  const [happy, setHappy] = useState(false);

  useImperativeHandle(ref, () => ({
    feed: (food) => feed(food),
    pet: () => stroke(),
  }), [pet.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Where its mouth roughly is, in the stage's pixels.
  const mouth = () => {
    const b = box.current.getBoundingClientRect(), r = img.current.getBoundingClientRect();
    return { x: r.left - b.left + r.width / 2, y: r.top - b.top + r.height * 0.42, w: r.width, h: r.height };
  };

  const hearts = (n, at) => {
    for (let i = 0; i < n; i++) {
      const h = document.createElement("span");
      h.className = "pz-heart";
      h.style.left = `${at.x + (Math.random() - 0.5) * at.w * 0.8}px`;
      h.style.top = `${at.y - at.h * 0.2}px`;
      fx.current.appendChild(h);
      h.animate([{ transform: "translate(-50%,0) scale(.6)", opacity: 0 }, { opacity: 1, offset: 0.2 },
        { transform: `translate(${(Math.random() - 0.5) * 60 - 50}%, -${70 + Math.random() * 50}px) scale(1)`, opacity: 0 }],
        { duration: 1100 + Math.random() * 500, delay: i * 120, easing: "cubic-bezier(.2,.7,.3,1)", fill: "both" }).finished.then(() => h.remove());
    }
  };

  const squash = (times, ms) => img.current.animate(
    Array.from({ length: times * 2 + 1 }, (_, i) => ({ transform: i % 2 ? "scale(1.1, .88)" : "scale(1, 1)" })),
    { duration: ms, easing: "ease-in-out" }).finished;

  async function feed(food) {
    if (!box.current || !img.current || reduced()) return;
    const m = mouth(), b = box.current.getBoundingClientRect();
    const f = document.createElement("img");
    f.src = `/gacha/comida/${food || "fresa"}.png`;
    f.className = "pz-food";
    fx.current.appendChild(f);
    // from the left edge, in an arc, into its mouth
    const x0 = 24, y0 = b.height * 0.75, peak = Math.min(y0, m.y) - b.height * 0.35;
    const frames = Array.from({ length: 13 }, (_, i) => {
      const t = i / 12, x = x0 + (m.x - x0) * t, y = (1 - t) * (1 - t) * y0 + 2 * (1 - t) * t * peak + t * t * m.y;
      return { transform: `translate(${x}px, ${y}px) translate(-50%,-50%) rotate(${t * 540}deg) scale(${1 - t * 0.35})` };
    });
    await f.animate(frames, { duration: 750, easing: "linear", fill: "forwards" }).finished;
    f.remove();
    crumbs(m, food);
    setHappy(true);
    hearts(3, m);
    await squash(3, 700);
    setTimeout(() => setHappy(false), 500);
  }

  function crumbs(at, food) {
    const colors = { fresa: ["#e8343a", "#ffd23a", "#3fae4a"], brocoli: ["#2f8a3a", "#4cb35a", "#a8d878"], zanahoria: ["#f08a2a", "#ffad5a", "#3fae4a"],
      pescado: ["#5aa8f0", "#cfe8ff", "#3a8ae0"], onigiri: ["#fbfbf4", "#1e3a2a", "#ffffff"], galleta: ["#e0a868", "#4a2a18", "#c98a4a"] }[food] || ["#fff"];
    for (let i = 0; i < 14; i++) {
      const c = document.createElement("i");
      c.className = "pz-crumb";
      c.style.background = colors[i % colors.length];
      c.style.left = `${at.x}px`; c.style.top = `${at.y}px`;
      fx.current.appendChild(c);
      const a = (i / 14) * Math.PI * 2 + Math.random() * 0.4, d = 30 + Math.random() * 40;
      c.animate([{ transform: "translate(-50%,-50%) scale(1.4)", opacity: 1 },
        { transform: `translate(calc(-50% + ${Math.cos(a) * d}px), calc(-50% + ${Math.sin(a) * d + 18}px)) scale(.6)`, opacity: 0 }],
        { duration: 520 + Math.random() * 200, easing: "cubic-bezier(.15,.8,.3,1)", fill: "forwards" }).finished.then(() => c.remove());
    }
    const pop = document.createElement("i");
    pop.className = "pz-pop";
    pop.style.left = `${at.x}px`; pop.style.top = `${at.y}px`;
    fx.current.appendChild(pop);
    pop.animate([{ transform: "translate(-50%,-50%) scale(.2)", opacity: 1 }, { transform: "translate(-50%,-50%) scale(1.6)", opacity: 0 }],
      { duration: 380, easing: "ease-out", fill: "forwards" }).finished.then(() => pop.remove());
  }

  async function stroke() {
    if (!box.current || !img.current || reduced()) return;
    const m = mouth(), r = img.current.getBoundingClientRect(), b = box.current.getBoundingClientRect();
    const top = r.top - b.top, span = Math.max(24, m.w * 0.22);
    const hand = document.createElement("img");
    hand.src = "/gacha/mano.png";
    hand.className = "pz-hand";
    fx.current.appendChild(hand);
    setHappy(true);
    const k = [];
    k.push({ transform: `translate(${m.x}px, ${top - 90}px) translate(-50%,-100%)`, opacity: 0 });
    k.push({ transform: `translate(${m.x}px, ${top + 14}px) translate(-50%,-100%)`, opacity: 1, offset: 0.12 });
    for (let i = 0; i < 6; i++) k.push({ transform: `translate(${m.x + (i % 2 ? span : -span)}px, ${top + 18}px) translate(-50%,-100%) rotate(${i % 2 ? 8 : -8}deg)`, offset: 0.12 + (i + 1) * 0.12 });
    k.push({ transform: `translate(${m.x}px, ${top - 80}px) translate(-50%,-100%)`, opacity: 0 });
    const done = hand.animate(k, { duration: 1900, easing: "ease-in-out", fill: "forwards" }).finished;
    setTimeout(() => hearts(4, m), 500);
    img.current.animate([{ transform: "scale(1,1)" }, { transform: "scale(1.05,.93)" }, { transform: "scale(1,1)" }, { transform: "scale(1.05,.93)" }, { transform: "scale(1,1)" }, { transform: "scale(1.05,.93)" }, { transform: "scale(1,1)" }],
      { duration: 1600, delay: 250, easing: "ease-in-out" });
    await done;
    hand.remove();
    setTimeout(() => setHappy(false), 300);
  }

  return (
    <div ref={box} className={`pz-stage r-${pet.rarity}`}>
      <div className="pz-room" aria-hidden="true" />
      <div className="pz-shadow" />
      <div className="pz-pet">
        <img ref={img} key={pet.id} className={`pz-big ${pet.pixel ? "px" : ""}`} src={happy && pet.happy ? pet.happy : pet.art} alt={pet.name} draggable="false" />
      </div>
      <div ref={fx} className="pz-fx" aria-hidden="true" />
      <span className="pz-tag">{RARITY[pet.rarity]}</span>
    </div>
  );
});

function Ready({ at }) {
  const [, tick] = useState(0);
  useEffect(() => { if (!at) return; const t = setInterval(() => tick((n) => n + 1), 1000); return () => clearInterval(t); }, [at]);
  if (!at) return null;
  const s = Math.max(0, Math.round((new Date(at) - Date.now()) / 1000));
  if (!s) return null;
  return <small className="pz-wait">{Math.floor(s / 60)}:{String(s % 60).padStart(2, "0")}</small>;
}

function Bar({ label, value, kind }) {
  return (
    <div className={`pz-bar ${kind}`}>
      <span>{label}</span>
      <div role="progressbar" aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${value}%` }} /></div>
      <b>{Math.round(value)}%</b>
    </div>
  );
}

function Care({ pet, data, busy, feed, play }) {
  const [food, setFood] = useState("fresa");
  const waitFood = pet.ready.food && new Date(pet.ready.food) > Date.now();
  const waitPlay = pet.ready.play && new Date(pet.ready.play) > Date.now();
  return (
    <div className="card pz-care">
      <Bar label="Comida" value={pet.hunger} kind="food" />
      <Bar label="Felicidad" value={pet.happiness} kind="joy" />
      <div className="pz-foods" role="radiogroup" aria-label="Comida">
        {data.foods.map((f) => (
          <button key={f.id} role="radio" aria-checked={food === f.id} className={food === f.id ? "on" : ""} title={f.name} onClick={() => setFood(f.id)}>
            <img src={`/gacha/comida/${f.id}.png`} alt={f.name} />
          </button>
        ))}
      </div>
      <div className="pz-actions">
        <button disabled={busy || waitFood || pet.hunger >= 99} onClick={() => feed(food)}>
          Alimentar · <Money value={data.prices.food} currency={data.currency} /> <Ready at={pet.ready.food} />
        </button>
        <button className="ghost" disabled={busy || waitPlay || pet.happiness >= 99} onClick={play}>
          Jugar · <Money value={data.prices.play} currency={data.currency} /> <Ready at={pet.ready.play} />
        </button>
      </div>
      <p className="muted small">Cada comida llena {data.amounts.food}% y jugar da {data.amounts.play}% de felicidad. Puedes cuidarla cada 30 minutos, aquí o con <code>/mascota</code>.</p>
    </div>
  );
}

function Info({ pet, data, busy, act }) {
  const [name, setName] = useState(null);
  const [selling, setSelling] = useState(false);
  useEffect(() => { setName(null); setSelling(false); }, [pet.id]);
  const xp = pet.xp_next ? Math.min(100, (pet.xp / pet.xp_next) * 100) : 100;
  const canEvolve = pet.evolve && pet.level >= pet.evolve.level;
  const only = data.pets.length <= 1;
  return (
    <div className={`card pz-info r-${pet.rarity}`}>
      <div className="pz-name">
        {name === null ? (
          <>
            <h2>{pet.name}</h2>
            <button className="link-btn" onClick={() => setName(pet.nickname || "")}>Renombrar</button>
          </>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); act("rename", { pet: pet.id, name }, null, "Nombre guardado.").then(() => setName(null)); }}>
            <input value={name} maxLength={24} autoFocus placeholder={pet.species} onChange={(e) => setName(e.target.value)} />
            <button disabled={busy}>Guardar</button>
            <button type="button" className="link-btn" onClick={() => setName(null)}>Cancelar</button>
          </form>
        )}
      </div>
      <p className="muted small">{pet.nickname ? `${pet.species} · ` : ""}{RARITY[pet.rarity]} · {pet.archetype}</p>
      {pet.description && <p className="pz-desc">{pet.description}</p>}
      <div className="pz-level">
        <span>Nivel <b>{pet.level}</b><small className="muted"> / {pet.max_level}</small></span>
        <span className="muted small">{formatNumber(pet.xp)} / {formatNumber(pet.xp_next)} XP</span>
      </div>
      <div className="bar"><div style={{ transform: `scaleX(${xp / 100})` }} /></div>
      {pet.perk && <p className="pz-perk">✦ {pet.perk}{pet.active ? "" : <span className="muted"> (solo la activa)</span>}</p>}

      <div className="pz-buttons">
        {pet.active ? <span className="pz-active">★ Es tu mascota activa</span>
          : <button disabled={busy} onClick={() => act("active", { pet: pet.id }, null, `${pet.name} es ahora tu mascota activa.`)}>Hacer activa</button>}
        {pet.active && pet.earner && <button className="ghost" disabled={busy} onClick={() => act("collect", {}, null, (d) => `Cobraste ${formatNumber(d.paid)}.`)}>Cobrar ganancias</button>}
      </div>

      {pet.evolve && (
        <div className="pz-evolve">
          <img className="pz-img px" src={pet.evolve.art} alt="" />
          <div>
            <b>Evoluciona a {pet.evolve.name}</b>
            <span className="muted small">{canEvolve ? "¡Ya puede!" : `Al nivel ${pet.evolve.level}`}</span>
          </div>
          <button disabled={busy || !canEvolve} onClick={() => act("evolve", { pet: pet.id }, null, (d) => `¡${d.from} evolucionó a ${d.to}!`)}>
            <Money value={pet.evolve.price} currency={data.currency} />
          </button>
        </div>
      )}

      <div className="pz-sell">
        {!selling ? (
          <button className="link-btn" disabled={only} title={only ? "Es la única que tienes" : ""} onClick={() => setSelling(true)}>Vender a LOJI…</button>
        ) : (
          <div className="pz-confirm" role="alertdialog" aria-label="Vender mascota">
            <p>¿Vender a <b>{pet.name}</b> por <Money value={pet.sell} currency={data.currency} />? No se puede deshacer.{pet.active && " Antes elige otra como activa."}</p>
            <button className="danger" disabled={busy || pet.active} onClick={() => act("sell", { pet: pet.id }, null, (d) => `Vendiste a ${pet.name} por ${formatNumber(d.paid)}.`)}>Vender</button>
            <button className="link-btn" onClick={() => setSelling(false)}>Mejor no</button>
          </div>
        )}
      </div>
    </div>
  );
}

function Cards({ data, busy, act, notice }) {
  return (
    <div className="pz-cards">
      <p className="muted pz-intro">
        Cuando te sale en el gacha una mascota que ya tienes, te llega su <b>carta</b>. Dásela a tu mascota (+{formatNumber(data.card_xp)} XP cada una) o véndesela a LOJI.
      </p>
      {notice && <p className={`pz-notice${notice.ok ? "" : " bad"}`} role="status">{notice.text}</p>}
      {!data.cards.length ? (
        <div className="pz-empty card"><p>No tienes cartas repetidas. Salen cuando repites mascota en el <Link to="/gacha">Gacha</Link>.</p></div>
      ) : (
        <ul className="pz-card-grid">
          {data.cards.map((c) => (
            <li key={c.species_id} className={`pz-pcard r-${c.rarity}`}>
              <span className="pz-count">×{c.count}</span>
              <img className={`pz-img ${c.pixel ? "px" : ""}`} src={c.art} alt="" />
              <b>{c.name}</b>
              <span className="muted small">{RARITY[c.rarity]} · se vende por <Money value={c.price} currency={data.currency} /></span>
              <div className="pz-card-actions">
                <button disabled={busy || !c.owned} title={c.owned ? "" : "No tienes esta mascota"}
                  onClick={() => act("cards-use", { species: c.species_id, count: 1 }, null, (d) => `+${formatNumber(d.gained)} XP para tu ${c.name}.${d.level_up ? ` ¡Nivel ${d.level}!` : ""}`)}>Dársela</button>
                {c.owned && c.count > 1 && <button className="ghost" disabled={busy}
                  onClick={() => act("cards-use", { species: c.species_id, count: c.count }, null, (d) => `+${formatNumber(d.gained)} XP para tu ${c.name}.${d.level_up ? ` ¡Nivel ${d.level}!` : ""}`)}>Todas</button>}
                <button className="ghost" disabled={busy}
                  onClick={() => act("cards-sell", { species: c.species_id, count: 1 }, null, (d) => `Vendiste una carta por ${formatNumber(d.paid)}.`)}>Vender 1</button>
                {c.count > 1 && <button className="ghost" disabled={busy}
                  onClick={() => act("cards-sell", { species: c.species_id, count: c.count }, null, (d) => `Vendiste ${c.count} cartas por ${formatNumber(d.paid)}.`)}>Vender todas</button>}
              </div>
              {!c.owned && <span className="muted small">No tienes esta mascota: solo se puede vender.</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
