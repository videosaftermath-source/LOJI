import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMe } from "../../App.jsx";
import { api } from "../../api.js";
import { Balance, Price, have } from "./pay.jsx";
import { drawPet, loadPets, petAtlas } from "./pets.js";
import "../staff/staff.css";
import "./city.css";

const NEEDS = { booster: "Solo para boosters del servidor", vip: "Solo para miembros VIP" };

// The companions shop: every pet costs the same; some are only for boosters or VIP members. They're just for show.
// Their story, one line each: they are trained to look cute next to you, and that's all they do.
const LORE = {
  "perrito": "Graduado con honores en «Mover la cola en el momento justo».",
  "koala": "Duerme 20 horas al día. Las otras 4 posa a tu lado.",
  "gato-naranja": "Sus rayas están peinadas una a una cada mañana.",
  "oso-miel": "Huele a miel. Nadie sabe por qué, y nadie pregunta.",
  "zorro-panuelo": "Se anuda el pañuelo él solo. Tardó tres años en aprender.",
  "conejo-blanco": "Entrenado para brillar en la nieve y en cualquier foto.",
  "shiba": "Su cara de «¿yo?» es 100 % profesional.",
  "hamster-bellota": "Guarda una bellota de emergencia. Nunca la usa.",
  "hamster-rojo": "Pelirrojo natural, y lo sabe.",
  "gato-azul": "Experto en sentarse justo donde mejor queda.",
  "dino": "El último de su especie en tomarse la ternura en serio.",
  "ajolote": "Sonríe siempre. Es su único trabajo y lo borda.",
  "gata-luna": "Aparece en las noches de luna llena… y en las otras también.",
  "zorro-fresa": "Huele a fresa. Ha ganado tres concursos de adorabilidad.",
  "hamster-bollo": "Tan redondo que rueda cuando se ríe.",
  "gato-pudding": "Tiembla un poquito, como un buen pudin.",
  "gato-cupcake": "Viene con su propio envoltorio de magdalena.",
  "conejo-macaron": "Dulce por fuera, más dulce por dentro.",
  "erizo-tarta": "Sus púas son de nata. No pinchan, decoran.",
  "oso-chocolate": "No se derrite al sol: lo entrenaron para eso.",
  "gata-rosa": "Rosa de nacimiento, elegante por vocación.",
  "conejita-rosa": "Se arregla el lazo antes de cada paseo.",
  "zorrita-flores": "Lleva flores nuevas cada día. Nadie la ha visto cogerlas.",
};

