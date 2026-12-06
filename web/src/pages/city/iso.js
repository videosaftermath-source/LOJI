// The city drawn in isometric on a <canvas>: the same picture as the Discord image (core/city/render.py), plus a
// camera (pan, zoom, fly to a barrio) and hit testing for hover and clicks.
export const K = 10; // world pixels per map unit
const Z = 1.2; // height scale

export const iso = (u, v, z = 0) => [(u - v) * K, ((u + v) * K) / 2 - z * Z];
export function toMap(wx, wy) {
  const a = wx / K, b = (2 * wy) / K;
  return [(a + b) / 2, (b - a) / 2];
}

export const BARRIO_COLORS = {
  hutongs: "#d8ae6a", gulou: "#c86cff", sanlitun: "#ff5fa2",
  xicheng: "#6fae6a", dongcheng: "#5aa39a", fengtai: "#87b85a", guomao: "#4f9a7a",
};
const GROUND = {
  hutongs: [64, 52, 44], gulou: [52, 36, 66], sanlitun: [70, 38, 54],
  xicheng: [42, 56, 40], dongcheng: [38, 54, 52], fengtai: [46, 58, 36], guomao: [36, 54, 46],
};
const ROOFS = {
  xicheng: [[196, 92, 70], [120, 150, 92], [205, 160, 80]],
  dongcheng: [[78, 140, 160], [196, 92, 70], [150, 120, 180]],
  fengtai: [[205, 160, 80], [120, 150, 92], [196, 92, 70]],
  guomao: [[78, 140, 160], [205, 160, 80], [90, 120, 170]],
};
const WALLS = [[232, 220, 200], [222, 206, 186], [240, 232, 220]];

const rgb = (c, f = 1) => `rgb(${c.map((x) => Math.max(0, Math.min(255, Math.round(x * f)))).join(",")})`;
function hash(s) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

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

function box(g, x, y, w, h, z, c, top, base = 0) {
  poly(g, [iso(x + w, y, base), iso(x + w, y + h, base), iso(x + w, y + h, z), iso(x + w, y, z)], rgb(c, 0.78));
  poly(g, [iso(x, y + h, base), iso(x + w, y + h, base), iso(x + w, y + h, z), iso(x, y + h, z)], rgb(c, 0.62));
  quad(g, x, y, w, h, rgb(top || c), z);
}

function roof(g, x, y, w, h, z, rise, c) {
  const a = iso(x, y, z), b = iso(x + w, y, z), cc = iso(x + w, y + h, z), e = iso(x, y + h, z);
  const m = Math.min(w, h) / 2;
  if (w >= h) {
    const r1 = iso(x + m, y + h / 2, z + rise), r2 = iso(x + w - m, y + h / 2, z + rise);
    poly(g, [a, b, r2, r1], rgb(c, 1.1));
    poly(g, [b, cc, r2], rgb(c, 0.8));
    poly(g, [e, cc, r2, r1], rgb(c, 0.66));
  } else {
    const r1 = iso(x + w / 2, y + m, z + rise), r2 = iso(x + w / 2, y + h - m, z + rise);
    poly(g, [a, e, r2, r1], rgb(c, 1.1));
    poly(g, [b, cc, r2, r1], rgb(c, 0.8));
    poly(g, [e, cc, r2], rgb(c, 0.66));
  }
}

// How tall each kind of house is (for hit testing).
export const HEIGHT = { hutongs: 12, gulou: 20, sanlitun: 19, default: 18, lot: 9 };

