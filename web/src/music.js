// Background music: one song per section of the website, looping, quiet. On by default; «Música» in the sound panel
// of the top bar turns it off (and on), apart from the sound effects. The songs live in Workers KV (see worker/index.js).
// Browsers don't let a page start sound by itself: the music begins with the first tap, click or key.
import { isXmas } from "./season.js";
import { musicOn, onSoundChange } from "./sound.js";

const VOLUME = 0.22;
const FADE = 900; // ms

// Which songs go where: the first section that matches the address. Several songs = one of them at random.
// A third item is the section's Christmas song instead (see season.js).
const SECTIONS = [
  [/^\/ciudad\/casa\//, ["jardin-de-los-melocotones"]],
  [/^\/ciudad\/avatar/, ["flores-de-loto"]],
  [/^\/plaza\/ramen/, ["pizzatron-3000"]],
  [/^\/plaza\/vias/, ["cart-surfer"]],
  [/^\/plaza\/sacos/, ["melodia-del-te"]], // Atrapabolsas, in the Casa de té
  [/^\/plaza\/te/, ["tienda-de-te"], ["holiday-medley"]], // the Casa de té itself (a loop)
  [/^\/plaza/, ["linternas", "festival-de-la-luna"], ["santas-mix"]],
  [/^\/ciudad/, ["zen", "festival-de-la-luna", "linternas"]],
  [/^\/casino/, ["tres-reyes", "dinastia"]],
  [/^\/gacha/, ["buda-sonriente"]],
  [/^\/ranking/, ["mandato-del-cielo"]],
  [/^\/vip/, ["ceremonia-del-te"]],
  [/^\/staff/, ["formas-de-razonar"]],
  [/^\/(perfil\/|$)/, ["cancion-de-cuna"]],
];
const GUEST = "paz-eterna"; // the welcome page, before logging in

let ctx = null;
const decks = []; // two players, to fade from one song to the next: {el, gain}
let current = null; // {section, song, deck}
let wanted = null; // {section, song} for when sound is allowed
let held = false; // a record player (YouTube) is playing in the house: the background waits

function deck() {
  const el = new Audio();
  el.loop = true;
  el.preload = "auto";
  const d = { el, gain: null };
  decks.push(d);
  return d;
}

// The first tap unlocks sound: from then on the volume goes through Web Audio (iPhones ignore an <audio>'s volume).
function unlock() {
  if (ctx) return apply(); // a song that wasn't allowed to start tries again
  const AC = window.AudioContext || window.webkitAudioContext;
  if (AC) {
    ctx = new AC();
    for (const d of decks) wire(d);
  }
  apply();
}
function wire(d) {
  if (!ctx || d.gain) return;
  try {
    d.gain = ctx.createGain();
    d.gain.gain.value = 0;
    d.el.volume = 1; // the gain sets the volume from now on
    ctx.createMediaElementSource(d.el).connect(d.gain).connect(ctx.destination);
  } catch {
    d.gain = null;
  }
}
for (const ev of ["pointerdown", "keydown", "touchstart"]) window.addEventListener(ev, unlock, { passive: true });

function level(d, to, ms) {
  if (d.gain && ctx) {
    const g = d.gain.gain, now = ctx.currentTime;
    g.cancelScheduledValues(now);
    g.setValueAtTime(g.value, now);
    g.linearRampToValueAtTime(to, now + ms / 1000);
  } else {
    d.el.volume = to; // before the unlock, or without Web Audio
  }
}

function stop(d) {
  if (!d) return;
  level(d, 0, FADE);
  setTimeout(() => { if (current?.deck !== d) d.el.pause(); }, FADE + 50);
}

function apply() {
  const on = musicOn() && !held && !document.hidden && wanted;
  if (!on) {
    if (current) { level(current.deck, 0, FADE / 2); setTimeout(() => current && !(musicOn() && !held && !document.hidden) && current.deck.el.pause(), FADE / 2 + 50); }
    return;
  }
  if (ctx?.state === "suspended") ctx.resume().catch(() => {});
  if (!current || current.song !== wanted.song) {
    const old = current?.deck;
    const d = decks.find((x) => x !== old) || deck();
    wire(d);
    d.el.src = `/music/${wanted.song}.m4a`;
    d.el.currentTime = 0;
    level(d, 0, 0);
    current = { ...wanted, deck: d };
    stop(old);
  }
  const d = current.deck;
  const p = d.el.play();
  if (p?.catch) p.then(() => level(d, VOLUME, FADE)).catch(() => {}); // not allowed yet: the next tap tries again
  else level(d, VOLUME, FADE);
}

// The song for an address (or the welcome page). Moving inside a section keeps its song.
export function musicFor(pathname, guest) {
  let section = "guest", songs = [GUEST];
  if (!guest) {
    const i = SECTIONS.findIndex(([re]) => re.test(pathname));
    if (i < 0) return;
    section = String(i);
    songs = (isXmas() && SECTIONS[i][2]) || SECTIONS[i][1];
  }
  if (wanted?.section === section) return;
  wanted = { section, song: songs[Math.floor(Math.random() * songs.length)] };
  apply();
}

// While something else plays (the house's record player), the background music waits.
export function holdMusic(on) {
  held = on;
  apply();
}

onSoundChange(() => apply());
document.addEventListener("visibilitychange", () => apply());
