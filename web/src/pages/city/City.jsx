import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api, formatNumber } from "../../api.js";
import Money from "../../components/Money.jsx";
import { Balance, Price, have } from "./pay.jsx";
import { useNight } from "./daylight.js";
import { BARRIO_COLORS, barrioAt, bounds, draw, iso, loadSprites, plotAt, toMap } from "./iso.js";
import "../staff/staff.css";
import "./city.css";

const ease = (t) => 1 - Math.pow(1 - t, 3);
const LANDMARK_INFO = {
  palace: ["Ciudad Prohibida del Sótano", "Al norte, la residencia del Emperador. Al sur, el Museo del servidor (pronto)."],
  council: ["Consejo Supremo", "Cinco residencias junto a los lagos, reservadas para el Consejo."],
  plaza: ["Plaza del Sótano", "La zona social: pasea con tu avatar, saluda y reacciona con los demás."],
  park: ["Parque Jingshan", "Un respiro verde al norte del palacio."],
  tower: ["Torres Jingshan", "Apartamentos y un penthouse en lo más alto de cada torre."],
};

function inRect(u, v, [x, y, w, h]) {
  return u >= x && u <= x + w && v >= y && v <= y + h;
}

function Fit(box, w, h, pad = 40) {
  const [x0, y0, x1, y1] = box;
  const s = Math.min((w - pad * 2) / (x1 - x0), (h - pad * 2) / (y1 - y0));
  return { x: (x0 + x1) / 2, y: (y0 + y1) / 2, s };
}

function Due(iso_) {
  if (!iso_) return "";
  return new Date(iso_).toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long" });
}

