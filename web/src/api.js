// Small helper to talk to the bot through the Worker (/api/...).
export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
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
  if (!res.ok) throw new ApiError(res.status, data?.error || "Algo salió mal");
  return data;
}

export const LOGIN_URL = "/api/auth/login";

export function formatNumber(n) {
  return new Intl.NumberFormat("es-ES").format(n ?? 0);
}
