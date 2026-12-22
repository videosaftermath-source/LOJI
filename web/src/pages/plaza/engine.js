// The Plaza's world: the map (core/city/plaza.py draws it), walking with A*, and the mini avatar sheets
// (core/city/mini.py). Everything here is plain functions, the page (Plaza.jsx) does the drawing loop.

import { isXmas } from "../../season.js";

export const MINI = { w: 16, h: 28, feet: [8, 26] };
export const DIRS = { down: 0, left: 1, right: 2, up: 3 };
export const SPEED = 70; // map px per second

// Christmas: the snowy Plaza (web/public/plaza/navidad, painted over the usual one, same streets and doors), see
// season.js for until when.
export const plazaDir = (now = new Date()) => (isXmas(now) ? "/plaza/navidad" : "/plaza");

// A walkable map: the Plaza (core/city/plaza.py) or a room behind one of its doors, like the Casa de té
// (core/city/tearoom.py, in /plaza/te/). Rooms may have NPCs standing in them, each with its mini sheet.
export async function loadMap(dir = "/plaza", file = "plaza.json") {
  const data = await (await fetch(`${dir}/${file}`)).json();
  const raw = Uint8Array.from(atob(data.walk), (c) => c.charCodeAt(0));
  const walk = new Uint8Array(data.cols * data.rows);
  for (let i = 0; i < walk.length; i++) walk[i] = (raw[i >> 3] >> (7 - (i & 7))) & 1;
  const img = (src) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src; });
  const [gd, gn, pd, pn] = await Promise.all(["ground_day", "ground_night", "props_day", "props_night"].map((n) => img(`${dir}/${n}.png`)));
  // open water to draw below the map while fishing, when the map has it (else its own last rows are repeated)
  const [sd, sn] = data.sea ? await Promise.all(["sea_day", "sea_night"].map((n) => img(`${dir}/${n}.png`))) : [null, null];
  const npcs = await Promise.all((data.npcs || []).map(async (n) => ({ ...n, img: await img(n.sheet) })));
  return { ...data, fishing: data.fishing || [], npcs, walkable: walk,
    images: { day: { ground: gd, props: pd, sea: sd }, night: { ground: gn, props: pn, sea: sn } } };
}

export const cellOf = (map, x, y) => [Math.floor(x / map.cell), Math.floor(y / map.cell)];
export const free = (map, cx, cy) => cx >= 0 && cy >= 0 && cx < map.cols && cy < map.rows && map.walkable[cy * map.cols + cx] === 1;
export const center = (map, cx, cy) => [cx * map.cell + map.cell / 2, cy * map.cell + map.cell / 2];

// The walkable cell nearest to a point (for taps on a wall, the water or a tree).
export function nearestFree(map, x, y) {
  const [cx, cy] = cellOf(map, x, y);
  if (free(map, cx, cy)) return [cx, cy];
  for (let r = 1; r < 20; r++) {
    let best = null, bd = Infinity;
    for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) {
      if (Math.max(Math.abs(dx), Math.abs(dy)) !== r || !free(map, cx + dx, cy + dy)) continue;
      const d = dx * dx + dy * dy;
      if (d < bd) { bd = d; best = [cx + dx, cy + dy]; }
    }
    if (best) return best;
  }
  return null;
}

// Can you walk in a straight line from a to b? (steps along the line, checking cells and their corners)
function clear(map, ax, ay, bx, by) {
  const d = Math.hypot(bx - ax, by - ay), n = Math.ceil(d / (map.cell / 3));
  for (let i = 0; i <= n; i++) {
    const t = n ? i / n : 0, x = ax + (bx - ax) * t, y = ay + (by - ay) * t;
    for (const [ox, oy] of [[0, 0], [-2.5, -2.5], [2.5, -2.5], [-2.5, 2.5], [2.5, 2.5]]) {
      const [cx, cy] = cellOf(map, x + ox, y + oy);
      if (!free(map, cx, cy)) return false;
    }
  }
  return true;
}

// A path from (x, y) to (tx, ty) in map px: a list of points to walk through. Empty if there's no way.
export function findPath(map, x, y, tx, ty) {
  const start = nearestFree(map, x, y), goal = nearestFree(map, tx, ty);
  if (!start || !goal) return [];
  const [gx, gy] = goal, W = map.cols, key = (cx, cy) => cy * W + cx;
  const end = free(map, ...cellOf(map, tx, ty)) ? [tx, ty] : center(map, gx, gy);
  if (clear(map, x, y, end[0], end[1])) return [end];
  const open = new MinHeap(), g = new Map(), from = new Map();
  const h = (cx, cy) => { const dx = Math.abs(cx - gx), dy = Math.abs(cy - gy); return Math.max(dx, dy) + 0.414 * Math.min(dx, dy); };
  g.set(key(...start), 0); open.push(h(...start), start);
  let found = false, steps = 0;
  while (open.size && steps++ < 20000) {
    const [cx, cy] = open.pop();
    if (cx === gx && cy === gy) { found = true; break; }
    const gc = g.get(key(cx, cy));
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      if (!dx && !dy) continue;
      const nx = cx + dx, ny = cy + dy;
      if (!free(map, nx, ny)) continue;
      if (dx && dy && (!free(map, cx + dx, cy) || !free(map, cx, cy + dy))) continue; // no cutting corners
      const ng = gc + (dx && dy ? 1.414 : 1), k = key(nx, ny);
      if (ng < (g.get(k) ?? Infinity)) { g.set(k, ng); from.set(k, [cx, cy]); open.push(ng + h(nx, ny), [nx, ny]); }
    }
  }
  if (!found) return [];
  const cells = [];
  for (let c = goal; c; c = from.get(key(...c))) cells.unshift(c);
  const pts = cells.map((c) => center(map, ...c));
  pts[pts.length - 1] = end;
  // straighten it: skip every point you can see past
  const out = [];
  let ax = x, ay = y, i = 0;
  while (i < pts.length) {
    let j = pts.length - 1;
    while (j > i && !clear(map, ax, ay, pts[j][0], pts[j][1])) j--;
    out.push(pts[j]);
    [ax, ay] = pts[j];
    i = j + 1;
  }
  return out;
}

