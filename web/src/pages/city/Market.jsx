// El mercado comunitario: los miembros se venden casas, muebles y ropa (core/city/market.py).
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api, formatNumber } from "../../api.js";
import { Balance, Price, have } from "./pay.jsx";
import { loadAvatarSprites, paint } from "./avatar.js";
import { loadRoomSprites, thumb } from "./room.js";
import "../staff/staff.css";
import "./city.css";

const KINDS = [["all", "Todo"], ["plot", "Casas"], ["furniture", "Muebles"], ["clothes", "Ropa"]];
const KIND_NAME = { plot: "Casa", furniture: "Mueble", clothes: "Ropa" };
const EXTRA = ["head", "face"];
const wearing = (look, slot, id) =>
  slot === "outfit" ? { ...look, outfit: id } : EXTRA.includes(slot) ? { ...look, [slot]: id } : { ...look, outfit: null, [slot]: id };

function left(iso, now) {
  const s = Math.max(0, Math.floor((new Date(iso) - now) / 1000));
  if (s <= 0) return "terminando…";
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  if (d) return `${d} d ${h} h`;
  if (h) return `${h} h ${m} min`;
  if (m) return `${m} min`;
  return `${s} s`;
}

export default function MarketPage() {
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [tab, setTab] = useState("buy");
  const [kind, setKind] = useState("all");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [selling, setSelling] = useState(null); // {kind, ref, name}
  const [now, setNow] = useState(() => Date.now());
  const [room, setRoom] = useState(null);
  const [av, setAv] = useState(null);

  const load = useCallback(async () => {
    try {
      const d = await api("/market");
      setData(d); setError(null); setBalance?.(d.balance);
    } catch (e) { setError(e.message); }
  }, [setBalance]);
  useEffect(() => {
    load();
    loadRoomSprites().then(setRoom).catch(() => {});
    loadAvatarSprites().then(setAv).catch(() => {});
    const t = setInterval(() => setNow(Date.now()), 1000);
    const r = setInterval(load, 30000); // bids from others
    return () => { clearInterval(t); clearInterval(r); };
  }, [load]);

  const act = async (action, body, ok) => {
    setBusy(true); setNotice(null);
    try {
      const r = await api(`/market/${action}`, { method: "POST", body });
      if (r.balance !== undefined) setBalance?.(r.balance);
      setNotice({ ok: true, text: typeof ok === "function" ? ok(r) : ok });
      setSelling(null);
      await load();
      return r;
    } catch (e) {
      setNotice({ ok: false, text: e.message });
    } finally { setBusy(false); }
  };

  const open = useMemo(() => (data?.listings || []).filter((l) => kind === "all" || l.kind === kind), [data, kind]);
  const mine = useMemo(() => (data?.listings || []).filter((l) => l.mine), [data]);

  if (error) return <div className="ct"><p className="alert">{error}</p><Link to="/ciudad" className="ct-back-link">← Volver a la ciudad</Link></div>;
  if (!data) return <div className="loading" aria-busy="true"><span className="spinner" /></div>;
  const cur = data.currency, R = data.rules;
  const pic = { room, av, look: data.look };

  return (
    <div className="ct mk">
      <header className="ct-head">
        <div>
          <Link to="/ciudad" className="ct-back-link">← Ciudad</Link>
          <h1 className="sx-title">Mercado</h1>
          <p className="ct-muted">Casas, muebles y ropa de otros miembros. Precio fijo o subasta; LOJI se queda un {R.fee} % de cada venta.</p>
        </div>
        <Balance wallet={data} currency={cur} />
      </header>

      <div className="hm-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "buy"} className={tab === "buy" ? "on" : ""} onClick={() => setTab("buy")}>Comprar</button>
        <button role="tab" aria-selected={tab === "sell"} className={tab === "sell" ? "on" : ""} onClick={() => setTab("sell")}>Vender</button>
        <button role="tab" aria-selected={tab === "mine"} className={tab === "mine" ? "on" : ""} onClick={() => setTab("mine")}>
          Mis anuncios{mine.length ? ` · ${mine.length}` : ""}
        </button>
      </div>

      {notice && <p className={`mk-notice${notice.ok ? "" : " bad"}`} role="status">{notice.text}</p>}

      {tab === "buy" && (
        <section className="ct-card">
          <div className="mk-filters">
            {KINDS.map(([k, label]) => (
              <button key={k} className={kind === k ? "on" : ""} onClick={() => setKind(k)}>{label}</button>
            ))}
          </div>
          {open.length === 0 ? (
            <p className="ct-muted mk-empty">No hay nada a la venta{kind !== "all" ? " en esta sección" : ""} ahora mismo. ¡Sé el primero en anunciar algo!</p>
          ) : (
            <ul className="mk-grid">
              {open.map((l) => (
                <Listing key={l.id} l={l} pic={pic} now={now} cur={cur} people={data.people} wallet={data} busy={busy}
                  onBuy={() => act("buy", { id: l.id }, `¡${l.name} es tuyo!`)}
                  onBid={(amount) => act("bid", { id: l.id, amount }, `Pujaste ${formatNumber(amount)}. Te avisamos por Discord si alguien te supera.`)} />
              ))}
            </ul>
          )}
        </section>
      )}

      {tab === "sell" && (
        <section className="ct-card">
          {!data.can_sell && (
            <p className="mk-notice bad">Para vender hay que llevar {R.min_days} días en el servidor (llevas {data.days}). Mientras, puedes comprar y vender muebles al banco.</p>
          )}
          <p className="ct-muted">Lo que anuncias queda apartado: no puedes usarlo hasta que se venda o retires el anuncio. Máximo {R.max} anuncios a la vez.</p>
          {selling && (
            <SellForm item={selling} rules={R} cur={cur} busy={busy} onCancel={() => setSelling(null)}
              onSell={(body) => act("sell", { kind: selling.kind, ref: selling.ref, ...body }, `${selling.name} ya está en el mercado.`)} />
          )}
          <Group title="Tus casas" empty="No tienes casa.">
            {data.sellable.plots.map((p) => (
              <li key={p.ref} className="mk-item">
                <PlotPic />
                <strong>{p.name}</strong>
                <small className="ct-muted">Nivel {p.level}{p.listed ? " · a la venta" : ""}</small>
                <button className="ct-ghost" disabled={!data.can_sell || !!p.listed} onClick={() => setSelling({ kind: "plot", ref: p.ref, name: p.name })}>Anunciar</button>
              </li>
            ))}
          </Group>
          <p className="ct-muted small">La casa se vende con su nivel y con los muebles que tengas colocados dentro.</p>
          <Group title="Muebles guardados" empty="No tienes muebles guardados. Guarda uno desde tu casa para venderlo.">
            {data.sellable.furniture.map((f) => (
              <li key={f.ref} className="mk-item">
                <FurniturePic room={room} item={f.item} wall={f.wall} />
                <strong>{f.name}</strong>
                <small className="ct-muted">{f.listed ? "A la venta" : <>El banco te da <Price value={f.bank} currency={cur} /></>}</small>
                <div className="mk-two">
                  <button className="ct-ghost" disabled={!data.can_sell || !!f.listed} onClick={() => setSelling({ kind: "furniture", ref: f.ref, name: f.name })}>Anunciar</button>
                  <button className="ct-ghost" disabled={busy || !!f.listed}
                    onClick={() => window.confirm(`¿Vender ${f.name} al banco por ${formatNumber(f.bank)}?`) &&
                      act("bank", { ref: f.ref }, (r) => `El banco te pagó ${formatNumber(r.paid)} por ${f.name}.`)}>
                    Al banco
                  </button>
                </div>
              </li>
            ))}
          </Group>
          <p className="ct-muted small">El banco compra cualquier mueble por el {R.bank} % de lo que costó (los regalos no valen nada).</p>
          <Group title="Ropa que no llevas puesta" empty="No tienes ropa para vender (la básica y la que llevas puesta no cuentan).">
            {data.sellable.clothes.map((c) => (
              <li key={c.ref} className="mk-item">
                <ClothesPic av={av} look={data.look} slot={c.slot} item={c.item} />
                <strong>{c.name}</strong>
                <small className="ct-muted">En la tienda: <Price value={c.price} currency={cur} /></small>
                <button className="ct-ghost" disabled={!data.can_sell} onClick={() => setSelling({ kind: "clothes", ref: c.ref, name: c.name })}>Anunciar</button>
              </li>
            ))}
          </Group>
        </section>
      )}

      {tab === "mine" && (
        <section className="ct-card">
          <h3>A la venta</h3>
          {mine.length === 0 ? <p className="ct-muted">No tienes nada a la venta.</p> : (
            <ul className="mk-grid">
              {mine.map((l) => (
                <Listing key={l.id} l={l} pic={pic} now={now} cur={cur} people={data.people} wallet={data} busy={busy}
                  onCancel={() => act("cancel", { id: l.id }, `Retiraste ${l.name}. Vuelve a ser tuyo.`)} />
              ))}
            </ul>
          )}
          <h3>Historial</h3>
          {data.history.length === 0 ? <p className="ct-muted">Aún no has cerrado ningún anuncio.</p> : (
            <ul className="mk-history">
              {data.history.map((l) => (
                <li key={l.id}>
                  <span>{l.name}</span>
                  <span className="ct-muted">
                    {l.status === "sold" ? <>vendido a {data.people[l.buyer]?.name || "alguien"} por <Price value={l.final} currency={cur} /></>
                      : l.status === "cancelled" ? "retirado" : "sin vender"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

function Group({ title, empty, children }) {
  const list = [children].flat().filter(Boolean);
  return (
    <div className="hm-group">
      <h3>{title}</h3>
      {list.length ? <ul className="mk-grid">{children}</ul> : <p className="ct-muted">{empty}</p>}
    </div>
  );
}

function Listing({ l, pic, now, cur, people, wallet, busy, onBuy, onBid, onCancel }) {
  const [amount, setAmount] = useState(l.next_bid || l.price);
  useEffect(() => { setAmount(l.next_bid || l.price); }, [l.next_bid, l.price]);
  const seller = people[l.seller];
  const auction = l.mode === "auction";
  return (
    <li className={`mk-item${l.leading ? " lead" : ""}`}>
      <span className="mk-kind">{KIND_NAME[l.kind]}{auction ? " · subasta" : ""}</span>
      {l.kind === "plot" ? <PlotPic />
        : l.kind === "furniture" ? <FurniturePic room={pic.room} item={l.item} wall={l.detail?.wall} />
          : <ClothesPic av={pic.av} look={pic.look} slot={l.detail?.slot} item={l.item} />}
      <strong>{l.name}</strong>
      {l.kind === "plot" && <small className="ct-muted">{l.detail.barrio_name} · nivel {l.detail.level} · {l.detail.pieces} mueble{l.detail.pieces === 1 ? "" : "s"} dentro</small>}
      <small className="mk-seller">
        {seller?.avatar && <img src={seller.avatar} alt="" className="avatar xs" />}
        {l.mine ? "Tú" : seller?.name || "Alguien"}
      </small>
      <div className="mk-price">
        {auction ? (
          <>
            <span className="ct-muted">{l.bids ? `Puja actual (${l.bids})` : "Sale por"}</span>
            <Price value={l.bids ? l.bid : l.price} currency={cur} />
          </>
        ) : <Price value={l.price} currency={cur} />}
      </div>
      <small className="ct-muted">Termina en {left(l.ends_at, now)}</small>
      {onCancel ? (
        <button className="ct-ghost" disabled={busy || l.bids > 0} title={l.bids ? "Una subasta con pujas no se puede retirar" : ""} onClick={onCancel}>
          {l.bids ? "Tiene pujas" : "Retirar"}
        </button>
      ) : l.mine ? (
        <span className="ct-muted mk-tag">Tu anuncio</span>
      ) : auction ? (
        l.leading ? <span className="mk-tag lead">Vas ganando</span> : (
          <form className="mk-bid" onSubmit={(e) => { e.preventDefault(); onBid(Number(amount)); }}>
            <input type="number" min={l.next_bid} step="1" value={amount} onChange={(e) => setAmount(e.target.value)} aria-label="Tu puja" />
            <button className="ct-buy" disabled={busy || Number(amount) < l.next_bid || have(wallet) < Number(amount)}>Pujar</button>
          </form>
        )
      ) : (
        <button className="ct-buy" disabled={busy || have(wallet) < l.price}
          onClick={() => window.confirm(`¿Comprar ${l.name} por ${formatNumber(l.price)}?`) && onBuy()}>Comprar</button>
      )}
    </li>
  );
}

function SellForm({ item, rules, cur, busy, onSell, onCancel }) {
  const [mode, setMode] = useState("fixed");
  const [price, setPrice] = useState("");
  const [hours, setHours] = useState(rules.hours[0]);
  const n = Number(price) || 0;
  const fee = n ? Math.max(1, Math.ceil((n * rules.fee) / 100)) : 0;
  return (
    <form className="mk-sell" onSubmit={(e) => { e.preventDefault(); onSell({ mode, price: n, hours }); }}>
      <h3>Anunciar {item.name}</h3>
      <div className="mk-filters">
        <button type="button" className={mode === "fixed" ? "on" : ""} onClick={() => setMode("fixed")}>Precio fijo</button>
        <button type="button" className={mode === "auction" ? "on" : ""} onClick={() => setMode("auction")}>Subasta</button>
      </div>
      <label>
        {mode === "fixed" ? "Precio" : "Precio de salida"}
        <input type="number" min={rules.min_price} max={rules.max_price} value={price} onChange={(e) => setPrice(e.target.value)} required autoFocus />
      </label>
      {mode === "auction" ? (
        <label>
          Duración
          <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
            {rules.hours.map((h) => <option key={h} value={h}>{h} horas</option>)}
          </select>
        </label>
      ) : <p className="ct-muted small">El anuncio dura {rules.fixed_days} días; el primero que pague se lo lleva.</p>}
      {mode === "auction" && (
        <p className="ct-muted small">Cada puja sube al menos un {rules.step} %. Si alguien puja en los últimos {rules.snipe} minutos, la subasta se alarga {rules.snipe} minutos.</p>
      )}
      {n >= rules.min_price && (
        <p className="small">Si se vende{mode === "auction" ? " a ese precio" : ""}, te llegan <Price value={n - fee} currency={cur} /> (comisión de <Price value={fee} currency={cur} />).</p>
      )}
      <div className="mk-two">
        <button type="button" className="ct-ghost" onClick={onCancel}>Cancelar</button>
        <button className="ct-buy" disabled={busy || n < rules.min_price}>Poner a la venta</button>
      </div>
    </form>
  );
}

function PlotPic() {
  return (
    <div className="mk-pic mk-plot" aria-hidden="true">
      <svg viewBox="0 0 64 48" width="64" height="48">
        <path d="M8 24 32 8l24 16v18H8z" fill="#3a1d20" stroke="#f2c14e" strokeWidth="2" strokeLinejoin="round" />
        <rect x="27" y="29" width="10" height="13" fill="#f2c14e" opacity="0.85" />
      </svg>
    </div>
  );
}

function FurniturePic({ room, item, wall }) {
  const ref = useRef(null);
  useEffect(() => { if (room) thumb(ref.current, room, item, wall ? "wall" : "floor"); }, [room, item, wall]);
  return <canvas ref={ref} width={96} height={72} className="mk-pic" aria-hidden="true" />;
}

function ClothesPic({ av, look, slot, item }) {
  const ref = useRef(null);
  useEffect(() => {
    if (av && look) paint(ref.current, av, wearing(look, slot, item), { crop: !EXTRA.includes(slot) && slot !== "outfit" });
  }, [av, look, slot, item]);
  return <canvas ref={ref} width={96} height={104} className="mk-pic mk-wear" aria-hidden="true" />;
}
