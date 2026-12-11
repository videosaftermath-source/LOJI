// Same Worker as index.js, but the site's files are bundled inside it (see embed.mjs).
import Worker, { Plaza } from "./index.js";

export { Plaza }; // the live Plaza (a Durable Object)
import Files, { ART } from "./assets.generated.js";
import { keyOf } from "./files.mjs";

const Decoded = new Map();
function Body(path) {
  if (!Decoded.has(path)) Decoded.set(path, Uint8Array.from(atob(Files[path].b64), (c) => c.charCodeAt(0)));
  return Decoded.get(path);
}

// The art lives in Workers KV (binding FILES; see files.mjs), the rest is bundled in. Each picture's key carries its
// hash, so KV can keep its edge copy for a day without ever serving an old version. The browser keeps it an hour and
// then asks again with its etag: an unchanged picture is a tiny 304.
async function FromKV(env, request, pathname) {
  const Hash = ART[pathname];
  if (!env.FILES || !Hash) return null;
  const Headers_ = { "cache-control": "public, max-age=3600", etag: `"${Hash}"` };
  if (request.headers.get("if-none-match") === `"${Hash}"`) return new Response(null, { status: 304, headers: Headers_ });
  const { value, metadata } = await env.FILES.getWithMetadata(keyOf(pathname, Hash), { type: "stream", cacheTtl: 86400 });
  if (!value) return null;
  return new Response(value, { headers: { ...Headers_, "content-type": metadata?.type || "application/octet-stream" } });
}

const Assets = (env) => ({
  async fetch(request) {
    const { pathname } = new URL(request.url);
    if (!Files[pathname]) {
      const Art = await FromKV(env, request, pathname);
      if (Art) return Art;
    }
    // Unknown paths without a file extension are app pages: serve index.html (single-page app).
    const Path = Files[pathname] ? pathname : /\.[a-z0-9]+$/i.test(pathname) ? null : "/index.html";
    if (!Path) return new Response("Not found", { status: 404, headers: { "cache-control": "no-store" } });
    // the page itself is asked for again every time, so a deploy shows up at once (its scripts, under /assets/, keep for good)
    const Cache = Path.startsWith("/assets/") ? "public, max-age=31536000, immutable" : Path.endsWith(".html") ? "no-cache" : "public, max-age=300";
    return new Response(Body(Path), { headers: { "content-type": Files[Path].type, "cache-control": Cache } });
  },
});

export default {
  fetch(request, env, ctx) {
    return Worker.fetch(request, { ...env, ASSETS: env.ASSETS || Assets(env) }, ctx);
  },
};
