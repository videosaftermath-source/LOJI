// Las vías del Sótano: the tunnel, built piece by piece from the run's seed (the same seed always gives the same
// tunnel). A run is made of sections; each one ends at a station where you can get off with your points.
//
// A segment is one sleeper of track. Its fields:
//   curve  how much the tunnel bends here (- left, + right); the view bends with it
//   turn   -1 / 1 inside a curve: the side to lean to
//   need   inside the middle of a curve: lean the right way or you tip over
//   warn   -1 / 1 a few segments before a curve: the warning lantern
//   lantern a paper lantern hanging over the track: jump or stand up to take it
//   beam   a low beam: duck under it
//   dark   no lanterns on the walls: only your cart's light
//   station, stop  the station platform at the end of the section, and where the cart stops

export const SECTION = 300; // segments from one station to the next
export const STATION = 16;  // segments of platform
export const speedOf = (k) => Math.min(12, 7 + 1.2 * k); // segments a second, by section

export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Section k (0 = the first) of the run with this seed.
export function section(seed, k) {
  const R = rng((seed * 31 + k * 7919 + 1) >>> 0);
  const segs = [];
  const push = (n, o = {}) => { for (let i = 0; i < n; i++) segs.push({ curve: 0, ...o }); };
  push(k === 0 ? 40 : 22); // a calm start
  let curves = 0;
  const end = SECTION - STATION - 24;
  while (segs.length < end - 30) {
    const dark = k >= 1 && R() < 0.1 + 0.04 * k;
    // a straight, with things on it
    const start = segs.length;
    push(Math.max(10, Math.round(16 + R() * 22 - k * 2)), { dark });
    const len = segs.length - start;
    if (R() < 0.65) segs[start + 2 + Math.floor(R() * (len - 4))].lantern = true;
    if (curves >= 2 && R() < 0.25 + 0.07 * k) {
      const b = start + 5 + Math.floor(R() * Math.max(1, len - 7));
      if (segs[b] && !segs[b].lantern) segs[b].beam = true;
    }
    // a curve: eases in, holds and eases out
    const dir = R() < 0.5 ? -1 : 1, cl = Math.round(13 + R() * 11), str = (0.55 + R() * 0.55) * (1 + k * 0.08);
    if (segs.length - 4 >= 0) segs[segs.length - 4].warn = dir;
    for (let i = 0; i < cl; i++) {
      segs.push({ curve: dir * str * Math.sin((Math.PI * (i + 0.5)) / cl), turn: dir, need: i >= 3 && i < cl - 2, dark });
    }
    curves++;
  }
  push(SECTION - STATION - segs.length); // a straight to the station
  for (let i = 0; i < STATION; i++) segs.push({ curve: 0, station: k + 1, stop: i === 9 });
  return segs;
}

// ---------------- scoring (core/city/cart.py checks the totals) ----------------
export const POINTS = { ride: 1, jump: 3, spin: 8, lantern: 5, duck: 3, wave: 2, wheelie: 2, station: 50 };
export const COMBO_GAP = 4;   // seconds between tricks to keep the combo going
export const MULT_MAX = 3;    // the combo multiplies up to x3
export const STAND = 1.5;     // standing up on the cart: everything is worth more (and it's riskier)
export const AIR = 0.75;      // seconds in the air
export const SPIN = 0.5;      // seconds a spin takes
export const WAVE = 0.8;
