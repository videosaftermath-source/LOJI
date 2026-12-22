// The Plaza, live: one Durable Object holds everyone walking around and tells the others where they go.
//
// The Worker checks who you are with the bot (/api/plaza/me) before you get here, and passes it in X-Plaza-Who.
// It uses WebSocket hibernation, so an empty or quiet Plaza costs nothing while nobody sends anything.
//
// Messages (JSON), browser -> Plaza:
//   {t: "move", x, y, tx, ty}  where you are and where you're walking to (each browser finds the path itself)
//   {t: "emote", e}           a reaction from EMOTES, or "wave"
//   {t: "fish", s, side, fx, fy}  fishing at a pier's end (s: idle, wait, bite, reel, off); {t: "catch", f} what you caught
//   {t: "room", r, x, y}      you went into another room (ROOMS) through the same connection, standing at x, y
// Plaza -> browser:
//   {t: "hi", me, people, chat}  on arrival: everyone who's here, and the last chat messages
//   {t: "room", r, people}       you're now in room r, with these people
//   {t: "join", p} {t: "leave", id} {t: "move", id, x, y, tx, ty} {t: "emote", id, e}
//   {t: "say", m} {t: "delete", mids} {t: "chat", on, channel}
//   {t: "tea", id, tea}       someone has a tea in their hand now ({id, until}; bought from Xiao Yue, see PlazaTea)
//
// Rooms: the square, its minigames and the places to walk in all share this one connection (and this one object),
// so going through a door is one message, not a new connection. Moves, reactions and fishing reach only your
// room; the chat reaches everyone.
//
// Chat messages don't come through the socket: the bot checks them (POST /api/plaza/say, or a message in the
// Discord channel) and the Worker hands them here with POST /event. See core/city/chat.py.

const EMOTES = new Set(["wave", "❤️", "😂", "😮", "👍", "🎉", "😢", "🔥", "✨"]);
const SIZE = [1024, 576]; // the Plaza's map (web/public/plaza/plaza.json)
// where people appear: the same as "spawn" in plaza.json (core/city/plaza_art.py)
const SPAWN = [[522, 340], [480, 340], [566, 340], [410, 300], [622, 300], [522, 226]];
const MAX_PEOPLE = 60;
const BURST = 12; // messages allowed per 4 seconds per person
const FISH_STATES = new Set(["idle", "wait", "bite", "reel", "off"]);
const HISTORY = 50;
const ROOMS = new Set(["plaza", "vias", "ramen", "te", "sacos"]); // chat messages kept for whoever arrives

const num = (v, max) => (Number.isFinite(v) ? Math.max(0, Math.min(max, Math.round(v))) : null);

