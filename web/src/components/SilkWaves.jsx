import { useEffect, useRef } from "react";
import { reduceMotion } from "../casino.js";

// Thin threads of gold and red that drift like silk behind the staff hero. One canvas, paused off-screen.
export default function SilkWaves({ lines = 7, className = "" }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const still = reduceMotion();
    let w = 0, h = 0, raf = 0, visible = true, t0 = performance.now();

    const size = () => {
      const dpr = Math.min(2, devicePixelRatio || 1);
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const draw = (now) => {
      const t = (now - t0) / 1000;
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < lines; i++) {
        const k = i / (lines - 1);
        const g = ctx.createLinearGradient(0, 0, w, 0);
        const a = 0.26 + 0.34 * Math.sin(Math.PI * k);
        g.addColorStop(0, "rgba(242,193,78,0)");
        g.addColorStop(0.3, `rgba(242,193,78,${a})`);
        g.addColorStop(0.72, `rgba(224,36,47,${a * 0.9})`);
        g.addColorStop(1, "rgba(224,36,47,0)");
        ctx.strokeStyle = g;
        ctx.lineWidth = i === Math.floor(lines / 2) ? 1.4 : 1;
        ctx.beginPath();
        const base = h * (0.36 + k * 0.3);
        for (let x = 0; x <= w; x += 6) {
          const u = x / w;
          const y = base
            + Math.sin(u * 5.2 + t * 0.32 + i * 0.55) * h * 0.06
            + Math.sin(u * 11.0 - t * 0.21 + i * 1.3) * h * 0.018 * (1 + k);
          x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      if (!still && visible) raf = requestAnimationFrame(draw);
    };

    size();
    draw(t0 + 4000);
    const ro = new ResizeObserver(() => { size(); if (still) draw(t0 + 4000); });
    ro.observe(canvas);
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible && !still) raf = requestAnimationFrame(draw);
    });
    io.observe(canvas);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); };
  }, [lines]);
  return <canvas ref={ref} className={className} aria-hidden="true" />;
}