class MinHeap {
  constructor() { this.a = []; }
  get size() { return this.a.length; }
  push(p, v) {
    const a = this.a; a.push([p, v]);
    let i = a.length - 1;
    while (i > 0) { const j = (i - 1) >> 1; if (a[j][0] <= a[i][0]) break; [a[i], a[j]] = [a[j], a[i]]; i = j; }
  }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      a[0] = last;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1, r = l + 1;
        let m = i;
        if (l < a.length && a[l][0] < a[m][0]) m = l;
        if (r < a.length && a[r][0] < a[m][0]) m = r;
        if (m === i) break;
        [a[i], a[m]] = [a[m], a[i]]; i = m;
      }
    }
    return top[1];
  }
}

// ---------------- people ----------------
export function person(p) {
  return { id: p.id, name: p.name, v: p.v, avatar: p.avatar, x: p.x, y: p.y, path: [], dir: "down", phase: 0, walking: false,
    emote: null, wave: 0, say: null, fish: p.fish || null, pet: p.pet || null, petAt: null, tea: p.tea || null };
}

// Walk someone towards (tx, ty).
export function goTo(map, who, tx, ty) {
  who.path = findPath(map, who.x, who.y, tx, ty);
  who.walking = who.path.length > 0;
}

// Moves everyone a bit along their path.
export function step(who, dt) {
  if (who.wave > 0) who.wave = Math.max(0, who.wave - dt);
  if (!who.path.length) { who.walking = false; return; }
  let left = SPEED * dt;
  while (left > 0 && who.path.length) {
    const [px, py] = who.path[0];
    const dx = px - who.x, dy = py - who.y, d = Math.hypot(dx, dy);
    if (d > 0.01) who.dir = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? "left" : "right") : (dy < 0 ? "up" : "down");
    if (d <= left) { who.x = px; who.y = py; who.path.shift(); left -= d; } else { who.x += (dx / d) * left; who.y += (dy / d) * left; left = 0; }
  }
  who.walking = who.path.length > 0;
  who.phase += dt;
}

// Which frame of the sheet: [column, row]
export function frame(who) {
  if (who.wave > 0 && !who.walking) return [Math.floor(who.wave * 5) % 2 ? 3 : 0, DIRS.down];
  if (!who.walking) return [0, DIRS[who.dir]];
  return [[1, 0, 2, 0][Math.floor(who.phase * 8) % 4], DIRS[who.dir]];
}

// ---------------- sheets ----------------
const sheets = new Map();

// The mini avatar sheet of someone, by day and by night (a little darker and bluer, like everything at night).
export function sheetOf(id, v) {
  const k = `${id}:${v}`;
  if (!sheets.has(k)) {
    const s = { ready: false };
    const img = new Image();
    img.onload = () => {
      const night = document.createElement("canvas");
      night.width = img.width; night.height = img.height;
      const c = night.getContext("2d");
      c.drawImage(img, 0, 0);
      c.globalCompositeOperation = "source-atop";
      c.fillStyle = "rgba(24, 30, 80, 0.3)";
      c.fillRect(0, 0, img.width, img.height);
      Object.assign(s, { ready: true, day: img, night });
    };
    img.src = `/api/plaza/mini/${id}.png?v=${encodeURIComponent(v || "")}`;
    sheets.set(k, s);
  }
  return sheets.get(k);
}

// ---------------- Discord pictures ----------------
const pics = new Map();

// Someone's Discord picture, for the little circle next to their name (null until it has loaded).
export function picOf(url) {
  if (!url) return null;
  if (!pics.has(url)) {
    const img = new Image();
    const p = { img, ready: false };
    img.onload = () => { p.ready = true; };
    img.referrerPolicy = "no-referrer";
    img.src = url;
    pics.set(url, p);
  }
  const p = pics.get(url);
  return p.ready ? p.img : null;
}

// Breaks text into lines that fit `max` pixels (long words are cut).
export function wrap(ctx, text, max, lines = 4) {
  const out = [];
  let line = "";
  for (const word of text.split(" ")) {
    let w = word;
    while (ctx.measureText(w).width > max) {
      let n = w.length - 1;
      while (n > 1 && ctx.measureText(w.slice(0, n)).width > max) n--;
      if (line) { out.push(line); line = ""; }
      out.push(w.slice(0, n)); w = w.slice(n);
    }
    const next = line ? `${line} ${w}` : w;
    if (ctx.measureText(next).width > max && line) { out.push(line); line = w; } else line = next;
  }
  if (line) out.push(line);
  if (out.length > lines) { out.length = lines; out[lines - 1] = out[lines - 1].replace(/.?$/, "…"); }
  return out;
}