export class Plaza {
  constructor(ctx, env) {
    this.ctx = ctx;
    this.env = env;
    // "ping" gets its "pong" without waking the room up (a pong costs nothing; a woken room does)
    this.ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));
  }

  people(except, room) {
    const out = [];
    for (const ws of this.ctx.getWebSockets()) {
      const p = ws.deserializeAttachment();
      if (p && p.id !== except && p.ready && RoomOf(p) === room) out.push(Public(p));
    }
    return out;
  }

  send(ws, msg) {
    try { ws.send(JSON.stringify(msg)); } catch { /* gone */ }
  }

  // to everyone, or only to those in one room
  broadcast(msg, except, room) {
    const text = JSON.stringify(msg);
    for (const ws of this.ctx.getWebSockets()) {
      if (ws === except) continue;
      if (room && RoomOf(ws.deserializeAttachment()) !== room) continue;
      try { ws.send(text); } catch { /* gone */ }
    }
  }

  async fetch(request) {
    if (new URL(request.url).pathname === "/event") return this.event(await request.json());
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
    const spawn = SPAWN[Math.floor(Math.random() * SPAWN.length)];
    const me = { id: who.id, name: String(who.name || "Alguien").slice(0, 40), v: String(who.v || ""), avatar: Url(who.avatar), pet: PetId(who.pet), tea: Tea(who.tea), x: spawn[0], y: spawn[1],
      tx: spawn[0], ty: spawn[1], room: "plaza", ready: true, n: 0, since: Date.now() };
    server.serializeAttachment(me);
    this.send(server, { t: "hi", me: Public(me), people: this.people(me.id, "plaza"), chat: (await this.ctx.storage.get("chat")) || [] });
    this.broadcast({ t: "join", p: Public(me) }, server, "plaza");
    return new Response(null, { status: 101, webSocket: client });
  }

  // A chat message (already checked by the bot), a deletion from Discord, or the chat turned on or off.
  async event(e) {
    if (e?.t === "say" && e.m?.text) {
      const m = { id: String(e.m.id || ""), name: String(e.m.name || "Alguien").slice(0, 80), avatar: Url(e.m.avatar),
        text: String(e.m.text).slice(0, 300), from: e.m.from === "discord" ? "discord" : "plaza", mid: e.m.mid ? String(e.m.mid) : null,
        ts: Number(e.m.ts) || Date.now() };
      const chat = (await this.ctx.storage.get("chat")) || [];
      chat.push(m);
      await this.ctx.storage.put("chat", chat.slice(-HISTORY));
      this.broadcast({ t: "say", m });
    } else if (e?.t === "delete" && Array.isArray(e.mids)) {
      const mids = new Set(e.mids.map(String));
      const chat = (await this.ctx.storage.get("chat")) || [];
      await this.ctx.storage.put("chat", chat.filter((m) => !mids.has(m.mid)));
      this.broadcast({ t: "delete", mids: [...mids] });
    } else if (e?.t === "tea" && e.id) {
      // a tea bought in the Casa de té (the bot said yes): in their hand, for everyone to see
      const id = String(e.id), tea = Tea(e.tea);
      for (const ws of this.ctx.getWebSockets()) {
        const p = ws.deserializeAttachment();
        if (p?.id === id) { p.tea = tea; ws.serializeAttachment(p); }
      }
      this.broadcast({ t: "tea", id, tea });
    } else if (e?.t === "chat") {
      if (!e.on) await this.ctx.storage.delete("chat");
      this.broadcast({ t: "chat", on: !!e.on, channel: e.channel ? String(e.channel).slice(0, 100) : null });
    } else return new Response("?", { status: 400 });
    return new Response("ok");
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
      this.broadcast({ t: "move", id: me.id, x, y, tx, ty }, ws, RoomOf(me));
    } else if (m?.t === "emote" && EMOTES.has(m.e)) {
      ws.serializeAttachment(me);
      this.broadcast({ t: "emote", id: me.id, e: m.e }, ws, RoomOf(me));
    } else if (m?.t === "fish" && FISH_STATES.has(m.s)) {
      // fishing at the end of a pier: others see the rod, the float and the fight
      const side = m.side === "left" ? "left" : "right";
      const fx = num(m.fx, SIZE[0]), fy = num(m.fy, SIZE[1]);
      me.fish = m.s === "off" ? null : { s: m.s, side, fx, fy };
      ws.serializeAttachment(me);
      this.broadcast({ t: "fish", id: me.id, s: m.s, side, fx, fy }, ws, RoomOf(me));
    } else if (m?.t === "catch" && typeof m.f === "string") {
      // a catch also puts the rod back up (one message instead of two)
      if (me.fish) me.fish = { ...me.fish, s: "idle", fx: null, fy: null };
      ws.serializeAttachment(me);
      this.broadcast({ t: "catch", id: me.id, f: m.f.slice(0, 48) }, ws, RoomOf(me));
    } else if (m?.t === "room" && ROOMS.has(m.r)) {
      // through a door: the old room sees you leave, the new one sees you arrive
      const from = RoomOf(me);
      const x = num(m.x, SIZE[0]), y = num(m.y, SIZE[1]);
      if (x !== null && y !== null) Object.assign(me, { x, y, tx: x, ty: y });
      me.room = m.r;
      me.fish = null;
      ws.serializeAttachment(me);
      if (from !== m.r) {
        this.broadcast({ t: "leave", id: me.id }, ws, from);
        this.broadcast({ t: "join", p: Public(me) }, ws, m.r);
      }
      this.send(ws, { t: "room", r: m.r, people: this.people(me.id, m.r) });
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
    if (!still) this.broadcast({ t: "leave", id: me.id }, ws, RoomOf(me));
    try { ws.close(1000, "bye"); } catch { /* already closed */ }
  }
}

