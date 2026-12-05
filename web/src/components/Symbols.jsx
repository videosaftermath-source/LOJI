// Slot machine symbols. Gradients are defined once in <SymbolDefs /> (rendered by App).
export function SymbolDefs() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
      <defs>
        <radialGradient id="g-cherry" cx="35%" cy="30%" r="70%"><stop offset="0" stopColor="#ff8a8a" /><stop offset=".45" stopColor="#e3122b" /><stop offset="1" stopColor="#7a0614" /></radialGradient>
        <radialGradient id="g-lemon" cx="35%" cy="30%" r="75%"><stop offset="0" stopColor="#fff7a8" /><stop offset=".5" stopColor="#ffd21f" /><stop offset="1" stopColor="#c98a00" /></radialGradient>
        <radialGradient id="g-grape" cx="35%" cy="30%" r="70%"><stop offset="0" stopColor="#d9a6ff" /><stop offset=".5" stopColor="#8b3dd8" /><stop offset="1" stopColor="#44137a" /></radialGradient>
        <linearGradient id="g-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff1b0" /><stop offset=".45" stopColor="#f2c14e" /><stop offset="1" stopColor="#a8700e" /></linearGradient>
        <linearGradient id="g-leaf" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#8ee36b" /><stop offset="1" stopColor="#2f8a2a" /></linearGradient>
        <linearGradient id="g-gem" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#d6fbff" /><stop offset=".5" stopColor="#3cc8f0" /><stop offset="1" stopColor="#0b6e9e" /></linearGradient>
        <linearGradient id="g-seven" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ff6b6b" /><stop offset=".5" stopColor="#e3122b" /><stop offset="1" stopColor="#8a0716" /></linearGradient>
      </defs>
    </svg>
  );
}

const ART = {
  cherry: (
    <>
      <path d="M50 18c-4 14-14 28-22 40M50 18c4 16 8 26 20 36" fill="none" stroke="#3b7a2a" strokeWidth="4" strokeLinecap="round" />
      <path d="M50 18c10-8 24-8 30 0-10 6-22 6-30 0z" fill="url(#g-leaf)" />
      <circle cx="28" cy="66" r="17" fill="url(#g-cherry)" />
      <circle cx="70" cy="62" r="17" fill="url(#g-cherry)" />
      <ellipse cx="22" cy="59" rx="5" ry="3.5" fill="#fff" opacity=".55" />
      <ellipse cx="64" cy="55" rx="5" ry="3.5" fill="#fff" opacity=".55" />
    </>
  ),
  lemon: (
    <>
      <path d="M14 52c0-18 16-30 36-30s36 12 36 30-16 30-36 30S14 70 14 52z" fill="url(#g-lemon)" transform="rotate(-18 50 52)" />
      <path d="M10 60l8-4M90 44l-8 4" stroke="#c98a00" strokeWidth="5" strokeLinecap="round" />
      <ellipse cx="38" cy="40" rx="10" ry="5" fill="#fff" opacity=".45" transform="rotate(-18 38 40)" />
    </>
  ),
  grape: (
    <>
      <path d="M50 22l-2-10" stroke="#3b7a2a" strokeWidth="4" strokeLinecap="round" />
      <path d="M50 20c8-8 22-8 28-2-8 6-20 6-28 2z" fill="url(#g-leaf)" />
      {[[36, 34], [52, 32], [68, 36], [30, 50], [46, 48], [62, 50], [38, 64], [54, 64], [46, 79]].map(([x, y], i) => (
        <g key={i}><circle cx={x} cy={y} r="10" fill="url(#g-grape)" /><circle cx={x - 3} cy={y - 3} r="2.5" fill="#fff" opacity=".5" /></g>
      ))}
    </>
  ),
  bell: (
    <>
      <path d="M50 12a5 5 0 015 5v3c13 3 21 15 21 30v14l8 8H16l8-8V50c0-15 8-27 21-30v-3a5 5 0 015-5z" fill="url(#g-gold)" stroke="#8a5a08" strokeWidth="2" />
      <circle cx="50" cy="82" r="8" fill="url(#g-gold)" stroke="#8a5a08" strokeWidth="2" />
      <path d="M36 36c3-6 8-9 14-10" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity=".6" fill="none" />
    </>
  ),
  star: (
    <>
      <path d="M50 8l12.4 25.2 27.8 4-20.1 19.6 4.7 27.7L50 71.4 25.2 84.5l4.7-27.7L9.8 37.2l27.8-4z" fill="url(#g-gold)" stroke="#8a5a08" strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M50 22l7 14" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity=".6" />
    </>
  ),
  diamond: (
    <>
      <path d="M26 20h48l18 20-42 48L8 40z" fill="url(#g-gem)" stroke="#0a5a80" strokeWidth="2" strokeLinejoin="round" />
      <path d="M8 40h84M26 20l12 20 12-20 12 20 12-20M38 40l12 48 12-48" fill="none" stroke="#e8feff" strokeWidth="1.6" opacity=".7" />
    </>
  ),
  seven: (
    <>
      <path d="M20 16h62l-4 14-28 56H28l28-54H24z" fill="url(#g-seven)" stroke="url(#g-gold)" strokeWidth="5" strokeLinejoin="round" />
      <path d="M28 22h40" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity=".45" />
    </>
  ),
};

export const SYMBOLS = Object.keys(ART);
export const SYMBOL_NAMES = { cherry: "Cereza", lemon: "Limón", grape: "Uvas", bell: "Campana", star: "Estrella", diamond: "Diamante", seven: "Siete" };

export default function SlotSymbol({ id, className }) {
  return (
    <svg viewBox="0 0 100 100" className={className} role="img" aria-label={SYMBOL_NAMES[id]}>
      {ART[id]}
    </svg>
  );
}
