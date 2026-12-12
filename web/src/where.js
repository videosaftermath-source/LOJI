// Where you are on the website, for your profile's "En la Plaza ahora" (POST /api/me/where, core/profile_extras.py).
// The page says it when it changes and again every minute while it's open and visible; the server forgets it after
// three minutes without news.
import { api } from "./api.js";

let current = null, sent = null, timer = null;

function send(force) {
  const w = document.visibilityState === "visible" ? current : null;
  if (!force && w === sent) return;
  sent = w;
  api("/me/where", { method: "POST", body: { where: w } }).catch(() => { sent = undefined; });
}

export function setWhere(where) {
  if (where === current) return;
  current = where || null;
  send(false);
  clearInterval(timer);
  if (current) timer = setInterval(() => document.visibilityState === "visible" && send(true), 60000);
}

if (typeof document !== "undefined") document.addEventListener("visibilitychange", () => send(false));

// "hace 3 h"
export function ago(iso) {
  if (!iso) return null;
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 90) return "hace un momento";
  const m = s / 60, h = m / 60, d = h / 24;
  if (m < 60) return `hace ${Math.round(m)} min`;
  if (h < 24) return `hace ${Math.round(h)} h`;
  if (d < 30) return `hace ${Math.round(d)} ${Math.round(d) === 1 ? "día" : "días"}`;
  return `el ${new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" })}`;
}
