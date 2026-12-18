// El Arbolito: the scene, drawn on a small canvas that the page scales up (image-rendering: pixelated).
// The tree, its skirt colours, the twinkling lights, the ornaments and the stars are a kit an artist friend of LOJI
// made for us (./kit). The gift boxes are drawn here, pixel by pixel, to match it: the same muted colours, soft
// shading lit from the top left and an outline in a darker shade of each colour, never black.
import treeRojo from "./kit/tree-rojo.png";
import treeVerde from "./kit/tree-verde.png";
import treeMarino from "./kit/tree-marino.png";
import treeTurquesa from "./kit/tree-turquesa.png";
import treeAmbar from "./kit/tree-ambar.png";
import treeMorado from "./kit/tree-morado.png";
import treeAmarillo from "./kit/tree-amarillo.png";
import treeCiruela from "./kit/tree-ciruela.png";
import treeBlanco from "./kit/tree-blanco.png";
import treeGris from "./kit/tree-gris.png";
import lightsUrl from "./kit/lights.png";
import starsUrl from "./kit/stars.png";
import balls1 from "./kit/balls1.png";
import balls2 from "./kit/balls2.png";
import balls3 from "./kit/balls3.png";
import balls4 from "./kit/balls4.png";
import balls5 from "./kit/balls5.png";
import balls6 from "./kit/balls6.png";
import balls7 from "./kit/balls7.png";
import balls8 from "./kit/balls8.png";
import twigsUrl from "./kit/twigs.png";

export const W = 256;
export const H = 284;
const OY = 10; // where the 256x256 tree sprite starts
const TREES = { rojo: treeRojo, verde: treeVerde, marino: treeMarino, turquesa: treeTurquesa, ambar: treeAmbar, morado: treeMorado,
  amarillo: treeAmarillo, ciruela: treeCiruela, blanco: treeBlanco, gris: treeGris };
const STARS = { dorada: 0, plata: 1, roja: 2, rosa: 3 }; // 32x30 cells in stars.png
const LIGHT_W = 144, LIGHT_H = 192, LIGHT_FRAMES = 14, LIGHT_X = 48, LIGHT_Y = 16; // lights.png fits the tree at (48, 16)

// the ornament sets: [image, [x, y] of each ornament, width, height]
const grid = (xs, ys) => ys.flatMap((y) => xs.map((x) => [x, y]));
const ROUND12 = [[17, 0], [49, 0], [81, 0], [1, 16], [33, 16], [65, 16], [17, 32], [49, 32], [81, 32], [1, 48], [33, 48], [65, 48]];
const SETS = {
  lisas: [balls1, ROUND12, 16, 16],
  rayas: [balls2, ROUND12, 16, 16],
  nordicas: [balls3, [[0, 15], [32, 15], [64, 15], [16, 31], [48, 31], [80, 31], [0, 47], [32, 47], [64, 47]], 16, 16],
  zigzag: [balls4, [[0, 16], [32, 16], [64, 16], [16, 32], [48, 32], [80, 32], [0, 48], [32, 48], [64, 48]], 16, 16],
  cruces: [balls5, [[0, 16], [32, 16], [64, 16], [16, 32], [48, 32], [80, 32]], 16, 16],
  gotas: [balls6, grid([2, 18, 34, 50, 66, 82], [16, 32, 48]), 12, 15],
  estrellas: [balls7, grid([16, 32, 48, 64, 80], [16, 32]), 15, 16],
  mini: [balls8, grid([1, 9, 17, 25, 33, 41], [0, 8]), 7, 7],
  ramitas: [twigsUrl, [[1, 2], [17, 2], [1, 18], [17, 18]], 13, 12],
};
const MIX = ["lisas", "rayas", "nordicas", "zigzag", "cruces", "gotas", "estrellas"];
// where ornaments hang: the centre of each one, inside the branches (worked out from the tree's own pixels)
const SPOTS = [[124, 40], [124, 63], [101, 69], [125, 86], [157, 94], [106, 99], [124, 114], [151, 120], [105, 127], [74, 128],
  [131, 136], [84, 152], [116, 154], [178, 154], [146, 158], [99, 170], [128, 174], [150, 182], [80, 184], [111, 190],
  [171, 196], [133, 198], [92, 204]];
