import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, formatNumber } from "../../api.js";
import { useMe } from "../../App.jsx";
import { Scene, W, H, drawGift, drawIcon, hash, MAX_SHOWN } from "./draw.js";
import "./xmas.css";

const STILL = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const DEFAULT_TREE = { color: "rojo", topper: "dorada", lights: "calidas", balls: "lisas" };

// ---------------- the scene ----------------

function Stage({ tree, gifts, options, seed, title, subtitle, onGift, canOpen, children }) {
  const canvas = useRef(null);
  const scene = useRef(null);
  const [hover, setHover] = useState(null);
  useEffect(() => { scene.current = new Scene(canvas.current); }, []);
  useEffect(() => { scene.current.setTree(tree || DEFAULT_TREE, seed, options); }, [tree, seed, options]);
  useEffect(() => { scene.current.setGifts(gifts || []); }, [gifts]);
  useEffect(() => {
    let raf, last = 0;
    const loop = (t) => {
      raf = requestAnimationFrame(loop);
      if (t - last < 66) return; // ~15 frames a second: pixel art doesn't need more
      last = t;
      scene.current.draw(t / 1000, { still: STILL, highlight: hover?.id });
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [hover]);

  const at = (e) => {
    const r = canvas.current.getBoundingClientRect();
    return scene.current.hit(((e.clientX - r.left) / r.width) * W, ((e.clientY - r.top) / r.height) * H);
  };
  const byId = useMemo(() => Object.fromEntries((gifts || []).map((g) => [g.id, g])), [gifts]);
  const move = (e) => {
    const id = at(e);
    const r = canvas.current.getBoundingClientRect();
    setHover(id ? { id, x: e.clientX - r.left, y: e.clientY - r.top } : null);
  };
  const g = hover && byId[hover.id];
  return (
    <div className="xm-stage">
      <div className="xm-stage-title">
        <h2>{title}</h2>
        {subtitle && <span>{subtitle}</span>}
      </div>
      <canvas ref={canvas} className={`xm-canvas${hover ? " point" : ""}`} width={W} height={H} onMouseMove={move} onMouseLeave={() => setHover(null)}
        onClick={(e) => { const id = at(e); if (id && onGift) onGift(byId[id]); }} aria-label={`${title}: árbol con ${gifts?.length || 0} regalos`} role="img" />
      {g && (
        <div className="xm-tip" style={{ left: hover.x, top: hover.y }}>
          {g.opened ? "Abierto · " : ""}{g.from ? `De ${g.from.name}` : g.mine ? "Tuyo (anónimo)" : "Anónimo"}
          {canOpen && !g.opened && g.inside === undefined && <b> · pulsa para abrir</b>}
        </div>
      )}
      {(gifts?.length || 0) > MAX_SHOWN && <span className="xm-more">+{gifts.length - MAX_SHOWN} regalos más</span>}
      {children}
    </div>
  );
}

// a gift drawn at a whole-number scale, so its pixels stay square
function GiftCanvas({ box, options, frame = null, scale = 3, className = "" }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current;
    drawGift(c, box, options.gift_colors, { frame });
    c.style.width = `${c.width * scale}px`;
    c.style.height = `${c.height * scale}px`;
  }, [box.shape, box.wrap, box.color, frame, scale, options]);
  return <canvas ref={ref} className={`xm-gift ${className}`} />;
}

// a star or a set of ornaments from the kit (they load on their own, so size it once drawn)
function Icon({ name, scale = 2 }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current;
    drawIcon(c, name);
    const fit = () => { c.style.width = `${c.width * scale}px`; c.style.height = `${c.height * scale}px`; };
    fit();
    const t = setTimeout(fit, 300);
    return () => clearTimeout(t);
  }, [name, scale]);
  return <canvas ref={ref} className="xm-icon" />;
}

// ---------------- your tree ----------------

function Choice({ label, value, children }) {
  return (
    <fieldset className="xm-field">
      <legend><span className="xm-label">{label}</span> <span className="xm-value">{value}</span></legend>
      {children}
    </fieldset>
  );
}

