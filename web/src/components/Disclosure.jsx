// Shown on the casino pages: LOJI coins have no real-world value and can never be cashed out.
export default function Disclosure() {
  return (
    <aside className="disclosure" role="note" aria-label="Aviso sobre las monedas">
      <strong>Las monedas de LOJI no tienen valor real.</strong> Son puntos virtuales del servidor de Discord: no se
      pueden vender, retirar ni cambiar por dinero, criptomonedas ni ninguna otra divisa. Se ganan participando en el
      servidor, y los VIP de pago reciben algunas como parte de sus ventajas, pero esta web nunca te pedirá un pago.
      El casino es un juego de entretenimiento, no un casino real ni apuestas con dinero: lo que ganas aquí nunca se
      convierte en dinero.
    </aside>
  );
}
