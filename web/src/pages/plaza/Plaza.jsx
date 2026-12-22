import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api } from "../../api.js";
import { useMe } from "../../App.jsx";
import Money from "../../components/Money.jsx";
import { BUZZ, buzz } from "../../buzz.js";
import { goReal, useImmersive } from "../../immersive.js";
import { install, useInstall } from "../../install.js";
import { useNight } from "../city/daylight.js";
import { MINI, findPath, frame, goTo, loadMap, person, plazaDir, picOf, sheetOf, step, wrap } from "./engine.js";
import "../staff/staff.css";
import "../city/city.css";
import Fishing from "./Fishing.jsx";
import Cart from "./Cart.jsx";
import Sacks from "./Sacks.jsx";
import { musicFor } from "../../music.js";
import Ramen from "./Ramen.jsx";
import TeaShop, { drawTea } from "./Tea.jsx";
import { drawPet, follow, loadPets, petsReady } from "../city/pets.js";
import "./plaza.css";
import { PlazaLoader, SceneLoader } from "./Loading.jsx";
import { setWhere } from "../../where.js";

const EMOTES = ["❤️", "😂", "😮", "👍", "🎉", "😢", "🔥", "✨"];
const BUBBLE = 3; // seconds an emote stays over someone's head
const WAVE = 1.6;
const SAY = (text) => Math.min(9, 4 + text.length / 25); // seconds a chat bubble stays
const CHAT_MAX = 200;
const TOAST = 4500; // ms a new message shows at the top while the chat is closed (immersive mode)
const CONNECT_WAIT = 10_000; // ms to get into the live room before trying again
const TIP = "loji:install-tip"; // you closed the "install it as an app" card
const SEA_H = 24; // the bottom 24 px of the map are open water, below the piers

// Places behind a door that open right here, without leaving /plaza: the live connection stays open behind them
// and going in or out is one message through it (see web/worker/plaza.js, rooms). Other doors go to other pages.
const SCENES = { "/plaza/vias": "vias", "/plaza/ramen": "ramen", "/plaza/te": "te", "/plaza/sacos": "sacos" };
// Minigames inside a room: you come back out into that room, not onto the square.
const INSIDE = { sacos: "te" };
// Rooms you walk around in (with others), drawn here like the square: their map's folder and file.
const ROOMS = { te: ["/plaza/te", "room.json", "Casa de té", "en la Casa de té"] };

// where a door takes you, for the loading screen («Entrando en …»)
const PLACE = { plaza: "la Plaza", te: "la Casa de té", ramen: "el puesto de ramen", vias: "las vías del Sótano", sacos: "Atrapabolsas" };

// Socket states shown in the corner
const STATUS = {
  connecting: "Conectando…",
  live: null,
  offline: "Sin conexión con la Plaza: estás tú solo. Reintentando…",
  replaced: "Abriste la Plaza en otra ventana.",
  full: "La Plaza está llena ahora mismo. Reintentando…",
  away: "Te fuiste de la pestaña: la Plaza se pausó. Vuelve y te reconectas solo.",
};

