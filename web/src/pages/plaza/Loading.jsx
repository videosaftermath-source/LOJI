import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import "./loading.css";

// The Plaza's loading screens, over the whole window:
// - PlazaLoader, while the Plaza opens: the square at night behind the name, «Sótano Social Plaza.», and a bar that
//   follows what's really loading (you, the map, the live room).
// - SceneLoader, going through a door (the Casa de té, the ramen stall, the mine, a minigame) or back out: a cook
//   kneading dough (pixel art, core/city/loading_art.py) on blue light, and a bar.
// Both stay a moment at least, so they don't flash, and fade out.

const PLAZA_MIN = 1600; // ms
const SCENE_MIN = 1200;
const FADE = 450;

const PLAZA_STEPS = ["Encendiendo los faroles…", "Abriendo las tiendas…", "Saludando a los vecinos…", "¡Listo!"];

const TIPS = [
  "Toca el suelo para caminar; toca una puerta para entrar.",
  "En la Casa de té, Xiao Yue sirve tés que llevas en la mano.",
  "Con las reacciones saludas a quien tengas cerca.",
  "En el muelle se puede pescar: ponte al final y lanza.",
  "Las vías del Sótano: inclínate en las curvas y agáchate bajo las vigas.",
  "En Atrapabolsas, con cinco sacos encima, esquiva el sexto.",
];

// steps: how many of the three things have loaded (0..3); ready: everything's here
export function PlazaLoader({ steps, ready, onDone }) {
  const [gone, setGone] = useState(false);
  const t0 = useRef(performance.now());
  useEffect(() => {
    if (!ready) return;
    const wait = Math.max(0, PLAZA_MIN - (performance.now() - t0.current));
    const a = setTimeout(() => setGone(true), wait);
    const b = setTimeout(() => onDone?.(), wait + FADE);
    return () => { clearTimeout(a); clearTimeout(b); };
  }, [ready]);
  const k = ready ? 1 : Math.min(0.92, 0.08 + steps * 0.28);
  // straight on the page (a portal): over the top bar, the menu and the guide, whatever layer the Plaza is in
  return createPortal(
    <div className={`ld ld-plaza${gone ? " out" : ""}`} role="status" aria-live="polite">
      <div className="ld-bg" aria-hidden="true" />
      <div className="ld-lanterns" aria-hidden="true">{Array.from({ length: 9 }, (_, i) => <i key={i} style={{ "--i": i }} />)}</div>
      <div className="ld-title">
        <span className="ld-eyebrow">Bienvenido al</span>
        <h1>Sótano Social <em>Plaza.</em></h1>
        <p>La calle de los faroles, las tiendas y la gente del servidor.</p>
      </div>
      <div className="ld-foot">
        <div className="ld-bar"><b style={{ width: `${k * 100}%` }} /></div>
        <span className="ld-step">{PLAZA_STEPS[ready ? 3 : Math.min(2, steps)]}</span>
      </div>
    </div>,
    document.body,
  );
}