// small berries and twigs between the big ones ("mezcla")
const SMALL = [[112, 50], [138, 76], [88, 112], [164, 138], [62, 168], [168, 172], [120, 206], [140, 102]];

// ---------------- loading ----------------

const IMAGES = new Map();
function img(url) {
  if (!IMAGES.has(url)) {
    const i = new Image();
    i.src = url;
    IMAGES.set(url, i);
  }
  return IMAGES.get(url);
}
const ready = (i) => i.complete && i.naturalWidth > 0;
const whenReady = (list) => Promise.all(list.map((i) => (ready(i) ? null : new Promise((ok) => {
  i.addEventListener("load", ok, { once: true }); i.addEventListener("error", ok, { once: true });
}))));
export function loadKit() {
  return whenReady([...Object.values(TREES), lightsUrl, starsUrl, ...Object.values(SETS).map((s) => s[0])].map(img));
}

// ---------------- helpers ----------------

export function rgb(hex) {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
const hexOf = (c) => `#${c.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("")}`;

export function hash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
const rand = (seed) => () => {
  seed = (seed + 0x6d2b79f5) >>> 0;
  let t = seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

// five shades like the kit's baubles: outline, shadow, base, light, highlight (shadows a touch cooler, lights warmer)
const RAMPS = new Map();
export function ramp(hex) {
  if (RAMPS.has(hex)) return RAMPS.get(hex);
  const base = rgb(hex);
  const mix = (t, k) => base.map((v, i) => v + (t[i] - v) * k);
  const out = [mix([6, 8, 22], 0.6), mix([6, 8, 22], 0.3), base, mix([255, 244, 214], 0.16), mix([255, 244, 214], 0.36)].map(hexOf);
  RAMPS.set(hex, out);
  return out;
}
const GOLD = ["#4a3818", "#86672e", "#b8924a", "#dcbb72", "#f3dfa4"];
const RED = ["#3a0707", "#5e0b0b", "#82181a", "#a32a2a", "#c25050"];
const LIGHT_PAPERS = new Set(["plata", "rosa", "mostaza"]);
export function ribbonFor(color) { return LIGHT_PAPERS.has(color) ? RED : GOLD; }
const accentFor = (color) => (LIGHT_PAPERS.has(color) ? "#6e1414" : "#ddd0b0");

// ---------------- gift boxes ----------------

// body and lid sizes in pixels (the kit's baubles are 16 px)
const SHAPES = {
  cubo: { bw: 20, bh: 15, lh: 5, rib: 4 },
  alta: { bw: 14, bh: 22, lh: 5, rib: 3 },
  plana: { bw: 28, bh: 8, lh: 4, rib: 4 },
  sombrerera: { bw: 22, bh: 13, lh: 6, rib: 3, round: true },
};
const shapeOf = (shape) => SHAPES[shape] || SHAPES.cubo;
const BOW = [ // a = outline, b = shadow, c = base, d = light
  ".aaa...aaa.",
  "adcca.accda",
  "adcbbabbcda",
  ".aabbcbbaa.",
];

// a paper pattern: a shade change (-2..+2) or "A" (the accent colour) for one pixel of the paper
function pattern(wrap, x, y) {
  switch (wrap) {
    case "brillante": { const d = (x + y) % 23; return d === 3 || d === 4 ? 1 : d === 5 ? 2 : 0; }
    case "rayas": return y % 3 === 0 ? -1 : 0;
    case "nordico": { const r = y % 7, m = x % 4; return (r === 2 && m === 0) || (r === 3 && (m === 1 || m === 3)) || (r === 4 && m === 2) ? "A" : r === 6 ? -1 : 0; }
    case "cruces": { const sx = (x + (Math.floor(y / 6) % 2) * 3) % 6, sy = y % 6; return (sx === 2 && sy >= 1 && sy <= 3) || (sy === 2 && sx >= 1 && sx <= 3) ? "A" : 0; }
    case "lunares": { const sx = (x + (Math.floor(y / 4) % 2) * 2) % 4; return sx === 1 && y % 4 === 1 ? 2 : 0; }
    case "escoces": { const a = x % 6 < 2, b = y % 6 < 2; return a && b ? -2 : a || b ? -1 : x % 6 === 4 || y % 6 === 4 ? 1 : 0; }
    case "copos": { const sx = (x + (Math.floor(y / 7) % 2) * 3) % 7, sy = y % 7; return sx === 3 && sy === 3 ? "A" : Math.abs(sx - 3) === 1 && Math.abs(sy - 3) === 1 ? 1 : 0; }
    default: return 0;
  }
}

class Pix {
  constructor(w, h) { this.w = w; this.h = h; this.d = new Uint8ClampedArray(w * h * 4); }
  set(x, y, hex, a = 255) {
    x = Math.round(x); y = Math.round(y);
    if (x < 0 || y < 0 || x >= this.w || y >= this.h || !hex) return;
    const [r, g, b] = rgb(hex), i = (y * this.w + x) * 4;
    if (a < 255 && this.d[i + 3]) {
      const k = a / 255;
      this.d[i] += (r - this.d[i]) * k; this.d[i + 1] += (g - this.d[i + 1]) * k; this.d[i + 2] += (b - this.d[i + 2]) * k;
      return;
    }
    this.d[i] = r; this.d[i + 1] = g; this.d[i + 2] = b; this.d[i + 3] = a;
  }
  canvas() {
    const c = document.createElement("canvas");
    c.width = this.w; c.height = this.h;
    c.getContext("2d").putImageData(new ImageData(this.d, this.w, this.h), 0, 0);
    return c;
  }
}

function paper(p, P, wrap, accent, X, Y, x, y, tone) {
  const t = pattern(wrap, x, y);
  if (t === "A") return p.set(X, Y, tone <= 1 ? hexOf(rgb(accent).map((v, i) => v * 0.7 + rgb(P[1])[i] * 0.3)) : accent);
  p.set(X, Y, P[Math.max(1, Math.min(4, tone + t))]);
}

// the box with its bottom-left corner at (ox, oy). lift: 0 shut, a number = the lid that far up, "off" = put aside
function paintBox(p, box, P, R, ox, oy, lift = 0) {
  const s = shapeOf(box.shape), { bw, bh, rib } = s, wrap = box.wrap, accent = accentFor(box.color);
  const top = oy - bh, rx = Math.floor((bw - rib) / 2), band = Math.floor(bh / 2) - 1, open = lift !== 0;
  // a round hatbox curves at the bottom corners
  const inside = (x, y) => y < 0 || (x >= 0 && x < bw && y < bh && !(s.round && ((y === bh - 1 && (x < 2 || x > bw - 3)) || (y === bh - 2 && (x < 1 || x > bw - 2)))));
  for (let y = 0; y < bh; y++) {
    for (let x = 0; x < bw; x++) {
      if (!inside(x, y)) continue;
      const X = ox + x, Y = top + y;
      const ribbon = s.round ? y >= band && y < band + 3 : x >= rx && x < rx + rib;
      const edge = !inside(x - 1, y) || !inside(x + 1, y) || !inside(x, y + 1);
      if (edge) { p.set(X, Y, ribbon && !s.round ? R[0] : P[0]); continue; }
      const side = x >= bw - 4, shade = y <= 1 && !open;
      if (ribbon) {
        const k = s.round ? y - band : x - rx;
        const rt = s.round ? [3, 2, 1][k] : k === 0 ? 3 : k === rib - 1 ? 1 : 2;
        p.set(X, Y, R[Math.max(1, rt - (side ? 1 : 0) - (shade ? 1 : 0))]);
      } else paper(p, P, wrap, accent, X, Y, x, y, shade || side ? 1 : x === 1 ? 3 : 2);
    }
  }
  if (open) { // the open box: dark inside, light coming out
    const inner = hexOf(rgb(P[0]).map((v) => v * 0.5));
    for (let x = 1; x < bw - 1; x++) { p.set(ox + x, top, P[0]); p.set(ox + x, top + 1, inner); p.set(ox + x, top + 2, inner); }
    for (let x = 2; x < bw - 2; x++) p.set(ox + x, top + 1, "#f3dfa4", x % 3 === 0 ? 210 : 120);
  }
  const lw = bw + 2;
  if (lift === "off") paintLid(p, s, P, R, wrap, accent, lw, ox - Math.round(lw * 0.7), oy - s.lh, true);
  else paintLid(p, s, P, R, wrap, accent, lw, ox - 1 + (open ? 2 : 0), top - s.lh - (lift || 0), false);
}

function paintLid(p, s, P, R, wrap, accent, lw, lx, ly, aside) {
  const { lh, rib } = s, rx = Math.floor((lw - rib) / 2);
  // soft corners; a hatbox's lid is an oval seen from the front
  const cut = s.round ? [4, 2, 1] : [1];
  const inside = (x, y) => x >= 0 && x < lw && y >= 0 && y < lh && !(y < cut.length && (x < cut[y] || x > lw - 1 - cut[y]));
  for (let y = 0; y < lh; y++) {
    for (let x = 0; x < lw; x++) {
      if (!inside(x, y)) continue;
      const X = lx + x, Y = ly + y;
      const ribbon = !s.round && x >= rx && x < rx + rib;
      const edge = !inside(x - 1, y) || !inside(x + 1, y) || !inside(x, y - 1) || y === lh - 1;
      if (edge) { p.set(X, Y, ribbon && y !== lh - 1 ? R[0] : P[0]); continue; }
      if (ribbon) p.set(X, Y, R[x === rx ? 4 : x === rx + rib - 1 ? 2 : 3]);
      else paper(p, P, wrap, accent, X, Y, x, y + 3, s.round && y === lh - 2 ? 2 : !inside(x, y - 2) && x < lw - 5 ? 4 : x >= lw - 4 ? 2 : 3);
    }
  }
  if (aside) return;
  const bx = lx + Math.floor((lw - BOW[0].length) / 2), by = ly - BOW.length + 1;
  BOW.forEach((row, y) => [...row].forEach((c, x) => { if (c !== ".") p.set(bx + x, by + y, R["abcd".indexOf(c)]); }));
}

// a shut box's size
function boxSize(shape) {
  const s = shapeOf(shape);
  return { w: s.bw + 2, h: s.bh + s.lh + BOW.length - 1 };
}

const FRAME = 64; // the opening frames are drawn on a 64x64 square
const GIFTS = new Map();
function giftSprite(box, giftColors, frame = null) {
  const key = `${box.shape}|${box.wrap}|${box.color}|${frame}`;
  if (GIFTS.has(key)) return GIFTS.get(key);
  const colors = Object.fromEntries((giftColors || []).map((c) => [c.id, c.hex]));
  const P = ramp(colors[box.color] || "#8a1b1b"), R = ribbonFor(box.color);
  const { w, h } = boxSize(box.shape);
  let p;
  if (frame === null) {
    p = new Pix(w, h);
    paintBox(p, box, P, R, 1, h);
  } else {
    p = new Pix(FRAME, FRAME);
    const ox = Math.round((FRAME - w) / 2) + 1, oy = FRAME - 6;
    if (frame === 3) { // light rising from the open box
      const rnd = rand(hash(key)), bh = shapeOf(box.shape).bh;
      for (let i = 0; i < 28; i++) {
        const x = ox + 2 + Math.floor(rnd() * (w - 6)), y = oy - bh - 3 - Math.floor(rnd() * 24);
        p.set(x, y, i % 3 ? "#f3dfa4" : "#fff7dc", 90 + Math.floor(rnd() * 150));
      }
    }
    paintBox(p, box, P, R, ox, oy, [0, 0, 7, "off"][frame]);
  }
  const out = p.canvas();
  GIFTS.set(key, out);
  return out;
}

// one gift on its own canvas (the options, the lists and the opening window: frame 0-3)
export function drawGift(canvas, box, giftColors, { frame = null } = {}) {
  const s = giftSprite(box, giftColors, frame);
  const pad = frame === null ? 2 : 0;
  canvas.width = s.width + pad * 2; canvas.height = s.height + pad;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(s, pad, pad);
}

// a star or two ornaments of a set, for the option buttons
export function drawIcon(canvas, name) {
  const ctx = canvas.getContext("2d");
  const piece = (set, n, x) => { const [url, cells, w, h] = SETS[set], c = cells[n % cells.length]; ctx.drawImage(img(url), c[0], c[1], w, h, x, 16 - h, w, h); return w; };
  const paint = () => {
    if (name in STARS) {
      canvas.width = 32; canvas.height = 30;
      ctx.drawImage(img(starsUrl), STARS[name] * 32, 0, 32, 30, 0, 0, 32, 30);
    } else if (name === "mezcla") {
      canvas.width = 35; canvas.height = 16;
      piece("nordicas", 2, 0); piece("estrellas", 0, 19);
    } else if (SETS[name]) {
      const w = SETS[name][2];
      canvas.width = w * 2 + 3; canvas.height = 16;
      piece(name, 0, 0); piece(name, 4, w + 3);
    }
  };
  const need = name in STARS ? [starsUrl] : name === "mezcla" ? [balls3, balls7] : SETS[name] ? [SETS[name][0]] : [];
  whenReady(need.map(img)).then(paint);
}

// ---------------- lights in colour ----------------

let colourLights = null;
function lightsIn(colours) {
  const sheet = img(lightsUrl);
  if (!colours || !ready(sheet)) return sheet;
  if (colourLights) return colourLights;
  const c = document.createElement("canvas");
  c.width = sheet.naturalWidth; c.height = sheet.naturalHeight;
  const ctx = c.getContext("2d");
  ctx.drawImage(sheet, 0, 0);
  const d = ctx.getImageData(0, 0, c.width, c.height);
  const hues = [[255, 98, 92], [104, 176, 255], [124, 230, 120], [255, 214, 92], [255, 140, 214]];
  for (let i = 0; i < d.data.length; i += 4) {
    if (!d.data[i + 3]) continue;
    const r = d.data[i], g = d.data[i + 1], b = d.data[i + 2];
    if (Math.abs(r - b) < 40) continue; // the wire is grey: leave it
    const p = i / 4, x = (p % c.width) % LIGHT_W, y = Math.floor(p / c.width);
    const k = (r + g) / 508, h = hues[hash(`${x >> 2},${y >> 2}`) % hues.length];
    d.data[i] = h[0] * k; d.data[i + 1] = h[1] * k; d.data[i + 2] = h[2] * k;
  }
  ctx.putImageData(d, 0, 0);
  return (colourLights = c);
}

// ---------------- the scene ----------------

// where gifts sit on and around the skirt: [centre x, bottom y]
const SLOTS = [[128, 280], [94, 278], [162, 278], [62, 273], [194, 273], [111, 268], [145, 268], [78, 263], [178, 263], [34, 281], [222, 281]];
export const MAX_SHOWN = SLOTS.length;

export class Scene {
  constructor(canvas) {
    canvas.width = W; canvas.height = H;
    this.ctx = canvas.getContext("2d");
    this.ctx.imageSmoothingEnabled = false;
    this.tree = null; this.gifts = []; this.rects = []; this.ornaments = []; this.small = [];
    this.snow = Array.from({ length: 34 }, (_, i) => { const r = rand(i * 977 + 5); return [r() * W, r() * H, 0.25 + r() * 0.6, r() * 6.28]; });
    loadKit().then(() => { this.loaded = true; });
  }

  setTree(tree, seed = 1, options) {
    this.tree = tree;
    this.giftColors = options?.gift_colors || this.giftColors;
    const r = rand(seed || 1);
    const hang = (set, [x, y]) => { const [, cells, w, h] = SETS[set]; return { set, cell: cells[Math.floor(r() * cells.length)], x: Math.round(x - w / 2), y: Math.round(y - h / 2) + OY }; };
    const kind = tree?.balls;
    this.ornaments = kind === "sin" ? [] : SPOTS.map((spot) => hang(kind === "mezcla" ? MIX[Math.floor(r() * MIX.length)] : SETS[kind] ? kind : "lisas", spot));
    this.small = kind === "mezcla" ? SMALL.map((spot, i) => hang(i % 2 ? "ramitas" : "mini", spot)) : [];
  }

  setGifts(gifts) { this.gifts = gifts.slice(0, MAX_SHOWN); }

  draw(time, { still = false, highlight = null } = {}) {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, W, H);
    if (!this.loaded) return;
    const t = this.tree || {};
    const glow = ctx.createRadialGradient(128, 150, 10, 128, 150, 150);
    glow.addColorStop(0, "rgba(242, 193, 78, 0.10)"); glow.addColorStop(1, "rgba(242, 193, 78, 0)");
    ctx.fillStyle = glow; ctx.fillRect(0, 0, W, H);
    ctx.drawImage(img(TREES[t.color] || treeRojo), 0, OY);
    for (const o of [...this.small, ...this.ornaments]) {
      const [url, , w, h] = SETS[o.set];
      ctx.drawImage(img(url), o.cell[0], o.cell[1], w, h, o.x, o.y, w, h);
    }
    if (t.lights !== "sin") {
      const f = still ? 0 : Math.floor(time * 7) % LIGHT_FRAMES;
      ctx.drawImage(lightsIn(t.lights === "colores"), f * LIGHT_W, 0, LIGHT_W, LIGHT_H, LIGHT_X, LIGHT_Y + OY, LIGHT_W, LIGHT_H);
    }
    ctx.drawImage(img(starsUrl), (STARS[t.topper] ?? 0) * 32, 0, 32, 30, 113, OY - 2, 32, 30);
    // the gifts, back row first
    this.rects = [];
    const placed = this.gifts.map((gift, i) => ({ gift, slot: SLOTS[i] })).sort((a, b) => a.slot[1] - b.slot[1]);
    for (const { gift, slot } of placed) {
      const s = giftSprite(gift.box, this.giftColors, gift.opened ? 3 : null);
      const x = gift.opened ? slot[0] - FRAME / 2 : Math.round(slot[0] - s.width / 2);
      const y = gift.opened ? slot[1] - FRAME + 6 : slot[1] - s.height;
      ctx.drawImage(s, x, y);
      if (highlight === gift.id) {
        ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 0.22;
        ctx.drawImage(s, x, y);
        ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
      }
      const b = boxSize(gift.box.shape);
      this.rects.push({ id: gift.id, x: slot[0] - b.w / 2, y: slot[1] - b.h, w: b.w, h: b.h });
    }
    ctx.fillStyle = "#e9eef5";
    for (const [sx, sy, v, ph] of this.snow) {
      const y = still ? sy : (sy + time * 9 * v) % H, x = still ? sx : (sx + Math.sin(time * 0.7 + ph) * 3 + W) % W;
      ctx.globalAlpha = 0.25 + v * 0.5;
      ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
    }
    ctx.globalAlpha = 1;
  }

  hit(px, py) {
    for (let i = this.rects.length - 1; i >= 0; i--) {
      const r = this.rects[i];
      if (px >= r.x && px < r.x + r.w && py >= r.y && py < r.y + r.h) return r.id;
    }
    return null;
  }
}
