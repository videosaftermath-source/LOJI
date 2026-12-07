// Casino sounds, synthesized with Web Audio (no files to download, no licenses).
// On unless the player turns them off (with the background music); the choice is remembered.

const KEY = "loji-sound";
let ctx = null;
let master = null;
const listeners = new Set();

export function soundOn() {
  return localStorage.getItem(KEY) !== "off"; // on unless turned off
}

export function setSound(on) {
  localStorage.setItem(KEY, on ? "on" : "off");
  if (on) audio(); // unlock on the click that turned it on
  listeners.forEach((f) => f(on));
}

export function onSoundChange(f) {
  listeners.add(f);
  return () => listeners.delete(f);
}

function audio() {
  if (!ctx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    ctx = new AC();
    master = ctx.createGain();
    master.gain.value = 0.5;
    const comp = ctx.createDynamicsCompressor();
    master.connect(comp).connect(ctx.destination);
  }
  if (ctx.state === "suspended") ctx.resume();
  return ctx;
}

function ready() {
  return soundOn() ? audio() : null;
}

// One tone with a quick attack and exponential decay.
function tone({ freq, type = "sine", start = 0, dur = 0.15, vol = 0.3, slide = null, detune = 0 }) {
  const a = ctx;
  const t = a.currentTime + start;
  const osc = a.createOscillator();
  const g = a.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  if (slide) osc.frequency.exponentialRampToValueAtTime(slide, t + dur);
  osc.detune.value = detune;
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(vol, t + 0.008);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  osc.connect(g).connect(master);
  osc.start(t);
  osc.stop(t + dur + 0.02);
}

// A short burst of filtered noise (clicks, ball, whoosh).
function noise({ start = 0, dur = 0.05, vol = 0.25, freq = 3000, q = 1, type = "bandpass", sweep = null }) {
  const a = ctx;
  const t = a.currentTime + start;
  const len = Math.max(1, Math.floor(a.sampleRate * dur));
  const buf = a.createBuffer(1, len, a.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len);
  const src = a.createBufferSource();
  src.buffer = buf;
  const f = a.createBiquadFilter();
  f.type = type;
  f.frequency.setValueAtTime(freq, t);
  if (sweep) f.frequency.exponentialRampToValueAtTime(sweep, t + dur);
  f.Q.value = q;
  const g = a.createGain();
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  src.connect(f).connect(g).connect(master);
  src.start(t);
}

const NOTES = { C5: 523.25, D5: 587.33, E5: 659.25, G5: 783.99, A5: 880, C6: 1046.5, E6: 1318.5, G6: 1568 };

