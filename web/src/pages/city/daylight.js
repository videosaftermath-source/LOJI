import { useEffect, useState } from "react";

// Day from 7:00 to 19:00 on the visitor's own clock.
export const isNight = (d = new Date()) => { const h = d.getHours(); return h >= 19 || h < 7; };

// [night, setNight]: follows the visitor's clock while the page is open. The ☀/☾ switch wins until the next sunrise or sunset.
export function useNight() {
  const [auto, setAuto] = useState(isNight);
  const [manual, setManual] = useState(null);
  useEffect(() => {
    const t = setInterval(() => setAuto(isNight()), 60_000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => setManual(null), [auto]);
  const night = manual ?? auto;
  return [night, (v) => setManual(typeof v === "function" ? v(night) : v)];
}
