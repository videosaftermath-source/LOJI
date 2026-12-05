// Visual effects: coin rain + confetti for wins, and falling sakura petals in the background.
import { reduceMotion } from "./casino.js";

const RED = "#e0242f", GOLD = "#f2c14e";

// A full-screen canvas that draws `count` particles falling with gravity, then removes itself.
export function celebrate(kind = "win") {
  if (reduceMotion()) return;
  const canvas = document.createElement("canvas");
  canvas.className = "fx-canvas";
  document.body.appendChild(canvas);
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const W = (canvas.width = innerWidth * dpr), H = (canvas.height = innerHeight * dpr);
  const c = canvas.getContext("2d");
  const big = kind === "jackpot";
  const parts = Array.from({ length: big ? 140 : 60 }, (_, i) => {
    const coin = i % (big ? 2 : 3) === 0;
    return {
      coin,
      x: W * (0.2 + Math.random() * 0.6),
      y: H * (big ? 0.35 : 0.45),
      vx: (Math.random() - 0.5) * 14 * dpr,
      vy: -(8 + Math.random() * (big ? 16 : 11)) * dpr,
      r: (coin ? 7 + Math.random() * 5 : 4 + Math.random() * 4) * dpr,
      spin: Math.random() * Math.PI * 2,
      vs: (Math.random() - 0.5) * 0.4,
      color: Math.random() < 0.5 ? RED : GOLD,
    };
  });
  const g = 0.38 * dpr;
  let frame = 0;
  const end = big ? 210 : 140;
  const tick = () => {
    c.clearRect(0, 0, W, H);
    const fade = Math.min(1, (end - frame) / 30);
    for (const p of parts) {
      p.vy += g;
      p.vx *= 0.99;
      p.x += p.vx;
      p.y += p.vy;
      p.spin += p.vs;
      c.save();
      c.globalAlpha = fade;
      c.translate(p.x, p.y);
      if (p.coin) {
        // a coin seen turning: an ellipse whose width follows the spin
        c.scale(Math.abs(Math.cos(p.spin)) * 0.8 + 0.2, 1);
        const grd = c.createRadialGradient(-p.r * 0.3, -p.r * 0.3, 1, 0, 0, p.r);
        grd.addColorStop(0, "#fff1b0");
        grd.addColorStop(0.5, GOLD);
        grd.addColorStop(1, "#a8700e");
        c.fillStyle = grd;
        c.beginPath();
        c.arc(0, 0, p.r, 0, Math.PI * 2);
        c.fill();
      } else {
        c.rotate(p.spin);
        c.fillStyle = p.color;
        c.fillRect(-p.r, -p.r * 0.4, p.r * 2, p.r * 0.8);
      }
      c.restore();
    }
    if (++frame < end) requestAnimationFrame(tick);
    else canvas.remove();
  };
  requestAnimationFrame(tick);
}

// Sakura petals drifting down behind the content. Returns a stop function.
export function startPetals(canvas, count = 16) {
  if (reduceMotion()) return () => {};
  const c = canvas.getContext("2d");
  let W, H, dpr, raf, running = true;
  const resize = () => {
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    W = canvas.width = innerWidth * dpr;
    H = canvas.height = innerHeight * dpr;
  };
  resize();
  const make = (top) => ({
    x: Math.random() * W,
    y: top ? -20 : Math.random() * H,
    s: (5 + Math.random() * 6) * dpr,
    vy: (0.25 + Math.random() * 0.45) * dpr,
    vx: (0.1 + Math.random() * 0.35) * dpr,
    a: Math.random() * Math.PI * 2,
    va: 0.005 + Math.random() * 0.015,
    sway: Math.random() * Math.PI * 2,
    o: 0.25 + Math.random() * 0.35,
  });
  const petals = Array.from({ length: count }, () => make(false));
  const draw = (p) => {
    c.save();
    c.translate(p.x, p.y);
    c.rotate(p.a);
    c.scale(1, Math.abs(Math.sin(p.a * 1.7)) * 0.6 + 0.4);
    c.globalAlpha = p.o;
    c.fillStyle = "#f6a5c0";
    c.beginPath();
    c.moveTo(0, -p.s);
    c.bezierCurveTo(p.s, -p.s * 0.6, p.s * 0.8, p.s * 0.6, 0, p.s);
    c.bezierCurveTo(-p.s * 0.8, p.s * 0.6, -p.s, -p.s * 0.6, 0, -p.s);
    c.fill();
    c.restore();
  };
  const tick = () => {
    if (!running) return;
    c.clearRect(0, 0, W, H);
    for (let i = 0; i < petals.length; i++) {
      const p = petals[i];
      p.sway += 0.01;
      p.x += p.vx + Math.sin(p.sway) * 0.3 * dpr;
      p.y += p.vy;
      p.a += p.va;
      if (p.y > H + 20 || p.x > W + 20) petals[i] = make(true);
      draw(p);
    }
    raf = requestAnimationFrame(tick);
  };
  const vis = () => {
    cancelAnimationFrame(raf);
    if (!document.hidden && running) raf = requestAnimationFrame(tick);
  };
  addEventListener("resize", resize);
  document.addEventListener("visibilitychange", vis);
  raf = requestAnimationFrame(tick);
  return () => {
    running = false;
    cancelAnimationFrame(raf);
    removeEventListener("resize", resize);
    document.removeEventListener("visibilitychange", vis);
  };
}

// Sound and confetti for how a round ended.
import { resultSound } from "./sound.js";
export function reward(tone) {
  resultSound(tone);
  if (tone === "win" || tone === "jackpot") celebrate(tone);
}
