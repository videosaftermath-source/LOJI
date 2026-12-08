// The avatars, drawn from the layers of core/city/avatar.py (web/public/city/avatar): every sprite has the same size
// and the same feet, so a look is its layers stacked (the same order as Layers there):
// body -> eyes -> shoes -> bottom -> top (or an outfit) -> hair (cut under a hat) -> face -> head.
let cache = null;
export function loadAvatarSprites() {
  cache ||= (async () => {
    const atlas = await (await fetch("/city/avatar/atlas.json", { cache: "no-cache" })).json();
    const sheet = await new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = `/city/avatar/sheet.png?v=${atlas.v || ""}`; });  // v: the sheet's hash, so no browser mixes an old sheet with a new atlas
    return { atlas, sheet };
  })();
  return cache;
}

export function layers(look, atlas) {
  const b = look.body;
  const out = [`body:${b}:${look.skin}`, `eyes:${b}:${look.eyes}`];
  if (look.outfit) out.push(`item:${look.outfit}:${b}`);
  else for (const s of ["shoes", "bottom", "top"]) if (look[s]) out.push(`item:${look[s]}:${b}`);
  const hat = look.head && atlas?.hats?.includes(look.head);
  out.push(`hair:${look.hair}:${look.hair_color}${hat ? ":gorro" : ""}`);
  if (look.face) out.push(`item:${look.face}:${b}`);
  if (look.head) out.push(`item:${look.head}:${b}`);
  return out;
}

// Draw a look with its feet at (x, y), `scale` pixels per sprite pixel.
export function drawAvatar(g, av, look, x, y, scale = 1) {
  const [w, h] = av.atlas.size, [fx, fy] = av.atlas.feet;
  for (const name of layers(look, av.atlas)) {
    const s = av.atlas.sprites[name];
    if (s) g.drawImage(av.sheet, s[0], s[1], w, h, x - fx * scale, y - fy * scale, w * scale, h * scale);
  }
}

// A look on its own canvas (previews and the shop's cards).
export function paint(canvas, av, look, { crop = false } = {}) {
  if (!canvas || !av || !look) return;
  const g = canvas.getContext("2d");
  const [w, h] = av.atlas.size, [fx, fy] = av.atlas.feet;
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.imageSmoothingEnabled = false;
  // crop: just the body from the neck down, for clothes
  const top = crop ? av.atlas.neck ?? 26 : 0, H = h - top;
  const k = Math.floor(Math.min(canvas.width / w, canvas.height / H)) || 1;
  const x = (canvas.width - w * k) / 2 + fx * k, y = (canvas.height - H * k) / 2 + (fy - top) * k;
  g.save();
  if (crop) { g.beginPath(); g.rect(0, (canvas.height - H * k) / 2, canvas.width, H * k); g.clip(); }
  drawAvatar(g, av, look, Math.round(x), Math.round(y), k);
  g.restore();
}
