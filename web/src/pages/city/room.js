// A room inside a house, drawn with the sprites of core/city/furniture.py (web/public/city/home).
// World units are sprite pixels: voxel (x, y, z) sits at (2(x - y), x + y - 2z) from the room's corner.
import { drawAvatar } from "./avatar.js";
import { besideOwner, drawPet, petsReady } from "./pets.js";

export const TILE = 8;
const WALL_H = 26;

let cache = null;
export function loadRoomSprites() {
  cache ||= (async () => {
    const atlas = await (await fetch("/city/home/atlas.json")).json();
    const img = (src) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src; });
    const [day, night] = await Promise.all([img("/city/home/day.png"), img("/city/home/night.png")]);
    const c = document.createElement("canvas");
    c.width = day.width; c.height = day.height;
    const cx = c.getContext("2d", { willReadFrequently: true });
    cx.drawImage(day, 0, 0);
    return { atlas, day, night, alpha: cx.getImageData(0, 0, c.width, c.height).data, width: c.width };
  })();
  return cache;
}

export const vox = (x, y, z = 0) => [2 * (x - y), x + y - 2 * z];

export function spriteName(item, rot) { return `item:${item}:${rot}`; }

// Where a piece's sprite goes, and its depth (wall pieces first, then rugs, then furniture from the back).
export function place(sp, cat, p) {
  const c = cat[p.item];
  const name = spriteName(p.item, p.rot);
  const s = sp.atlas.sprites[name];
  if (!s || !c) return null;
  let ox, oy, depth;
  if (c.kind === "wall") {
    [ox, oy] = p.rot === "y" ? [p.x * TILE, 0] : [0, p.x * TILE];
    depth = -1000 + p.x;
  } else {
    [ox, oy] = [p.x * TILE, p.y * TILE];
    const [w, d] = footprint(c, p.rot);
    depth = (c.kind === "rug" ? -500 : 0) + p.x + p.y + w + d;
  }
  const [wx, wy] = vox(ox, oy);
  return { s, x: wx - s[4], y: wy - s[5], w: s[2], h: s[3], depth };
}

export function footprint(c, rot) { return rot % 2 ? [c.d, c.w] : [c.w, c.d]; }

export function cells(c, p) {
  const out = [];
  if (c.kind === "wall") { for (let i = 0; i < c.w; i++) out.push(`${p.rot}:${p.x + i}`); return out; }
  const [w, d] = footprint(c, p.rot);
  for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) out.push(`${p.x + i}:${p.y + j}`);
  return out;
}

// Same rules as core/city/home.Fits: inside the room, not on a window, not on another piece of the same layer.
export function fits(room, cat, p, others) {
  const c = cat[p.item];
  if (c.kind === "wall") {
    const len = p.rot === "y" ? room.w : room.d;
    if (p.x < 0 || p.x + c.w > len) return false;
    for (let i = 0; i < c.w; i++) if (room.windows[p.rot].includes(p.x + i)) return false;
  } else {
    const [w, d] = footprint(c, p.rot);
    if (p.x < 0 || p.y < 0 || p.x + w > room.w || p.y + d > room.d) return false;
  }
  const mine = new Set(cells(c, p));
  for (const o of others) {
    if (o.id === p.id || cat[o.item]?.kind !== c.kind) continue;
    if (cells(cat[o.item], o).some((k) => mine.has(k))) return false;
  }
  return true;
}

// Mouse (world point) -> where a piece would go: a floor tile, or a slot on the wall the pointer is over.
export function spotAt(room, c, wx, wy, rot) {
  if (c.kind === "wall") {
    const wall = wx >= 0 ? "y" : "x";
    const along = wall === "y" ? wx / 2 : -wx / 2;
    return { x: Math.round(along / TILE - c.w / 2), y: 0, rot: wall };
  }
  const x = (wx / 2 + wy) / 2, y = (wy - wx / 2) / 2;
  const [w, d] = footprint(c, rot);
  return { x: Math.round(x / TILE - w / 2), y: Math.round(y / TILE - d / 2), rot };
}

function blit(g, sheet, r) { g.drawImage(sheet, r.s[0], r.s[1], r.s[2], r.s[3], r.x, r.y, r.w, r.h); }

