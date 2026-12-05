import { useEffect, useState } from "react";
import { onSoundChange, setSound, soundOn } from "../sound.js";

export default function SoundToggle() {
  const [on, setOn] = useState(soundOn);
  useEffect(() => onSoundChange(setOn), []);
  return (
    <button className={`icon-btn sound ${on ? "on" : ""}`} onClick={() => setSound(!on)} aria-pressed={on} title={on ? "Silenciar" : "Activar sonido"} aria-label={on ? "Silenciar" : "Activar sonido"}>
      <svg viewBox="0 0 24 24" className="ico" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 9h4l5-4v14l-5-4H4z" />
        {on ? <path d="M16.5 8.5a5 5 0 010 7M19 6a8.5 8.5 0 010 12" /> : <path d="M17 9l5 6M22 9l-5 6" />}
      </svg>
    </button>
  );
}
