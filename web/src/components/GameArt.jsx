import SlotSymbol from "./Symbols.jsx";

// Illustrations for the casino lobby tiles. Uses the gradients from <SymbolDefs />.
const WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26];

function Wedges({ cx, cy, r, inner }) {
  const step = (Math.PI * 2) / WHEEL.length;
  return WHEEL.map((n, i) => {
    const a0 = i * step - Math.PI / 2 - step / 2;
    const a1 = a0 + step;
    const p = (a, rad) => `${cx + rad * Math.cos(a)},${cy + rad * Math.sin(a)}`;
    const fill = n === 0 ? "#1f9d55" : i % 2 ? "#141016" : "#c4161f";
    return <path key={n} d={`M${p(a0, inner)} L${p(a0, r)} A${r} ${r} 0 0 1 ${p(a1, r)} L${p(a1, inner)} A${inner} ${inner} 0 0 0 ${p(a0, inner)}Z`} fill={fill} />;
  });
}

const ART = {
  slots: (
    <svg viewBox="0 0 160 110">
      <rect x="34" y="14" width="92" height="84" rx="12" fill="url(#g-seven)" stroke="url(#g-gold)" strokeWidth="3" />
      <rect x="44" y="34" width="72" height="40" rx="6" fill="#120d10" />
      {[0, 1, 2].map((i) => (
        <g key={i} transform={`translate(${48 + i * 22} 40)`}><rect width="20" height="28" rx="3" fill="#fbf4ea" /><g transform="translate(1 4) scale(.18)"><SlotSymbol id="seven" /></g></g>
      ))}
      <rect x="54" y="20" width="52" height="9" rx="4.5" fill="url(#g-gold)" />
      <path d="M126 40h8v-14" stroke="url(#g-gold)" strokeWidth="4" strokeLinecap="round" fill="none" />
      <circle cx="134" cy="22" r="6" fill="url(#g-cherry)" />
    </svg>
  ),
  coinflip: (
    <svg viewBox="0 0 160 110">
      <ellipse cx="80" cy="96" rx="34" ry="5" fill="#000" opacity=".35" />
      <circle cx="80" cy="52" r="36" fill="url(#g-gold)" stroke="#8a5a08" strokeWidth="3" />
      <circle cx="80" cy="52" r="27" fill="none" stroke="#8a5a08" strokeWidth="2" strokeDasharray="3 4" />
      <text x="80" y="64" textAnchor="middle" fontSize="32" fontWeight="800" fill="#7a4a06" fontFamily="serif">龍</text>
      <path d="M58 30c6-6 14-9 22-9" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity=".55" fill="none" />
    </svg>
  ),
  roulette: (
    <svg viewBox="0 0 160 110">
      <circle cx="80" cy="56" r="46" fill="url(#g-gold)" />
      <circle cx="80" cy="56" r="41" fill="#2a1a14" />
      <Wedges cx={80} cy={56} r={39} inner={24} />
      <circle cx="80" cy="56" r="22" fill="url(#g-gold)" />
      <circle cx="80" cy="56" r="8" fill="#5a3a10" />
      <circle cx="94" cy="24" r="4" fill="#fff" />
    </svg>
  ),
  crash: (
    <svg viewBox="0 0 160 110">
      <path d="M14 96C60 92 96 70 120 26" stroke="#c4161f" strokeWidth="4" fill="none" strokeLinecap="round" opacity=".8" />
      <g transform="translate(118 26) rotate(40)">
        <path d="M0-22c8 8 10 22 6 34H-6c-4-12-2-26 6-34z" fill="#f3e9e6" />
        <circle cy="-6" r="4" fill="#3cc8f0" />
        <path d="M-6 8l-7 8 7-2zM6 8l7 8-7-2z" fill="#c4161f" />
        <path d="M-4 14c0 8 4 12 4 12s4-4 4-12z" fill="#f2c14e" />
      </g>
    </svg>
  ),
  blackjack: (
    <svg viewBox="0 0 160 110">
      <g transform="rotate(-12 70 60)"><rect x="40" y="18" width="50" height="72" rx="6" fill="#fbf4ea" stroke="#ddd" /><text x="50" y="40" fontSize="16" fontWeight="800" fill="#141016">A</text><text x="65" y="68" fontSize="26" fill="#141016">♠</text></g>
      <g transform="rotate(10 100 60)"><rect x="76" y="18" width="50" height="72" rx="6" fill="#fbf4ea" stroke="#ddd" /><text x="84" y="40" fontSize="16" fontWeight="800" fill="#c4161f">K</text><text x="99" y="68" fontSize="26" fill="#c4161f">♥</text></g>
    </svg>
  ),
  mines: (
    <svg viewBox="0 0 160 110">
      <g transform="translate(30 24) scale(.6)"><SlotSymbol id="diamond" /></g>
      <circle cx="108" cy="62" r="24" fill="#1d1418" stroke="#4a3236" strokeWidth="3" />
      <path d="M120 40l8-10" stroke="#a99491" strokeWidth="4" strokeLinecap="round" />
      <circle cx="130" cy="28" r="5" fill="#f2c14e" />
      <circle cx="100" cy="54" r="5" fill="#fff" opacity=".35" />
    </svg>
  ),
  hilo: (
    <svg viewBox="0 0 160 110">
      <rect x="55" y="18" width="50" height="72" rx="6" fill="#fbf4ea" />
      <text x="80" y="66" textAnchor="middle" fontSize="30" fontWeight="800" fill="#141016">7</text>
      <path d="M30 50l12-14 12 14z" fill="#1f9d55" />
      <path d="M106 60l12 14 12-14z" fill="#c4161f" />
    </svg>
  ),
  race: (
    <svg viewBox="0 0 160 110">
      <path d="M58 26c-14 0-24 12-24 30 0 16 8 30 20 34l6-14c-6-4-10-12-10-20 0-10 6-16 14-16h32c8 0 14 6 14 16 0 8-4 16-10 20l6 14c12-4 20-18 20-34 0-18-10-30-24-30z" fill="url(#g-gold)" stroke="#8a5a08" strokeWidth="2" />
      {[44, 60, 100, 116].map((x) => <circle key={x} cx={x} cy={x < 80 ? 50 : 50} r="3" fill="#8a5a08" />)}
    </svg>
  ),
};

export default function GameArt({ game }) {
  return <div className="game-art" aria-hidden="true">{ART[game]}</div>;
}
