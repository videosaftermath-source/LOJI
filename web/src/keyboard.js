// The phone's keyboard: how much of the screen it covers, as --kb on <html> (0px when it's closed).
// Browsers don't move fixed things out of its way (least of all in full screen), so whatever must stay above it — the
// Plaza's chat — adds var(--kb) to its bottom. The size comes from the visual viewport, which shrinks under the keyboard.
const vv = typeof window !== "undefined" ? window.visualViewport : null;

function measure() {
  const kb = vv ? Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop)) : 0;
  document.documentElement.style.setProperty("--kb", `${kb > 60 ? kb : 0}px`); // small gaps are toolbars, not a keyboard
  window.dispatchEvent(new CustomEvent("loji:keyboard", { detail: kb > 60 ? kb : 0 }));
}

if (vv) {
  vv.addEventListener("resize", measure);
  vv.addEventListener("scroll", measure);
  measure();
}