// The Cuadro's image, laid on the wall inside its frame.
function picture(g, img, p) {
  if (!img?.complete || !img.naturalWidth) return;
  const base = p.x * TILE + 1, W = 14, H = 10, ztop = 19;
  g.save();
  g.imageSmoothingEnabled = true;
  if (p.rot === "y") {
    const [ox, oy] = vox(base, 1, ztop);
    g.transform((2 * W) / img.naturalWidth, W / img.naturalWidth, 0, (2 * H) / img.naturalHeight, ox, oy);
  } else {
    const [ox, oy] = vox(1, base + W, ztop);
    g.transform((2 * W) / img.naturalWidth, -W / img.naturalWidth, 0, (2 * H) / img.naturalHeight, ox, oy);
  }
  g.drawImage(img, 0, 0);
  g.restore();
}

// Where someone stands: the free floor tile nearest the middle of the room (rugs don't count as taken).
export function freeSpot(room, cat, items) {
  return freeSpots(room, cat, items, 1)[0];
}

// n free tiles for people (same rules as core/city/snapshot.Spots): never right next to furniture if there's room
// elsewhere (they'd look stuck in it), the middle of the room first, and in pairs mirrored around the middle.
export function freeSpots(room, cat, items, n) {
  const taken = new Set();
  for (const p of items) if (cat[p.item] && !["rug", "wall"].includes(cat[p.item].kind) && p.x != null) cells(cat[p.item], p).forEach((k) => taken.add(k));
  const cx = (room.w - 1) / 2, cy = (room.d - 1) / 2;
  const isFree = ([x, y]) => x >= 0 && y >= 0 && x < room.w && y < room.d && !taken.has(`${x}:${y}`);
  const crowded = ([x, y]) => { for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) if (taken.has(`${x + i}:${y + j}`)) return 1; return 0; };
  const tiles = [];
  for (let x = 0; x < room.w; x++) for (let y = 0; y < room.d; y++) if (isFree([x, y])) tiles.push([x, y]);
  const dist = ([x, y]) => Math.hypot(x - cx, y - cy - 0.5);
  tiles.sort((a, b) => crowded(a) - crowded(b) || dist(a) - dist(b) || a[0] - b[0]);
  const out = [], used = (t) => out.some(([x, y]) => x === t[0] && y === t[1]);
  const apart = (t, also = []) => ![...out, ...also].some(([x, y]) => Math.abs(x - y - (t[0] - t[1])) < 2);
  const mirror = ([x, y]) => [Math.round(cx + (y - cy)), Math.round(cy + (x - cx))]; // the other side of the middle
  const good = (t) => isFree(t) && !used(t) && !crowded(t);
  while (out.length < n) {
    if (out.length + 1 < n) {  // a pair: two good tiles mirrored around the middle
      const t = tiles.find((q) => { const m = mirror(q); return !used(q) && apart(q) && good(m) && (m[0] !== q[0] || m[1] !== q[1]) && apart(m, [q]); });
      if (t) { out.push(t, mirror(t)); continue; }
    }
    const t = tiles.find((q) => !used(q) && apart(q)) || tiles.find((q) => !used(q));
    if (!t) break;
    out.push(t);
  }
  while (out.length < n) out.push([0, 0]);
  return out;
}

