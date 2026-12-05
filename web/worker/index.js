// Cloudflare Worker: serves the website (the files in dist/) and forwards /api/* to the bot.
//
// The bot is reached in one of two ways:
//   - LOJI_API: a Workers VPC binding to the Cloudflare Tunnel that runs next to the bot (no domain needed).
//   - LOJI_API_URL: a public address of the tunnel, e.g. https://api.yourdomain.com (if you own a domain).
// Every request carries WEB_SECRET, so the bot ignores anything that didn't come through here.

const SECRET_HEADER = "x-loji-secret";
const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

function Json(status, error) {
  return new Response(JSON.stringify({ error }), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

async function Proxy(request, env, url) {
  if (!env.WEB_SECRET) return Json(500, "Falta WEB_SECRET en el Worker");
  // Changes (bets, sanctions...) only from our own pages: blocks other sites posting on your behalf.
  if (!SAFE.has(request.method)) {
    const Origin = request.headers.get("origin");
    if (Origin !== url.origin) return Json(403, "Origen no permitido");
  }
  const Headers_ = new Headers(request.headers);
  Headers_.set(SECRET_HEADER, env.WEB_SECRET);
  Headers_.delete("host");
  const Init = {
    method: request.method,
    headers: Headers_,
    body: SAFE.has(request.method) ? undefined : request.body,
    redirect: "manual",
  };
  const Path = url.pathname + url.search;
  try {
    if (env.LOJI_API) return await env.LOJI_API.fetch("http://loji-api" + Path, Init);
    if (env.LOJI_API_URL) return await fetch(env.LOJI_API_URL.replace(/\/$/, "") + Path, Init);
    return Json(500, "El Worker no sabe dónde está el bot (LOJI_API o LOJI_API_URL)");
  } catch (e) {
    return Json(502, "El bot no responde ahora mismo. Prueba en un rato.");
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/api/")) return Proxy(request, env, url);
    return env.ASSETS.fetch(request);
  },
};
