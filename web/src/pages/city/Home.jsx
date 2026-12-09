import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api, formatNumber } from "../../api.js";
import Money from "../../components/Money.jsx";
import { MedalIcon, StaffIcon } from "../../components/Medals.jsx";
import { Balance, Price, have } from "./pay.jsx";
import { drawRoom, fits, freeSpots, loadRoomSprites, pieceAt, spotAt, thumb } from "./room.js";
import { loadAvatarSprites, paint } from "./avatar.js";
import { loadPets } from "./pets.js";
import { holdMusic } from "../../music.js";
import "../staff/staff.css";
import "./city.css";
import { useNight } from "./daylight.js";

export default function Home() {
  const { home } = useParams();
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [sp, setSp] = useState(null);
  const [night, setNight] = useNight();
  const [edit, setEdit] = useState(false);
  const [tab, setTab] = useState("shop");
  const [placing, setPlacing] = useState(null); // {id, item, rot} being placed
  const [ghost, setGhost] = useState(null);
  const [selected, setSelected] = useState(null);
  const [hover, setHover] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [zoomed, setZoomed] = useState(null); // the Cuadro opened big
  const [vitrina, setVitrina] = useState(false); // the Vitrina de medallas opened
  const [pictures, setPictures] = useState({});
  const canvas = useRef(null), wrap = useRef(null), cam = useRef({ s: 2, x: 0, y: 0 }), state = useRef({});

  const load = useCallback(async () => {
    try {
      setData(await api(`/city/home/${encodeURIComponent(home)}`));
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, [home]);
  const [av, setAv] = useState(null);
  useEffect(() => { load(); loadRoomSprites().then(setSp).catch(() => setError("No se pudieron cargar los dibujos.")); }, [load]);
  useEffect(() => { loadAvatarSprites().then(setAv).catch(() => {}); loadPets().catch(() => {}); }, []);

  const cat = useMemo(() => {
    const out = {};
    for (const [id, c] of Object.entries(data?.pieces || {})) out[id] = { id, ...c };
    for (const c of data?.catalog || []) out[c.id] = c;
    return out;
  }, [data]);

  // Pictures of the Cuadros
  useEffect(() => {
    for (const p of data?.items || []) {
      if (p.item !== "cuadro" || !p.picture || pictures[p.id]) continue;
      const img = new Image();
      img.src = `/api/city/picture/${p.id}?v=${p.version || 0}`;
      setPictures((m) => ({ ...m, [p.id]: img }));
    }
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  // Who is in the house: whoever lives here and the visitors, each on a free tile (the furniture moves them along)
  const people = useMemo(() => {
    if (!data?.room) return [];
    const who = [data.owner, ...(data.visitors || [])].filter((p, i, all) => p && data.looks?.[p.id] && all.findIndex((q) => q?.id === p.id) === i);
    const spots = freeSpots(data.room, cat, data.items, who.length);
    return who.map((p, i) => ({ id: p.id, look: data.looks[p.id], pet: data.pets?.[p.id] || null, x: spots[i][0], y: spots[i][1] }));
  }, [data, cat]);

  // Being here: every 30 s the house learns you're still in (and you learn who else is)
  useEffect(() => {
    if (!data?.home) return;
    let gone = false;
    const url = `/city/visit/${encodeURIComponent(home)}`;
    const beat = async () => {
      try {
        const r = await api(`${url}/here`, { method: "POST", body: {} });
        if (!gone) setData((d) => (d ? { ...d, ...r } : d));
      } catch (e) {
        if (!gone && e.status === 403) setError(e.message); // sent away, or the house was closed
      }
    };
    const t = setInterval(beat, 30000);
    const bye = () => fetch(`/api${url}/leave`, { method: "POST", keepalive: true, credentials: "same-origin", headers: { "content-type": "application/json" }, body: "{}" });
    window.addEventListener("pagehide", bye);
    return () => { gone = true; clearInterval(t); window.removeEventListener("pagehide", bye); if (!data.mine) bye(); };
  }, [home, data?.home, data?.mine]); // eslint-disable-line react-hooks/exhaustive-deps

  const visit = async (action, body) => {
    setBusy(true); setNotice(null);
    try {
      const r = await api(`/city/visit/${encodeURIComponent(home)}/${action}`, { method: "POST", body });
      if (r.friends) setData((d) => ({ ...d, friends: r.friends }));
      if (r.privacy) setData((d) => ({ ...d, privacy: r.privacy }));
      if (r.playlist) setData((d) => ({ ...d, playlist: r.playlist }));
      if (r.kicked) setData((d) => ({ ...d, visitors: d.visitors.filter((v) => v.id !== r.kicked) }));
      if (action === "privacy" && r.privacy !== "abierta") await load();
      return r;
    } catch (e) { setNotice({ ok: false, text: e.message }); return null; } finally { setBusy(false); }
  };
  state.current = { data, sp, night, ghost, selected, hover, pictures, cat, people, av };

  // Fit the room in the stage
  const fit = useCallback(() => {
    const S = state.current;
    const el = wrap.current;
    if (!S.sp || !S.data || !el) return;
    const R = S.sp.atlas.sprites[`room:${S.data.kind}`];
    const s = Math.max(1, Math.min((el.clientWidth - 40) / R[2], (el.clientHeight - 40) / R[3]));
    cam.current = { s: s >= 2 ? Math.floor(s) : s, x: R[2] / 2 - R[4], y: R[3] / 2 - R[5] };
  }, []);
  useEffect(() => { fit(); }, [fit, sp, data?.kind]);
  useEffect(() => { const f = () => fit(); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, [fit]);

  // Draw loop
  useEffect(() => {
    let raf;
    const frame = () => {
      const c = canvas.current, S = state.current;
      if (c && S.sp && S.data) {
        const dpr = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
        if (c.width !== Math.round(w * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
        const g = c.getContext("2d");
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.clearRect(0, 0, c.width, c.height);
        const k = cam.current.s * dpr;
        g.setTransform(k, 0, 0, k, c.width / 2 - cam.current.x * k, c.height / 2 - cam.current.y * k);
        g.imageSmoothingEnabled = false;
        drawRoom(g, S.sp, S.data, S.cat, S);
      }
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, []);

  const toWorld = (e) => {
    const r = canvas.current.getBoundingClientRect();
    return [(e.clientX - r.left - r.width / 2) / cam.current.s + cam.current.x, (e.clientY - r.top - r.height / 2) / cam.current.s + cam.current.y];
  };

  const onMove = (e) => {
    if (!sp || !data) return;
    const [wx, wy] = toWorld(e);
    if (placing) {
      const c = cat[placing.item];
      const spot = spotAt(data.room, c, wx, wy, placing.rot);
      const g = { ...placing, ...spot };
      setGhost({ ...g, ok: fits(data.room, cat, g, data.items) });
      return;
    }
    const p = pieceAt(sp, cat, data.items, wx, wy);
    setHover(p?.id || null);
  };

  const sell = async (piece) => {
    const name = cat[piece.item]?.name || piece.item;
    if (!window.confirm(`¿Vender ${name} por ${formatNumber(piece.sell)}? (el 90 % de lo que costó, menos un 3 % de impuesto)`)) return null;
    const r = await act("sell", { id: piece.id });
    if (r) setNotice({ ok: true, text: `Vendiste ${name}: te llegan ${formatNumber(r.paid)}.` });
    return r;
  };
  const act = async (action, body) => {
    setBusy(true);
    setNotice(null);
    try {
      const r = await api(`/city/home/${encodeURIComponent(home)}/${action}`, { method: "POST", body });
      if (r.balance != null) setBalance(r.balance);
      await load();
      return r;
    } catch (e) {
      setNotice({ ok: false, text: e.message });
      return null;
    } finally {
      setBusy(false);
    }
  };

  const onClick = async (e) => {
    if (!data) return;
    if (placing) {
      // Touch screens have no hover: the first tap shows where it goes, a tap on the same spot puts it there.
      const [wx, wy] = toWorld(e);
      const spot = spotAt(data.room, cat[placing.item], wx, wy, placing.rot);
      if (!ghost || ghost.x !== spot.x || ghost.y !== spot.y || ghost.rot !== spot.rot) {
        const g = { ...placing, ...spot };
        setGhost({ ...g, ok: fits(data.room, cat, g, data.items) });
        return;
      }
      if (!ghost.ok) return;
      const r = await act("place", { id: placing.id, x: ghost.x, y: ghost.y, rot: ghost.rot });
      if (r) { setPlacing(null); setGhost(null); setSelected(placing.id); }
      return;
    }
    const [wx, wy] = toWorld(e);
    const p = pieceAt(sp, cat, data.items, wx, wy);
    if (!edit) {
      if (p?.item === "cuadro" && p.picture) setZoomed(p.id);
      if (p?.item === "vitrina-medallas") setVitrina(true);
      return;
    }
    setSelected(p?.id || null);
  };

  const rotate = useCallback(() => {
    setPlacing((pl) => (pl && cat[pl.item]?.kind !== "wall" ? { ...pl, rot: (pl.rot + 1) % 2 } : pl));
    setGhost((g) => {
      if (!g || cat[g.item]?.kind === "wall") return g;
      const n = { ...g, rot: (g.rot + 1) % 2 }, D = state.current.data;
      return { ...n, ok: fits(D.room, cat, n, D.items) };
    });
  }, [cat]);
  useEffect(() => {
    const key = (e) => {
      if (e.key === "r" || e.key === "R") rotate();
      if (e.key === "Escape") { setPlacing(null); setGhost(null); setSelected(null); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [rotate]);

  const startPlacing = (piece) => {
    setSelected(null);
    setPlacing({ id: piece.id, item: piece.item, rot: cat[piece.item]?.kind === "wall" ? "y" : (Number.isInteger(piece.rot) ? piece.rot : 0) });
    setNotice({ ok: true, text: cat[piece.item]?.kind === "wall" ? "Elige una pared y haz clic para colgarlo." : "Haz clic donde quieras ponerlo. R para girar, Esc para cancelar." });
  };

  const buy = async (c) => {
    const r = await act("buy", { item: c.id });
    if (r) { startPlacing(r.item); wrap.current?.scrollIntoView({ behavior: "smooth", block: "center" }); setNotice({ ok: true, text: `¡${c.name} comprado! Haz clic en la casa para ponerlo. R gira, Esc lo deja guardado.` }); }
  };

  const sel = data?.items.find((p) => p.id === selected);

  const upload = async (piece, file) => {
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) return setNotice({ ok: false, text: "La imagen pesa más de 8 MB." });
    setBusy(true);
    try {
      const res = await fetch(`/api/city/picture/${piece.id}`, { method: "POST", credentials: "same-origin", headers: { "content-type": file.type }, body: file });
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.error || "No se pudo subir la imagen.");
      setPictures((m) => { const n = { ...m }; delete n[piece.id]; return n; });
      setData((d) => ({ ...d, items: d.items.map((p) => (p.id === piece.id ? { ...p, picture: true, version: Date.now() } : p)) }));
      setNotice({ ok: true, text: "¡Listo! Tu cuadro ya tiene imagen." });
    } catch (e) {
      setNotice({ ok: false, text: e.message });
    } finally {
      setBusy(false);
    }
  };

  if (error) return <div className="ct"><p className="alert">{error}</p><Link to="/ciudad" className="ct-back-link">← Volver a la ciudad</Link></div>;
  if (!data || !sp) return <div className="loading" aria-busy="true"><span className="spinner" /></div>;

  const Room = data.room;
  return (
    <div className="ct hm">
      <header className="ct-head">
        <div>
          <Link to={data.barrio ? `/ciudad?parcela=${data.home}` : "/ciudad"} className="ct-back-link">← Ciudad</Link>
          <h1 className="sx-title">{data.name}</h1>
          <p className="ct-muted">
            {Room.name}{data.barrio && !["gulou", "sanlitun", "torres", "penthouses"].includes(data.barrio) ? ` · nivel ${data.level}` : ""}
            {data.owner ? <> · vive aquí <b>{data.owner.name}</b></> : " · sin dueño todavía"}
          </p>
        </div>
        {data.mine && (
          <div className="hm-actions">
            {data.upgrade && <Balance wallet={data} currency={data.currency} />}
            {data.upgrade && (
              <button className="ct-buy" disabled={busy || have(data) < data.upgrade.price} onClick={() => act("upgrade", {}).then((r) => r && setNotice({ ok: true, text: `¡Tu casa ahora es ${data.upgrade.name}!` }))}>
                Mejorar a {data.upgrade.name} · <Price value={data.upgrade.price} currency={data.currency} />
              </button>
            )}
            <button className={edit ? "ct-ghost on" : "ct-ghost"} onClick={() => { setEdit(!edit); setPlacing(null); setGhost(null); setSelected(null); }}>
              {edit ? "Terminar de decorar" : "Decorar"}
            </button>
          </div>
        )}
      </header>

      <div className={`ct-stage hm-stage${night ? " night" : ""}`} ref={wrap}>
        <canvas data-lenis-prevent ref={canvas} onMouseMove={onMove} onMouseLeave={() => { setHover(null); }} onClick={onClick}
          style={{ cursor: placing ? (ghost?.ok ? "copy" : "not-allowed") : hover && (edit || data.items.find((p) => p.id === hover)?.picture) ? "pointer" : "default" }} />
        <div className="ct-tools">
          <span />
          <div className="ct-zoom">
            {placing && cat[placing.item]?.kind !== "wall" && <button onClick={rotate} title="Girar (R)" aria-label="Girar">⟳</button>}
            <button className={night ? "on" : ""} onClick={() => setNight(!night)} title={night ? "Ver de día" : "Ver de noche"} aria-label="Día o noche">{night ? "☾" : "☀"}</button>
          </div>
        </div>
        {notice && <p className={`ct-hint hm-notice${notice.ok ? "" : " bad"}`}>{notice.text}</p>}
        {!notice && data.items.length === 0 && <p className="ct-hint">{data.mine ? "Tu casa está vacía. Pulsa «Decorar» para comprar tus primeros muebles." : "Aquí todavía no hay muebles."}</p>}
        {edit && sel && !placing && (
          <div className="ct-float">
            <section className="ct-card hm-sel">
              <header><b>{cat[sel.item]?.name || sel.item}</b><button className="ct-x" onClick={() => setSelected(null)} aria-label="Cerrar">×</button></header>
              <div className="hm-row">
                {cat[sel.item]?.kind !== "wall" && <button className="ct-ghost" disabled={busy} onClick={() => act("place", { id: sel.id, x: sel.x, y: sel.y, rot: (sel.rot + 1) % 2 })}>Girar</button>}
                <button className="ct-ghost" disabled={busy} onClick={() => startPlacing(sel)}>Mover</button>
                <button className="ct-ghost" disabled={busy} title="Lo quita de la casa y lo deja en «Guardado» para colocarlo otra vez" onClick={() => act("store", { id: sel.id }).then(() => setSelected(null))}>Quitar</button>
                {sel.sell > 0 && <button className="ct-ghost" disabled={busy} title="LOJI te da el 90 % de lo que costó, menos un 3 % de impuesto" onClick={() => sell(sel).then((r) => r && setSelected(null))}>Vender · {formatNumber(sel.sell)}</button>}
                {sel.item === "cuadro" && (
                  <label className="ct-buy hm-upload">
                    {sel.picture ? "Cambiar imagen" : "Subir imagen"}
                    <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" hidden onChange={(e) => upload(sel, e.target.files[0])} />
                  </label>
                )}
              </div>
            </section>
          </div>
        )}
      </div>

      <div className="hm-social">
        <People data={data} av={av} busy={busy} visit={visit} />
        {data.jukebox && <Jukebox data={data} busy={busy} visit={visit} />}
      </div>

      {edit && data.mine && (
        <section className="ct-card hm-shop">
          <div className="hm-tabs">
            <button className={tab === "shop" ? "on" : ""} onClick={() => setTab("shop")}>Tienda</button>
            <button className={tab === "storage" ? "on" : ""} onClick={() => setTab("storage")}>Guardado · {data.storage.length}</button>
            <Balance wallet={data} currency={data.currency} />
          </div>
          {tab === "shop" ? (
            GROUPS(data.catalog).map(([group, list]) => (
              <div key={group} className="hm-group">
                <h3>{group}</h3>
                <ul className="hm-grid">
                  {list.map((c) => (
                    <li key={c.id}>
                      <button disabled={busy || have(data) < c.price} onClick={() => buy(c)} title={have(data) < c.price ? `Te faltan ${formatNumber(c.price - have(data))}` : `Comprar ${c.name}`}>
                        <Thumb sp={sp} item={c.id} kind={c.kind} />
                        <b>{c.name}</b>
                        <span><Price value={c.price} currency={data.currency} /></span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ))
          ) : data.storage.length ? (
            <ul className="hm-grid">
              {data.storage.map((p) => (
                <li key={p.id}>
                  <button onClick={() => { startPlacing(p); wrap.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }}>
                    <Thumb sp={sp} item={p.item} kind={cat[p.item]?.kind} />
                    <b>{cat[p.item]?.name || p.item}</b>
                    <span>Colocar</span>
                  </button>
                  {p.sell > 0 && <button className="hm-sell" disabled={busy} onClick={() => sell(p)}>Vender · {formatNumber(p.sell)}</button>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="ct-muted">No tienes nada guardado. Lo que compres o quites de la casa aparece aquí.</p>
          )}
        </section>
      )}

      {zoomed && pictures[zoomed] && (
        <div className="hm-lightbox" onClick={() => setZoomed(null)} role="dialog" aria-label="Cuadro">
          <img src={pictures[zoomed].src} alt="Cuadro" />
        </div>
      )}

      {vitrina && (
        <div className="hm-lightbox" onClick={() => setVitrina(false)} role="dialog" aria-label="Vitrina de medallas">
          <section className="ct-card hm-vitrina" onClick={(e) => e.stopPropagation()}>
            <header><b>Vitrina de {data.owner?.name || "alguien"}</b><button className="ct-x" onClick={() => setVitrina(false)} aria-label="Cerrar">×</button></header>
            {(data.vitrina || []).length ? (
              <ul>
                {data.vitrina.map((m) => (
                  <li key={m.id} title={m.how || m.name}>
                    {m.id.startsWith("staff:") ? <StaffIcon s={m} size={72} /> : <MedalIcon id={m.id} tier={m.tier} size={72} />}
                    <span>{m.name}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="ct-muted">{data.mine ? "Tu vitrina está vacía. Elige tus medallas destacadas en tu perfil de la web o con /tarjeta medallas." : "Esta vitrina aún está vacía."}</p>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

function People({ data, av, busy, visit }) {
  const here = [data.owner, ...(data.visitors || [])].filter((p, i, all) => p && all.findIndex((q) => q?.id === p.id) === i);
  const friends = new Set(data.friends || []);
  return (
    <section className="ct-card hm-people">
      <header>
        <h3>En la casa · {here.length}</h3>
        {data.mine && (
          <div className="hm-privacy" role="group" aria-label="Quién puede entrar">
            {Object.entries(data.privacies || {}).map(([k, n]) => (
              <button key={k} className={data.privacy === k ? "on" : ""} disabled={busy} onClick={() => visit("privacy", { privacy: k })}>{n}</button>
            ))}
          </div>
        )}
        {!data.mine && <span className="ct-muted">{data.privacies?.[data.privacy]}</span>}
      </header>
      <ul>
        {here.map((p) => (
          <li key={p.id}>
            <Face av={av} look={data.looks?.[p.id]} fallback={p.avatar} />
            <span><b>{p.name}</b>{p.id === data.owner?.id ? <small>vive aquí</small> : friends.has(p.id) ? <small>amigo</small> : null}</span>
            {data.mine && p.id !== data.owner?.id && (
              <span className="hm-row">
                <button className="ct-ghost" disabled={busy} onClick={() => visit("friend", { user: p.id, on: !friends.has(p.id) })}>{friends.has(p.id) ? "Quitar amigo" : "Hacer amigo"}</button>
                <button className="ct-ghost bad" disabled={busy} onClick={() => visit("kick", { user: p.id })} title="No podrá volver en una hora">Echar</button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {data.mine && data.privacy === "amigos" && <p className="ct-muted">Solo entran tus amigos. Para añadir a alguien, abre la casa, deja que entre y pulsa «Hacer amigo».</p>}
    </section>
  );
}

function Face({ av, look, fallback }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current;
    if (!c || !av || !look) return;
    const tmp = document.createElement("canvas");
    tmp.width = av.atlas.size[0]; tmp.height = av.atlas.size[1];
    paint(tmp, av, look);
    const g = c.getContext("2d");
    g.clearRect(0, 0, c.width, c.height);
    g.imageSmoothingEnabled = false;
    g.drawImage(tmp, 6, 0, 36, 36, 0, 0, c.width, c.height);
  }, [av, look]);
  if (!look) return fallback ? <img className="hm-face" src={fallback} alt="" /> : <span className="hm-face" />;
  return <canvas ref={ref} width={56} height={56} className="hm-face" />;
}

function Jukebox({ data, busy, visit }) {
  const [playing, setPlaying] = useState(null); // index in the list
  useEffect(() => { holdMusic(playing != null); return () => holdMusic(false); }, [playing]); // the background music waits
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");
  const list = data.playlist || [];
  const ids = list.map((s) => s.id);
  const src = playing != null && ids.length
    ? `https://www.youtube-nocookie.com/embed/${ids[playing]}?autoplay=1&playlist=${[...ids.slice(playing + 1), ...ids.slice(0, playing)].join(",") || ids[playing]}&loop=1`
    : null;
  return (
    <section className="ct-card hm-jukebox">
      <header>
        <h3>Tocadiscos</h3>
        {data.mine && !editing && <button className="ct-ghost" onClick={() => { setText(list.map((s) => `https://youtu.be/${s.id}`).join("\n")); setEditing(true); }}>Editar lista</button>}
      </header>
      {editing ? (
        <form onSubmit={async (e) => { e.preventDefault(); const r = await visit("playlist", { links: text.split("\n") }); if (r) { setEditing(false); setPlaying(null); } }}>
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder={"Un enlace de YouTube por línea (hasta 10)\nhttps://youtu.be/..."} />
          <div className="hm-row">
            <button className="ct-buy" disabled={busy}>Guardar</button>
            <button type="button" className="ct-ghost" onClick={() => setEditing(false)}>Cancelar</button>
          </div>
        </form>
      ) : list.length ? (
        <>
          {src && <iframe className="hm-player" src={src} title="Tocadiscos" allow="autoplay; encrypted-media" allowFullScreen />}
          <ol className="hm-songs">
            {list.map((s, i) => (
              <li key={s.id} className={playing === i ? "on" : ""}>
                <button onClick={() => setPlaying(playing === i ? null : i)}>
                  <img src={`https://i.ytimg.com/vi/${s.id}/default.jpg`} alt="" loading="lazy" />
                  <span>{s.title}</span>
                  <b aria-label={playing === i ? "Parar" : "Escuchar"}>{playing === i ? "■" : "▶"}</b>
                </button>
              </li>
            ))}
          </ol>
          <p className="ct-muted">Cada uno escucha en su pantalla; la música no suena sola al entrar.</p>
        </>
      ) : (
        <p className="ct-muted">{data.mine ? "Aún no hay canciones. Pulsa «Editar lista» y pega enlaces de YouTube." : "Este tocadiscos aún no tiene canciones."}</p>
      )}
    </section>
  );
}

function GROUPS(catalog) {
  const out = new Map();
  for (const c of catalog) { if (!out.has(c.group)) out.set(c.group, []); out.get(c.group).push(c); }
  return [...out.entries()];
}

function Thumb({ sp, item, kind }) {
  const ref = useRef(null);
  useEffect(() => { thumb(ref.current, sp, item, kind); }, [sp, item, kind]);
  return <canvas ref={ref} width={96} height={72} className="hm-thumb" />;
}