function TreeEditor({ options, draft, setDraft, saved, onSave, busy }) {
  const name = (list, id) => list.find((o) => o.id === id)?.name;
  const set = (k, v) => setDraft({ ...draft, [k]: v });
  const changed = !saved || Object.keys(DEFAULT_TREE).some((k) => draft[k] !== saved[k]);
  return (
    <div className="xm-editor">
      <Choice label="Falda" value={name(options.colors, draft.color)}>
        <div className="xm-swatches">
          {options.colors.map((c) => (
            <button key={c.id} type="button" className="xm-swatch" style={{ "--c": c.hex }} aria-pressed={draft.color === c.id}
              onClick={() => set("color", c.id)} title={c.name} aria-label={c.name} />
          ))}
        </div>
      </Choice>
      <Choice label="Remate" value={name(options.toppers, draft.topper)}>
        <div className="xm-tiles four">
          {options.toppers.map((o) => (
            <button key={o.id} type="button" className="xm-tile" aria-pressed={draft.topper === o.id} onClick={() => set("topper", o.id)}>
              <Icon name={o.id} /><span>{o.name}</span>
            </button>
          ))}
        </div>
      </Choice>
      <Choice label="Luces" value={name(options.lights, draft.lights)}>
        <div className="xm-tiles three">
          {options.lights.map((o) => (
            <button key={o.id} type="button" className="xm-tile" aria-pressed={draft.lights === o.id} onClick={() => set("lights", o.id)}>
              <span className={`xm-bulbs ${o.id}`} aria-hidden="true"><i /><i /><i /><i /></span><span>{o.name}</span>
            </button>
          ))}
        </div>
      </Choice>
      <Choice label="Bolas" value={name(options.balls, draft.balls)}>
        <div className="xm-tiles three">
          {options.balls.map((o) => (
            <button key={o.id} type="button" className="xm-tile" aria-pressed={draft.balls === o.id} onClick={() => set("balls", o.id)}>
              {o.id === "sin" ? <span className="xm-ball sin" aria-hidden="true" /> : <Icon name={o.id} />}<span>{o.name}</span>
            </button>
          ))}
        </div>
      </Choice>
      <div className="xm-foot">
        <button className="xm-cta" disabled={busy || !changed} onClick={onSave}>
          {saved ? (changed ? "Guardar mi árbol" : "Tu árbol está guardado ✓") : "Crear mi árbol"}
        </button>
        <small>Lo puedes cambiar cuando quieras hasta el 6 de enero.</small>
      </div>
    </div>
  );
}

// ---------------- people ----------------

function Members({ onPick, picked, refresh }) {
  const [q, setQ] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    const t = setTimeout(() => api(`/arbolito/miembros?q=${encodeURIComponent(q)}`).then(setData).catch((e) => setError(e.message)), q ? 250 : 0);
    return () => clearTimeout(t);
  }, [q, refresh]);
  return (
    <div className="xm-members">
      <input className="xm-search" placeholder="Buscar a alguien…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar miembros" />
      {error && <p className="alert">{error}</p>}
      {!data ? <div className="loading small"><span className="spinner" /></div> : (
        <div className="xm-groups">
          {data.groups.map((g) => (
            <section key={g.id}>
              <h3 style={{ "--rc": g.color || "var(--muted)" }}>{g.name} — {g.count}</h3>
              <ul>
                {g.members.map((m) => (
                  <li key={m.id}>
                    <button type="button" className={`xm-person${picked === m.id ? " on" : ""}`} onClick={() => onPick(m)} style={{ "--rc": g.color || "var(--text)" }}>
                      {m.avatar ? <img src={m.avatar} alt="" loading="lazy" /> : <span className="xm-noav" />}
                      <span className="xm-name">{m.name}{m.me && <small> (tú)</small>}</span>
                      {m.given && <span className="xm-given" title="Ya le dejaste un regalo">✓</span>}
                      {m.gifts > 0 && <span className="xm-count" title="Regalos bajo su árbol">🎁 {m.gifts}</span>}
                      {!m.tree && <span className="xm-notree" title="Aún no ha decorado su árbol">sin árbol</span>}
                    </button>
                  </li>
                ))}
                {g.count > g.members.length && <li className="xm-hint">…y {g.count - g.members.length} más: búscalos por nombre.</li>}
              </ul>
            </section>
          ))}
          {data.groups.length === 0 && <p className="muted small">Nadie se llama así.</p>}
        </div>
      )}
    </div>
  );
}

