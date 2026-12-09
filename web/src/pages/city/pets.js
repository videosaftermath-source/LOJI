// The companions (core/city/companions.py): their sprites (tools/companions.py → /pets/) and how they move.
// "big" for the house, the shop and the profile; "mini" for the Plaza. All drawings look to the right.

let atlas = null, day = null, night = null, loading = null;

export function loadPets() {
  if (!loading) {
    loading = (async () => {
      const a = await (await fetch("/pets/atlas.json")).json();
      const img = await new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = `/pets/sheet.png?v=${a.v || ""}`; });
      const n = document.createElement("canvas");
      n.width = img.width; n.height = img.height;
      const c = n.getContext("2d");
      c.drawImage(img, 0, 0);
      c.globalCompositeOperation = "source-atop"; // a little darker and bluer at night, like the rest
      c.fillStyle = "rgba(24, 30, 80, 0.3)";
      c.fillRect(0, 0, n.width, n.height);
      atlas = a; day = img; night = n;
      return a;
    })().catch((e) => { loading = null; throw e; });
  }
  return loading;
}

export const petsReady = () => !!atlas;
export const petAtlas = () => atlas;
export const petSheet = () => day;

/** Draws a pet standing at (x, y) (its feet). t: seconds, for the animation. */
export function drawPet(g, id, size, x, y, { walking = false, t = 0, flip = false, dark = false, scale = 1 } = {}) {
  const P = atlas?.pets?.[id];
  if (!P) return;
  const list = P[size][walking ? "walk" : "idle"];
  const n = list.length, i = Math.floor(Math.max(0, t) * (walking ? 10 : 4)) % n; // t can come a hair below 0
  const [sx, sy, w, h] = list[i];
  // one drawing only: it hops while it walks
  const hop = walking && n === 1 ? -Math.abs(Math.sin(t * 11)) * (size === "mini" ? 2 : 4) : 0;
  const dw = w * scale, dh = h * scale;
  g.save();
  g.translate(Math.round(x), Math.round(y + hop));
  if (flip) g.scale(-1, 1);
  g.drawImage(dark ? night : day, sx, sy, w, h, Math.round(-dw / 2), Math.round(-dh), dw, dh);
  g.restore();
}

// ---------------- following someone around the Plaza ----------------
const GAP = 13; // map px behind its owner, along the way they walked
const CRUMBS = 60;

/** Moves someone's pet after them: it walks on their footprints, so it never cuts through a wall. */
export function follow(who, dt) {
  if (!who.pet) { who.petAt = null; return null; }
  let s = who.petAt;
  if (!s || Math.hypot(s.x - who.x, s.y - who.y) > 120) { // just arrived, or jumped: start next to them
    s = who.petAt = { x: who.x - GAP, y: who.y + 1, trail: [[who.x - GAP, who.y + 1], [who.x, who.y]], walking: false, flip: false, t: Math.random() * 5 };
  }
  const last = s.trail[s.trail.length - 1];
  if (Math.hypot(who.x - last[0], who.y - last[1]) > 1) { s.trail.push([who.x, who.y]); if (s.trail.length > CRUMBS) s.trail.shift(); }
  // the point GAP px back along the trail
  let need = GAP, tx = s.trail[0][0], ty = s.trail[0][1];
  for (let i = s.trail.length - 1; i > 0; i--) {
    const [ax, ay] = s.trail[i], [bx, by] = s.trail[i - 1];
    const d = Math.hypot(ax - bx, ay - by);
    if (d >= need) { tx = ax + ((bx - ax) * need) / d; ty = ay + ((by - ay) * need) / d; need = 0; break; }
    need -= d;
  }
  const dx = tx - s.x, dy = ty - s.y, d = Math.hypot(dx, dy);
  const speed = Math.max(55, d * 5);
  if (d > 0.6) {
    const k = Math.min(1, (speed * dt) / d);
    s.x += dx * k; s.y += dy * k;
    if (Math.abs(dx) > 0.3) s.flip = dx < 0;
    s.walking = true;
  } else {
    s.walking = false;
    if (!who.walking && Math.abs(who.x - s.x) > 1) s.flip = who.x < s.x; // waiting: looks at its owner
  }
  s.t += dt;
  return s;
}

// ---------------- in a house: it pads around its owner ----------------
/** Where a pet stands next to someone in a house (screen px of the room), at time t. */
export function besideOwner(fx, fy, t, seed) {
  const a = t * 0.45 + seed, v = Math.cos(a);
  return { x: fx + 18 + Math.sin(a) * 12, y: fy + 3 + Math.sin(a * 0.7) * 2, walking: Math.abs(v) > 0.35, flip: v < 0 };
}