// label: where you're going («la Casa de té»); ready: its map is here (a minigame is ready at once)
export function SceneLoader({ label, ready, onDone }) {
  const [gone, setGone] = useState(false);
  const [k, setK] = useState(0);
  const t0 = useRef(performance.now());
  const tip = useRef(TIPS[Math.floor(Math.random() * TIPS.length)]);
  // the bar runs up to 90 % in the minimum time, and to the end once it's ready
  useEffect(() => {
    let raf;
    const tick = () => {
      const p = Math.min(1, (performance.now() - t0.current) / SCENE_MIN);
      setK((v) => Math.max(v, p * 0.9));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);
  useEffect(() => {
    if (!ready) return;
    const wait = Math.max(0, SCENE_MIN - (performance.now() - t0.current));
    const a = setTimeout(() => { setK(1); setGone(true); }, wait);
    const b = setTimeout(() => onDone?.(), wait + FADE);
    return () => { clearTimeout(a); clearTimeout(b); };
  }, [ready]);
  return createPortal(
    <div className={`ld ld-scene${gone ? " out" : ""}`} role="status" aria-live="polite">
      <div className="ld-rings" aria-hidden="true" />
      <div className="ld-cook" aria-hidden="true" />
      <div className="ld-scene-foot">
        <span className="ld-where">Entrando en <b>{label}</b>…</span>
        <div className="ld-bar ld-bar-blue">
          <span className="ld-spin" aria-hidden="true">↻</span>
          <b style={{ width: `${k * 100}%` }} />
        </div>
        <small className="ld-tip">{tip.current}</small>
      </div>
    </div>,
    document.body,
  );
}

// The start screen of a minigame (the ramen stall, Atrapabolsas, the mine): its poster (public/plaza/portadas) on red
// light, under SceneLoader, which fades away on top of it. The poster has its buttons drawn on it; real buttons go
// exactly over them (spots: [label, [x, y, w, h] in % of the poster, onClick]). Under it: how to play, your marks,
// going back and the week's top three.
export function GameStart({ title, poster, spots, how, note, endless, left, stats, ranking, unit, me, busy, onBack, back, rules: open = false, onRules }) {
  const [own, setOwn] = useState(false);
  const rules = onRules ? open : own;
  const toggle = onRules || (() => setOwn((v) => !v));
  const top = (ranking || []).slice(0, 3);
  return createPortal(
    <div className="ld ld-scene gs" role="dialog" aria-modal="true" aria-label={title}>
      <div className="ld-rings" aria-hidden="true" />
      <div className="gs-wrap">
        <div className="gs-poster">
          <img src={poster} alt={title} draggable="false" />
          {spots.map(([label, [x, y, w, h], on]) => (
            <button key={label} type="button" className="gs-spot" aria-label={label} disabled={busy && label !== "Instrucciones"} onClick={on}
              style={{ left: `${x}%`, top: `${y}%`, width: `${w}%`, height: `${h}%` }} />
          ))}
        </div>
        {/* on a phone the poster's buttons are small for a finger: the same ones, big, under it */}
        <div className="gs-big">
          {spots.map(([label, , on], i) => (
            <button key={label} type="button" className={i === 1 && label !== "Instrucciones" ? "gs-red" : "gs-cream"}
              disabled={busy && label !== "Instrucciones"} onClick={on}>{label.toUpperCase()}</button>
          ))}
        </div>
        <div className="gs-under">
          {stats && <div className="gs-stats">{stats.map(([v, l]) => <span key={l}><b>{v}</b>{l}</span>)}</div>}
          {left && <small className="gs-left">{left}</small>}
          <div className="gs-links">
            {!spots.some(([l]) => l === "Instrucciones") && (
              <button type="button" className="gs-link" onClick={toggle} aria-expanded={rules}>{rules ? "Ocultar instrucciones" : "Cómo se juega"}</button>
            )}
            <button type="button" className="gs-link" onClick={onBack}>← {back}</button>
          </div>
          {rules && (
            <div className="gs-rules">
              <ul>{how.map((h, i) => <li key={i}>{h}</li>)}</ul>
              {note && <p>{note}</p>}
              {endless && <p><b>Modo infinito:</b> {endless}</p>}
            </div>
          )}
          {ranking && (
            <div className="gs-top">
              <b>Top de la semana{endless ? " · infinito" : ""}</b>
              {top.length ? (
                <ol>{top.map((r, i) => (
                  <li key={r.id} className={me && String(r.id) === String(me.id) ? "me" : ""}>
                    <span>{["🥇", "🥈", "🥉"][i]}</span><span className="gs-name">{r.name}</span><b>{r.score.toLocaleString("es-ES")} {unit}</b>
                  </li>))}
                </ol>
              ) : <small>Nadie todavía esta semana. ¡Sé el primero!</small>}
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}