export default function Plaza() {
  const [me, setMe] = useState(null);
  const [plaza, setPlaza] = useState(null);  // the square's map
  const [rooms, setRooms] = useState({});     // the rooms' maps, loaded the first time you go in
  const [error, setError] = useState(null);
  const [night, setNight] = useNight();
  const [status, setStatus] = useState("connecting");
  const [count, setCount] = useState(1);
  const [door, setDoor] = useState(null);
  const [nearSpot, setNearSpot] = useState(null); // the end of a pier you're standing at
  const [fishing, setFishing] = useState(null);
  const [emotesOpen, setEmotesOpen] = useState(false);
  const fishingRef = useRef(null);
  fishingRef.current = fishing;
  const [chat, setChat] = useState([]);
  const [chatOn, setChatOn] = useState({ on: false });
  const [chatOpen, setChatOpen] = useState(false); // closed when the Plaza opens: 💬 opens it
  const [unread, setUnread] = useState(0);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState(null);
  const chatList = useRef(null);
  const openRef = useRef(chatOpen);
  openRef.current = chatOpen;
  const navigate = useNavigate();
  const route = useLocation(); // not "location": that name is the browser's address, which the live connection needs
  // which room you're in: the square, or a place behind one of its doors (an old /plaza/vias link lands here too)
  const [scene, setScene] = useState(() => (Object.values(SCENES).includes(route.state?.sala) ? route.state.sala : "plaza"));
  // where you are, for your profile: the room or game you're in, fishing on a pier
  useEffect(() => { setWhere(fishing ? "pesca" : scene); }, [scene, !fishing]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => setWhere(null), []);
  const sceneRef = useRef(scene);
  sceneRef.current = scene;
  const cameFrom = useRef(null); // the door you went in by: you come back out in front of it
  const [teaOpen, setTeaOpen] = useState(false);
  const map = ROOMS[scene] ? rooms[scene] || null : plaza; // the map you're walking on now
  const mapRef = useRef(map);
  mapRef.current = map;
  const { me: account } = useMe() || {};
  const [full, enterFull, exitFull] = useImmersive({ auto: true });
  const installKind = useInstall();
  const [tip, setTip] = useState(() => !localStorage.getItem(TIP));
  const [toast, setToast] = useState(null);
  const toastTimer = useRef(null);
  useEffect(() => () => clearTimeout(toastTimer.current), []);

  const stage = useRef(null);
  const canvas = useRef(null);
  const world = useRef({ people: new Map(), me: null, cam: null, scale: 3, night: false, mark: null });
  const sock = useRef(null);
  world.current.night = night;
  if (typeof window !== "undefined") window.__plaza = world.current; // read-only peek, for browser tests

  useEffect(() => {
    let dead = false;
    loadPets().catch(() => {}); // the pets are an extra: the Plaza opens without them
    Promise.all([api("/plaza/me"), loadMap(plazaDir())])
      .then(([m, data]) => { if (!dead) { setMe(m); setPlaza(data); setChatOn(m.chat || { on: false }); } })
      .catch((e) => !dead && setError(e.message || "No se pudo abrir la Plaza."));
    return () => { dead = true; };
  }, []);

  // ---------------- the live room ----------------
  useEffect(() => {
    if (!me || !plaza) return;
    const W = world.current;
    const map = plaza;
    const spawn = map.spawn[Math.floor(Math.random() * map.spawn.length)];
    W.me = person({ ...me, x: spawn[0], y: spawn[1] });
    W.people = new Map([[me.id, W.me]]);
    let ws = null, closed = false, retry = 0, timer = null, ping = null, stuck = null;
    const sync = () => setCount(W.people.size);

    const open = () => {
      setStatus((s) => (s === "live" ? "connecting" : s));
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      try { ws = new WebSocket(`${proto}//${window.location.host}/api/plaza/live`); } catch { return later(); }
      sock.current = ws;
      // never stuck on "Conectando…": no hello from the room in a while (the bot restarting, a lost line), try again
      const mine_ = ws;
      clearTimeout(stuck);
      stuck = setTimeout(() => { if (sock.current === mine_ && !mine_.hello) { try { mine_.close(); } catch { /* gone */ } } }, CONNECT_WAIT);
      ws.onmessage = (ev) => {
        let m;
        try { m = JSON.parse(ev.data); } catch { return; }
        if (m.t === "hi") {
          ws.hello = true; clearTimeout(stuck);
          retry = 0;
          setStatus("live");
          const mine = W.me;
          W.people = new Map([[me.id, mine]]);
          for (const p of m.people) { const o = person(p); W.people.set(p.id, o); if (p.tx !== p.x || p.ty !== p.y) goTo(mapRef.current, o, p.tx, p.ty); }
          if (m.me?.avatar) mine.avatar = m.me.avatar;
          if (m.me && "pet" in m.me) mine.pet = m.me.pet || null;
          setChat(m.chat || []);
          sync();
          // (re)connected while inside a place: back into it; else tell everyone where I really am
          if (sceneRef.current !== "plaza") {
            const r = sceneRef.current, inside = W.me.room === r && ROOMS[r];
            send(inside ? { t: "room", r, x: Math.round(mine.x), y: Math.round(mine.y) } : { t: "room", r });
          }
          else send({ t: "move", x: mine.x, y: mine.y, tx: mine.path.at(-1)?.[0] ?? mine.x, ty: mine.path.at(-1)?.[1] ?? mine.y });
        } else if (m.t === "room") {
          // through a door: who's in the room I'm in now
          W.people = new Map([[me.id, W.me]]);
          for (const p of m.people) { const o = person(p); W.people.set(p.id, o); if (p.tx !== p.x || p.ty !== p.y) goTo(mapRef.current, o, p.tx, p.ty); }
          sync();
        } else if (m.t === "join") {
          if (m.p.id === me.id) return;
          W.people.set(m.p.id, person(m.p)); sync();
        } else if (m.t === "leave") {
          if (m.id === me.id) return;
          W.people.delete(m.id); sync();
        } else if (m.t === "move") {
          const o = W.people.get(m.id);
          if (!o || o === W.me) return;
          // walk on from where I see them, unless that's too far from where they really are
          if (Math.hypot(o.x - m.x, o.y - m.y) > 24) { o.x = m.x; o.y = m.y; }
          goTo(mapRef.current, o, m.tx, m.ty);
        } else if (m.t === "emote") {
          const o = W.people.get(m.id);
          if (o) emote(o, m.e);
        } else if (m.t === "fish") {
          const o = W.people.get(m.id);
          if (!o || o === W.me) return;
          o.fish = m.s === "off" ? null : { s: m.s, side: m.side, fx: m.fx, fy: m.fy };
          if (o.fish) { o.dir = m.side; o.path = []; }
        } else if (m.t === "catch") {
          const o = W.people.get(m.id);
          if (o && o !== W.me) {
            o.say = { text: `🎣 ${m.f}`, t: 4 };
            if (o.fish) o.fish = { ...o.fish, s: "idle", fx: null, fy: null };
          }
        } else if (m.t === "say") {
          setChat((c) => [...c, m.m].slice(-50));
          if (!openRef.current) {
            setUnread((n) => n + 1);
            if (m.m.id !== me.id) {
              setToast(m.m);
              clearTimeout(toastTimer.current);
              toastTimer.current = setTimeout(() => setToast(null), TOAST);
            }
          }
          const o = W.people.get(m.m.id);
          if (o) o.say = { text: m.m.text, t: SAY(m.m.text) };
        } else if (m.t === "delete") {
          const gone = new Set(m.mids);
          setChat((c) => c.filter((x) => !gone.has(x.mid)));
        } else if (m.t === "tea") {
          // a tea from Xiao Yue, in someone's hand (mine too)
          const o = W.people.get(m.id);
          if (o) o.tea = m.tea;
          if (m.id === me.id) W.me.tea = m.tea;
        } else if (m.t === "chat") {
          setChatOn({ on: m.on, channel: m.channel });
          if (!m.on) setChat([]);
        }
      };
      ws.onclose = (ev) => {
        clearTimeout(stuck);
        if (sock.current === ws) sock.current = null;
        clearInterval(ping);
        if (closed) return;
        // just me again
        W.people = new Map([[me.id, W.me]]); sync();
        if (ev.code === 4000) { setStatus("replaced"); return; }
        setStatus(ev.reason?.includes("llena") ? "full" : "offline");
        later();
      };
      // a plain "ping" keeps the line open; the room answers it without waking up
      ws.onopen = () => { ping = setInterval(() => { if (ws.readyState === 1) ws.send("ping"); }, 30_000); };
    };
    const later = () => { timer = setTimeout(open, Math.min(30_000, 1500 * 2 ** retry++)); };
    // a Plaza left open in a hidden tab lets go after a minute, and comes back when you look at it again
    let away = null;
    const onVisible = () => {
      if (document.hidden) {
        away = setTimeout(() => { away = null; closed = true; clearTimeout(timer); clearTimeout(stuck); clearInterval(ping); ws?.close(1000); sock.current = null; setStatus("away"); }, 60_000);
      } else {
        clearTimeout(away); away = null;
        if (closed) { closed = false; retry = 0; open(); }
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    open();
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      clearTimeout(away); clearTimeout(stuck); closed = true; clearTimeout(timer); clearInterval(ping); ws?.close(1000); sock.current = null;
    };
  }, [me, plaza]);

  const send = (m) => { const ws = sock.current; if (ws?.readyState === 1) ws.send(JSON.stringify(m)); };

  function emote(who, e) {
    if (e === "wave") { who.wave = WAVE; who.emote = { e: "👋", t: BUBBLE }; } else who.emote = { e, t: BUBBLE };
  }

  async function say(ev) {
    ev.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    setSending(true); setChatError(null);
    try {
      await api("/plaza/say", { method: "POST", body: { text } });
      setDraft("");
    } catch (e) {
      setChatError(e.message);
    } finally {
      setSending(false);
    }
  }

  // the newest message in view, and nothing unread while the chat is open
  useEffect(() => {
    if (chatOpen) setUnread(0);
    const el = chatList.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [chat, chatOpen]);

  // the phone's keyboard opening squeezes the chat (src/keyboard.js): keep the newest message in view
  useEffect(() => {
    const keep = () => { const el = chatList.current; if (el) el.scrollTop = el.scrollHeight; };
    window.addEventListener("loji:keyboard", keep);
    return () => window.removeEventListener("loji:keyboard", keep);
  }, []);

  // through a door into a place that opens here (SCENES). A room you walk in (ROOMS) tells the live room once its
  // map is here and you stand in it (the effect below); a minigame, right away.
  function enter(d) {
    const W = world.current, r = SCENES[d.to];
    cameFrom.current = d;
    W.me.path = []; W.me.walking = false;
    setDoor(null); setNearSpot(null);
    setScene(r);
    if (!ROOMS[r]) { W.me.room = r; send({ t: "room", r }); }
  }

  // the loading screens: the Plaza's, while it opens; the cook's, each time you go through a door (or back out)
  const [opening, setOpening] = useState(true);
  const [slow, setSlow] = useState(false); // the live room takes long: open the Plaza anyway, it keeps trying
  useEffect(() => { const t = setTimeout(() => setSlow(true), 8000); return () => clearTimeout(t); }, []);
  const [passing, setPassing] = useState(null);
  const firstScene = useRef(true);
  useEffect(() => {
    if (firstScene.current) { firstScene.current = false; return; }
    setPassing({ scene, key: performance.now() });
  }, [scene]);

  // each place behind a door has its own song (src/music.js), as if it were its own address
  useEffect(() => { musicFor(scene === "plaza" ? "/plaza" : `/plaza/${scene}`); }, [scene]);

  // a room's map, the first time you go in (an old link may also land you in one)
  useEffect(() => {
    if (!ROOMS[scene] || rooms[scene]) return;
    let dead = false;
    loadMap(ROOMS[scene][0], ROOMS[scene][1])
      .then((m) => !dead && setRooms((r) => ({ ...r, [scene]: m })))
      .catch(() => { if (!dead) { setScene("plaza"); setError(null); } });
    return () => { dead = true; };
  }, [scene, rooms]);

  // standing in a room: at its entrance, and the others there hear you arrive
  useEffect(() => {
    const W = world.current;
    if (!ROOMS[scene] || !map || !W.me || W.me.room === scene) return;
    const [x, y] = map.spawn[Math.floor(Math.random() * map.spawn.length)];
    Object.assign(W.me, { x, y, path: [], walking: false, dir: "down", room: scene });
    W.people = new Map([[W.me.id, W.me]]);
    send({ t: "room", r: scene, x, y });
  }, [scene, map]);

  // back out onto the square (or into the room the minigame is in), in front of the door you went in by
  function leaveScene() {
    const back = INSIDE[sceneRef.current] || "plaza";
    const doors = back === "plaza" ? plaza?.doors : rooms[back]?.doors;
    const W = world.current, d = cameFrom.current || doors?.find((x) => SCENES[x.to] === sceneRef.current);
    if (W.me && d) {
      W.me.x = Math.round(d.x + d.w / 2); W.me.y = Math.round(d.y + d.h - 2); W.me.path = []; W.me.walking = false; W.me.dir = "down";
    }
    cameFrom.current = null;
    setTeaOpen(false); setDoor(null);
    setScene(back);
    if (W.me) {
      W.me.room = back;
      if (back !== "plaza") W.people = new Map([[W.me.id, W.me]]);
      send({ t: "room", r: back, x: Math.round(W.me.x), y: Math.round(W.me.y) });
    }
  }

  function startFishing(i) {
    const W = world.current;
    const [x, y] = map.fishing[i];
    W.me.x = x; W.me.y = y; W.me.path = []; W.me.walking = false;
    send({ t: "move", x, y, tx: x, ty: y });
    W.fishing = true;
    setFishing({ i, side: i === 0 ? "left" : "right" });
    stage.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }

  function react(e) {
    const W = world.current;
    if (!W.me) return;
    emote(W.me, e);
    send({ t: "emote", e });
  }

  // ---------------- drawing ----------------
  useEffect(() => {
    if (!map) return;
    const W = world.current, cv = canvas.current, box = stage.current;
    const ctx = cv.getContext("2d");
    let raf = 0, last = performance.now(), doorShown = null, spotShown = -1;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const r = box.getBoundingClientRect();
      cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr);
      // a whole number of screen pixels per map pixel keeps the pixel art sharp; about map.view of the map fits
      // (by default 480x320, at least 2 px each). Never much smaller than the screen, so a tall phone has no empty
      // bands above and below the map (a thin one, under 6 %, is fine: the map sits in the middle)
      const [vw, vh] = map.view || [480, 320];
      const cover = Math.max(cv.height / map.size[1], cv.width / map.size[0]);
      W.scale = Math.max(map.view ? 1 : 2, Math.round(Math.min(cv.width / vw, cv.height / vh)), Math.ceil(cover - 0.06));
      // map.zoom: that much closer than the whole width of the map (the Plaza, 1.75), not a whole number: on today's
      // screens (2 px or more per CSS pixel) the uneven pixels don't show, and the camera follows you
      if (map.zoom) W.scale = Math.max(W.scale, (cv.width / map.size[0]) * map.zoom);
      W.dpr = dpr;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(box);

    const tick = (now) => {
      const dt = Math.min(0.1, (now - last) / 1000); last = now;
      for (const p of W.people.values()) {
        step(p, dt);
        follow(p, dt);
        if (p.emote && (p.emote.t -= dt) <= 0) p.emote = null;
        if (p.say && (p.say.t -= dt) <= 0) p.say = null;
      }
      if (W.mark && (W.mark.t -= dt) <= 0) W.mark = null;
      const here = sceneRef.current;
      if (here === "plaza" || ROOMS[here]) draw(ctx, cv, W, map); // nothing to draw while you're in a minigame
      // the door you're standing at
      const d = W.me && map.doors.find((d) => W.me.x > d.x - 6 && W.me.x < d.x + d.w + 6 && W.me.y > d.y - 6 && W.me.y < d.y + d.h + 16);
      if (d !== doorShown) { doorShown = d; setDoor(d || null); if (d) buzz(BUZZ.tick); }
      // the end of a pier
      const i = W.me && !W.me.walking ? map.fishing.findIndex(([fx, fy]) => Math.hypot(W.me.x - fx, W.me.y - fy) < 18) : -1;
      if (i !== spotShown) { spotShown = i; setNearSpot(i < 0 ? null : i); if (i >= 0) buzz(BUZZ.tick); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, [map]);

  function onTap(ev) {
    goReal(); // a tap is when the browser lets us take the whole screen (immersive mode, Android)
    const W = world.current;
    if (!W.me || !W.cam || fishingRef.current) return;
    const r = canvas.current.getBoundingClientRect();
    const k = W.scale / W.dpr;
    let x = W.cam.x + (ev.clientX - r.left) / k, y = W.cam.y + (ev.clientY - r.top) / k;
    // a tap on a shop's front walks you to its door; inside a room only on the door itself (or on the NPC, standing
    // behind its counter), so a tap on the wall or the sofa doesn't take you to the nearest door
    const front = (d) => (scene === "plaza" ? 90 : d.to.startsWith("npc:") ? 60 : 6);
    const d = map.doors.find((d) => x > d.x && x < d.x + d.w && y > d.y - front(d) && y < d.y + d.h);
    if (d) { x = d.x + d.w / 2; y = d.y + d.h - 2; }
    const path = findPath(map, W.me.x, W.me.y, x, y);
    if (!path.length) return;
    W.me.path = path; W.me.walking = true;
    const [tx, ty] = path.at(-1);
    W.mark = { x: tx, y: ty, t: 0.6 };
    send({ t: "move", x: Math.round(W.me.x), y: Math.round(W.me.y), tx: Math.round(tx), ty: Math.round(ty) });
  }

  if (error) {
    return (
      <div className="sx ct pz">
        <section className="ct-card"><h2>No se pudo abrir la Plaza</h2><p className="ct-muted">{error}</p></section>
      </div>
    );
  }

  const note = STATUS[status];
  const chatBtn = chatOn.on && (
    <button type="button" className={`pz-chat-btn${chatOpen ? " on" : ""}`} onClick={() => setChatOpen((o) => !o)}
      aria-label={chatOpen ? "Cerrar el chat" : "Abrir el chat"} aria-expanded={chatOpen}>
      💬{unread > 0 && !chatOpen && <span className="pz-unread">{unread > 9 ? "9+" : unread}</span>}
    </button>
  );
  const nightBtn = (
    <button type="button" onClick={() => setNight((n) => !n)} aria-label={night ? "Ver de día" : "Ver de noche"} title={night ? "Ver de día" : "Ver de noche"}>{night ? "☾" : "☀"}</button>
  );
  const closeTip = () => { localStorage.setItem(TIP, "1"); setTip(false); };
  const loaded = (me ? 1 : 0) + (plaza ? 1 : 0) + (status !== "connecting" ? 1 : 0);
  return (
    <>
    {opening && <PlazaLoader steps={loaded} ready={!!me && !!plaza && (status !== "connecting" || slow)} onDone={() => setOpening(false)} />}
    {passing && !opening && (
      <SceneLoader key={passing.key} label={PLACE[passing.scene] || "la Plaza"} ready={passing.scene === "plaza" ? !!plaza : ROOMS[passing.scene] ? !!rooms[passing.scene] : true}
        onDone={() => setPassing((p) => (p?.key === passing.key ? null : p))} />
    )}
    {scene === "vias" && <Cart me={me} onExit={leaveScene} />}
    {scene === "ramen" && <Ramen me={me} onExit={leaveScene} />}
    {scene === "sacos" && <Sacks me={me} onExit={leaveScene} />}
    <div className={`sx ct pz${full ? " pz-full" : ""}`} style={scene === "plaza" || ROOMS[scene] ? undefined : { display: "none" }}>
      {!full && <header className="ct-head">
        <div>
          <span className="eyebrow">Ciudad del Sótano</span>
          {ROOMS[scene] ? <h1>{ROOMS[scene][2].split(" ").slice(0, -1).join(" ")} <em>{ROOMS[scene][2].split(" ").at(-1)}</em></h1> : <h1>La <em>Plaza</em></h1>}
        </div>
        <div className="ct-stats">
          <span className="sx-stat"><b>{count}</b> {count === 1 ? "persona" : "personas"} {ROOMS[scene] ? ROOMS[scene][3] : "en la Plaza"}</span>
        </div>
      </header>}

      <div className={`ct-stage pz-stage${chatOn.on && chatOpen ? " pz-with-chat" : ""}`} ref={stage}>
        <canvas ref={canvas} onPointerDown={onTap} aria-label="La Plaza: toca el suelo para caminar" />
        {!map && <p className="pz-loading">{ROOMS[scene] ? `Entrando en la ${ROOMS[scene][2]}…` : "Abriendo la Plaza…"}</p>}
        {full ? (
          <div className="pz-fs-top">
            <div className="pz-fs-bar">
              <button type="button" onClick={() => exitFull()} aria-label="Salir de la pantalla completa" title="Salir de la pantalla completa">✕</button>
              {nightBtn}
            </div>
            <div className="pz-fs-bar pz-fs-info">
              <span title="Personas en la Plaza">👥 <b>{count}</b></span>
              {account && <Money value={account.coins.balance} currency={account.coins.currency} />}
            </div>
          </div>
        ) : (
          <div className="ct-tools">
            {ROOMS[scene] ? <button type="button" className="ct-back" onClick={leaveScene}>← Plaza</button> : <Link className="ct-back" to="/ciudad">← Ciudad</Link>}
            <div className="ct-zoom">
              {chatBtn}
              {nightBtn}
              <button type="button" onClick={() => enterFull(true)} aria-label="Pantalla completa" title="Pantalla completa"><FullIcon /></button>
            </div>
          </div>
        )}
        {full && chatOn.on && !fishing && <div className="pz-fs-chat">{chatBtn}</div>}
        {full && toast && !chatOpen && !fishing && (
          <button type="button" className="pz-toast" onClick={() => { setChatOpen(true); setToast(null); }}>
            <b>{toast.name}</b> {toast.text}
          </button>
        )}
        {full && tip && installKind && !fishing && !door && nearSpot === null && !emotesOpen && !chatOpen && (
          <div className="pz-install" role="note">
            <img src="/icon-192.png" alt="" />
            {installKind === "android" ? (
              <>
                <p><b>Instala LOJI como app</b> y la Plaza se abrirá siempre a pantalla completa.</p>
                <button type="button" className="ct-buy" onClick={() => install().then(closeTip)}>Instalar</button>
              </>
            ) : (
              <p><b>Pantalla completa de verdad:</b> toca <ShareIcon /> <i>Compartir</i> y luego <i>«Añadir a pantalla de inicio»</i>.</p>
            )}
            <button type="button" className="ct-x" onClick={closeTip} aria-label="Cerrar">×</button>
          </div>
        )}
        {note && <p className="pz-status">{note}</p>}
        {nearSpot !== null && !fishing && !door && (
          <div className="pz-door">
            <span className="pz-door-icon" aria-hidden>🎣</span>
            <b>Final del muelle</b>
            <button type="button" className="ct-buy" onClick={() => startFishing(nearSpot)}>Pescar</button>
          </div>
        )}
        {fishing && (
          <Fishing key={fishing.i} me={world.current.me} spot={fishing} night={night} send={send} onExit={() => { world.current.fishing = false; setFishing(null); }} />
        )}
        {teaOpen && <TeaShop onClose={() => setTeaOpen(false)} />}
        {door && !fishing && !teaOpen && (
          <div className="pz-door">
            <span className="pz-door-icon" aria-hidden>{door.icon}</span>
            <b>{door.label}</b>
            {!door.to ? <span className="ct-muted">Muy pronto</span>
              : door.to === "plaza" ? <button type="button" className="ct-buy" onClick={leaveScene}>Salir</button>
              : door.to.startsWith("npc:") ? <button type="button" className="ct-buy" onClick={() => setTeaOpen(true)}>Hablar</button>
              : <button type="button" className="ct-buy" onClick={() => (SCENES[door.to] ? enter(door) : navigate(door.to))}>Entrar</button>}
          </div>
        )}
        <div className="pz-react" hidden={!!fishing}>
          {emotesOpen && (
            <div className="pz-emotes" id="pz-emotes" role="toolbar" aria-label="Reacciones">
              <button type="button" onClick={() => { react("wave"); setEmotesOpen(false); }} title="Saludar">👋</button>
              {EMOTES.map((e) => <button type="button" key={e} onClick={() => { react(e); setEmotesOpen(false); }}>{e}</button>)}
            </div>
          )}
          <button type="button" className={`pz-react-btn${emotesOpen ? " on" : ""}`} aria-expanded={emotesOpen} aria-controls="pz-emotes"
            aria-label="Reacciones" title="Reacciones" onClick={() => setEmotesOpen((o) => !o)}>{emotesOpen ? "✕" : "😊"}</button>
        </div>
        {map && !door && nearSpot === null && !fishing && <p className="ct-hint pz-hint">Toca el suelo para caminar</p>}
        {chatOn.on && chatOpen && (
          <section className="pz-chat" aria-label="Chat de la Plaza">
            <header>
              <b>Chat</b>
              <span>{chatOn.channel ? `unido a #${chatOn.channel} de Discord` : "unido a Discord"}</span>
              {full && <button type="button" className="ct-x" onClick={() => setChatOpen(false)} aria-label="Cerrar el chat">×</button>}
            </header>
            <ol ref={chatList}>
              {chat.length === 0 && <li className="pz-chat-empty">Nadie ha escrito todavía. ¡Saluda!</li>}
              {chat.map((m, i) => (
                <li key={m.mid || `${m.ts}-${i}`}>
                  {m.avatar ? <img src={m.avatar} alt="" referrerPolicy="no-referrer" /> : <span className="pz-noface" />}
                  <div>
                    <b>{m.name}</b>{m.from === "discord" && <em title="Escrito en Discord">Discord</em>}
                    <p>{m.text}</p>
                  </div>
                </li>
              ))}
            </ol>
            <form onSubmit={say}>
              <input value={draft} onChange={(e) => { setDraft(e.target.value); setChatError(null); }} maxLength={CHAT_MAX}
                placeholder="Escribe algo…" aria-label="Mensaje" enterKeyHint="send" />
              <button type="submit" className="ct-buy" disabled={sending || !draft.trim()}>Enviar</button>
            </form>
            <small className={chatError ? "pz-chat-err" : ""}>
              {chatError || `Lo que escribas sale en ${chatOn.channel ? `#${chatOn.channel}` : "el canal"} de Discord. Sin enlaces.`}
            </small>
          </section>
        )}
      </div>
    </div>
    </>
  );
}

function FullIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
      <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" />
    </svg>
  );
}

function ShareIcon() { // Safari's Share symbol, so it's easy to find
  return (
    <svg width="14" height="16" viewBox="0 0 14 16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-label="Compartir" style={{ verticalAlign: "-2px" }}>
      <path d="M7 10V1M4 4l3-3 3 3M4.5 7H2v8h10V7H9.5" />
    </svg>
  );
}

// ---------------- one frame ----------------
function draw(ctx, cv, W, map) {
  const S = W.scale, vw = cv.width / S, vh = cv.height / S;
  const [mw, mh] = map.size;
  const look = W.night ? map.images.night : map.images.day;
  // the camera follows me, and stays inside the map (or centers it if the screen is bigger)
  const fx = W.me ? W.me.x : mw / 2, fy = W.me ? W.me.y - 20 : mh / 2;
  const cx = vw >= mw ? (mw - vw) / 2 : Math.max(0, Math.min(mw - vw, fx - vw / 2));
  // fishing at the end of a pier, the camera may go a bit past the bottom of the map so the controls don't cover you
  const below = W.fishing ? 70 : 0;
  const cy = vh >= mh + below ? (mh - vh) / 2 : Math.max(0, Math.min(mh - vh + below, fy + below / 2 - vh / 2));
  W.cam = { x: Math.round(cx * S) / S, y: Math.round(cy * S) / S };
  const ox = -W.cam.x, oy = -W.cam.y;

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = W.night ? "#0b0d1c" : "#1a1113";
  ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.setTransform(S, 0, 0, S, Math.round(ox * S), Math.round(oy * S));
  ctx.drawImage(look.ground, 0, 0);
  if (W.fishing) { // more sea below the map: a strip of open water (or the map's last rows), repeated (no seam)
    if (look.sea) for (let y = mh; y < mh + 160; y += look.sea.height) ctx.drawImage(look.sea, 0, y);
    else for (let y = mh; y < mh + 160; y += SEA_H) ctx.drawImage(look.ground, 0, mh - SEA_H, mw, SEA_H, 0, y, mw, SEA_H);
  }

  // where I tapped
  if (W.mark) {
    ctx.globalAlpha = Math.min(1, W.mark.t * 2);
    ctx.strokeStyle = "#ffd88a"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.ellipse(W.mark.x, W.mark.y, 5, 2.5, 0, 0, Math.PI * 2); ctx.stroke();
    ctx.globalAlpha = 1;
  }

  // props and people, back to front
  const things = [];
  for (const p of map.props) if (!p.overlay) things.push([p.base, 0, p]);
  for (const n of map.npcs || []) things.push([n.y, 3, n]);
  for (const p of W.people.values()) {
    things.push([p.y, 1, p]);
    if (p.petAt && petsReady()) things.push([p.petAt.y, 2, p.petAt, p.pet]);
  }
  things.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  for (const [, kind, t, id] of things) {
    if (kind === 0) ctx.drawImage(look.props, t.sx, t.sy, t.w, t.h, t.x, t.y, t.w, t.h);
    else if (kind === 3) drawNpc(ctx, t, W);
    else if (kind === 2) drawPet(ctx, id, "mini", t.x, t.y, { walking: t.walking, t: t.t, flip: t.flip, dark: W.night });
    else drawPerson(ctx, t, W.night, t === W.me);
  }
  for (const p of map.props) if (p.overlay) ctx.drawImage(look.props, p.sx, p.sy, p.w, p.h, p.x, p.y, p.w, p.h);

  // names and reactions, in screen pixels so the text is crisp
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const dpr = W.dpr || 1;
  for (const n of map.npcs || []) {
    label(ctx, n.name, Math.round((n.x + ox) * S), Math.round((n.y - MINI.feet[1] + oy) * S) - 4 * dpr, dpr, false, null, true);
  }
  for (const p of W.people.values()) {
    const sx = Math.round((p.x + ox) * S), sy = Math.round((p.y - MINI.feet[1] + oy) * S);
    label(ctx, p.name, sx, sy - 4 * dpr, dpr, p === W.me, picOf(p.avatar));
    let top = sy - 22 * dpr;
    if (p.say) top = bubble(ctx, p.say, sx, top, dpr);
    if (p.emote) {
      const a = Math.min(1, p.emote.t * 3), rise = (BUBBLE - p.emote.t) * 6 * dpr;
      ctx.globalAlpha = a;
      ctx.font = `${Math.round(22 * dpr)}px system-ui, "Apple Color Emoji", "Segoe UI Emoji", sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "bottom";
      ctx.fillText(p.emote.e, sx, top - rise);
      ctx.globalAlpha = 1;
    }
  }
}

// Someone who works here (Xiao Yue at her bar): standing, and waving when you come close.
function drawNpc(ctx, n, W) {
  const near = W.me && Math.hypot(W.me.x - n.x, W.me.y - (n.y + 40)) < 60;
  const t = performance.now() / 1000;
  const col = near && Math.floor(t * 2) % 2 === 0 ? 3 : 0;
  const bob = !near && Math.floor(t * 1.2) % 2 ? 1 : 0; // a little breathing
  ctx.drawImage(n.img, col * MINI.w, 0, MINI.w, MINI.h - bob, Math.round(n.x) - MINI.feet[0], Math.round(n.y) - MINI.feet[1] + bob, MINI.w, MINI.h - bob);
}

function drawPerson(ctx, p, night, mine) {
  const x = Math.round(p.x), y = Math.round(p.y);
  // a soft shadow under the feet
  ctx.fillStyle = "rgba(0,0,0,0.28)";
  ctx.beginPath(); ctx.ellipse(x, y, 5, 2, 0, 0, Math.PI * 2); ctx.fill();
  if (mine) {
    ctx.strokeStyle = "rgba(255, 216, 138, 0.7)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.ellipse(x, y, 7, 3, 0, 0, Math.PI * 2); ctx.stroke();
  }
  if (p.fish) rod(ctx, p, x, y);
  const sheet = sheetOf(p.id, p.v);
  if (!sheet.ready) return;
  const [col, row] = frame(p);
  const img = night ? sheet.night : sheet.day;
  ctx.drawImage(img, col * MINI.w, row * MINI.h, MINI.w, MINI.h, x - MINI.feet[0], y - MINI.feet[1], MINI.w, MINI.h);
  if (p.tea && !p.fish) drawTea(ctx, p, x, y);
}

// The rod in their hands, the line and the float (map pixels). The float bobs, dips when a fish bites.
function rod(ctx, p, x, y) {
  const s = p.fish.side === "left" ? -1 : 1, t = performance.now() / 1000;
  const hx = x + s * 4, hy = y - 11, tx = x + s * 14, ty = y - 25;
  ctx.strokeStyle = "#6b4423"; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(tx, ty); ctx.stroke();
  ctx.strokeStyle = "rgba(235, 235, 245, 0.75)"; ctx.lineWidth = 0.6;
  ctx.beginPath(); ctx.moveTo(tx, ty);
  if (p.fish.fx == null) { ctx.lineTo(tx, ty + 9); ctx.stroke(); return; }
  const bite = p.fish.s === "bite", reel = p.fish.s === "reel";
  const fx = p.fish.fx + (reel ? Math.sin(t * 9) * 1.5 : 0);
  const fy = p.fish.fy + (bite ? 1.5 + Math.sin(t * 22) * 1 : Math.sin(t * 2.4) * 0.7);
  if (reel) ctx.lineTo(fx, fy); else ctx.quadraticCurveTo((tx + fx) / 2, Math.max(ty, fy) + 6, fx, fy);
  ctx.stroke();
  if (reel) { // splashing
    ctx.strokeStyle = "rgba(220, 240, 255, 0.8)";
    ctx.beginPath(); ctx.ellipse(fx, fy + 1, 4 + Math.sin(t * 12) * 1.5, 1.6, 0, 0, Math.PI * 2); ctx.stroke();
    return;
  }
  if (bite) { ctx.strokeStyle = "rgba(220, 240, 255, 0.8)"; ctx.beginPath(); ctx.ellipse(fx, fy + 1, 5, 2, 0, 0, Math.PI * 2); ctx.stroke(); }
  ctx.fillStyle = "#f4f1ea"; ctx.fillRect(Math.round(fx) - 1, Math.round(fy) - 2, 2, 2);
  ctx.fillStyle = "#e0313b"; ctx.fillRect(Math.round(fx) - 1, Math.round(fy) - 3, 2, 1);
}

function label(ctx, text, x, y, dpr, mine, pic, npc = false) {
  const name = text.length > 18 ? text.slice(0, 17) + "…" : text;
  ctx.font = `600 ${Math.round(11 * dpr)}px Inter, system-ui, sans-serif`;
  ctx.textAlign = "center"; ctx.textBaseline = "bottom";
  const face = 12 * dpr, gap = pic ? face + 4 * dpr : 0;
  const w = ctx.measureText(name).width + 10 * dpr + gap, h = 16 * dpr, left = x - w / 2;
  ctx.fillStyle = npc ? "rgba(120, 22, 32, 0.85)" : mine ? "rgba(60, 38, 8, 0.82)" : "rgba(10, 7, 8, 0.72)";
  ctx.beginPath(); ctx.roundRect(left, y - h, w, h, 5 * dpr); ctx.fill();
  if (pic) {
    // their Discord picture, in a little circle before the name
    const cx = left + 3 * dpr + face / 2, cy = y - h / 2;
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, face / 2, 0, Math.PI * 2); ctx.clip();
    ctx.drawImage(pic, cx - face / 2, cy - face / 2, face, face);
    ctx.restore();
  }
  ctx.fillStyle = mine ? "#ffd88a" : "#f3ece6";
  ctx.fillText(name, x + gap / 2, y - 3 * dpr);
}

// A chat bubble over someone's head. Returns where the next thing (a reaction) goes, above it.
function bubble(ctx, say, x, bottom, dpr) {
  ctx.font = `500 ${Math.round(12 * dpr)}px Inter, system-ui, sans-serif`;
  const lines = wrap(ctx, say.text, 170 * dpr);
  const lh = 15 * dpr, pad = 7 * dpr;
  const w = Math.max(...lines.map((l) => ctx.measureText(l).width)) + pad * 2, h = lines.length * lh + pad * 2 - 3 * dpr;
  const left = x - w / 2, top = bottom - h - 6 * dpr;
  ctx.globalAlpha = Math.min(1, say.t * 2);
  ctx.fillStyle = "rgba(255, 250, 244, 0.96)";
  ctx.beginPath(); ctx.roundRect(left, top, w, h, 8 * dpr); ctx.fill();
  ctx.beginPath(); ctx.moveTo(x - 5 * dpr, top + h - 0.5); ctx.lineTo(x, top + h + 6 * dpr); ctx.lineTo(x + 5 * dpr, top + h - 0.5); ctx.fill();
  ctx.fillStyle = "#1b1214"; ctx.textAlign = "center"; ctx.textBaseline = "top";
  lines.forEach((l, i) => ctx.fillText(l, x, top + pad - 1 * dpr + i * lh));
  ctx.globalAlpha = 1;
  return top - 2 * dpr;
}
