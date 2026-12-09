import { useEffect, useRef, useState } from "react";
import { musicOn, onSoundChange, setMusic, setSound, soundOn } from "../sound.js";

// The speaker in the top bar opens a little panel with two switches: the music and the sound effects (SFX).
export default function SoundToggle() {
  const [, redraw] = useState(0);
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => onSoundChange(() => redraw((n) => n + 1)), []);
  useEffect(() => {
    if (!open) return;
    const out = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", out);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); };
  }, [open]);

  const music = musicOn(), sfx = soundOn(), any = music || sfx;
  return (
    <div className="sound-box" ref={box}>
      <button className={`icon-btn sound ${any ? "on" : ""}`} onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="true" title="Sonido" aria-label="Sonido">
        <svg viewBox="0 0 24 24" className="ico" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 9h4l5-4v14l-5-4H4z" />
          {any ? <path d="M16.5 8.5a5 5 0 010 7M19 6a8.5 8.5 0 010 12" /> : <path d="M17 9l5 6M22 9l-5 6" />}
        </svg>
      </button>
      {open && (
        <div className="sound-panel" role="group" aria-label="Sonido">
          <Switch label="Música" on={music} onChange={setMusic} />
          <Switch label="SFX" on={sfx} onChange={setSound} />
        </div>
      )}
    </div>
  );
}

function Switch({ label, on, onChange }) {
  return (
    <button className={`sound-row ${on ? "on" : ""}`} role="switch" aria-checked={on} onClick={() => onChange(!on)}>
      <span>{label}</span>
      <i className="sound-knob" aria-hidden="true" />
    </button>
  );
}
