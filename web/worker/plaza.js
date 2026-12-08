// The Plaza, live: one Durable Object holds everyone walking around and tells the others where they go.
//
// The Worker checks who you are with the bot (/api/plaza/me) before you get here, and passes it in X-Plaza-Who.
// It uses WebSocket hibernation, so an empty or quiet Plaza costs nothing while nobody sends anything.
//
// Messages (JSON), browser -> Plaza:
//   {t: "move", x, y, tx, ty}  where you are and where you're walking to (each browser finds the path itself)
//   {t: "emote", e}           a reaction from EMOTES, or "wave"
// Plaza -> browser:
//   {t: "hi", me, people}     on arrival: everyone who's here
//   {t: "join", p} {t: "leave", id} {t: "move", id, x, y, tx, ty} {t: "emote", id, e}

const EMOTES = new Set(["wave", "❤️", "😂", "😮", "👍", "🎉", "😢", "🔥", "✨"]);
const SIZE = [1024, 640];
const MAX_PEOPLE = 60;
const BURST = 12; // messages allowed per 4 seconds per person

const num = (v, max) => (Number.isFinite(v) ? Math.max(0, Math.min(max, Math.round(v))) : null);

export class Plaza {
  constructor(ctx, env) {
    this.ctx = ctx;
    this.env = env;
  }

  people(except) {
    const out = [];
    for (const ws of this.ctx.getWebSockets()) {
      const p = ws.deserializeAttachment();
      if (p && p.id !== except && p.ready) out.push(Public(p));
    }
    return out;
  }

  send(ws, msg) {
    try { ws.send(JSON.stringify(msg)); } catch { /* gone */ }
  }

  broadcast(msg, except) {
    const text = JSON.stringify(msg);
    for (const ws of this.ctx.getWebSockets()) {
      if (ws === except) continue;
      try { ws.send(text); } catch { /* gone */ }
    }
  }

  async fetch(request) {
    if (request.headers.get("upgrade") !== "websocket") return new Response("Expected a WebSocket", { status: 426 });
    let who;
    try { who = JSON.parse(decodeURIComponent(request.headers.get("x-plaza-who") || "")); } catch { who = null; }
    if (!who?.id) return new Response("Who are you?", { status: 401 });
    // One window per person: a new one replaces the old.
    let count = 0;
    for (const ws of this.ctx.getWebSockets()) {
      const p = ws.deserializeAttachment();
      if (p?.id === who.id) {
        try { ws.close(4000, "Abriste la Plaza en otra ventana"); } catch { /* already closed */ }
      } else count++;
    }
    if (count >= MAX_PEOPLE) return new Response("La Plaza está llena", { status: 503 });
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    const spawn = [[512, 270], [470, 276], [556, 276], [430, 266], [600, 266], [512, 284]][Math.floor(Math.random() * 6)];
    const me = { id: who.id, name: String(who.name || "Alguien").slice(0, 40), v: String(who.v || ""), x: spawn[0], y: spawn[1],
      tx: spawn[0], ty: spawn[1], ready: true, n: 0, since: Date.now() };
    server.serializeAttachment(me);
    this.send(server, { t: "hi", me: Public(me), people: this.people(me.id) });
    this.broadcast({ t: "join", p: Public(me) }, server);
    return new Response(null, { status: 101, webSocket: client });
  }

  async webSocketMessage(ws, data) {
    const me = ws.deserializeAttachment();
    if (!me) return;
    // a little rate limit, kept on the socket itself
    const now = Date.now();
    if (now - me.since > 4000) { me.since = now; me.n = 0; }
    if (++me.n > BURST) { ws.serializeAttachment(me); return; }
    let m;
    try { m = JSON.parse(typeof data === "string" ? data : new TextDecoder().decode(data)); } catch { return; }
    if (m?.t === "move") {
      const x = num(m.x, SIZE[0]), y = num(m.y, SIZE[1]), tx = num(m.tx, SIZE[0]), ty = num(m.ty, SIZE[1]);
      if ([x, y, tx, ty].some((v) => v === null)) return;
      Object.assign(me, { x, y, tx, ty });
      ws.serializeAttachment(me);
      this.broadcast({ t: "move", id: me.id, x, y, tx, ty }, ws);
    } else if (m?.t === "emote" && EMOTES.has(m.e)) {
      ws.serializeAttachment(me);
      this.broadcast({ t: "emote", id: me.id, e: m.e }, ws);
    } else if (m?.t === "ping") {
      ws.serializeAttachment(me);
      this.send(ws, { t: "pong" });
    }
  }

  async webSocketClose(ws) {
    this.leave(ws);
  }

  async webSocketError(ws) {
    this.leave(ws);
  }

  leave(ws) {
    const me = ws.deserializeAttachment();
    if (!me) return;
    ws.serializeAttachment(null);
    // the same person may still be here in a newer window
    const still = this.ctx.getWebSockets().some((o) => o !== ws && o.deserializeAttachment()?.id === me.id);
    if (!still) this.broadcast({ t: "leave", id: me.id }, ws);
    try { ws.close(1000, "bye"); } catch { /* already closed */ }
  }
}

function Public(p) {
  return { id: p.id, name: p.name, v: p.v, x: p.x, y: p.y, tx: p.tx, ty: p.ty };
}

// The door to the Plaza, in the Worker: who you are (asked to the bot with your session), then into the room.
export async function PlazaLive(request, env, url, ask) {
  if (request.headers.get("upgrade") !== "websocket") return new Response("Expected a WebSocket", { status: 426 });
  if (request.headers.get("origin") !== url.origin) return new Response("Origen no permitido", { status: 403 });
  if (!env.PLAZA) return new Response("La Plaza no está disponible", { status: 503 });
  const answer = await ask(new Request(new URL("/api/plaza/me", url), { headers: { cookie: request.headers.get("cookie") || "" } }));
  if (!answer.ok) return new Response("Entra con Discord", { status: answer.status === 401 ? 401 : 502 });
  const who = await answer.json();
  const stub = env.PLAZA.get(env.PLAZA.idFromName("plaza"));
  // header values must be plain ASCII: names can have accents and emoji
  const headers = new Headers({ upgrade: "websocket", "x-plaza-who": encodeURIComponent(JSON.stringify(who)) });
  return stub.fetch("https://plaza/live", { headers });
}
