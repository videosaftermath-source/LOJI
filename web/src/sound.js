// Sound effects (SFX), synthesized with Web Audio (no files to download, no licenses), and the switches for them and
// for the background music (music.js). Each one is on unless the player turns it off; the choice is remembered.

const KEY = "loji-sound"; // the effects (and, before there were two switches, the music too)
const MUSIC = "loji-music";
let ctx = null;
let master = null;
const listeners = new Set();

/** The sound effects. */
export function soundOn() {
  return localStorage.getItem(KEY) !== "off"; // on unless turned off
}

/** The background music. Whoever had turned all sound off before keeps the music off too. */
export function musicOn() {
  const v = localStorage.getItem(MUSIC);
  return v ? v !== "off" : soundOn();
}

export function setSound(on) {
  if (localStorage.getItem(MUSIC) == null) localStorage.setItem(MUSIC, musicOn() ? "on" : "off"); // from now on, apart
  localStorage.setItem(KEY, on ? "on" : "off");
  if (on) audio(); // unlock on the click that turned it on
  listeners.forEach((f) => f());
}

export function setMusic(on) {
  localStorage.setItem(MUSIC, on ? "on" : "off");
  listeners.forEach((f) => f());
}

/** Called whenever either switch changes. */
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

// ---------------- Las vías del Sótano ----------------
let rumbleNode = null; // the cart rolling on the rails: looping noise, louder and brighter with speed

// level 0..1 (0 = stopped). Call it every frame; it follows the sound switch.
export function rumble(level) {
  const on = level > 0 && soundOn();
  if (!on && !rumbleNode) return;
  const a = on ? audio() : ctx;
  if (!a) return;
  if (!rumbleNode) {
    const len = a.sampleRate * 2;
    const buf = a.createBuffer(1, len, a.sampleRate);
    const d = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) { last = (last + 0.04 * (Math.random() * 2 - 1)) / 1.04; d[i] = last * 6; } // brown noise
    const src = a.createBufferSource();
    src.buffer = buf; src.loop = true;
    const f = a.createBiquadFilter();
    f.type = "lowpass"; f.frequency.value = 200;
    const g = a.createGain();
    g.gain.value = 0;
    src.connect(f).connect(g).connect(master);
    src.start();
    rumbleNode = { src, f, g };
  }
  const t = a.currentTime;
  rumbleNode.g.gain.setTargetAtTime(on ? 0.05 + 0.13 * level : 0, t, 0.08);
  rumbleNode.f.frequency.setTargetAtTime(160 + 380 * level, t, 0.1);
}

