// Bridge for a domain that lives in another Cloudflare account (sotanosocial.uk).
// It passes every request to the real website (the "loji" Worker) and back, so the browser only ever sees the domain.
// Deploy it in the account that owns the domain and add the domain under the Worker's Settings → Domains & Routes.
const TARGET = "https://loji.lojibot.workers.dev";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    // www.sotanosocial.uk -> sotanosocial.uk, so the login cookie is always on one address.
    if (url.hostname.startsWith("www.")) { url.hostname = url.hostname.slice(4); return Response.redirect(url, 301); }
    const target = new URL(url.pathname + url.search, TARGET);
    const headers = new Headers(request.headers);
    // The website only accepts changes coming from its own pages: tell it they came from its own address.
    if (headers.get("origin") === url.origin) headers.set("origin", target.origin);
    headers.delete("host");
    const answer = await fetch(target, {
      method: request.method,
      headers,
      body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
      redirect: "manual",
    });
    const out = new Response(answer.body, answer);
    const location = out.headers.get("location");
    if (location?.startsWith(TARGET)) out.headers.set("location", url.origin + location.slice(TARGET.length));
    return out;
  },
};
