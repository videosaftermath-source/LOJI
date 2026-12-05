const DATE = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric" });
const SHORT = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short" });

export const day = (iso) => (iso ? DATE.format(new Date(iso)).replace(".", "") : "—");
export const short = (iso) => (iso ? SHORT.format(new Date(iso)).replace(".", "") : "—");

export function ago(iso) {
  if (!iso) return "—";
  const s = Math.max(1, Math.round((Date.now() - new Date(iso)) / 1000));
  if (s < 3600) return `hace ${Math.max(1, Math.round(s / 60))} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  if (s < 86400 * 60) return `hace ${Math.round(s / 86400)} d`;
  return day(iso);
}

export function left(iso) {
  const s = (new Date(iso) - Date.now()) / 1000;
  if (s <= 0) return "terminada";
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600);
  return d ? `quedan ${d} d ${h} h` : `quedan ${Math.max(1, h)} h`;
}

// "3 meses", "1 año y 2 meses", "12 días" (same words as the bot's profile).
export function since(iso) {
  if (!iso) return "—";
  const days = Math.max(0, Math.floor((Date.now() - new Date(iso)) / 86400000));
  const y = Math.floor(days / 365), m = Math.floor((days % 365) / 30);
  if (y) return `${y} año${y > 1 ? "s" : ""}${m ? ` y ${m} mes${m > 1 ? "es" : ""}` : ""}`;
  if (m) return `${m} mes${m > 1 ? "es" : ""}`;
  return days === 0 ? "hoy" : `${days} día${days > 1 ? "s" : ""}`;
}
