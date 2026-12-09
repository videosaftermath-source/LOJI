// The Plaza's immersive mode: the stage fills the whole screen, without the site's bar, menu or footer.
// It covers the Plaza and its minigames (/plaza/*) and ends when you leave them.
//
// On Android and computers it also asks for real fullscreen, which hides the browser's own bars. Browsers only allow
// that from a tap, so when the mode starts on its own (phones, on opening the Plaza) the first tap asks for it.
// iPhones don't allow real fullscreen for a page: there the mode only hides the site, and the way to lose Safari's
// bars is to add the website to the home screen (install.js).
import { useEffect, useSyncExternalStore } from "react";

const SKIP = "loji:plaza-normal"; // you left the mode on this visit: don't start it again on its own
let on = false;
let real = false; // we asked for real fullscreen and got it
const listeners = new Set();
const emit = () => listeners.forEach((f) => f());

const canReal = () => typeof document !== "undefined" && !!document.documentElement.requestFullscreen && !standalone();
export const standalone = () => typeof window !== "undefined" &&
  (window.matchMedia?.("(display-mode: standalone)").matches || window.matchMedia?.("(display-mode: fullscreen)").matches || navigator.standalone === true);
export const touchScreen = () => typeof window !== "undefined" && !!window.matchMedia?.("(pointer: coarse)").matches;

function set(v) {
  if (on === v) return;
  on = v;
  document.body.classList.toggle("immersive", v);
  emit();
}

/** From a tap: ask for real fullscreen too, where the browser allows it. */
export function goReal() {
  if (!on || !canReal() || document.fullscreenElement) return;
  document.documentElement.requestFullscreen({ navigationUI: "hide" }).then(() => { real = true; }).catch(() => {});
}

export function enter(fromTap = false) {
  sessionStorage.removeItem(SKIP);
  set(true);
  if (fromTap) goReal();
}

/** byYou: you chose to leave, so it won't start on its own again until you come back another day. */
export function exit(byYou = true) {
  if (byYou) sessionStorage.setItem(SKIP, "1");
  set(false);
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  real = false;
}

if (typeof document !== "undefined") {
  // Android's back gesture (or Esc) leaves real fullscreen: take that as leaving the mode
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && real) { real = false; if (on) exit(true); }
  });
}

const subscribe = (f) => { listeners.add(f); return () => listeners.delete(f); };

/** [on, enter, exit]. auto: start it on its own on phones (unless you left it on this visit). */
export function useImmersive({ auto = false } = {}) {
  const value = useSyncExternalStore(subscribe, () => on, () => false);
  useEffect(() => {
    if (auto && !on && touchScreen() && !sessionStorage.getItem(SKIP)) set(true);
  }, [auto]);
  return [value, enter, exit];
}

/** The mode lives in the Plaza and its minigames: anywhere else, it ends. */
export function leaveOutside(pathname) {
  if (on && !pathname.startsWith("/plaza")) exit(false);
}