export default function City() {
  const { setBalance } = useMe();
  const [params] = useSearchParams();
  const [city, setCity] = useState(null);
  const [error, setError] = useState(null);
  const [focus, setFocus] = useState(null); // barrio id, or null for the whole city
  const [selected, setSelected] = useState(null); // plot id
  const [landmark, setLandmark] = useState(null);
  const [tower, setTower] = useState(null); // tower number
  const [unit, setUnit] = useState(null); // apartment id
  const [hover, setHover] = useState(null); // {kind, id, x, y}
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const canvas = useRef(null);
  const wrap = useRef(null);
  const cam = useRef({ x: 0, y: 450, s: 0.5 });
  const fly = useRef(null);
  const size = useRef({ w: 800, h: 600 });
  const drag = useRef(null);
  const state = useRef({});
  const inited = useRef(false);

  const spritesP = useRef(null);
  const [night, setNight] = useNight();
  const load = useCallback(async () => {
    try {
      spritesP.current ||= loadSprites();
      const [d, sprites] = await Promise.all([api("/city"), spritesP.current]);
      setCity({ ...d, sprites });
      setBalance?.(d.me.balance);
    } catch (e) {
      setError(e.message || "No se pudo cargar la ciudad");
    }
  }, [setBalance]);
  useEffect(() => { load(); }, [load]);

  const byId = useMemo(() => Object.fromEntries((city?.plots || []).map((p) => [p.id, p])), [city]);
  const plotsOf = useCallback((b) => (city?.plots || []).filter((p) => p.barrio === b), [city]);
  const overview = useCallback(() => {
    if (!city) return cam.current;
    const all = bounds(city.plots);
    all[1] -= 80; // the towers stand up
    return Fit(all, size.current.w, size.current.h, 24);
  }, [city]);

  const flyTo = useCallback((target) => {
    fly.current = { from: { ...cam.current }, to: target, t0: performance.now(), ms: 650 };
  }, []);

  const enter = useCallback((b) => {
    setFocus(b);
    setSelected(null);
    setLandmark(null);
    setConfirm(null);
    if (b) flyTo(Fit(bounds(plotsOf(b)), size.current.w, size.current.h, 60));
    else flyTo(overview());
  }, [flyTo, overview, plotsOf]);

  // Keep what the draw loop needs in a ref, so it doesn't restart on every state change.
  state.current = { city, focus, selected: byId[selected], hover, landmark, night };

  // Size and first camera
  useEffect(() => {
    if (!city) return;
    const resize = () => {
      if (!wrap.current || !canvas.current) return; // the map isn't on screen right now
      const r = wrap.current.getBoundingClientRect();
      size.current = { w: r.width, h: r.height };
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.current.width = Math.round(r.width * dpr);
      canvas.current.height = Math.round(r.height * dpr);
    };
    resize();
    if (!inited.current) {
      cam.current = overview();
      inited.current = true;
      const asked = city.plots.find((p) => p.id === params.get("parcela"));
      const flat = (city.units || []).find((u) => u.id === params.get("parcela"));
      if (flat) { setTower(flat.tower); setUnit(flat.id); }
      if (asked) {
        enter(asked.barrio);
        setSelected(asked.id);
      }
    }
    const ro = new ResizeObserver(resize);
    if (wrap.current) ro.observe(wrap.current);
    return () => ro.disconnect();
  }, [city, overview, !!error]); // eslint-disable-line react-hooks/exhaustive-deps

  // Draw loop
  useEffect(() => {
    if (!city) return;
    let raf;
    const frame = (now) => {
      if (!canvas.current || !size.current?.w) { raf = requestAnimationFrame(frame); return; } // not on screen right now
      const g = canvas.current.getContext("2d");
      const f = fly.current;
      if (f) {
        const t = Math.min(1, (now - f.t0) / f.ms), e = ease(t);
        cam.current = { x: f.from.x + (f.to.x - f.from.x) * e, y: f.from.y + (f.to.y - f.from.y) * e, s: f.from.s + (f.to.s - f.from.s) * e };
        if (t >= 1) fly.current = null;
      }
      const S = state.current, c = cam.current, dpr = canvas.current.width / size.current.w;
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.fillStyle = S.night ? "#0a0a14" : "#0d090a";
      g.fillRect(0, 0, canvas.current.width, canvas.current.height);
      g.setTransform(c.s * dpr, 0, 0, c.s * dpr, (size.current.w / 2 - c.x * c.s) * dpr, (size.current.h / 2 - c.y * c.s) * dpr);
      g.imageSmoothingEnabled = c.s * dpr * S.city.sprites.atlas.scale < 0.95; // crisp pixels once zoomed in
      draw(g, S.city, {
        focus: S.focus,
        hoverBarrio: S.hover?.kind === "barrio" ? S.hover.id : null,
        hoverPlot: S.hover?.kind === "plot" ? S.city.plots.find((p) => p.id === S.hover.id) : null,
        selected: S.selected,
        night: S.night,
        time: now,
      });
      // Barrio names over the whole city
      if (!S.focus && c.s < 1.4) {
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        const small = size.current.w < 640;
        g.font = `600 ${small ? 10.5 : 12.5}px Inter, system-ui, sans-serif`;
        g.textAlign = "center";
        g.textBaseline = "middle";
        for (const [b, info] of Object.entries(S.city.layout.barrios)) {
          const ps = S.city.plots.filter((p) => p.barrio === b);
          const [x0, y0, x1, y1] = bounds(ps);
          // A ring-shaped barrio (the Hutongs around the palace) has its middle on someone else's ground:
          // put the name on its plot nearest that middle instead.
          let mx = (x0 + x1) / 2, my = (y0 + y1) / 2, best = Infinity, near = null;
          for (const p of ps) {
            const [a, bb] = iso(p.x + p.size / 2, p.y + p.size / 2);
            const d = (a - mx) ** 2 + (bb - my) ** 2;
            if (d < best) { best = d; near = [a, bb]; }
          }
          if (near && best > 60 * 60) [mx, my] = near;
          const sx = (mx - c.x) * c.s + size.current.w / 2, sy = (my - c.y) * c.s + size.current.h / 2;
          const w = g.measureText(info.name).width + (small ? 12 : 20), hh = small ? 18 : 24;
          g.fillStyle = S.hover?.id === b ? "rgba(60,38,10,0.95)" : "rgba(12,8,9,0.85)";
          g.strokeStyle = S.hover?.id === b ? "#f2c14e" : "rgba(255,236,222,0.25)";
          g.beginPath(); g.roundRect(sx - w / 2, sy - hh / 2, w, hh, small ? 7 : 9); g.fill(); g.stroke();
          g.fillStyle = S.hover?.id === b ? "#ffe08a" : "#f6eee9";
          g.fillText(info.name, sx, sy + 0.5);
        }
      }
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [city]);

  const world = (e) => {
    const r = canvas.current.getBoundingClientRect(), c = cam.current;
    return [(e.clientX - r.left - size.current.w / 2) / c.s + c.x, (e.clientY - r.top - size.current.h / 2) / c.s + c.y, e.clientX - r.left, e.clientY - r.top];
  };
  const plotMode = () => focus || cam.current.s > overview().s * 1.8;

  const pick = (e) => {
    const [wx, wy, sx, sy] = world(e);
    if (plotMode()) {
      const p = plotAt(city, wx, wy);
      if (p) return { kind: "plot", id: p.id, x: sx, y: sy };
    }
    const [u, v] = toMap(wx, wy);
    for (const [i, t] of city.layout.towers.entries()) {
      const [tx, ty] = iso(t.x + 1.5, t.y + 1.5);
      if (Math.abs(wx - tx) < 16 && wy < ty + 8 && wy > ty - 100) return { kind: "tower", id: i + 1, x: sx, y: sy };
    }
    for (const k of ["palace", "council", "plaza", "park"]) if (inRect(u, v, city.layout.landmarks[k].rect)) return { kind: "landmark", id: k, x: sx, y: sy };
    const b = barrioAt(city.layout, u, v);
    return b ? { kind: "barrio", id: b, x: sx, y: sy } : null;
  };

  const onMove = (e) => {
    const d = drag.current;
    if (d) {
      const dx = e.clientX - d.x, dy = e.clientY - d.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) d.moved = true;
      if (d.moved) {
        fly.current = null;
        cam.current = { ...cam.current, x: d.cx - dx / cam.current.s, y: d.cy - dy / cam.current.s };
        setHover(null);
        return;
      }
    }
    setHover(pick(e));
  };
  const onDown = (e) => {
    drag.current = { x: e.clientX, y: e.clientY, cx: cam.current.x, cy: cam.current.y, moved: false };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  };
  const onUp = (e) => {
    const d = drag.current;
    drag.current = null;
    if (d?.moved) return;
    const h = pick(e);
    setConfirm(null);
    if (!h) return;
    if (h.kind === "barrio" && !plotMode()) return enter(h.id);
    if (h.kind === "barrio") { if (h.id !== focus) enter(h.id); return; }
    if (h.kind === "landmark") { setSelected(null); setTower(null); setLandmark(h.id); return; }
    if (h.kind === "tower") { setSelected(null); setLandmark(null); setUnit(null); setTower(h.id); return; }
    if (h.kind === "plot") {
      const p = byId[h.id];
      if (focus && p.barrio !== focus) return enter(p.barrio);
      setLandmark(null);
      setTower(null);
      setSelected(h.id);
    }
  };
  const zoom = (factor, sx, sy) => {
    const c = cam.current;
    const s = Math.max(overview().s * 0.7, Math.min(6, c.s * factor));
    const ax = sx ?? size.current.w / 2, ay = sy ?? size.current.h / 2;
    const wx = (ax - size.current.w / 2) / c.s + c.x, wy = (ay - size.current.h / 2) / c.s + c.y;
    fly.current = null;
    cam.current = { s, x: wx - (ax - size.current.w / 2) / s, y: wy - (ay - size.current.h / 2) / s };
  };
  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    const onWheel = (e) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      zoom(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  });

  const act = async (kind, plot) => {
    setBusy(true);
    setNotice(null);
    try {
      const r = await api(`/city/${kind}`, { method: "POST", body: { plot } });
      setNotice(kind === "buy" ? { ok: true, text: plot.startsWith("torre") ? `¡${r.name} es tuyo! Bienvenido a la torre.` : `¡${r.name} es tuya! Bienvenido al barrio.` } : { ok: true, text: `Vendiste la parcela. Te llegan ${formatNumber(r.refund)}.` });
      setBalance?.(r.balance);
      setConfirm(null);
      await load();
    } catch (e) {
      setNotice({ ok: false, text: e.message });
      await load();
    } finally {
      setBusy(false);
    }
  };

  if (error) return <p className="alert">{error}</p>;
  if (!city) return <div className="loading"><span className="spinner" /></div>;

  const free = city.plots.filter((p) => !p.owner).length;
  const P = byId[selected];
  const home = byId[city.me.plots.find((x) => byId[x.id])?.id];
  const U = unit && (city.units || []).find((u) => u.id === unit);
  const cursor = hover ? "pointer" : "grab";

  return (
    <div className="sx ct">
      <header className="ct-head">
        <div>
          <span className="eyebrow">La ciudad del servidor</span>
          <h1>Ciudad <em>del Sótano</em></h1>
        </div>
        <div className="ct-stats">
          <span className="sx-stat"><b>{free}</b> parcelas libres de {city.plots.length}</span>
          <Balance wallet={city.me} currency={city.currency} />
          <Link className="ct-ghost hm-enter av-link" to="/ciudad/avatar">Mi avatar</Link>
          <Link className="ct-ghost hm-enter av-link" to="/mascotas?ver=companeros">Mascotas</Link>
        </div>
      </header>
      {!city.enabled && <p className="alert">La ciudad está cerrada por ahora: puedes mirar, pero no comprar.</p>}

      <div className="ct-main">
        <div className="ct-stage" ref={wrap}>
          <canvas data-lenis-prevent
            ref={canvas}
            style={{ cursor: drag.current?.moved ? "grabbing" : cursor }}
            onPointerMove={onMove}
            onPointerDown={onDown}
            onPointerUp={onUp}
            onPointerLeave={() => { setHover(null); drag.current = null; }}
            aria-label="Mapa de la ciudad"
          />
          {hover && !drag.current?.moved && <Tip hover={hover} city={city} byId={byId} focus={focus} />}
          <div className="ct-tools">
            {focus && <button className="ct-back" onClick={() => enter(null)}>← Toda la ciudad</button>}
            <div className="ct-zoom">
              <button onClick={() => setNight((n) => !n)} aria-label={night ? "Ver de día" : "Ver de noche"} title={night ? "Ver de día" : "Ver de noche"}>{night ? "☀" : "☾"}</button>
              <button onClick={() => zoom(1.3)} aria-label="Acercar">+</button>
              <button onClick={() => zoom(1 / 1.3)} aria-label="Alejar">−</button>
            </div>
          </div>
          {!focus && !P && !landmark && !tower && <p className="ct-hint">Pasa el cursor por un barrio y haz clic para entrar · rueda para hacer zoom · arrastra para moverte</p>}
          {(P || landmark || tower || notice) && (
            <div className="ct-float">
              {notice && <p className={`ct-notice ${notice.ok ? "ok" : "bad"}`}>{notice.text}</p>}
              {P ? (
                <PlotCard p={P} city={city} confirm={confirm} setConfirm={setConfirm} busy={busy} act={act} close={() => setSelected(null)} />
              ) : U ? (
                <PlotCard p={U} city={city} confirm={confirm} setConfirm={setConfirm} busy={busy} act={act} close={() => { setUnit(null); setConfirm(null); }} />
              ) : tower ? (
                <TowerCard n={tower} city={city} pick={(id) => { setConfirm(null); setUnit(id); }} close={() => setTower(null)} />
              ) : landmark ? (
                <section className="ct-card">
                  <h2>{LANDMARK_INFO[landmark][0]}</h2>
                  <p className="ct-muted">{LANDMARK_INFO[landmark][1]}</p>
                  {landmark === "plaza" && <Link className="ct-buy hm-enter" to="/plaza">Ir a la Plaza</Link>}
                  {landmark === "palace" && <Link className="ct-buy hm-enter" to="/ciudad/casa/palacio">Entrar al Palacio</Link>}
                  {landmark === "council" && (
                    <div className="hm-row">
                      {[1, 2, 3, 4, 5].map((n) => <Link key={n} className="ct-ghost hm-enter" to={`/ciudad/casa/consejo-${n}`}>Casa {n}</Link>)}
                    </div>
                  )}
                  <button className="ct-ghost" onClick={() => setLandmark(null)}>Cerrar</button>
                </section>
              ) : null}
            </div>
          )}
        </div>

        <div className="ct-below">
          <Barrios city={city} focus={focus} enter={(b) => { enter(b); wrap.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }}
            home={home} goHome={() => { enter(home.barrio); setSelected(home.id); wrap.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }} />
          <section className="ct-card ct-rules">
            <h3>Cómo funciona</h3>
            <ul>
              <li>Una casa por persona (dos para boosters) y un apartamento en las Torres Jingshan. Los boosters pueden tener además una parcela en la Torre del Tambor.</li>
              <li>La renta es semanal y <b>gratis con {city.rules.active_messages} mensajes</b> esa semana. Si no llegas, se cobra el {city.rules.rent_percent}% del precio.</li>
              <li>{city.rules.unpaid_weeks} semanas sin poder pagar y la parcela vuelve a estar en venta.</li>
              <li>Si pierdes el rol que pide tu barrio, tienes {city.rules.grace_hours} horas para recuperarlo.</li>
              <li>Si vendes tu parcela (o tus muebles y tu ropa) te damos el {city.rules.sell_percent}% de lo que costó, menos un {city.rules.sell_tax}% de impuesto.</li>
            </ul>
          </section>
        </div>

      </div>
    </div>
  );
}

