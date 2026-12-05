// Smooth scrolling with Lenis, driven by GSAP's clock so scroll and animations stay in sync.
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import gsap from "gsap";
import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { reduceMotion } from "./casino.js";

let lenis = null;

export function useSmoothScroll() {
  useEffect(() => {
    if (reduceMotion()) return;
    lenis = new Lenis({ autoRaf: false, lerp: 0.12 });
    const raf = (t) => lenis.raf(t * 1000);
    gsap.ticker.add(raf);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(raf);
      lenis.destroy();
      lenis = null;
    };
  }, []);

  // A new page starts at the top.
  const { pathname } = useLocation();
  useEffect(() => {
    if (lenis) lenis.scrollTo(0, { immediate: true });
    else window.scrollTo(0, 0);
  }, [pathname]);
}
