// A playing card. `card` is {rank, suit, red} or null for one lying face down.
export default function PlayingCard({ card, className = "" }) {
  if (!card) return <div className={`pcard back ${className}`} aria-label="Carta boca abajo"><span className="back-art">LOJI</span></div>;
  return (
    <div className={`pcard ${card.red ? "red" : ""} ${className}`} aria-label={`${card.rank}${card.suit}`}>
      <span className="corner tl">{card.rank}<br />{card.suit}</span>
      <span className="pip">{card.suit}</span>
      <span className="corner br">{card.rank}<br />{card.suit}</span>
    </div>
  );
}