// A tea in someone's hand: {id, until} (core/city/tea.py), or nothing
function Tea(v) {
  return v && typeof v.id === "string" && /^[a-z]{1,16}$/.test(v.id) && Number.isFinite(v.until) ? { id: v.id, until: v.until } : null;
}

function RoomOf(p) {
  return p?.room || "plaza";
}

// The pet walking with someone (core/city/companions.py): a plain id, or nothing
function PetId(v) {
  return typeof v === "string" && /^[a-z-]{1,24}$/.test(v) ? v : null;
}

function Public(p) {
  return { id: p.id, name: p.name, v: p.v, avatar: p.avatar, pet: p.pet || null, tea: p.tea || null, x: p.x, y: p.y, tx: p.tx, ty: p.ty, fish: p.fish || null };
}

// Only Discord's picture server (the page draws these pictures).
function Url(u) {
  const s = String(u || "");
  return /^https:\/\/(cdn|media)\.discordapp\.(com|net)\//.test(s) && s.length < 300 ? s : null;
}

// What the Worker does for the chat (see index.js):
//   POST /api/plaza/say from the page: the bot checks it and posts it in Discord; if it said yes, the room hears it.
//   POST /api/plaza/discord from the bot (a message or a deletion in the Discord channel), signed with WEB_SECRET.
export async function PlazaSay(request, env, url, ask) {
  const answer = await ask(request);
  if (!answer.ok || !env.PLAZA) return answer;
  const m = await answer.clone().json().catch(() => null);
  if (m?.text) await Room(env).fetch("https://plaza/event", { method: "POST", body: JSON.stringify({ t: "say", m }) });
  return answer;
}

//   POST /api/plaza/tea/buy from the page: the bot charges it; if it said yes, the room sees the cup in your hand.
export async function PlazaTea(request, env, url, ask) {
  const answer = await ask(request);
  if (!answer.ok || !env.PLAZA) return answer;
  const m = await answer.clone().json().catch(() => null);
  if (m?.id && m.tea) await Room(env).fetch("https://plaza/event", { method: "POST", body: JSON.stringify({ t: "tea", id: m.id, tea: m.tea }) });
  return answer;
}

export async function PlazaFromDiscord(request, env) {
  if (request.method !== "POST" || !env.PLAZA) return new Response("No", { status: 405 });
  if (!(await Same(request.headers.get("x-loji-secret") || "", env.WEB_SECRET || ""))) return new Response("No", { status: 403 });
  const e = await request.json().catch(() => null);
  if (!e) return new Response("?", { status: 400 });
  const body = e.t === "say" ? { t: "say", m: e } : e;
  return Room(env).fetch("https://plaza/event", { method: "POST", body: JSON.stringify(body) });
}

const Room = (env) => env.PLAZA.get(env.PLAZA.idFromName("plaza"));

// Compares two secrets without telling how much of them matched (by their hashes, so lengths don't matter).
async function Same(a, b) {
  if (!a || !b) return false;
  const h = async (s) => new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
  const [x, y] = await Promise.all([h(a), h(b)]);
  return crypto.subtle.timingSafeEqual(x, y);
}

// The door to the Plaza, in the Worker: who you are (asked to the bot with your session), then into the room.
export async function PlazaLive(request, env, url, ask) {
  if (request.headers.get("upgrade") !== "websocket") return new Response("Expected a WebSocket", { status: 426 });
  if (request.headers.get("origin") !== url.origin) return new Response("Origen no permitido", { status: 403 });
  if (!env.PLAZA) return new Response("La Plaza no está disponible", { status: 503 });
  // who you are, asked to the bot; if it doesn't answer soon (restarting), say so: the page tries again by itself
  const answer = await Promise.race([
    ask(new Request(new URL("/api/plaza/me", url), { headers: { cookie: request.headers.get("cookie") || "" } })),
    new Promise((ok) => setTimeout(() => ok(new Response("El bot tarda en contestar", { status: 504 })), 8000)),
  ]);
  if (!answer.ok) return new Response("Entra con Discord", { status: answer.status === 401 ? 401 : 502 });
  const who = await answer.json();
  const stub = Room(env);
  // header values must be plain ASCII: names can have accents and emoji
  const headers = new Headers({ upgrade: "websocket", "x-plaza-who": encodeURIComponent(JSON.stringify(who)) });
  return stub.fetch("https://plaza/live", { headers });
}
