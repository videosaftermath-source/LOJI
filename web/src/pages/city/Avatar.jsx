import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api, formatNumber } from "../../api.js";
import Money from "../../components/Money.jsx";
import { PayWith, Price, have, usePay } from "./pay.jsx";
import { loadAvatarSprites, paint } from "./avatar.js";
import "../staff/staff.css";
import "./city.css";

const SLOT_NAMES = { top: "Arriba", bottom: "Abajo", shoes: "Calzado", outfit: "Conjunto" };

export default function AvatarPage() {
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [av, setAv] = useState(null);
  const [error, setError] = useState(null);
  const [tab, setTab] = useState("you");
  const [trying, setTrying] = useState(null); // an item from the shop, on the preview
  const [busy, setBusy] = useState(false);
  const [payChoice, setPay] = usePay();
  const pay = data?.jade == null ? "monedas" : payChoice; // a bot without jade yet: coins only
  const [notice, setNotice] = useState(null);

  const load = useCallback(async () => {
    try { setData(await api("/city/avatar")); setError(null); } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); loadAvatarSprites().then(setAv).catch(() => setError("No se pudieron cargar los dibujos.")); }, [load]);

  const items = useMemo(() => Object.fromEntries((data?.catalog || []).map((c) => [c.id, c])), [data]);
  const wear = (look, id) => {
    const c = items[id];
    if (!c) return look;
    return c.slot === "outfit" ? { ...look, outfit: id } : { ...look, outfit: null, [c.slot]: id };
  };
  const preview = data && (trying ? wear(data.look, trying) : data.look);

  const save = async (change) => {
    setBusy(true); setNotice(null);
    const before = data.look;
    setData((d) => ({ ...d, look: { ...d.look, ...change } })); // feels instant; the server has the last word
    try {
      const r = await api("/city/avatar/look", { method: "POST", body: change });
      setData((d) => ({ ...d, look: r.look }));
    } catch (e) {
      setData((d) => ({ ...d, look: before }));
      setNotice({ ok: false, text: e.message });
    } finally { setBusy(false); }
  };
  const buy = async (c) => {
    setBusy(true); setNotice(null);
    try {
      const r = await api("/city/avatar/buy", { method: "POST", body: { item: c.id, pay } });
      setBalance?.(r.balance);
      setData((d) => ({ ...d, balance: r.balance, jade: r.jade, owned: [...d.owned, c.id] }));
      setTrying(null);
      await save(c.slot === "outfit" ? { outfit: c.id } : { [c.slot]: c.id });
      setNotice({ ok: true, text: `¡${c.name} es tuyo! Ya lo llevas puesto.` });
    } catch (e) { setNotice({ ok: false, text: e.message }); } finally { setBusy(false); }
  };

  if (error) return <div className="ct"><p className="alert">{error}</p><Link to="/ciudad" className="ct-back-link">← Volver a la ciudad</Link></div>;
  if (!data || !av) return <div className="loading" aria-busy="true"><span className="spinner" /></div>;

  const O = data.options, owned = new Set(data.owned);
  const tryC = trying && items[trying];
  return (
    <div className="ct av">
      <header className="ct-head">
        <div>
          <Link to="/ciudad" className="ct-back-link">← Ciudad</Link>
          <h1 className="sx-title">Tu avatar</h1>
          <p className="ct-muted">Así te ven en tu casa y en las casas que visitas. Cambiar el cuerpo, la piel, los ojos y el pelo es gratis.</p>
        </div>
        <PayWith pay={pay} setPay={setPay} wallet={data} currency={data.currency} />
      </header>

      <div className="av-main">
        <section className="ct-stage av-stage">
          <Preview av={av} look={preview} />
          {tryC && (
            <div className="av-try">
              <span>Probando <b>{tryC.name}</b></span>
              {owned.has(tryC.id) ? (
                <button className="ct-buy" disabled={busy} onClick={() => { save(tryC.slot === "outfit" ? { outfit: tryC.id } : { [tryC.slot]: tryC.id }); setTrying(null); }}>Ponérmelo</button>
              ) : (
                <button className="ct-buy" disabled={busy || have(data, pay) < tryC.price || (tryC.line === "vibe" && !data.booster)} onClick={() => buy(tryC)}>
                  Comprar · <Price value={tryC.price} pay={pay} currency={data.currency} />
                </button>
              )}
              <button className="ct-ghost" onClick={() => setTrying(null)}>Quitar</button>
            </div>
          )}
          {notice && <p className={`ct-hint hm-notice${notice.ok ? "" : " bad"}`}>{notice.text}</p>}
        </section>

        <section className="ct-card av-panel">
          <div className="hm-tabs">
            {[["you", "Tú"], ["shop", "Tienda"], ["closet", `Armario · ${data.owned.length}`]].map(([k, n]) => (
              <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{n}</button>
            ))}
          </div>

          {tab === "you" && (
            <div className="av-you">
              <Choice label="Cuerpo">
                {Object.entries(O.bodies).map(([k, n]) => <button key={k} className={pick(data.look.body === k)} onClick={() => save({ body: k })}>{n}</button>)}
              </Choice>
              <Choice label="Piel">
                {Object.entries(O.skins).map(([k, s]) => <Swatch key={k} color={s.color} on={data.look.skin === k} title={s.name} onClick={() => save({ skin: k })} />)}
              </Choice>
              <Choice label="Ojos">
                {Object.entries(O.eyes).map(([k, c]) => <Swatch key={k} color={c} on={data.look.eyes === k} title={k} onClick={() => save({ eyes: k })} />)}
              </Choice>
              <Choice label="Peinado">
                {Object.entries(O.hair).map(([k, n]) => (
                  <button key={k} className={`av-hair ${pick(data.look.hair === k)}`} onClick={() => save({ hair: k })}>
                    <Mini av={av} look={{ ...data.look, hair: k }} head />{n}
                  </button>
                ))}
              </Choice>
              <Choice label="Color de pelo">
                {Object.entries(O.hair_colors).map(([k, c]) => <Swatch key={k} color={c} on={data.look.hair_color === k} title={k} onClick={() => save({ hair_color: k })} />)}
              </Choice>
            </div>
          )}

          {tab === "shop" && Object.entries(O.lines).map(([line, title]) => {
            const list = data.catalog.filter((c) => c.line === line);
            const locked = line === "vibe" && !data.booster;
            return (
              <div key={line} className={`hm-group av-line-${line}`}>
                <h3>{title}{locked && <small className="ct-muted"> · mejora el servidor para desbloquearla</small>}</h3>
                <ul className="hm-grid av-grid">
                  {list.map((c) => (
                    <li key={c.id}>
                      <button className={trying === c.id ? "on" : ""} onClick={() => setTrying(trying === c.id ? null : c.id)} disabled={locked}>
                        <Mini av={av} look={wear(data.look, c.id)} crop={c.slot !== "outfit"} />
                        <b>{c.name}</b>
                        <span>{owned.has(c.id) ? "Ya es tuyo" : <><Price value={c.price} pay={pay} currency={data.currency} />{have(data, pay) < c.price && " · te falta"}</>}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}

          {tab === "closet" && (
            <div className="hm-group">
              {["outfit", "top", "bottom", "shoes"].map((slot) => {
                const list = data.owned.filter((id) => (items[id]?.slot || slotOf(id)) === slot);
                if (!list.length) return null;
                return (
                  <div key={slot} className="hm-group">
                    <h3>{SLOT_NAMES[slot]}</h3>
                    <ul className="hm-grid av-grid">
                      {list.map((id) => {
                        const on = slot === "outfit" ? data.look.outfit === id : !data.look.outfit && data.look[slot] === id;
                        return (
                          <li key={id}>
                            <button className={on ? "on" : ""} disabled={busy || on} onClick={() => save(slot === "outfit" ? { outfit: id } : { [slot]: id })}>
                              <Mini av={av} look={slot === "outfit" ? { ...data.look, outfit: id } : { ...data.look, outfit: null, [slot]: id }} crop={slot !== "outfit"} />
                              <b>{items[id]?.name || "Básico"}</b>
                              <span>{on ? "Lo llevas puesto" : "Ponérmelo"}</span>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

// The free starter clothes aren't in the catalog: their slot is in their name.
const slotOf = (id) => (id.startsWith("camiseta") ? "top" : id.startsWith("pantalon") ? "bottom" : "shoes");
const pick = (on) => (on ? "on" : "");

function Choice({ label, children }) {
  return <div className="av-choice"><span>{label}</span><div>{children}</div></div>;
}

function Swatch({ color, on, title, onClick }) {
  return <button className={`av-swatch ${pick(on)}`} style={{ "--c": color }} title={title} aria-label={title} onClick={onClick} />;
}

function Preview({ av, look }) {
  const ref = useRef(null);
  useEffect(() => { paint(ref.current, av, look); }, [av, look]);
  return <canvas ref={ref} width={288} height={448} className="av-preview" aria-label="Tu avatar" />;
}

function Mini({ av, look, crop, head }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current;
    if (!c) return;
    if (!head) return paint(c, av, look, { crop });
    // just the head, for the hairstyles
    const g = c.getContext("2d");
    const tmp = document.createElement("canvas");
    tmp.width = av.atlas.size[0]; tmp.height = av.atlas.size[1];
    paint(tmp, av, look);
    g.clearRect(0, 0, c.width, c.height);
    g.imageSmoothingEnabled = false;
    g.drawImage(tmp, 4, 2, 28, 28, 0, 0, c.width, c.height);
  }, [av, look, crop, head]);
  return head ? <canvas ref={ref} width={56} height={56} className="av-head" /> : <canvas ref={ref} width={80} height={120} className="av-mini" />;
}
