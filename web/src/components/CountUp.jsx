import { useEffect, useRef } from "react";
import gsap from "gsap";
import { formatNumber } from "../api.js";
import { reduceMotion } from "../casino.js";

// A number that counts up to its value when it appears (used for winnings).
export default function CountUp({ value, duration = 0.9 }) {
  const el = useRef(null);
  useEffect(() => {
    if (!el.current) return;
    if (reduceMotion() || value <= 0) {
      el.current.textContent = formatNumber(value);
      return;
    }
    const o = { n: 0 };
    const t = gsap.to(o, { n: value, duration, ease: "power2.out", onUpdate: () => el.current && (el.current.textContent = formatNumber(Math.round(o.n))) });
    return () => t.kill();
  }, [value, duration]);
  return <span ref={el} className="num">{formatNumber(value)}</span>;
}
