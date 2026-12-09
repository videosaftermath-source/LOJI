// Installing the website as an app (manifest.webmanifest): it opens without the browser's bars, so the Plaza fills
// the whole screen, iPhones included. Android (Chrome) offers a real "Instalar" prompt; on an iPhone it's done by hand
// from Safari's Share menu, so we just tell how.
import { useSyncExternalStore } from "react";
import { standalone } from "./immersive.js";

let prompt = null; // Chrome's install prompt, kept for when you tap "Instalar"
const listeners = new Set();
const emit = () => listeners.forEach((f) => f());

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); prompt = e; emit(); });
  window.addEventListener("appinstalled", () => { prompt = null; emit(); });
}

const isIOS = () => typeof navigator !== "undefined" &&
  (/iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1));

/** "android": we can show Chrome's prompt; "ios": tell how to add it by hand; null: nothing to offer. */
function kind() {
  if (standalone()) return null;
  if (prompt) return "android";
  if (isIOS()) return "ios";
  return null;
}

export function useInstall() {
  return useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f); }, kind, () => null);
}

export async function install() {
  if (!prompt) return false;
  const p = prompt;
  prompt = null; emit();
  await p.prompt();
  return (await p.userChoice)?.outcome === "accepted";
}