// ---------------- leaving a gift ----------------

function GiftWizard({ options, to, balance, given, onDone, onBack }) {
  const [step, setStep] = useState(0);
  const [box, setBox] = useState({ shape: "cubo", wrap: "brillante", color: "lacre" });
  const [message, setMessage] = useState("");
  const [song, setSong] = useState("");
  const [coins, setCoins] = useState(0);
  const [anonymous, setAnonymous] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const name = (list, id) => list.find((o) => o.id === id)?.name;
  const max = Math.min(options.max_coins, balance ?? options.max_coins);

  if (given) return (
    <div className="xm-editor">
      <h3 className="xm-h">Ya le dejaste un regalo a {to.name} 🎁</h3>
      <p className="muted">Solo se puede uno por árbol. Si quieres cambiarlo, retíralo en «Mis regalos» y deja otro.</p>
      <button className="xm-ghost" onClick={onBack}>← Elegir a otra persona</button>
    </div>
  );

  const send = async () => {
    setBusy(true); setError(null);
    try {
      const r = await api("/arbolito/regalo", { method: "POST", body: { to: to.id, ...box, message, song, coins, anonymous } });
      onDone(r);
    } catch (e) { setError(e.message); }
    setBusy(false);
  };

  return (
    <div className="xm-editor">
      <div className="xm-wizard-head">
        <button className="xm-ghost small" onClick={step ? () => setStep(0) : onBack}>←</button>
        <div>
          <h3 className="xm-h">Un regalo para {to.name}</h3>
          <small className="muted">{step === 0 ? "Elige la caja" : "Lo que va dentro"}</small>
        </div>
        <GiftCanvas box={box} options={options} scale={3} className="xm-gift-mini" />
      </div>
      {step === 0 ? (
        <>
          <Choice label="Forma" value={name(options.shapes, box.shape)}>
            <div className="xm-tiles four">
              {options.shapes.map((o) => (
                <button key={o.id} type="button" className="xm-tile" aria-pressed={box.shape === o.id} onClick={() => setBox({ ...box, shape: o.id })}>
                  <GiftCanvas box={{ ...box, shape: o.id }} options={options} scale={2} className="xm-gift-tile" /><span>{o.name}</span>
                </button>
              ))}
            </div>
          </Choice>
          <Choice label="Papel" value={name(options.wraps, box.wrap)}>
            <div className="xm-wraps">
              {options.wraps.map((o) => (
                <button key={o.id} type="button" className="xm-wrap" aria-pressed={box.wrap === o.id} onClick={() => setBox({ ...box, wrap: o.id })}>
                  <b>{o.name}</b><i>{o.note}</i>
                </button>
              ))}
            </div>
          </Choice>
          <Choice label="Color" value={name(options.gift_colors, box.color)}>
            <div className="xm-swatches">
              {options.gift_colors.map((c) => (
                <button key={c.id} type="button" className="xm-swatch" style={{ "--c": c.hex }} aria-pressed={box.color === c.id}
                  onClick={() => setBox({ ...box, color: c.id })} title={c.name} aria-label={c.name} />
              ))}
            </div>
          </Choice>
          <div className="xm-foot"><button className="xm-cta" onClick={() => setStep(1)}>Siguiente: tu mensaje</button></div>
        </>
      ) : (
        <>
          <label className="xm-field">
            <span className="xm-label">Tu mensaje</span>
            <textarea rows={5} maxLength={options.message_max} value={message} onChange={(e) => setMessage(e.target.value)}
              placeholder={`Unas palabras bonitas para ${to.name}…`} />
            <small className="xm-counter">{message.length}/{options.message_max}</small>
          </label>
          <label className="xm-field">
            <span className="xm-label">Una canción <small>(opcional)</small></span>
            <input value={song} onChange={(e) => setSong(e.target.value)} placeholder="Enlace de YouTube, Spotify o SoundCloud" />
          </label>
          <div className="xm-field">
            <span className="xm-label">Monedas dentro <small>(hasta {options.max_coins}, sin comisión)</small></span>
            <div className="xm-coins">
              <input type="range" min="0" max={Math.max(0, max)} step="10" value={coins} onChange={(e) => setCoins(Number(e.target.value))} aria-label="Monedas" />
              <input type="number" min="0" max={max} value={coins} onChange={(e) => setCoins(Math.max(0, Math.min(max, Number(e.target.value) || 0)))} />
            </div>
            <small className="muted">Tienes {formatNumber(balance)}. Se descuentan ahora y {to.name} las recibe al abrirlo.</small>
          </div>
          <label className="xm-check"><input type="checkbox" checked={anonymous} onChange={(e) => setAnonymous(e.target.checked)} /> Dejarlo de forma anónima</label>
          {error && <p className="alert">{error}</p>}
          <div className="xm-foot">
            <button className="xm-cta" disabled={busy || !(message.trim() || song.trim() || coins > 0)} onClick={send}>🎁 Dejar el regalo bajo su árbol</button>
            <small>Se abre el 25 de diciembre. Puedes retirarlo mientras siga cerrado.</small>
          </div>
        </>
      )}
    </div>
  );
}