function house(g, p) {
  const { x, y, size: s, barrio: B, id } = p;
  const i = s * 0.14;
  if (B === "hutongs") {
    box(g, x + i, y + i, s - 2 * i, s - 2 * i, 5, [150, 146, 140]);
    quad(g, x + s * 0.36, y + s * 0.36, s * 0.28, s * 0.28, rgb([120, 150, 92]), 5);
    for (const [bx, by, bw, bh] of [[x + i, y + i, s - 2 * i, s * 0.26], [x + i, y + s * 0.6, s - 2 * i, s * 0.26]]) {
      box(g, bx, by, bw, bh, 7, [170, 160, 150]);
      roof(g, bx, by, bw, bh, 7, 5, [62, 70, 82]);
    }
  } else if (B === "gulou") {
    box(g, x + i, y + i, s - 2 * i, s - 2 * i, 20, [150, 92, 220], [200, 140, 255]);
    g.strokeStyle = "rgb(255,220,255)";
    g.lineWidth = 1;
    g.beginPath();
    const pts = [iso(x + s - i, y + i, 20), iso(x + s - i, y + s - i, 20), iso(x + i, y + s - i, 20)];
    g.moveTo(...pts[0]); g.lineTo(...pts[1]); g.lineTo(...pts[2]);
    g.stroke();
  } else if (B === "sanlitun") {
    quad(g, x + s * 0.55, y + s * 0.08, s * 0.38, s * 0.3, rgb([70, 170, 220]));
    box(g, x + i, y + s * 0.4, s - 2 * i, s * 0.48, 13, [240, 232, 224]);
    roof(g, x + i, y + s * 0.4, s - 2 * i, s * 0.48, 13, 6, [255, 95, 162]);
  } else {
    box(g, x + i, y + i, s - 2 * i, s - 2 * i, 10, WALLS[hash(id) % 3]);
    roof(g, x + i, y + i, s - 2 * i, s - 2 * i, 10, 8, (ROOFS[B] || ROOFS.xicheng)[hash([...id].reverse().join("")) % 3]);
  }
}

function sign(g, p) {
  const [bx, by] = iso(p.x + p.size * 0.5, p.y + p.size * 0.5);
  g.strokeStyle = "rgb(120,100,80)";
  g.lineWidth = 1;
  g.beginPath(); g.moveTo(bx, by); g.lineTo(bx, by - 8); g.stroke();
  g.fillStyle = "#f2c14e";
  g.fillRect(bx - 3.5, by - 11, 7, 4.5);
}