function Tip({ hover, city, byId, focus }) {
  let body;
  if (hover.kind === "barrio") {
    const b = city.layout.barrios[hover.id];
    const ps = city.plots.filter((p) => p.barrio === hover.id);
    body = <><b>{b.name}</b><span>{ps.filter((p) => !p.owner).length} libres · {focus === hover.id ? b.about : "clic para entrar"}</span></>;
  } else if (hover.kind === "tower") {
    const us = (city.units || []).filter((u) => u.tower === hover.id);
    body = <><b>Torre {hover.id}</b><span>{us.filter((u) => !u.owner).length} de {us.length} libres · clic para ver</span></>;
  } else if (hover.kind === "landmark") {
    body = <><b>{LANDMARK_INFO[hover.id][0]}</b><span>clic para ver</span></>;
  } else {
    const p = byId[hover.id];
    body = p.owner ? (
      <span className="ct-tip-owner">{p.owner.avatar && <img src={p.owner.avatar} alt="" />}<span><b>{p.owner.name}</b><span>{city.layout.barrios[p.barrio].name} #{p.n}</span></span></span>
    ) : (
      <><b>{city.layout.barrios[p.barrio].name} #{p.n}</b><span>Se vende · <Money value={p.price} currency={city.currency} /></span></>
    );
  }
  return <div className="ct-tip" style={{ left: hover.x + 14, top: hover.y + 14 }}>{body}</div>;
}

