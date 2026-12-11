// Cloudflare Worker: serves the website (the files in dist/) and forwards /api/* to the bot.
//
// The bot is reached in one of two ways:
//   - LOJI_API: a Workers VPC binding to the Cloudflare Tunnel that runs next to the bot (no domain needed).
//   - LOJI_API_URL: a public address of the tunnel, e.g. https://api.yourdomain.com (if you own a domain).
// Every request carries WEB_SECRET, so the bot ignores anything that didn't come through here.

import { Plaza, PlazaFromDiscord, PlazaLive, PlazaSay, PlazaTea } from "./plaza.js";

export { Plaza };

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

// Background music (web/music/*.m4a, too big to ship inside the Worker): kept in Workers KV (binding MUSIC), uploaded
// with `npm run music:upload`. Answers Range requests, which Safari needs to play audio.
async function Music(request, env, url) {
  const Name = url.pathname.slice("/music/".length);
  if (!env.MUSIC || !/^[a-z0-9-]+\.m4a$/.test(Name)) return new Response("Not found", { status: 404 });
  const Body = await env.MUSIC.get(Name, { type: "arrayBuffer", cacheTtl: 86400 });
  if (!Body) return new Response("Not found", { status: 404 });
  const Size = Body.byteLength;
  const Headers_ = { "content-type": "audio/mp4", "accept-ranges": "bytes", "cache-control": "public, max-age=604800" };
  const Range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("range") || "");
  if (Range && (Range[1] || Range[2])) {
    let Start = Range[1] ? Number(Range[1]) : Size - Number(Range[2]);
    let End = Range[1] && Range[2] ? Math.min(Number(Range[2]), Size - 1) : Size - 1;
    Start = Math.max(0, Start);
    if (Start > End || Start >= Size) return new Response(null, { status: 416, headers: { "content-range": `bytes */${Size}` } });
    return new Response(request.method === "HEAD" ? null : Body.slice(Start, End + 1), {
      status: 206, headers: { ...Headers_, "content-range": `bytes ${Start}-${End}/${Size}`, "content-length": String(End - Start + 1) },
    });
  }
  return new Response(request.method === "HEAD" ? null : Body, { headers: { ...Headers_, "content-length": String(Size) } });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/plaza/live") return PlazaLive(request, env, url, (r) => Proxy(r, env, new URL(r.url)));
    if (url.pathname === "/api/plaza/say" && request.method === "POST") return PlazaSay(request, env, url, (r) => Proxy(r, env, url));
    if (url.pathname === "/api/plaza/tea/buy" && request.method === "POST") return PlazaTea(request, env, url, (r) => Proxy(r, env, url));
    if (url.pathname === "/api/plaza/discord") return PlazaFromDiscord(request, env);
    if (url.pathname.startsWith("/api/")) return Proxy(request, env, url);
    if (url.pathname.startsWith("/music/")) return Music(request, env, url);
    return env.ASSETS.fetch(request);
  },
};