export const sfx = {
  // UI
  click() {
    if (!ready()) return;
    noise({ dur: 0.03, vol: 0.18, freq: 2400, q: 2 });
  },
  bet() {
    if (!ready()) return;
    // chips clacking
    [0, 0.05, 0.09].forEach((s, i) => noise({ start: s, dur: 0.04, vol: 0.22 - i * 0.04, freq: 3200 + i * 500, q: 6 }));
  },

  // Slots
  lever() {
    if (!ready()) return;
    noise({ dur: 0.35, vol: 0.18, freq: 400, sweep: 1800, q: 0.8 });
    tone({ freq: 110, type: "triangle", dur: 0.25, vol: 0.15, slide: 70 });
  },
  reelTick(i = 0) {
    if (!ready()) return;
    noise({ dur: 0.025, vol: 0.08, freq: 1800 + i * 150, q: 4 });
  },
  reelStop(i = 0) {
    if (!ready()) return;
    tone({ freq: 180 - i * 15, type: "square", dur: 0.08, vol: 0.12, slide: 90 });
    noise({ dur: 0.05, vol: 0.2, freq: 900, q: 1.5 });
  },

  // Coin
  flip() {
    if (!ready()) return;
    tone({ freq: 2600, type: "sine", dur: 0.25, vol: 0.12, slide: 3400 });
    tone({ freq: 3900, type: "sine", dur: 0.2, vol: 0.06, start: 0.02 });
  },
  coinLand() {
    if (!ready()) return;
    [0, 0.12, 0.2, 0.25].forEach((s, i) => {
      tone({ freq: 2093 - i * 40, type: "triangle", start: s, dur: 0.18 - i * 0.03, vol: 0.18 / (i + 1) });
      tone({ freq: 3136, type: "sine", start: s, dur: 0.1, vol: 0.05 / (i + 1) });
    });
  },

  // Roulette: the ball clicks between pockets, slowing down over `seconds`.
  ball(seconds = 4) {
    if (!ready()) return;
    noise({ dur: seconds * 0.6, vol: 0.05, freq: 600, q: 0.5, type: "lowpass", sweep: 200 });
    let t = 0.1;
    let gap = 0.045;
    while (t < seconds - 0.1) {
      noise({ start: t, dur: 0.02, vol: 0.1, freq: 4200, q: 8 });
      gap *= 1.07;
      t += gap;
    }
    noise({ start: seconds - 0.05, dur: 0.06, vol: 0.25, freq: 2500, q: 3 });
  },

  // Gacha: a rising swell while the lantern charges, then one sound per card.
  summon(seconds = 2.2, rarity = "rare") {
    if (!ready()) return;
    noise({ dur: seconds, vol: 0.12, freq: 300, sweep: 5000, q: 0.7 });
    tone({ freq: 110, type: "sawtooth", dur: seconds, vol: 0.05, slide: rarity === "legendary" ? 440 : 330 });
    tone({ freq: 220, type: "triangle", dur: seconds, vol: 0.08, slide: rarity === "legendary" ? 880 : 660 });
    noise({ start: seconds - 0.05, dur: 0.6, vol: 0.3, freq: 1200, q: 0.5, type: "lowpass", sweep: 200 });
  },
  reveal(rarity = "common") {
    if (!ready()) return;
    const base = { common: "C5", rare: "E5", epic: "G5", legendary: "C6" }[rarity];
    noise({ dur: 0.08, vol: 0.12, freq: 2600, q: 2 });
    tone({ freq: NOTES[base], type: "triangle", dur: 0.3, vol: 0.14 });
    if (rarity === "epic" || rarity === "legendary") tone({ freq: NOTES[base] * 1.5, type: "sine", start: 0.06, dur: 0.4, vol: 0.1 });
    if (rarity === "legendary") {
      ["E6", "G6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: 0.12 + i * 0.1, dur: 0.6, vol: 0.12 }));
      coins(0.25, 10);
    }
  },

  // Results
  win() {
    if (!ready()) return;
    ["C5", "E5", "G5", "C6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: i * 0.08, dur: 0.25, vol: 0.2 }));
    coins(0.3, 6);
  },
  jackpot() {
    if (!ready()) return;
    ["C5", "E5", "G5", "C6", "E6", "G6"].forEach((n, i) => {
      tone({ freq: NOTES[n], type: "triangle", start: i * 0.09, dur: 0.35, vol: 0.2 });
      tone({ freq: NOTES[n], type: "sine", start: i * 0.09, dur: 0.35, vol: 0.08, detune: 8 });
    });
    tone({ freq: NOTES.C6, type: "triangle", start: 0.6, dur: 1.1, vol: 0.18 });
    tone({ freq: NOTES.G5, type: "triangle", start: 0.6, dur: 1.1, vol: 0.12 });
    coins(0.5, 18);
  },
  push() {
    if (!ready()) return;
    tone({ freq: NOTES.G5, type: "triangle", dur: 0.18, vol: 0.15 });
    tone({ freq: NOTES.C6, type: "triangle", start: 0.1, dur: 0.22, vol: 0.12 });
  },
  lose() {
    if (!ready()) return;
    tone({ freq: 330, type: "triangle", dur: 0.22, vol: 0.14, slide: 290 });
    tone({ freq: 247, type: "triangle", start: 0.16, dur: 0.35, vol: 0.12, slide: 200 });
  },
};

function coins(start, count) {
  for (let i = 0; i < count; i++) {
    const s = start + i * 0.06 + Math.random() * 0.03;
    tone({ freq: 2000 + Math.random() * 1200, type: "triangle", start: s, dur: 0.12, vol: 0.08 });
  }
}

export function resultSound(tone_) {
  ({ jackpot: sfx.jackpot, win: sfx.win, push: sfx.push, lose: sfx.lose })[tone_]?.();
}