export const cartSfx = {
  clack(speed = 0.5) { // a sleeper under the wheels
    if (!ready()) return;
    noise({ dur: 0.03, vol: 0.05 + 0.05 * speed, freq: 1400, q: 3 });
  },
  jump() {
    if (!ready()) return;
    noise({ dur: 0.22, vol: 0.12, freq: 500, sweep: 2200, q: 0.8 });
    tone({ freq: 260, type: "triangle", dur: 0.16, vol: 0.08, slide: 520 });
  },
  land() {
    if (!ready()) return;
    tone({ freq: 110, type: "triangle", dur: 0.14, vol: 0.18, slide: 60 });
    noise({ dur: 0.08, vol: 0.2, freq: 900, q: 1.2 });
    noise({ start: 0.05, dur: 0.04, vol: 0.12, freq: 3000, q: 4 });
  },
  spin() {
    if (!ready()) return;
    noise({ dur: 0.45, vol: 0.13, freq: 800, sweep: 3600, q: 1.5 });
  },
  trick(combo = 1) { // a little blip, higher as the combo grows
    if (!ready()) return;
    const f = 520 * Math.pow(1.0595, Math.min(14, (combo - 1) * 2));
    tone({ freq: f, type: "square", dur: 0.07, vol: 0.05 });
    tone({ freq: f * 1.5, type: "triangle", start: 0.05, dur: 0.1, vol: 0.06 });
  },
  lantern() {
    if (!ready()) return;
    [0, 0.07].forEach((s, i) => tone({ freq: [1568, 2093][i], type: "triangle", start: s, dur: 0.25, vol: 0.1 }));
  },
  duck() {
    if (!ready()) return;
    noise({ dur: 0.25, vol: 0.12, freq: 1800, sweep: 400, q: 1 });
  },
  wave() {
    if (!ready()) return;
    tone({ freq: 880, type: "sine", dur: 0.12, vol: 0.06, slide: 1320 });
  },
  warn() { // the warning lantern before a curve
    if (!ready()) return;
    tone({ freq: 1200, type: "square", dur: 0.05, vol: 0.035 });
    tone({ freq: 1200, type: "square", start: 0.1, dur: 0.05, vol: 0.035 });
  },
  crash() {
    if (!ready()) return;
    noise({ dur: 0.7, vol: 0.32, freq: 700, q: 0.6, type: "lowpass", sweep: 120 });
    tone({ freq: 140, type: "sawtooth", dur: 0.5, vol: 0.1, slide: 45 });
    [0.08, 0.2, 0.33].forEach((s) => noise({ start: s, dur: 0.06, vol: 0.18, freq: 2400 + Math.random() * 1500, q: 5 }));
  },
  brake() {
    if (!ready()) return;
    noise({ dur: 0.9, vol: 0.06, freq: 5200, q: 12, sweep: 3600 });
  },
  station() { // the station bell
    if (!ready()) return;
    [0, 0.35].forEach((s) => {
      tone({ freq: 1318.5, type: "sine", start: s, dur: 0.8, vol: 0.12 });
      tone({ freq: 3296, type: "sine", start: s, dur: 0.4, vol: 0.03 });
    });
  },
};

// ---------------- El puesto de ramen ----------------
export const ramenSfx = {
  pour() { // broth into the bowl
    if (!ready()) return;
    noise({ dur: 0.35, vol: 0.12, freq: 900, sweep: 350, q: 1.2, type: "lowpass" });
    [0.05, 0.13, 0.22].forEach((s, i) => tone({ freq: 380 + i * 90, type: "sine", start: s, dur: 0.07, vol: 0.06, slide: 700 + i * 120 }));
  },
  drop() { // a topping lands in the bowl
    if (!ready()) return;
    tone({ freq: 300 + Math.random() * 80, type: "sine", dur: 0.09, vol: 0.12, slide: 520 });
    noise({ dur: 0.03, vol: 0.06, freq: 2600, q: 3 });
  },
  serve(tip = 0) {
    if (!ready()) return;
    tone({ freq: NOTES.E5 * 2, type: "triangle", dur: 0.18, vol: 0.12 });
    tone({ freq: NOTES.G5 * 2, type: "triangle", start: 0.09, dur: 0.3, vol: 0.12 });
    coins(0.12, tip > 0 ? 3 + tip / 2 : 2);
  },
  miss() {
    if (!ready()) return;
    tone({ freq: 196, type: "square", dur: 0.18, vol: 0.06 });
    tone({ freq: 147, type: "square", start: 0.14, dur: 0.28, vol: 0.06 });
    noise({ dur: 0.12, vol: 0.12, freq: 500, q: 1 });
  },
  spill() { // the bowl falls off the end of the belt
    if (!ready()) return;
    noise({ start: 0.1, dur: 0.35, vol: 0.18, freq: 1200, q: 0.8, sweep: 300 });
    tone({ freq: 700, type: "triangle", start: 0.1, dur: 0.12, vol: 0.08, slide: 300 });
  },
  start() { // the shift opens: a little bell
    if (!ready()) return;
    ["G5", "C6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: i * 0.12, dur: 0.35, vol: 0.13 }));
  },
};

// Atrapabolsas: sacks caught and shelved, a knock, a peach, a cart unloaded.
// Recorded sounds (small WAV files): loaded once, then played through the same volume as the rest. Until one has
// loaded (or if it can't), the drawn sound stands in for it.
const SAMPLE_VOL = 0.4; // recorded sounds come in much louder than the drawn ones
const samples = new Map(); // url -> AudioBuffer, or null while loading / if it failed
function load(url) {
  const a = audio();
  if (!a || samples.has(url)) return;
  samples.set(url, null);
  fetch(url).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(r.status)))
    .then((b) => new Promise((ok, bad) => a.decodeAudioData(b, ok, bad)))
    .then((buf) => samples.set(url, buf))
    .catch(() => {});
}
function sample(url, { vol = 1, rate = 1 } = {}) {
  const buf = samples.get(url);
  if (!buf || !ready()) return false;
  const src = ctx.createBufferSource(), g = ctx.createGain();
  src.buffer = buf;
  src.playbackRate.value = rate;
  g.gain.value = vol * SAMPLE_VOL;
  src.connect(g).connect(master);
  src.start();
  return true;
}

