import { useCallback, useEffect, useState } from "react";
import { api, formatNumber } from "../api.js";
import { useMe } from "../App.jsx";
import { CoinIcon } from "../components/Money.jsx";
import PrizeCard, { Pips, RARITY_LABEL, RARITY_ORDER } from "../components/PrizeCard.jsx";
import Summon from "../components/Summon.jsx";
import ClickSpark from "../components/bits/ClickSpark.jsx";
import { sfx } from "../sound.js";

const pct = (x) => `${(x * 100).toFixed(x < 0.01 ? 2 : 1).replace(".", ",")}%`;

function Left(iso) {
  const s = Math.max(0, (new Date(iso) - Date.now()) / 1000);
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  return d ? `${d} d ${h} h` : h ? `${h} h ${m} min` : `${m} min`;
}

function Ago(iso) {
  const s = Math.max(1, Math.round((Date.now() - new Date(iso)) / 1000));
  if (s < 3600) return `hace ${Math.max(1, Math.round(s / 60))} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return `hace ${Math.round(s / 86400)} d`;
}

function PityBar({ label, value, max, soft, note }) {
  return (
    <div className="pity-row">
      <div className="pity-head"><span>{label}</span><span className="num">{value}/{max}</span></div>
      <div className="pity-bar">
        <i style={{ transform: `scaleX(${Math.min(1, value / max)})` }} />
        {soft && <b style={{ left: `${(soft / max) * 100}%` }} title="Desde aquí sube la probabilidad" />}
      </div>
      {note && <span className="pity-note">{note}</span>}
    </div>
  );
}

export default function Gacha() {
  const { me, setBalance } = useMe();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [current, setCurrent] = useState(null);
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState(null);
  const [notice, setNotice] = useState(null);
  const [wait, setWait] = useState(0);

  const load = useCallback(() => api("/gacha").then((d) => {
    setData(d);
    setCurrent((c) => c ?? d.banners[0]?.id ?? null);
  }).catch((e) => setError(e.status === 404 ? "El gacha de la web se activa cuando el bot se actualice. ¡Ya casi!" : e.message)), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => Math.max(0, w - 1)), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <div className="loading"><span className="spinner" /></div>;
  const banner = data.banners.find((b) => b.id === current) || data.banners[0];
  const currency = data.currency;

  if (!banner) {
    return (
      <section className="gacha enter">
        <div className="gacha-hero empty">
          <div className="gh-text">
            <span className="eyebrow">LOJI Gacha</span>
            <h1>No hay banners abiertos</h1>
            <p className="muted">Cuando el staff abra uno, aparecerá aquí con sus premios y tu pity.</p>
          </div>
        </div>
      </section>
    );
  }

  const featured = banner.pool.filter((p) => p.featured);
  const showcase = (featured.length ? featured : banner.pool.filter((p) => p.rarity === "legendary")).slice(0, 3);
  const byRarity = RARITY_ORDER.slice().reverse().map((r) => [r, banner.pool.filter((p) => p.rarity === r)]).filter(([, l]) => l.length);
  const pity = banner.pity;

  const pull = async (count) => {
    if (busy || wait) return;
    setBusy(true);
    setNotice(null);
    sfx.bet();
    try {
      const out = await api(`/gacha/${banner.id}`, { method: "POST", body: { count } });
      setOutcome(out);
      setBalance(out.balance);
      setWait(data.cooldown);
      setData((d) => ({
        ...d, balance: out.balance,
        banners: d.banners.map((b) => (b.id === banner.id ? { ...b, pity: out.pity } : b)),
        history: [...out.results.map((r) => ({ name: r.name, rarity: r.rarity, featured: r.featured, ts: new Date().toISOString() })).reverse(), ...d.history].slice(0, 30),
      }));
    } catch (e) {
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const last = outcome?.count || 1;

  return (
    <section className="gacha enter">
      {!data.enabled && <p className="alert">La economía está desactivada en el servidor ahora mismo.</p>}

      {data.banners.length > 1 && (
        <div className="seg banner-tabs" role="tablist">
          {data.banners.map((b) => (
            <button key={b.id} role="tab" aria-selected={b.id === banner.id} onClick={() => setCurrent(b.id)}>{b.name}</button>
          ))}
        </div>
      )}

      <div className="gacha-hero">
        <div className="gh-text">
          <span className="eyebrow">Banner · termina en {Left(banner.end)}</span>
          <h1>{banner.name}</h1>
          {banner.description && <p className="muted">{banner.description}</p>}
          <div className="pull-buttons">
            {[1, 10].map((n) => (
              <ClickSpark key={n} sparkColor={["#f2c14e", "#ff6a4d", "#fff1b0"]} sparkCount={12} sparkRadius={44} shape="star" style={{ width: "auto", height: "auto" }}>
                <button className={`pull ${n === 10 ? "ten" : ""}`} onClick={() => pull(n)} disabled={busy || wait > 0 || !data.enabled}>
                  <span className="pull-label">{wait > 0 ? `Espera ${wait}s` : `Tirar x${n}`}</span>
                  <span className="pull-cost"><CoinIcon currency={currency} /> {formatNumber(banner.cost * n)}</span>
                </button>
              </ClickSpark>
            ))}
          </div>
          {notice && <p className="pull-notice">{notice}</p>}
        </div>
        <div className="gh-showcase" aria-hidden="true">
          {showcase.map((p, i) => (
            <div key={p.key} className={`showcase-item s${i}`}>
              <img src={p.art} alt="" draggable="false" />
            </div>
          ))}
        </div>
      </div>

      <div className="gacha-grid">
        <div className="card pity-card">
          <h3>Tu pity en este banner</h3>
          <PityBar label="Legendaria" value={pity.legendary} max={pity.hard_pity} soft={pity.soft_pity}
            note={`Próxima tirada: ${pct(pity.next_chance)}${pity.legendary_guaranteed ? " · la destacada está garantizada" : ""}`} />
          <PityBar label="Épica o mejor" value={pity.epic} max={pity.epic_pity}
            note={pity.epic_guaranteed ? "La épica destacada está garantizada" : `Segura como mucho en ${pity.epic_pity - pity.epic} tiradas`} />
          <p className="muted small">El pity es tuyo y de este banner. Si sale una legendaria o épica que no es la destacada, la siguiente sí lo será.</p>
        </div>

        <div className="card rates-card">
          <h3>Probabilidades</h3>
          <ul className="rates">
            {RARITY_ORDER.slice().reverse().map((r) => (
              <li key={r} className={r}><Pips rarity={r} /><span>{RARITY_LABEL[r]}</span><b className="num">{pct(data.rates[r])}</b></li>
            ))}
          </ul>
          <p className="muted small">
            Legendaria segura en la tirada {pity.hard_pity} (sube desde la {pity.soft_pity}); épica o mejor cada {pity.epic_pity}.
            {data.booster && ` Eres booster: +${Math.round(data.booster_luck * 100)}% en legendaria y épica.`}
          </p>
        </div>
      </div>

      <h2>Premios</h2>
      {byRarity.map(([r, list]) => (
        <div key={r} className="pool-group">
          <div className="pool-head"><Pips rarity={r} /><span>{RARITY_LABEL[r]}</span><span className="muted small">{pct(data.rates[r])} en total</span></div>
          <div className="pool">
            {list.map((p) => <PrizeCard key={p.key} card={p} size="sm" />)}
          </div>
        </div>
      ))}

      <h2>Tus últimas tiradas</h2>
      <div className="card table-card">
        {data.history.length === 0 ? (
          <p className="muted">Aún no has tirado. ¡Prueba suerte!</p>
        ) : (
          <ul className="pull-history">
            {data.history.map((h, i) => (
              <li key={i} className={h.rarity}>
                <Pips rarity={h.rarity} />
                <span className="ph-name">{h.name}{h.featured && <em> · destacado</em>}</span>
                <span className="muted small">{Ago(h.ts)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {outcome && (
        <Summon
          key={outcome.results.map((r) => r.name).join() + outcome.balance}
          outcome={outcome}
          busy={busy || wait > 0}
          againLabel={wait > 0 ? `Espera ${wait}s` : `Tirar x${last} otra vez`}
          onClose={() => setOutcome(null)}
          onAgain={() => pull(last)}
        />
      )}
    </section>
  );
}
