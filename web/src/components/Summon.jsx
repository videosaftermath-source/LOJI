import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import gsap from "gsap";
import { reduceMotion } from "../casino.js";
import { sfx } from "../sound.js";
import { celebrate } from "../effects.js";
import PrizeCard, { RARITY_ORDER } from "./PrizeCard.jsx";
import LightRays from "./bits/LightRays.jsx";

const LANTERN = "https://cdn.jsdelivr.net/gh/microsoft/fluentui-emoji@1ffb34c752ecf5d402f04cfb4b392c77f57c54bc/assets/Red%20paper%20lantern/3D/red_paper_lantern_3d.png";
const GLOW = { common: "#c9b8b4", rare: "#5aa9ff", epic: "#b06cff", legendary: "#f2c14e" };
const CHARGE = 2.4; // seconds the lantern glows before it bursts

// The pull, full screen: the lantern charges with the colour of the best prize, bursts, and the cards turn over.
export default function Summon({ outcome, onClose, onAgain, againLabel, busy }) {
  const fast = reduceMotion();
  const [phase, setPhase] = useState(fast ? "reveal" : "charge"); // charge | reveal
  const [shown, setShown] = useState(fast ? outcome.results.length : 0); // cards turned over
  const root = useRef(null), lantern = useRef(null), halo = useRef(null), flash = useRef(null), grid = useRef(null);
  const best = outcome.best;
  const skip = useRef(false);

  // 1) The lantern rises, sways and glows; then a flash.
  useLayoutEffect(() => {
    if (phase !== "charge") return;
    sfx.summon(CHARGE, best);
    const tl = gsap.timeline({ onComplete: () => setPhase("reveal") });
    tl.fromTo(root.current, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power2.out" })
      .fromTo(lantern.current, { y: 120, scale: 0.6, opacity: 0 }, { y: 0, scale: 1, opacity: 1, duration: 0.8, ease: "back.out(1.4)" }, 0.1)
      .to(lantern.current, { rotation: 6, duration: 0.18, yoyo: true, repeat: 7, ease: "sine.inOut" }, 0.9)
      .fromTo(halo.current, { opacity: 0, scale: 0.4 }, { opacity: 0.55, scale: 1, duration: 0.8, ease: "power2.out" }, 0.3)
      .to(halo.current, { opacity: 1, scale: 1.8, duration: 1, ease: "power2.in" }, 1.3)
      .to(lantern.current, { scale: 1.2, duration: 1, ease: "power2.in" }, 1.3)
      .to(flash.current, { opacity: 1, duration: 0.12, ease: "power1.in" }, CHARGE - 0.1)
      .set(lantern.current, { opacity: 0 }, CHARGE);
    return () => tl.kill();
  }, [phase, best]);

  // 2) Cards deal in face down, then turn over one by one (a legendary takes a breath first).
  useLayoutEffect(() => {
    if (phase !== "reveal" || fast) return;
    gsap.to(flash.current, { opacity: 0, duration: 0.6, ease: "power2.out" });
    const cards = grid.current ? [...grid.current.children] : [];
    gsap.fromTo(cards, { y: 40, opacity: 0, scale: 0.9 }, { y: 0, opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", stagger: 0.05 });
    let i = 0, timer;
    const next = () => {
      if (skip.current || i >= outcome.results.length) return;
      const r = outcome.results[i];
      i += 1;
      setShown(i);
      const pause = r.rarity === "legendary" ? 900 : r.rarity === "epic" ? 520 : 260;
      timer = setTimeout(next, pause);
    };
    timer = setTimeout(next, 650);
    return () => clearTimeout(timer);
  }, [phase, fast, outcome]);

  // Cards that just turned over: a flip each, one sound for the best of them, confetti for a legendary.
  const turned = useRef(0);
  useEffect(() => {
    if (fast || shown <= turned.current) return;
    const cards = grid.current ? [...grid.current.children] : [];
    let top = "common";
    for (let k = turned.current; k < shown; k++) {
      const r = outcome.results[k];
      if (cards[k]) gsap.fromTo(cards[k], { rotationY: 90, scale: 1.08 }, { rotationY: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)" });
      if (RARITY_ORDER.indexOf(r.rarity) > RARITY_ORDER.indexOf(top)) top = r.rarity;
    }
    sfx.reveal(top);
    if (top === "legendary") celebrate("jackpot");
    turned.current = shown;
  }, [shown, fast, outcome]);

  const revealAll = () => {
    skip.current = true;
    setShown(outcome.results.length);
  };
  const done = shown >= outcome.results.length;

  // Escape closes once everything is shown.
  useEffect(() => {
    const key = (e) => e.key === "Escape" && done && onClose();
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [done, onClose]);

  return createPortal(
    <div className={`summon ${phase} best-${best}`} ref={root} role="dialog" aria-modal="true" aria-label="Resultado de la tirada" data-lenis-prevent>
      {!fast && (
        <div className="summon-rays" aria-hidden="true">
          <LightRays raysOrigin="top-center" raysColor={GLOW[best]} raysSpeed={1.2} lightSpread={0.9} rayLength={2.4} followMouse={false} cursorShadow={false} clickPulse={false} intensity={phase === "charge" ? 1.2 : 0.7} />
        </div>
      )}
      <div className="summon-flash" ref={flash} aria-hidden="true" />
      {phase === "charge" && (
        <div className="summon-center">
          <div ref={halo} className="halo" style={{ "--glow": GLOW[best] }} aria-hidden="true" />
          <img ref={lantern} src={LANTERN} alt="" className="lantern" draggable="false" />
        </div>
      )}
      {phase === "reveal" && (
        <div className="summon-body">
          <div className={`summon-grid n${outcome.results.length}`} ref={grid}>
            {outcome.results.map((c, i) => (
              <PrizeCard key={i} card={c} size={outcome.results.length === 1 ? "lg" : "md"} hidden={i >= shown} onClick={() => setShown((s) => Math.max(s, i + 1))} />
            ))}
          </div>
          <div className="summon-actions">
            {!done ? (
              <button className="ghost" onClick={revealAll}>Revelar todo</button>
            ) : (
              <>
                <button className="ghost" onClick={onClose}>Cerrar</button>
                <button className="play" onClick={onAgain} disabled={busy}>{againLabel}</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>,
    document.body
  );
}
