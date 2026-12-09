// A short vibration on phones that allow it (Android). iPhones don't let websites vibrate: there it does nothing.
// It follows the sound switch: with the sound off, no vibration either.
import { soundOn } from "./sound.js";

export const BUZZ = {
  tick: 12, // a door or the end of a pier, next to you
  bite: [70, 40, 70], // a fish took the bait
  catch: [30, 50, 120], // caught it
  crash: 180, // the cart turned over
};

export function buzz(pattern) {
  try {
    if (soundOn() && navigator.vibrate) navigator.vibrate(pattern);
  } catch { /* not allowed here */ }
}
