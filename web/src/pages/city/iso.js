// The city drawn in isometric on a <canvas> with the sprites of core/city/sprites.py (the same as the Discord image),
// plus a camera (pan, zoom, fly to a barrio) and hit testing for hover and clicks.
export const K = 10; // world pixels per map unit

export const iso = (u, v, z = 0) => [(u - v) * K, ((u + v) * K) / 2 - z];
export function toMap(wx, wy) {
  const a = wx / K, b = (2 * wy) / K;
  return [(a + b) / 2, (b - a) / 2];
}

export const BARRIO_COLORS = {
  hutongs: "#d8ae6a", gulou: "#c86cff", sanlitun: "#ff5fa2",
  xicheng: "#6fae6a", dongcheng: "#5aa39a", fengtai: "#87b85a", guomao: "#4f9a7a",
  torres: "#8fb4d8", penthouses: "#f2c14e", // the apartments
};
const GROUND = {
  hutongs: [64, 52, 44], gulou: [52, 36, 66], sanlitun: [70, 38, 54],
  xicheng: [42, 56, 40], dongcheng: [38, 54, 52], fengtai: [46, 58, 36], guomao: [36, 54, 46],
};

const rgb = (c, f = 1) => `rgb(${c.map((x) => Math.max(0, Math.min(255, Math.round(x * f)))).join(",")})`;

export function barrioAt(layout, u, v) {
  const [r3x, r3y, r3w, r3h] = layout.rings["3"];
  const [r2x, r2y, r2w, r2h] = layout.rings["2"];
  if (!(u > r3x && u < r3x + r3w && v > r3y && v < r3y + r3h)) return null;
  if (u > r2x && u < r2x + r2w && v > r2y && v < r2y + r2h) return "hutongs";
  if (v < 22) return u >= 74 ? "sanlitun" : "gulou";
  if (v < 54.3) return u < 50 ? "xicheng" : "dongcheng";
  return u < 50 ? "fengtai" : "guomao";
}

function poly(g, pts, fill) {
  g.beginPath();
  g.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]);
  g.closePath();
  g.fillStyle = fill;
  g.fill();
}
const quad = (g, x, y, w, h, fill, z = 0) => poly(g, [iso(x, y, z), iso(x + w, y, z), iso(x + w, y + h, z), iso(x, y + h, z)], fill);
function outline(g, x, y, w, h, stroke, width = 2) {
  const c = [iso(x, y), iso(x + w, y), iso(x + w, y + h), iso(x, y + h)];
  g.beginPath(); g.moveTo(...c[0]); c.slice(1).forEach((q) => g.lineTo(...q)); g.closePath();
  g.strokeStyle = stroke; g.lineWidth = width; g.stroke();
}

// ---------------- sprites (web/public/city, made by core/city/sprites.py) ----------------
export async function loadSprites() {
  const atlas = await (await fetch("/city/atlas.json")).json();
  const img = (src) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src; });
  const [day, night] = await Promise.all([img("/city/day.png"), img("/city/night.png")]);
  const c = document.createElement("canvas");
  c.width = day.width; c.height = day.height;
  const cx = c.getContext("2d", { willReadFrequently: true });
  cx.drawImage(day, 0, 0);
  const alpha = cx.getImageData(0, 0, c.width, c.height).data;
  return { atlas, day, night, alpha, width: c.width };
}

// Where a sprite lands in the world: its anchor sits on the map corner (u, v).
function place(sprites, name, u, v) {
  const s = sprites.atlas.sprites[name];
  if (!s) return null;
  const k = sprites.atlas.scale;
  const [ax, ay] = iso(u, v);
  return { s, x: ax - s[4] * k, y: ay - s[5] * k, w: s[2] * k, h: s[3] * k };
}

function blit(g, sprites, sheet, name, u, v) {
  const r = place(sprites, name, u, v);
  if (r) g.drawImage(sheet, r.s[0], r.s[1], r.s[2], r.s[3], r.x, r.y, r.w, r.h);
}

function opaque(sprites, name, u, v, wx, wy) {
  const r = place(sprites, name, u, v);
  if (!r || wx < r.x || wy < r.y || wx >= r.x + r.w || wy >= r.y + r.h) return false;
  const k = sprites.atlas.scale;
  const px = r.s[0] + Math.floor((wx - r.x) / k), py = r.s[1] + Math.floor((wy - r.y) / k);
  return sprites.alpha[(py * sprites.width + px) * 4 + 3] > 40;
}

