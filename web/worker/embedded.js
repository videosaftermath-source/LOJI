// Same Worker as index.js, but the site's files are bundled inside it (see embed.mjs).
import Worker, { Plaza } from "./index.js";

export { Plaza }; // the live Plaza (a Durable Object)
import Files from "./assets.generated.js";

const Decoded = new Map();
function Body(path) {
  if (!Decoded.has(path)) Decoded.set(path, Uint8Array.from(atob(Files[path].b64), (c) => c.charCodeAt(0)));
  return Decoded.get(path);
}

const Assets = {
  async fetch(request) {
    const { pathname } = new URL(request.url);
    // Unknown paths without a file extension are app pages: serve index.html (single-page app).
    const Path = Files[pathname] ? pathname : /\.[a-z0-9]+$/i.test(pathname) ? null : "/index.html";
    if (!Path) return new Response("Not found", { status: 404 });
    const Cache = Path.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "public, max-age=300";
    return new Response(Body(Path), { headers: { "content-type": Files[Path].type, "cache-control": Cache } });
  },
};

export default {
  fetch(request, env, ctx) {
    return Worker.fetch(request, { ...env, ASSETS: env.ASSETS || Assets }, ctx);
  },
};
