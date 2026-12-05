// A gacha prize: 3D art on a frame coloured by rarity.
export const RARITY_ORDER = ["common", "rare", "epic", "legendary"];
export const RARITY_LABEL = { common: "Común", rare: "Rara", epic: "Épica", legendary: "Legendaria" };

export function Pips({ rarity }) {
  const n = RARITY_ORDER.indexOf(rarity) + 1;
  return (
    <span className="pips" aria-label={RARITY_LABEL[rarity]}>
      {Array.from({ length: 4 }, (_, i) => <i key={i} className={i < n ? "on" : ""} />)}
    </span>
  );
}

export default function PrizeCard({ card, size = "md", hidden = false, onClick }) {
  if (hidden) {
    return (
      <button type="button" className={`prize-card back ${size}`} onClick={onClick} aria-label="Carta sin revelar">
        <span className="back-seal">福</span>
      </button>
    );
  }
  return (
    <div className={`prize-card ${card.rarity} ${size} ${card.featured ? "featured" : ""}`}>
      <div className="pc-glow" aria-hidden="true" />
      {card.featured && <span className="pc-ribbon">Destacado</span>}
      {card.new && <span className="pc-new">¡Nueva!</span>}
      <div className="pc-art">
        {card.art ? <img src={card.art} alt="" loading="lazy" draggable="false" /> : <span className="pc-fallback">?</span>}
      </div>
      <div className="pc-text">
        <Pips rarity={card.rarity} />
        <strong className="pc-name">{card.name}</strong>
        <span className="pc-sub">{card.detail && !card.new ? card.detail : card.subtitle}</span>
      </div>
    </div>
  );
}
