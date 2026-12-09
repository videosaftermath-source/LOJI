// The medals (core/medals.py): icons from web/public/medals (core/medal_art.py), the showcase on the profile and
// picking the featured ones.
import { useEffect, useState } from "react";
import { api, formatNumber } from "../api.js";

let atlas = null;
function useAtlas() {
  const [a, setA] = useState(null);
  useEffect(() => {
    atlas ||= fetch("/medals/atlas.json", { cache: "no-cache" }).then((r) => r.json());
    atlas.then(setA).catch(() => {});
  }, []);
  return a;
}

const TIERS = ["Bronce", "Plata", "Oro"];

export function MedalIcon({ id, tier, size = 48, off = false, title }) {
  const a = useAtlas();
  const at = a?.medals?.[id]?.[Math.max(0, (tier || 1) - 1)];
  if (!at) return <span className="md-icon" style={{ width: size, height: size }} />;
  const k = size / a.size, rows = Object.keys(a.medals).length;
  return (
    <span
      className={`md-icon${off ? " off" : ""}`}
      role="img"
      aria-label={title}
      title={title}
      style={{
        width: size, height: size,
        backgroundImage: `url(/medals/sheet.png?v=${a.v || ""})`,
        backgroundSize: `${a.size * 3 * k}px ${a.size * rows * k}px`,
        backgroundPosition: `-${at[0] * k}px -${at[1] * k}px`,
      }}
    />
  );
}

export function StaffIcon({ s, size = 48 }) {
  return s.icon ? <img className="md-staff" src={s.icon} alt="" width={size} height={size} /> : <span className="md-staff emoji" style={{ fontSize: size * 0.7 }}>{s.emoji || "🏅"}</span>;
}

const tierName = (m) => (m.id === "booster" ? "Booster" : m.tier ? TIERS[m.tier - 1] : "Aún no");

export default function Showcase({ medals, mine, onSaved }) {
  const [picking, setPicking] = useState(false);
  const [chosen, setChosen] = useState(medals.featured || []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  useEffect(() => { setChosen(medals.featured || []); }, [medals]);

  const byId = Object.fromEntries([...medals.list.map((m) => [m.id, m]), ...medals.staff.map((s) => [s.id, s])]);
  const featured = (medals.featured || []).map((id) => byId[id]).filter((m) => m && (m.tier || m.id.startsWith("staff:")));
  const got = medals.list.filter((m) => m.tier).length;
  const groups = [];
  for (const m of medals.list) {
    let g = groups.find((x) => x[0] === m.group);
    if (!g) groups.push((g = [m.group, []]));
    g[1].push(m);
  }
  const toggle = (id) => setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : c.length >= medals.max ? c : [...c, id]));
  const save = async () => {
    setBusy(true); setError(null);
    try {
      const r = await api("/me/medals", { method: "POST", body: { featured: chosen } });
      onSaved?.(r.featured);
      setPicking(false);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const Pick = ({ id, children }) =>
    picking ? (
      <button type="button" className={`md-cell pick${chosen.includes(id) ? " on" : ""}`} onClick={() => toggle(id)} aria-pressed={chosen.includes(id)}>
        {children}
        {chosen.includes(id) && <span className="md-n">{chosen.indexOf(id) + 1}</span>}
      </button>
    ) : <div className="md-cell">{children}</div>;

  return (
    <div className="card md">
      <div className="row-between">
        <span className="label">Medallas · {got}/{medals.list.length}</span>
        {mine && !picking && <button className="md-btn" onClick={() => setPicking(true)}>Elegir destacadas</button>}
        {mine && picking && (
          <span className="md-actions">
            <span className="muted small">{chosen.length}/{medals.max}</span>
            <button className="md-btn" onClick={() => { setPicking(false); setChosen(medals.featured || []); }}>Cancelar</button>
            <button className="md-btn gold" disabled={busy} onClick={save}>Guardar</button>
          </span>
        )}
      </div>
      {error && <p className="alert small">{error}</p>}
      {picking ? (
        <p className="muted small">Toca hasta {medals.max} medallas, en el orden en que quieres que salgan en tu <code>/perfil</code> y en tu vitrina.</p>
      ) : featured.length ? (
        <div className="md-featured">
          {featured.map((m) => (m.id.startsWith("staff:") ? <StaffIcon key={m.id} s={m} size={64} /> : <MedalIcon key={m.id} id={m.id} tier={m.tier} size={72} title={`${m.name} · ${tierName(m)}`} />))}
        </div>
      ) : mine ? <p className="muted small">Elige hasta {medals.max} medallas para lucirlas aquí y en tu <code>/perfil</code>.</p> : null}

      {groups.map(([group, list]) => (
        <div key={group} className="md-group">
          <h3>{group}</h3>
          <div className="md-grid">
            {list.map((m) => {
              const usable = !!m.tier;
              const inner = (
                <>
                  <MedalIcon id={m.id} tier={m.tier || 1} off={!m.tier} title={m.name} />
                  <span className="md-text">
                    <b>{m.name}</b>
                    <small className={m.tier ? "gold" : "muted"}>{tierName(m)}</small>
                    {m.next != null && m.unit ? (
                      <>
                        <span className="md-bar"><i style={{ transform: `scaleX(${Math.min(1, m.value / m.next)})` }} /></span>
                        <small className="muted">{formatNumber(m.value)} / {formatNumber(m.next)} {m.unit}</small>
                      </>
                    ) : m.goal ? <small className="muted">{m.goal}</small> : m.tier === m.tiers && m.id !== "booster" ? <small className="gold">¡Completa!</small> : null}
                    <small className="muted md-how">{m.how}</small>
                  </span>
                </>
              );
              return usable ? <Pick key={m.id} id={m.id}>{inner}</Pick> : <div key={m.id} className="md-cell locked">{inner}</div>;
            })}
          </div>
        </div>
      ))}
      {medals.staff.length > 0 && (
        <div className="md-group">
          <h3>Staff</h3>
          <div className="md-grid">
            {medals.staff.map((s) => (
              <Pick key={s.id} id={s.id}>
                <StaffIcon s={s} />
                <span className="md-text"><b>{s.name}</b><small className="muted">Medalla de staff</small></span>
              </Pick>
            ))}
          </div>
        </div>
      )}
      <p className="muted small">Cada medalla paga al conseguirla: bronce {formatNumber(medals.rewards[0])}, plata {formatNumber(medals.rewards[1])}, oro {formatNumber(medals.rewards[2])}.</p>
    </div>
  );
}
