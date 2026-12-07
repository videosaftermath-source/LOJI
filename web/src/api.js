// Small helper to talk to the bot through the Worker (/api/...).
export class ApiError extends Error {
  constructor(status, message, relogin = false) {
    super(message);
    this.status = status;
    this.relogin = relogin; // admin actions need a login from the last 72 hours
  }
}

export async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    credentials: "same-origin",
    headers: options.body ? { "content-type": "application/json" } : undefined,
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    // not JSON (e.g. the Worker couldn't reach the bot)
  }
  if (!res.ok) throw new ApiError(res.status, data?.error || "Algo salió mal", data?.relogin === true);
  return data;
}

export const LOGIN_URL = "/api/auth/login"; // old links; the buttons use login()

// Log in with Discord: ask the bot for Discord's address and go there from this page.
export async function login(e) {
  e?.preventDefault?.();
  try {
    const { url } = await api("/auth/start", { method: "POST", body: {} });
    if (url?.startsWith("https://discord.com/")) return window.location.assign(url);
  } catch {
    // the bot is offline: the old way at least shows why
  }
  window.location.assign(LOGIN_URL);
}

export function formatNumber(n) {
  return new Intl.NumberFormat("es-ES").format(n ?? 0);
}
