import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { MOODS } from "./guides.js";
import { sfx } from "../sound.js";
import "./guide.css";

// Xiao Yue (小月) at the bottom left, talking in a bubble, ringing what she talks about.
// steps: [{text, mood, target}] (components/guides.js). onDone(skipped) when it ends.
export default function Guide({ steps, onDone }) {
  const [i, setI] = useState(0);
  const [shown, setShown] = useState(0);
  const [ring, setRing] = useState(null);
  const next = useRef(null);
  const step = steps[i];
  const text = step.text;
  const typing = shown < text.length;
  const last = i === steps.length - 1;

  // the portraits load before she needs them, so her face doesn't blink when it changes
  useEffect(() => { MOODS.forEach((m) => { new Image().src = `/npc/xiaoyue/${m}.webp`; }); }, []);

  // the text writes itself, letter by letter (all at once if you'd rather have less motion)
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) { setShown(text.length); return; }
    setShown(0);
    const t = setInterval(() => setShown((n) => (n >= text.length ? (clearInterval(t), n) : n + 1)), 18);
    return () => clearInterval(t);
  }, [text]);

  // a ring around what she's pointing at, following it if the page moves
  useLayoutEffect(() => {
    let raf, el = null, tries = 0;
    const find = () => step.target && [...document.querySelectorAll(step.target)].find((e) => e.getClientRects().length);
    const place = () => {
      if (!el) {
        el = find(); // the page may still be loading what she points at
        if (el) {
          // bring it into view above her bubble (the bars on top and at the bottom never move, so they stay as they are)
          const r0 = el.getBoundingClientRect();
          const room = document.querySelector(".guide-bubble")?.getBoundingClientRect().top ?? window.innerHeight;
          if (!el.closest("nav.side, header.top") && (r0.top < 70 || r0.bottom > room - 12)) {
            window.scrollBy({ top: r0.top - 80, behavior: "smooth" });
          }
        } else {
          setRing(null);
          if (!step.target || ++tries > 180) return;
          raf = requestAnimationFrame(place);
          return;
        }
      }
      const r = el.getBoundingClientRect();
      setRing((o) => (o && o.x === r.left && o.y === r.top && o.w === r.width && o.h === r.height ? o : { x: r.left, y: r.top, w: r.width, h: r.height }));
      raf = requestAnimationFrame(place);
    };
    place();
    return () => cancelAnimationFrame(raf);
  }, [step.target, i]);

  useEffect(() => { next.current?.focus({ preventScroll: true }); }, [i]);

  const forward = () => {
    if (typing) { setShown(text.length); return; }
    sfx.click();
    if (last) onDone(false); else setI(i + 1);
  };

  useEffect(() => {
    const key = (e) => {
      if (e.key === "Escape") onDone(true);
      else if (e.key === "ArrowRight") forward();
      else if (e.key === "ArrowLeft" && i > 0) setI(i - 1);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });

  const pad = 8;
  return (
    <div className="guide" role="dialog" aria-modal="false" aria-label="Guía de Xiao Yue">
      {ring ? (
        <div className="guide-ring" style={{ left: ring.x - pad, top: ring.y - pad, width: ring.w + pad * 2, height: ring.h + pad * 2 }} />
      ) : (
        <div className="guide-dim" />
      )}
      <img key={step.mood} className="guide-girl" src={`/npc/xiaoyue/${step.mood || "sonrisa"}.webp`} alt="" />
      <div className="guide-bubble" onClick={(e) => { if (e.target === e.currentTarget || e.target.tagName === "P") forward(); }}>
        <span className="guide-name">Xiao Yue <span lang="zh">小月</span></span>
        <p aria-live="polite">
          <span>{text.slice(0, shown)}</span>
          <span className="guide-rest" aria-hidden="true">{text.slice(shown)}</span>
        </p>
        <div className="guide-bar">
          <button className="guide-skip" onClick={() => onDone(true)}>{last ? "Cerrar" : "Saltar"}</button>
          <span className="guide-count">{i + 1} / {steps.length}</span>
          {i > 0 && <button className="guide-back" onClick={() => setI(i - 1)} aria-label="Atrás">‹</button>}
          <button ref={next} className="guide-next" onClick={forward}>{last ? "¡Entendido!" : "Siguiente ›"}</button>
        </div>
      </div>
    </div>
  );
}