// ---------------- your gifts ----------------

function Inside({ inside, from }) {
  return (
    <div className="xm-inside">
      <p className="xm-from">{from ? `De ${from}` : "De alguien especial"}</p>
      {inside.message && <blockquote>{inside.message}</blockquote>}
      {inside.coins > 0 && <p className="xm-coins-won">🪙 +{formatNumber(inside.coins)} monedas</p>}
      {inside.song && (
        <div className="xm-song">
          {inside.song.title && <span>🎵 {inside.song.title}</span>}
          <iframe title={inside.song.title || "Canción"} src={inside.song.embed} height={inside.song.platform === "youtube" ? 200 : 152} loading="lazy"
            allow="autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" />
        </div>
      )}
    </div>
  );
}

function MyGifts({ data, options, onOpen, onTakeBack, busy }) {
  const { gifts, sent, season } = data;
  return (
    <div className="xm-editor">
      <h3 className="xm-h">Bajo tu árbol <span className="xm-pill">{gifts.length}</span></h3>
      {gifts.length === 0 ? <p className="muted small">Todavía nada. ¡Comparte tu árbol para que te dejen regalos!</p> : (
        <ul className="xm-list">
          {gifts.map((g) => (
            <li key={g.id}>
              <GiftCanvas box={g.box} options={options} scale={2} className="xm-gift-row" />
              <div><b>{g.from ? g.from.name : "Anónimo"}</b><small>{g.opened ? "Abierto" : season.can_open ? "¡Ya lo puedes abrir!" : "Se abre el 25"}</small></div>
              {g.opened ? <button className="xm-ghost small" onClick={() => onOpen(g, true)}>Ver</button>
                : season.can_open && <button className="xm-cta small" disabled={busy} onClick={() => onOpen(g)}>Abrir</button>}
            </li>
          ))}
        </ul>
      )}
      <h3 className="xm-h">Los que dejaste <span className="xm-pill">{sent.length}</span></h3>
      {sent.length === 0 ? <p className="muted small">Busca a alguien en «Regalar» y déjale algo bonito.</p> : (
        <ul className="xm-list">
          {sent.map((g) => (
            <li key={g.id}>
              <GiftCanvas box={g.box} options={options} scale={2} className="xm-gift-row" />
              <div><b>{g.to.name}</b><small>{g.opened ? "Ya lo abrió 💌" : "Cerrado"}{g.coins ? ` · ${formatNumber(g.coins)} monedas` : ""}{g.anonymous ? " · anónimo" : ""}</small></div>
              {!g.opened && <button className="xm-ghost small" disabled={busy} onClick={() => onTakeBack(g)}>Retirar</button>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Opening({ gift, options, already, onClose, onOpened }) {
  const [frame, setFrame] = useState(already ? 3 : 0);
  const [result, setResult] = useState(already ? { inside: gift.inside } : null);
  const [error, setError] = useState(null);
  const open = async () => {
    setError(null);
    setFrame(1);
    try {
      const [r] = await Promise.all([api(`/arbolito/regalo/${gift.id}/abrir`, { method: "POST", body: {} }), new Promise((ok) => setTimeout(ok, 700))]);
      setFrame(2);
      await new Promise((ok) => setTimeout(ok, 450));
      setFrame(3);
      setResult(r);
      onOpened(r);
    } catch (e) { setError(e.message); setFrame(0); }
  };
  return (
    <div className="xm-modal" role="dialog" aria-modal="true" aria-label="Abrir regalo" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="xm-modal-card">
        <button className="xm-close" onClick={onClose} aria-label="Cerrar">✕</button>
        <div className={`xm-open-art f${frame}`}>
          <GiftCanvas box={gift.box} options={options} frame={frame} scale={4} />
          {frame === 3 && <div className="xm-burst" aria-hidden="true">{Array.from({ length: 12 }, (_, i) => <i key={i} style={{ "--i": i }} />)}</div>}
        </div>
        {result ? <Inside inside={result.inside} from={gift.from?.name} /> : (
          <>
            <p className="xm-from">{gift.from ? `Un regalo de ${gift.from.name}` : "Un regalo anónimo"}</p>
            {error && <p className="alert">{error}</p>}
            <button className="xm-cta" disabled={frame > 0} onClick={open}>{frame > 0 ? "Abriendo…" : "🎀 Abrir"}</button>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------- the page ----------------

function Countdown({ season }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30000); return () => clearInterval(t); }, []);
  const opens = new Date(season.opens_at).getTime();
  if (season.can_open) return <span className="xm-chip gold">🎄 ¡Ya es Navidad! Abre tus regalos</span>;
  const left = Math.max(0, opens - now);
  const d = Math.floor(left / 864e5), h = Math.floor((left % 864e5) / 36e5);
  return <span className="xm-chip">Faltan <b>{d} días{d < 2 ? ` y ${h} h` : ""}</b> para abrir los regalos</span>;
}

export default function Arbolito() {
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState(params.get("de") ? "regalar" : "arbol");
  const [draft, setDraft] = useState(DEFAULT_TREE);
  const [visit, setVisit] = useState(null); // someone else's tree
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const [opening, setOpening] = useState(null);
  const [refresh, setRefresh] = useState(0);

  const load = useCallback(() => api("/arbolito").then((d) => {
    setData(d);
    if (d.tree) setDraft(d.tree);
    setBalance?.(d.balance);
  }).catch((e) => setError(e.status === 404 ? e.message : e.message)), [setBalance]);
  useEffect(() => { load(); }, [load]);

  const visitId = params.get("de");
  useEffect(() => {
    if (!visitId || !data || visitId === data.me.id) { setVisit(null); return; }
    api(`/arbolito/arbol/${visitId}`).then(setVisit).catch((e) => setNote({ ok: false, text: e.message }));
  }, [visitId, data, refresh]);

  const pick = (m) => {
    setNote(null);
    setParams((p) => { if (m.me) p.delete("de"); else p.set("de", m.id); return p; }, { replace: true });
    if (m.me) setTab("arbol");
    // on a phone the tree is above the list: show it
    if (window.innerWidth <= 900) document.querySelector(".xm-stage")?.scrollIntoView({ behavior: STILL ? "auto" : "smooth", block: "start" });
  };
  const home = () => { setParams((p) => { p.delete("de"); return p; }, { replace: true }); setTab("arbol"); };

  const save = async () => {
    setBusy(true); setNote(null);
    try {
      await api("/arbolito/arbol", { method: "POST", body: draft });
      setNote({ ok: true, text: data.tree ? "Árbol guardado ✨" : "¡Tu árbol ya está en pie! 🎄 Ahora déjale regalos a los demás." });
      await load();
    } catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };
  const takeBack = async (g) => {
    if (!window.confirm(`¿Retirar el regalo para ${g.to.name}?${g.coins ? " Las monedas vuelven a tu cartera." : ""}`)) return;
    setBusy(true);
    try { const r = await api(`/arbolito/regalo/${g.id}/retirar`, { method: "POST", body: {} }); setNote({ ok: true, text: r.message }); await load(); setRefresh((n) => n + 1); }
    catch (e) { setNote({ ok: false, text: e.message }); }
    setBusy(false);
  };

  const seedOf = (id) => hash(`arbolito:${id}`);
  if (error) return <section className="xm"><div className="xm-closed"><h1>🎄 El Arbolito</h1><p className="muted">{error}</p></div></section>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;

  const { season, options } = data;
  const mine = !visit;
  const stageTree = mine ? (tab === "arbol" ? draft : data.tree || draft) : visit.tree;
  const stageGifts = mine ? data.gifts : visit.gifts;

  return (
    <section className="xm">
      <header className="xm-hero">
        <div>
          <span className="xm-badge">❄️ Navidad en LOJI</span>
          <h1>El <em>Arbolito</em></h1>
          <p>Decora tu árbol y deja regalos bajo el de los demás: una caja a tu gusto, un mensaje bonito, una canción y hasta {options.max_coins} monedas sin comisión.</p>
        </div>
        <div className="xm-hero-side">
          <Countdown season={season} />
          <span className="xm-stats"><b>{formatNumber(data.stats.trees)}</b> árboles · <b>{formatNumber(data.stats.gifts)}</b> regalos</span>
        </div>
      </header>

      {note && <p className={note.ok ? "xm-note" : "alert"}>{note.text}</p>}

      <div className="xm-grid">
        <div className="xm-left">
          <Stage tree={stageTree} gifts={stageGifts} options={options} seed={seedOf(mine ? data.me.id : visit.user.id)}
            title={mine ? (data.tree ? "Tu árbol" : "Tu árbol (sin guardar)") : `Árbol de ${visit.user.name}`}
            subtitle={`${stageGifts.length} regalo${stageGifts.length === 1 ? "" : "s"}${!mine && !visit.tree ? " · aún no lo ha decorado" : ""}`}
            canOpen={mine && season.can_open}
            onGift={mine ? (g) => (g.opened ? setOpening({ gift: g, already: true }) : season.can_open ? setOpening({ gift: g }) : setNote({ ok: true, text: "Se abre el 25 de diciembre. ¡Paciencia! 🎄" })) : null}>
            {!mine && <button className="xm-back" onClick={home}>← Volver a mi árbol</button>}
          </Stage>
          {data.top.length > 0 && (
            <div className="xm-top">
              <span className="xm-label">Los árboles más queridos</span>
              <ol>
                {data.top.map((p) => (
                  <li key={p.id}><button type="button" onClick={() => { pick(p); setTab("regalar"); }}>{p.avatar && <img src={p.avatar} alt="" />}{p.name}<b>🎁 {p.gifts}</b></button></li>
                ))}
              </ol>
            </div>
          )}
        </div>

        <aside className="xm-panel">
          <nav className="xm-tabs" role="tablist">
            {[["arbol", "Mi árbol"], ["regalar", "Regalar"], ["regalos", `Mis regalos${data.gifts.some((g) => !g.opened) && season.can_open ? " •" : ""}`]].map(([k, l]) => (
              <button key={k} role="tab" aria-selected={tab === k} onClick={() => { setTab(k); if (k === "arbol") home(); }}>{l}</button>
            ))}
          </nav>
          <div className="xm-panel-body">
            {tab === "arbol" && <TreeEditor options={options} draft={draft} setDraft={setDraft} saved={data.tree} onSave={save} busy={busy} />}
            {tab === "regalar" && (visit
              ? (season.can_give
                ? <GiftWizard key={visit.user.id} options={options} to={visit.user} balance={data.balance} given={visit.given}
                    onBack={() => setParams((p) => { p.delete("de"); return p; }, { replace: true })}
                    onDone={(r) => { setNote({ ok: true, text: r.message }); setBalance?.(r.balance); load(); setRefresh((n) => n + 1); }} />
                : <div className="xm-editor"><p className="muted">Ya no se pueden dejar regalos este año. ¡Abre los tuyos! 🎄</p></div>)
              : <Members onPick={pick} picked={visitId} refresh={refresh} />)}
            {tab === "regalos" && <MyGifts data={data} options={options} busy={busy} onTakeBack={takeBack}
              onOpen={(g, already) => setOpening({ gift: g, already })} />}
          </div>
        </aside>
      </div>

      {opening && <Opening gift={opening.gift} options={options} already={opening.already} onClose={() => { setOpening(null); load(); }}
        onOpened={(r) => setBalance?.(r.balance)} />}
    </section>
  );
}