export default function PetsPage({ embedded = false }) {
  const { setBalance } = useMe();
  const [data, setData] = useState(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(null);
  const [picked, setPicked] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  const load = useCallback(async () => {
    try { setData(await api("/city/pets")); setError(null); } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); loadPets().then(() => setReady(true)).catch(() => setError("No se pudieron cargar los dibujos.")); }, [load]);

  const act = async (action, pet, text) => {
    setBusy(true); setNotice(null);
    try {
      const r = await api(`/city/pets/${action}`, { method: "POST", body: { pet } });
      setData(r);
      if (r.balance != null) setBalance?.(r.balance);
      setNotice({ ok: true, text });
    } catch (e) { setNotice({ ok: false, text: e.message }); } finally { setBusy(false); }
  };

  if (error) return <div className="ct"><p className="alert">{error}</p>{!embedded && <Link to="/ciudad" className="ct-back-link">← Volver a la ciudad</Link>}</div>;
  if (!data || !ready) return <div className="loading" aria-busy="true"><span className="spinner" /></div>;

  const shown = data.list.find((p) => p.id === (picked || data.active)) || null;
  const owned = data.list.filter((p) => p.owned).length;
  return (
    <div className="ct pt">
      {embedded ? (
        <header className="ct-head">
          <div className="pz-lore">
            <p><b>Academia de Compañeros de LOJI.</b> Estas mascotas han pasado años entrenando para una sola cosa: verse bonitas a tu lado.</p>
            <p className="ct-muted">No dan monedas, no suben de nivel y no hacen nada útil… y lo hacen de maravilla. Te siguen por la Plaza y te acompañan en las casas. Todas cuestan lo mismo.</p>
          </div>
          <Balance wallet={data} currency={data.currency} />
        </header>
      ) : (
        <header className="ct-head">
          <div>
            <Link to="/ciudad" className="ct-back-link">← Ciudad</Link>
            <h1 className="sx-title">Compañeros</h1>
            <p className="ct-muted">Una mascota que te sigue por la Plaza y te acompaña en las casas. Todas cuestan lo mismo y son solo de adorno.</p>
          </div>
          <Balance wallet={data} currency={data.currency} />
        </header>
      )}

      <div className="av-main">
        <section className="ct-stage pt-stage">
          {shown ? <Stage id={shown.id} /> : <p className="ct-muted pt-empty">Elige una mascota de la lista para verla aquí.</p>}
          {shown && (
            <div className="av-try">
              <span><b>{shown.name}</b>{data.active === shown.id && " · te acompaña"}</span>
              {shown.owned ? (
                data.active === shown.id
                  ? <button className="ct-ghost" disabled={busy} onClick={() => act("use", null, "Ahora vas sin mascota.")}>Dejarla en casa</button>
                  : <button className="ct-buy" disabled={busy || !shown.allowed} onClick={() => act("use", shown.id, `${shown.name} te acompaña.`)}>Que me acompañe</button>
              ) : (
                <button className="ct-buy" disabled={busy || !shown.allowed || have(data) < data.price} onClick={() => act("buy", shown.id, `¡${shown.name} es tuya!`)}>
                  Comprar · <Price value={data.price} currency={data.currency} />
                </button>
              )}
            </div>
          )}
          {shown && LORE[shown.id] && <p className="pt-lore">«{LORE[shown.id]}»</p>}
          {shown && !shown.allowed && <p className="ct-hint">{NEEDS[shown.group]}. {shown.owned ? "Sigue siendo tuya: volverá a salir contigo cuando lo seas." : ""}</p>}
          {notice && <p className={`ct-hint hm-notice${notice.ok ? "" : " bad"}`}>{notice.text}</p>}
        </section>

        <section className="ct-card av-panel">
          <p className="ct-muted pt-count">Tienes {owned} de {data.list.length}.</p>
          {Object.entries(data.groups).map(([group, title]) => {
            const list = data.list.filter((p) => p.group === group);
            const locked = group === "booster" ? !data.booster : group === "vip" ? !data.vip : false;
            return (
              <div key={group} className={`hm-group pt-group-${group}`}>
                <h3>{title}{locked && <small className="ct-muted"> · {NEEDS[group].toLowerCase()}</small>}</h3>
                <ul className="hm-grid av-grid">
                  {list.map((p) => (
                    <li key={p.id}>
                      <button className={shown?.id === p.id ? "on" : ""} onClick={() => setPicked(p.id)}>
                        <Thumb id={p.id} />
                        <b>{p.name}</b>
                        <span>{data.active === p.id ? "Te acompaña" : p.owned ? "Es tuya" : !p.allowed ? "Bloqueada" : <Price value={data.price} currency={data.currency} />}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </section>
      </div>
    </div>
  );
}

// A pet, still, fitted in a small box.
function Thumb({ id }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current, P = petAtlas()?.pets?.[id];
    if (!c || !P) return;
    const [, , w, h] = P.big.idle[0];
    const g = c.getContext("2d");
    g.clearRect(0, 0, c.width, c.height);
    g.imageSmoothingEnabled = false;
    const k = Math.min(2, (c.width - 8) / w, (c.height - 6) / h); // all at the same size, so you see which are big and which small
    drawPet(g, id, "big", c.width / 2, c.height - 3, { scale: k });
  }, [id]);
  return <canvas ref={ref} width={96} height={80} className="pt-thumb" />;
}

// The chosen pet, big, walking up and down its little stage.
function Stage({ id }) {
  const ref = useRef(null);
  useEffect(() => {
    const c = ref.current, P = petAtlas()?.pets?.[id];
    if (!c || !P) return;
    const g = c.getContext("2d");
    const [, , w, h] = P.big.idle[0];
    const k = Math.max(2, Math.min(4, Math.floor(Math.min(c.width / 3 / w, (c.height - 40) / h))));
    let raf, start = performance.now();
    const frame = (now) => {
      const t = (now - start) / 1000;
      // walks 3 s one way, rests 1.5 s, walks back, rests
      const cycle = t % 9, span = c.width / 2 - (w * k) / 2 - 16;
      let x, walking, flip;
      if (cycle < 3) { x = -span + (cycle / 3) * 2 * span; walking = true; flip = false; }
      else if (cycle < 4.5) { x = span; walking = false; flip = false; }
      else if (cycle < 7.5) { x = span - ((cycle - 4.5) / 3) * 2 * span; walking = true; flip = true; }
      else { x = -span; walking = false; flip = true; }
      g.clearRect(0, 0, c.width, c.height);
      g.imageSmoothingEnabled = false;
      g.fillStyle = "rgba(0,0,0,0.22)";
      g.beginPath(); g.ellipse(c.width / 2 + x, c.height - 22, (w * k) / 2.4, 5, 0, 0, Math.PI * 2); g.fill();
      drawPet(g, id, "big", c.width / 2 + x, c.height - 20, { walking, t, flip, scale: k });
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [id]);
  return <canvas ref={ref} width={420} height={240} className="pt-stage-cv" aria-label="Tu mascota" />;
}