// Atrapabolsas (web/public/plaza/sacos_sfx/): the sack landing on your head, put on the shelf, «splop» on the floor,
// the hit, the iron teapot, the vase and the bonsai hitting the stones, and «boing» for a life back
const SACKS = "/plaza/sacos_sfx/";
const SACK_SOUNDS = ["land", "place", "splop", "toonhit", "anvil", "vase", "fish", "boing"];
const vary = () => 0.94 + Math.random() * 0.12; // the same sound many times in a row: a little higher or lower each time

export const sacksSfx = {
  load() { // in the lobby, before playing
    if (soundOn()) for (const n of SACK_SOUNDS) load(`${SACKS}${n}.wav`);
  },
  catch() { // a sack lands on the stack
    if (sample(`${SACKS}land.wav`, { vol: 1.3, rate: vary() }) || !ready()) return;
    noise({ dur: 0.08, vol: 0.14, freq: 420, q: 0.9, type: "lowpass" });
    tone({ freq: 220 + Math.random() * 40, type: "sine", dur: 0.08, vol: 0.1, slide: 150 });
  },
  shelve() { // one onto the shelf
    if (sample(`${SACKS}place.wav`, { vol: 1.1, rate: vary() }) || !ready()) return;
    tone({ freq: NOTES.C5 * (1 + Math.random() * 0.05), type: "triangle", dur: 0.07, vol: 0.08 });
    noise({ dur: 0.05, vol: 0.06, freq: 700, q: 1, type: "lowpass" });
  },
  thud() { // a sack missed: splop, on the stones
    if (sample(`${SACKS}splop.wav`, { vol: 1.1, rate: vary() }) || !ready()) return;
    noise({ dur: 0.1, vol: 0.08, freq: 300, q: 0.8, type: "lowpass" });
  },
  fall(kind) { // something to dodge hits the stones
    const file = { tetera: "anvil", jarron: "vase", maceta: "fish" }[kind];
    if ((file && sample(`${SACKS}${file}.wav`, { vol: 0.8, rate: vary() })) || !ready()) return;
    noise({ dur: 0.12, vol: 0.1, freq: 380, q: 0.8, type: "lowpass" });
  },
  hurt(kind) { // hit by something, or too many sacks
    if (kind && kind !== "sacks") this.fall(kind); // the thing itself, then the hit
    if (sample(`${SACKS}toonhit.wav`, { vol: 1 }) || !ready()) return;
    noise({ dur: 0.25, vol: 0.2, freq: 260, q: 0.7, type: "lowpass" });
    tone({ freq: 196, type: "square", start: 0.05, dur: 0.16, vol: 0.06 });
    tone({ freq: 131, type: "square", start: 0.2, dur: 0.3, vol: 0.06 });
  },
  peach() { // a life back: boing
    if (sample(`${SACKS}boing.wav`, { vol: 1 }) || !ready()) return;
    ["E5", "G5", "C6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: i * 0.07, dur: 0.2, vol: 0.11 }));
  },
  cart() { // a cart unloaded
    if (!ready()) return;
    ["C5", "E5", "G5", "C6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: i * 0.09, dur: 0.3, vol: 0.12 }));
    coins(0.36, 4);
  },
  start() {
    this.load();
    if (!ready()) return;
    ["G5", "C6"].forEach((n, i) => tone({ freq: NOTES[n], type: "triangle", start: i * 0.12, dur: 0.35, vol: 0.13 }));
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