// Static scenery that never changes, sorted once.
function scenery(layout) {
  const out = [];
  for (const t of layout.towers) out.push([t.x + t.y + 6, "tower", t]);
  for (const c of layout.council) out.push([c.x + c.y + 4.2, "council", c]);
  for (const h of [[46.5, 32.4, 7, 2.2, 14], [45.8, 36, 8.4, 2.4, 16], [45.5, 45.4, 9, 3, 18], [46.5, 42, 7, 2, 12], [46, 49.6, 8, 1.6, 10]])
    out.push([h[0] + h[1] + h[2] + h[3], "hall", h]);
  for (const [x, y] of [[43, 30], [56, 30], [43, 51], [56, 51]]) out.push([x + y + 2, "corner", { x, y }]);
  return out;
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
  const { layout, plots } = city;
  const { focus, hoverBarrio, hoverPlot, selected } = view;
  const r3 = layout.rings["3"];
  quad(g, r3[0] - 1, r3[1] - 1, r3[2] + 2, r3[3] + 2, "#241a1c");
  // Future 4th ring, faint
  const r4 = layout.rings["4"];
  g.save();
  g.globalAlpha = 0.5;
  g.strokeStyle = "rgba(242,193,78,0.5)";
  g.setLineDash([10, 8]);
  g.beginPath();
  const c4 = [iso(r4[0], r4[1]), iso(r4[0] + r4[2], r4[1]), iso(r4[0] + r4[2], r4[1] + r4[3]), iso(r4[0], r4[1] + r4[3])];
  g.moveTo(...c4[0]); c4.slice(1).forEach((p) => g.lineTo(...p)); g.closePath(); g.stroke();
  g.restore();

  const dim = (b) => (focus && b !== focus ? 0.55 : 1);
  for (const p of plots) {
    const lift = !focus && hoverBarrio === p.barrio ? 1.6 : 1;
    quad(g, p.x - 0.5, p.y - 0.5, p.size + 1, p.size + 1, rgb(GROUND[p.barrio], dim(p.barrio) * lift));
  }
  const road = "#4a3f45";
  for (const r of [...ringRoads(layout.rings["2"], layout.road), ...ringRoads(r3, layout.road)]) quad(g, ...r, road);
  for (const [x, y, w, h] of layout.roads) {
    const x0 = Math.max(x, r3[0] - 1), y0 = Math.max(y, r3[1] - 1);
    const x1 = Math.min(x + w, r3[0] + r3[2] + 1), y1 = Math.min(y + h, r3[1] + r3[3] + 1);
    quad(g, x0, y0, x1 - x0, y1 - y0, road);
  }
  quad(g, ...layout.lake, "#1f3a2a");
  for (const [cx, cy, rx, ry] of [[35, 38, 3.4, 5.6], [35.2, 48.6, 3, 3.8]]) quad(g, cx - rx, cy - ry, rx * 2, ry * 2, "#2f78b8");
  quad(g, ...layout.landmarks.park.rect, "#3d6b34");
  quad(g, ...layout.landmarks.plaza.rect, "#bfb2a2");
  quad(g, ...layout.moat, "#2f78b8");
  quad(g, ...layout.landmarks.palace.rect, "#6e1c22");
  for (const p of plots) {
    const base = GROUND[p.barrio];
    quad(g, p.x, p.y, p.size, p.size, rgb(base, (p.owner ? 1.2 : 1.45) * dim(p.barrio) * (!focus && hoverBarrio === p.barrio ? 1.25 : 1)));
    if (p.mine) {
      g.strokeStyle = "#f2c14e";
      g.lineWidth = 2;
      g.beginPath();
      const c = [iso(p.x, p.y), iso(p.x + p.size, p.y), iso(p.x + p.size, p.y + p.size), iso(p.x, p.y + p.size)];
      g.moveTo(...c[0]); c.slice(1).forEach((q) => g.lineTo(...q)); g.closePath(); g.stroke();
    }
  }
  if (selected || hoverPlot) {
    for (const [p, col] of [[hoverPlot, "rgba(255,255,255,0.22)"], [selected, "rgba(242,193,78,0.45)"]]) {
      if (!p) continue;
      quad(g, p.x - 0.25, p.y - 0.25, p.size + 0.5, p.size + 0.5, col);
    }
  }
  const things = (city._scenery ||= scenery(layout)).slice();
  for (const p of plots) things.push([p.x + p.y + 2 * p.size, p.owner ? "house" : "sign", p]);
  things.sort((a, b) => a[0] - b[0]);
  for (const [, kind, w] of things) {
    if (kind === "house") house(g, w);
    else if (kind === "sign") sign(g, w);
    else if (kind === "tower") {
      box(g, w.x, w.y, 3, 3, 74, [127, 185, 217], [170, 210, 230]);
      g.strokeStyle = "rgb(70,110,140)";
      g.lineWidth = 1;
      for (let f = 8; f < 72; f += 9) { g.beginPath(); g.moveTo(...iso(w.x + 3, w.y, f)); g.lineTo(...iso(w.x + 3, w.y + 3, f)); g.stroke(); }
      box(g, w.x + 0.8, w.y + 0.8, 1.4, 1.4, 82, [242, 193, 78], null, 74);
    } else if (kind === "council") {
      box(g, w.x, w.y, 2.1, 2.1, 8, [155, 28, 36]);
      roof(g, w.x, w.y, 2.1, 2.1, 8, 6, [242, 193, 78]);
    } else if (kind === "hall") {
      const [x, y, ww, hh, z] = w;
      box(g, x, y, ww, hh, z, [155, 28, 36]);
      roof(g, x - 0.3, y - 0.3, ww + 0.6, hh + 0.6, z, 5, [231, 180, 63]);
    } else {
      box(g, w.x - 0.3, w.y - 0.3, 1.6, 1.6, 18, [155, 28, 36]);
      roof(g, w.x - 0.5, w.y - 0.5, 2, 2, 18, 7, [231, 180, 63]);
    }
  }
  if (selected) {
    const [sx, sy] = iso(selected.x + selected.size / 2, selected.y + selected.size / 2, (selected.owner ? HEIGHT[selected.barrio] || HEIGHT.default : HEIGHT.lot) + 10);
    const t = (view.time || 0) / 380;
    const bob = Math.sin(t) * 3;
    poly(g, [[sx - 6, sy - 12 + bob], [sx + 6, sy - 12 + bob], [sx, sy - 2 + bob]], "#f2c14e");
  }
}

// The plot under a world point, looking at the houses (they stand up) from front to back.
export function plotAt(plots, wx, wy) {
  let best = null, bestDepth = -Infinity;
  for (const p of plots) {
    const h = (p.owner ? HEIGHT[p.barrio] || HEIGHT.default : HEIGHT.lot) * Z;
    for (let t = 0; t <= h; t += 3) {
      const [u, v] = toMap(wx, wy + t);
      if (u >= p.x && u <= p.x + p.size && v >= p.y && v <= p.y + p.size) {
        const d = p.x + p.y + p.size;
        if (d > bestDepth) { best = p; bestDepth = d; }
        break;
      }
    }
  }
  return best;
}
