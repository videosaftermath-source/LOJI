// Same Worker as index.js, but the site's files are bundled inside it (see embed.mjs).
import Worker, { Plaza } from "./index.js";

export { Plaza }; // the live Plaza (a Durable Object)
import Files from "./assets.generated.js";
import { PREFIX, inKV } from "./files.mjs";

const Decoded = new Map();
function Body(path) {
  if (!Decoded.has(path)) Decoded.set(path, Uint8Array.from(atob(Files[path].b64), (c) => c.charCodeAt(0)));
  return Decoded.get(path);
}

// The art lives in Workers KV (binding FILES; see files.mjs), the rest is bundled in. A day in the browser's cache, and
// KV keeps its own copy at the edge, so a picture costs one Worker request per person per day at most.
async function FromKV(env, pathname) {
  if (!env.FILES || !inKV(pathname)) return null;
  const { value, metadata } = await env.FILES.getWithMetadata(PREFIX + pathname, { type: "stream", cacheTtl: 86400 });
  if (!value) return null;
  return new Response(value, { headers: { "content-type": metadata?.type || "application/octet-stream", "cache-control": "public, max-age=86400", etag: `"${metadata?.hash || ""}"` } });
}

const Assets = (env) => ({
  async fetch(request) {
    const { pathname } = new URL(request.url);
    if (!Files[pathname]) {
      const Art = await FromKV(env, pathname);
      if (Art) return Art;
    }
    // Unknown paths without a file extension are app pages: serve index.html (single-page app).
    const Path = Files[pathname] ? pathname : /\.[a-z0-9]+$/i.test(pathname) ? null : "/index.html";
    if (!Path) return new Response("Not found", { status: 404, headers: { "cache-control": "no-store" } });
    const Cache = Path.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "public, max-age=300";
    return new Response(Body(Path), { headers: { "content-type": Files[Path].type, "cache-control": Cache } });
  },
});

export default {
  fetch(request, env, ctx) {
    return Worker.fetch(request, { ...env, ASSETS: env.ASSETS || Assets(env) }, ctx);
  },
};
