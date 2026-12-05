import { useLayoutEffect, useRef, useState } from "react";
import gsap from "gsap";
import { useMe } from "../../App.jsx";
import { useLobby, play, reduceMotion } from "../../casino.js";
import BetPanel from "../../components/BetPanel.jsx";
import { GameLayout, Outcome } from "../../components/GameLayout.jsx";
import SlotSymbol, { SYMBOLS, SYMBOL_NAMES } from "../../components/Symbols.jsx";
import { sfx, resultSound } from "../../sound.js";
import { celebrate } from "../../effects.js";

const rand = () => SYMBOLS[Math.floor(Math.random() * SYMBOLS.length)];
const FILL = [14, 20, 26]; // symbols each reel travels: they stop one after another
const BULBS = 22;

function winners(reels) {
  if (reels[0] === reels[1] && reels[1] === reels[2]) return [true, true, true];
  const pair = reels.find((s, i) => reels.indexOf(s) !== i);
  return pair ? reels.map((s) => s === pair) : [false, false, false];
}

export default function Slots() {
  const { me, setBalance } = useMe();
  const { lobby, error } = useLobby();
  const [strips, setStrips] = useState(() => [0, 1, 2].map(() => [rand(), rand(), rand()]));
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [lit, setLit] = useState([false, false, false]);
  const [state, setState] = useState("idle"); // idle | spinning | win | jackpot
  const stripRefs = useRef([]);
  const pending = useRef(null);
  const cabinet = useRef(null);

  // After the strips are rebuilt for a spin, run the reels.
  useLayoutEffect(() => {
    if (!pending.current) return;
    const { resolve } = pending.current;
    pending.current = null;
    const fast = reduceMotion();
    const tl = gsap.timeline({ onComplete: resolve });
    stripRefs.current.forEach((el, i) => {
      const cell = el.firstChild.offsetHeight;
      const travel = (el.children.length - 3) * cell;
      gsap.set(el, { y: 0 });
      let seen = 0; // cells that have passed the payline, for the tick sound
      const onUpdate = () => {
        const n = Math.floor(-gsap.getProperty(el, "y") / cell);
        if (n > seen) {
          seen = n;
          sfx.reelTick(i);
        }
      };
      const onComplete = () => sfx.reelStop(i);
      if (fast) tl.to(el, { y: -travel, duration: 0.25, ease: "power2.out", onComplete }, i * 0.1);
      else tl.to(el, { y: -travel, duration: 1.1 + i * 0.45, ease: "back.out(0.9)", onUpdate, onComplete }, 0);
    });
  }, [strips]);

  const spin = async (amount) => {
    setBusy(true);
    setResult(null);
    setLit([false, false, false]);
    let data;
    try {
      data = await play("slots", { amount });
    } catch (e) {
      setBusy(false);
      setResult({ tone: "lose", title: e.message });
      return false;
    }
    setState("spinning");
    sfx.lever();
    gsap.fromTo(cabinet.current, { y: 0 }, { y: 2, duration: 0.06, yoyo: true, repeat: 3, ease: "none" });
    await new Promise((resolve) => {
      pending.current = { resolve };
      setStrips((old) =>
        old.map((s, i) => {
          const visible = s.slice(-3);
          const fill = Array.from({ length: FILL[i] }, rand);
          return [...visible, ...fill, rand(), data.reels[i], rand()];
        })
      );
    });
    // Keep only what's visible so the strips don't grow forever.
    stripRefs.current.forEach((el) => gsap.set(el, { y: 0 }));
    setStrips((old) => old.map((s) => s.slice(-3)));
    const outcome = Outcome(data.bet, data.payout);
    setLit(data.payout > 0 ? winners(data.reels) : [false, false, false]);
    setState(outcome.tone === "jackpot" ? "jackpot" : outcome.tone === "win" ? "win" : "idle");
    setResult(outcome);
    resultSound(outcome.tone);
    if (outcome.tone === "win" || outcome.tone === "jackpot") celebrate(outcome.tone);
    setBalance(data.balance);
    setBusy(false);
    return true;
  };

  if (error) return <p className="alert">{error}</p>;
  if (!lobby) return <div className="loading"><span className="spinner" /></div>;
  const settings = lobby.games.slots;

  const stage = (
    <div className={`slot-machine ${state}`} ref={cabinet}>
      <div className="marquee">
        <div className="bulbs" aria-hidden="true">
          {Array.from({ length: BULBS }, (_, i) => <i key={i} style={{ "--i": i }} />)}
        </div>
        <span className="marquee-title">LOJI <b>777</b></span>
      </div>
      <div className="reels">
        {strips.map((s, i) => (
          <div className="reel" key={i}>
            <div className="strip" ref={(el) => (stripRefs.current[i] = el)}>
              {s.map((sym, j) => (
                <div className={`cell ${j === s.length - 2 && lit[i] && !busy ? "lit" : ""}`} key={j}>
                  <SlotSymbol id={sym} />
                </div>
              ))}
            </div>
          </div>
        ))}
        <div className="payline" aria-hidden="true" />
      </div>
      <div className="machine-foot" aria-hidden="true"><span /><span /><span /></div>
    </div>
  );

  const panel = (
    <div className="side-col">
      <BetPanel game="slots" settings={settings} balance={me.coins.balance} currency={me.coins.currency} busy={busy} onPlay={spin} playLabel="Girar" />
      <div className="card paytable">
        <span className="label">Premios (× tu apuesta)</span>
        <table>
          <tbody>
            {settings.paytable.map((p) => (
              <tr key={p.symbol}>
                <td className="syms">{[0, 1, 2].map((k) => <SlotSymbol key={k} id={p.symbol} />)}</td>
                <td className="r num">×{p.three}</td>
                <td className="r num muted">{p.two ? `2 iguales ×${p.two}` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">Cuenta la fila del medio. Dos {SYMBOL_NAMES.cherry.toLowerCase()}s no pagan.</p>
      </div>
    </div>
  );

  return <GameLayout title="Tragamonedas" subtitle="Tres iguales en la línea del medio. El 777 paga lo máximo." stage={stage} panel={panel} result={result} currency={me.coins.currency} />;
}