function Barrios({ city, focus, enter, home, goHome }) {
  return (
    <section className="ct-card">
      <header className="ct-barrios-head">
        <div>
          <h2>Barrios</h2>
          <p className="ct-muted">{focus ? `Estás en ${city.layout.barrios[focus].name}. Elige una parcela en el mapa.` : "Elige un barrio para entrar y ver sus parcelas."}</p>
        </div>
        {(city.me.special || []).map((h) => <Link key={h.id} className="ct-home" to={`/ciudad/casa/${h.id}`}>🏯 {h.name}</Link>)}
        {home && <button className="ct-home" onClick={goHome}>🏠 Ir a mi casa · {city.me.plots[0].name}</button>}
      </header>
      <ul className="ct-barrios">
        {Object.entries(city.layout.barrios).map(([id, b]) => {
          const ps = city.plots.filter((p) => p.barrio === id);
          const info = city.barrios[id];
          return (
            <li key={id}>
              <button className={focus === id ? "on" : ""} onClick={() => enter(focus === id ? null : id)} style={{ "--bc": BARRIO_COLORS[id] }}>
                <span className="ct-bname"><i /><b>{b.name}</b></span>
                <small>{info.locked ? "🔒 " + info.locked : b.about}</small>
                <span className="ct-num"><span><b>{ps.filter((p) => !p.owner).length}</b> libres de {ps.length}</span><Money value={info.price} currency={city.currency} /></span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function PlotCard({ p, city, confirm, setConfirm, busy, act, close }) {
  const flat = Boolean(p.tower);
  const b = flat ? { name: `Torre ${p.tower}`, kind: "apartment" } : city.layout.barrios[p.barrio], info = city.barrios[p.barrio];
  const mine = city.me.plots.find((x) => x.id === p.id);
  const homeTaken = { home: city.me.has_home, booster: city.me.has_booster, apartment: city.me.has_flat }[b.kind];
  let problem = null;
  if (!p.owner) {
    if (!city.enabled) problem = "La ciudad está cerrada por ahora.";
    else if (info.locked) problem = info.locked;
    else if (homeTaken && flat) problem = "Ya tienes apartamento. Déjalo antes de comprar otro.";
    else if (homeTaken) problem = b.kind !== "home" ? "Ya tienes tu parcela de booster." : city.me.plots.filter((x) => city.layout.barrios[x.id.split("-")[0]]?.kind === "home").length > 1 ? "Ya tienes tus 2 casas." : "Ya tienes casa. Déjala antes de comprar otra.";
    else if (have(city.me) < p.price) problem = `Te faltan ${formatNumber(p.price - have(city.me))}.`;
  }
  return (
    <section className="ct-card ct-plot" style={{ "--bc": BARRIO_COLORS[p.barrio] }}>
      <header>
        <span className="ct-chip">{b.name}</span>
        <button className="ct-x" onClick={close} aria-label="Cerrar">×</button>
      </header>
      <h2>{flat ? p.name : <>{b.name} <em>#{p.n}</em></>}</h2>
      {p.owner ? (
        <div className="ct-owner">
          {p.owner.avatar && <img src={p.owner.avatar} alt="" />}
          <span><small>{mine ? (flat ? "Tu apartamento" : "Tu casa") : "Aquí vive"}</small><b>{p.owner.name}</b></span>
        </div>
      ) : null}
      {p.owner ? (
        <Link className={mine ? "ct-buy hm-enter" : "ct-ghost hm-enter"} to={`/ciudad/casa/${p.id}`}>{mine ? (flat ? "Entrar en mi apartamento" : "Entrar en mi casa") : (flat ? "Visitar" : "Visitar la casa")}</Link>
      ) : (
        <dl className="ct-facts">
          <div><dt>Precio</dt><dd><Price value={p.price} currency={city.currency} /></dd></div>
          <div><dt>Renta con menos de {city.rules.active_messages} mensajes</dt><dd><Money value={info.rent} currency={city.currency} /> / semana</dd></div>
        </dl>
      )}
      {mine && (
        <>
          <p className="ct-muted">
            Próxima renta: {Due(mine.rent_due)}. Llevas <b>{formatNumber(Math.min(mine.messages, city.rules.active_messages))} de {city.rules.active_messages}</b> mensajes
            {mine.messages >= city.rules.active_messages ? ": esta semana no pagas." : " para no pagarla."}
            {mine.unpaid > 0 && <b className="ct-warn"> Tienes {mine.unpaid} semana sin pagar.</b>}
            {mine.lost_at && <b className="ct-warn"> Perdiste el rol de este barrio: recupéralo pronto o perderás la parcela.</b>}
          </p>
          {confirm === "leave" ? (
            <div className="ct-confirm">
              <p>¿Seguro? Te llegan <Price value={mine.refund} currency={city.currency} /> (el {city.rules.sell_percent}% de lo que costó, con mejoras, menos un {city.rules.sell_tax}% de impuesto). Tus muebles pasan a «Guardado» y {flat ? "el apartamento" : "la parcela"} queda en venta.</p>
              <button className="ct-danger" disabled={busy} onClick={() => act("leave", p.id)}>{flat ? "Sí, venderlo" : "Sí, vender la parcela"}</button>
              <button className="ct-ghost" onClick={() => setConfirm(null)}>Cancelar</button>
            </div>
          ) : (
            <button className="ct-ghost" onClick={() => setConfirm("leave")}>{flat ? "Vender apartamento" : "Vender parcela"}</button>
          )}
        </>
      )}
      {!p.owner && (problem ? (
        <p className="ct-lock">{problem}</p>
      ) : confirm === "buy" ? (
        <div className="ct-confirm">
          <p>Vas a pagar <Price value={p.price} currency={city.currency} />. Te quedarán {formatNumber(have(city.me) - p.price)}.</p>
          <button className="ct-buy" disabled={busy} onClick={() => act("buy", p.id)}>{busy ? "Comprando…" : "Confirmar compra"}</button>
          <button className="ct-ghost" onClick={() => setConfirm(null)}>Cancelar</button>
        </div>
      ) : (
        <button className="ct-buy" onClick={() => setConfirm("buy")}>Comprar por <Price value={p.price} currency={city.currency} /></button>
      ))}
    </section>
  );
}

function TowerCard({ n, city, pick, close }) {
  const us = (city.units || []).filter((u) => u.tower === n).sort((a, b) => b.n - a.n);
  return (
    <section className="ct-card ct-plot ct-tower" style={{ "--bc": BARRIO_COLORS.torres }}>
      <header>
        <span className="ct-chip">Torres Jingshan</span>
        <button className="ct-x" onClick={close} aria-label="Cerrar">×</button>
      </header>
      <h2>Torre {n}</h2>
      <p className="ct-muted">{us.length ? "Un apartamento por persona. Elige uno para verlo." : "Los apartamentos abren muy pronto."}</p>
      <ul className="ct-units">
        {us.map((u) => (
          <li key={u.id}>
            <button className={`ct-unit${u.barrio === "penthouses" ? " top" : ""}${u.mine ? " mine" : ""}`} onClick={() => pick(u.id)}>
              <span className="ct-unit-n">{u.barrio === "penthouses" ? "Penthouse" : `Apto ${u.n}`}</span>
              {u.owner ? (
                <span className="ct-unit-who">{u.owner.avatar && <img src={u.owner.avatar} alt="" />}{u.mine ? "Tú" : u.owner.name}</span>
              ) : (
                <span className="ct-unit-free">Libre · <Money value={u.price} currency={city.currency} /></span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