export function drawRoom(g, sp, home, cat, view) {
  const { night, ghost, selected, hover, pictures, people = [], av } = view;
  const sheet = night ? sp.night : sp.day;
  const R = sp.atlas.sprites[`room:${home.kind}`];
  if (!R) return;
  g.drawImage(sheet, R[0], R[1], R[2], R[3], -R[4], -R[5], R[2], R[3]);
  const items = home.items.filter((p) => p.id !== ghost?.id || !ghost);
  const list = items.map((p) => ({ p, r: place(sp, cat, p) })).filter((o) => o.r).sort((a, b) => a.r.depth - b.r.depth);
  if (ghost) {
    const r = place(sp, cat, ghost);
    if (r) list.push({ p: ghost, r, ghost: true });
    list.sort((a, b) => a.r.depth - b.r.depth);
  }
  if (av) for (const who of people) {  // avatars stand among the furniture, by depth
    const [fx, fy] = vox((who.x + 0.5) * TILE, (who.y + 0.5) * TILE);
    list.push({ person: who, r: { depth: who.x + who.y + 1.5 }, fx, fy });
    if (who.pet && petsReady()) list.push({ pet: who.pet, seed: who.x * 7 + who.y * 3, r: { depth: who.x + who.y + 1.51 }, fx, fy });
  }
  list.sort((a, b) => a.r.depth - b.r.depth);
  const now = performance.now() / 1000;
  for (const { p, r, ghost: isGhost, person, pet, seed, fx, fy } of list) {
    if (pet) { // its pet pads about next to it
      const b = besideOwner(fx, fy, now, seed);
      drawPet(g, pet, "big", b.x, b.y, { walking: b.walking, t: now + seed, flip: b.flip, dark: night, scale: 0.8 });
      continue;
    }
    if (person) {
      if (night) g.filter = "brightness(0.82) saturate(0.9)";
      drawAvatar(g, av, person.look, fx, fy + 1);
      g.filter = "none";
      continue;
    }
    if (isGhost) g.globalAlpha = 0.65;
    blit(g, sheet, r);
    if (p.item === "cuadro" && pictures[p.id]) picture(g, pictures[p.id], p);
    if (isGhost) {
      g.globalAlpha = 1;
      tile(g, cat[p.item], p, ghost.ok ? "rgba(120,255,160,0.9)" : "rgba(255,80,80,0.95)");
    }
    if (!isGhost && (selected === p.id || hover === p.id)) tile(g, cat[p.item], p, selected === p.id ? "#f2c14e" : "rgba(255,255,255,0.7)");
  }
}

// The outline of the tiles (or wall slots) a piece takes.
function tile(g, c, p, color) {
  g.save();
  g.strokeStyle = color;
  g.lineWidth = 1.5;
  g.beginPath();
  if (c.kind === "wall") {
    const a = p.x * TILE, b = (p.x + c.w) * TILE;
    const pts = p.rot === "y" ? [vox(a, 1, 4), vox(b, 1, 4), vox(b, 1, WALL_H - 2), vox(a, 1, WALL_H - 2)]
      : [vox(1, a, 4), vox(1, b, 4), vox(1, b, WALL_H - 2), vox(1, a, WALL_H - 2)];
    g.moveTo(...pts[0]); pts.slice(1).forEach((q) => g.lineTo(...q));
  } else {
    const [w, d] = footprint(c, p.rot);
    const x0 = p.x * TILE, y0 = p.y * TILE, x1 = (p.x + w) * TILE, y1 = (p.y + d) * TILE;
    const pts = [vox(x0, y0, 0.5), vox(x1, y0, 0.5), vox(x1, y1, 0.5), vox(x0, y1, 0.5)];
    g.moveTo(...pts[0]); pts.slice(1).forEach((q) => g.lineTo(...q));
  }
  g.closePath();
  g.stroke();
  g.restore();
}

// The piece under a world point: the frontmost sprite with a pixel there.
export function pieceAt(sp, cat, items, wx, wy) {
  const list = items.map((p) => ({ p, r: place(sp, cat, p) })).filter((o) => o.r).sort((a, b) => b.r.depth - a.r.depth);
  for (const { p, r } of list) {
    if (wx < r.x || wy < r.y || wx >= r.x + r.w || wy >= r.y + r.h) continue;
    const px = r.s[0] + Math.floor(wx - r.x), py = r.s[1] + Math.floor(wy - r.y);
    if (sp.alpha[(py * sp.width + px) * 4 + 3] > 40) return p;
  }
  return null;
}

// A small picture of a piece for the shop (its first way of standing, by day).
export function thumb(canvas, sp, item, kind) {
  const s = sp.atlas.sprites[spriteName(item, kind === "wall" ? "y" : 0)];
  if (!s || !canvas) return;
  const g = canvas.getContext("2d");
  const k = Math.min(canvas.width / s[2], canvas.height / s[3]);
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.imageSmoothingEnabled = k < 1;
  g.drawImage(sp.day, s[0], s[1], s[2], s[3], (canvas.width - s[2] * k) / 2, (canvas.height - s[3] * k) / 2, s[2] * k, s[3] * k);
}
