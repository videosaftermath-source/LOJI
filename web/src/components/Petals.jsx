import { useEffect, useRef } from "react";
import { startPetals } from "../effects.js";

// Sakura petals drifting behind the page.
export default function Petals() {
  const el = useRef(null);
  useEffect(() => startPetals(el.current, innerWidth < 700 ? 9 : 16), []);
  return <canvas ref={el} className="petals" aria-hidden="true" />;
}
