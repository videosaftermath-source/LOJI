import { useEffect, useState } from "react";
import { api } from "../../api.js";
import { useMe } from "../../App.jsx";
import Money from "../../components/Money.jsx";
import "./tea.css";

// La Casa de té: Xiao Yue's bar (the panel), and the cup in your hand (drawn in the Plaza for everyone).
// The teas and their prices come from the bot (core/city/tea.py); buying one goes through the Worker, which tells
// the live room (web/worker/plaza.js, PlazaTea).

// What's in each cup: the tea's colour, and whether it's the tall cold one with pearls.
const CUPS = {
  jazmin: { tea: "#ecd67a" },
  oolong: { tea: "#c8823a" },
  matcha: { tea: "#7caa46" },
  boba: { tea: "#e6a0b0", tall: true },
  crisantemo: { tea: "#f0be3c" },
  puer: { tea: "#6e3c1e" },
};

const HELLO = [
  "¡Bienvenido a mi casa de té! Siéntate donde quieras, aquí nadie tiene prisa.",
  "¿Otra vez por aquí? Eso es que te gusta mi té… o mi compañía.",
  "Hoy el agua está en su punto. ¿Qué te sirvo?",
];

function minutesLeft(until) {
  return Math.max(0, Math.ceil((until - Date.now()) / 60000));
}

export default function TeaShop({ onClose }) {
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [served, setServed] = useState(null);
  const [hello] = useState(() => HELLO[Math.floor(Math.random() * HELLO.length)]);
  const { me: account, setBalance } = useMe() || {};

  useEffect(() => {
    let dead = false;
    api("/plaza/tea").then((s) => !dead && setState(s)).catch((e) => !dead && setError(e.message));
    return () => { dead = true; };
  }, []);

  async function order(id) {
    if (busy) return;
    setBusy(id); setError(null);
    try {
      const r = await api("/plaza/tea/buy", { method: "POST", body: { tea: id } });
      setServed(r.name);
      setState((s) => ({ ...s, current: r.tea, drunk: (s?.drunk || 0) + 1, balance: r.balance }));
      if (r.balance != null) setBalance?.(r.balance);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  const current = state?.current && state.current.until > Date.now() ? state.current : null;
  const currentName = current && state.teas.find((t) => t.id === current.id)?.name;
  const face = error ? "sorpresa" : served ? "risa" : "sonrisa";
  return (
    <section className="tea" role="dialog" aria-label="Xiao Yue, la casa de té">
      <img className="tea-face" src={`/npc/xiaoyue/${face}.webp`} alt="" />
      <div className="tea-box">
        <header>
          <b>Xiao Yue <span>小月</span></b>
          <button type="button" className="ct-x" onClick={onClose} aria-label="Cerrar">×</button>
        </header>
        <p className="tea-say">
          {error ? error
            : served ? `¡Aquí tienes tu ${served.toLowerCase()}! Cuidado, que quema. Te dura una hora: que todo el mundo vea lo bien que tomas el té.`
            : hello}
        </p>
        {!state && !error && <p className="ct-muted">Preparando la carta…</p>}
        {state && (
          <>
            <ul className="tea-menu">
              {state.teas.map((t) => (
                <li key={t.id} className={current?.id === t.id ? "on" : ""}>
                  <TeaIcon id={t.id} />
                  <div>
                    <b>{t.name}</b>
                    <small>{t.line}</small>
                  </div>
                  <button type="button" className="ct-buy" disabled={!!busy} onClick={() => order(t.id)}>
                    {busy === t.id ? "…" : <Money value={state.price} currency={account?.coins?.currency} />}
                  </button>
                </li>
              ))}
            </ul>
            <small className="ct-muted tea-foot">
              {current ? `Tienes en la mano: ${currentName}, ${minutesLeft(current.until)} min más.` : `Cada té te dura ${state.minutes} minutos en la mano, en toda la Plaza.`}
              {state.drunk > 0 && ` Llevas ${state.drunk} ${state.drunk === 1 ? "té" : "tés"} en esta casa.`}
            </small>
          </>
        )}
      </div>
    </section>
  );
}

// The little cup in the menu, drawn like the one in your hand.
function TeaIcon({ id }) {
  const c = CUPS[id] || CUPS.jazmin;
  return c.tall ? (
    <svg className="tea-ico" viewBox="0 0 8 12" aria-hidden shapeRendering="crispEdges">
      <rect x="6" y="0" width="1" height="4" fill="#f4f1ea" />
      <rect x="1" y="3" width="6" height="9" fill="#e9f0f2" />
      <rect x="2" y="4" width="4" height="7" fill={c.tea} />
      <rect x="2" y="9" width="1" height="1" fill="#2a1a14" /><rect x="4" y="10" width="1" height="1" fill="#2a1a14" /><rect x="3" y="8" width="1" height="1" fill="#2a1a14" />
    </svg>
  ) : (
    <svg className="tea-ico" viewBox="0 0 10 10" aria-hidden shapeRendering="crispEdges">
      <rect x="3" y="0" width="1" height="2" fill="#dfe6ea" /><rect x="5" y="1" width="1" height="2" fill="#dfe6ea" />
      <rect x="1" y="4" width="7" height="5" fill="#e9f0f2" />
      <rect x="8" y="5" width="1" height="2" fill="#c6d0d4" />
      <rect x="2" y="4" width="5" height="2" fill={c.tea} />
      <rect x="2" y="9" width="5" height="1" fill="#a7b2b8" />
    </svg>
  );
}

/** The cup in someone's hand (map px), while their tea lasts. Called from the Plaza's drawing. */
export function drawTea(ctx, p, x, y) {
  if (!p.tea || p.tea.until <= Date.now() || p.dir === "up") return;
  const c = CUPS[p.tea.id] || CUPS.jazmin;
  const hx = p.dir === "left" ? x - 8 : x + 5, hy = y - 13;
  const t = performance.now() / 1000;
  if (c.tall) {
    ctx.fillStyle = "#e9f0f2"; ctx.fillRect(hx, hy - 3, 4, 6);
    ctx.fillStyle = c.tea; ctx.fillRect(hx + 1, hy - 2, 2, 4);
    ctx.fillStyle = "#2a1a14"; ctx.fillRect(hx + 1, hy + 1, 1, 1); ctx.fillRect(hx + 2, hy, 1, 1);
    ctx.fillStyle = "#f4f1ea"; ctx.fillRect(hx + 3, hy - 5, 1, 3);
    return;
  }
  ctx.fillStyle = "#e9f0f2"; ctx.fillRect(hx, hy, 4, 3);
  ctx.fillStyle = c.tea; ctx.fillRect(hx + 1, hy, 2, 1);
  ctx.fillStyle = "#a7b2b8"; ctx.fillRect(hx, hy + 3, 4, 1);
  // a wisp of steam that sways and fades
  const k = (t * 1.4) % 1;
  ctx.globalAlpha = 0.7 * (1 - k);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(hx + 1 + Math.round(Math.sin(t * 3)), hy - 2 - Math.round(k * 4), 1, 1);
  ctx.fillRect(hx + 2 + Math.round(Math.sin(t * 3 + 2)), hy - 4 - Math.round(k * 4), 1, 1);
  ctx.globalAlpha = 1;
}