const ringRoads = ([x, y, w, h], R) => {
  const H = R / 2;
  return [[x - H, y - H, w + R, R], [x - H, y + h - H, w + R, R], [x - H, y - H, R, h + R], [x + w - H, y - H, R, h + R]];
};

export function bounds(plots) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const p of plots) {
    for (const [u, v] of [[p.x, p.y], [p.x + p.size, p.y], [p.x, p.y + p.size], [p.x + p.size, p.y + p.size]]) {
      const [a, b] = iso(u, v);
      x0 = Math.min(x0, a); x1 = Math.max(x1, a); y0 = Math.min(y0, b - 30); y1 = Math.max(y1, b);
    }
  }
  return [x0, y0, x1, y1];
}

export function draw(g, city, view) {
  const { layout, plots, sprites } = city;
  const { focus, hoverBarrio, hoverPlot, selected, night } = view;
  const sheet = night ? sprites.night : sprites.day;
  const r3 = layout.rings["3"];
  quad(g, r3[0] - 1, r3[1] - 1, r3[2] + 2, r3[3] + 2, night ? "#15131f" : "#241a1c");
  const r4 = layout.rings["4"];
  g.save();
  g.globalAlpha = 0.5;
  g.setLineDash([10, 8]);
  outline(g, ...r4, "rgba(242,193,78,0.5)", 1);
  g.restore();
  for (const p of plots) quad(g, p.x - 0.5, p.y - 0.5, p.size + 1, p.size + 1, rgb(GROUND[p.barrio], night ? 0.55 : 1));
  const road = night ? "#2c2a38" : "#4a3f45";
  for (const r of [...ringRoads(layout.rings["2"], layout.road), ...ringRoads(r3, layout.road)]) quad(g, ...r, road);
  for (const [x, y, w, h] of layout.roads) {
    const x0 = Math.max(x, r3[0] - 1), y0 = Math.max(y, r3[1] - 1);
    const x1 = Math.min(x + w, r3[0] + r3[2] + 1), y1 = Math.min(y + h, r3[1] + r3[3] + 1);
    quad(g, x0, y0, x1 - x0, y1 - y0, road);
  }
  // Everything that stands up, back to front.
  const things = [];
  for (const l of layout.sprites) things.push([l.rect[0] + l.rect[2] + l.rect[1] + l.rect[3], l.sprite, l.rect[0], l.rect[1], null]);
  for (const p of plots) things.push([p.x + p.y + 2 * p.size, p.sprite, p.x, p.y, p]);
  things.sort((a, b) => a[0] - b[0]);
  for (const [, name, u, v, p] of things) {
    const faded = focus && p && p.barrio !== focus;
    if (faded) g.globalAlpha = 0.4;
    blit(g, sprites, sheet, name, u, v);
    if (faded) g.globalAlpha = 1;
  }
  // Highlights on top
  if (!focus && hoverBarrio) {
    g.fillStyle = BARRIO_COLORS[hoverBarrio] + "40";
    for (const p of plots) if (p.barrio === hoverBarrio) quad(g, p.x - 0.5, p.y - 0.5, p.size + 1, p.size + 1, BARRIO_COLORS[hoverBarrio] + "38");
  }
  for (const p of plots) if (p.mine) outline(g, p.x, p.y, p.size, p.size, "#f2c14e", 2);
  if (hoverPlot) outline(g, hoverPlot.x, hoverPlot.y, hoverPlot.size, hoverPlot.size, "rgba(255,255,255,0.85)", 1.5);
  if (selected) {
    outline(g, selected.x, selected.y, selected.size, selected.size, "#f2c14e", 2.5);
    const r = place(sprites, selected.sprite, selected.x, selected.y);
    const [sx] = iso(selected.x + selected.size / 2, selected.y + selected.size / 2);
    const top = r ? r.y : iso(selected.x, selected.y)[1];
    const bob = Math.sin((view.time || 0) / 380) * 3;
    poly(g, [[sx - 6, top - 14 + bob], [sx + 6, top - 14 + bob], [sx, top - 4 + bob]], "#f2c14e");
  }
}

// The plot under a world point: the frontmost sprite that has a pixel there.
export function plotAt(city, wx, wy) {
  const sorted = city._byDepth ||= city.plots.slice().sort((a, b) => b.x + b.y + 2 * b.size - (a.x + a.y + 2 * a.size));
  for (const p of sorted) if (opaque(city.sprites, p.sprite, p.x, p.y, wx, wy)) return p;
  return null;
}
