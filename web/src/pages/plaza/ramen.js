// El puesto de ramen: the recipes and the shift's rules. core/city/ramen.py checks the shift's log and pays.

import { rng } from "./track.js";

export const INGREDIENTS = ["blanco", "soja", "picante", "fideos", "huevo", "chashu", "cebollino", "nori", "naruto", "chile"];
export const BROTHS = ["blanco", "soja", "picante"];
export const NAMES = {
  blanco: "Caldo blanco", soja: "Caldo de soja", picante: "Caldo picante", fideos: "Fideos", huevo: "Huevo",
  chashu: "Chashu", cebollino: "Cebollino", nori: "Nori", naruto: "Naruto", chile: "Chile",
};
export const SHORT = { blanco: "Blanco", soja: "Soja", picante: "Picante" };

export const BOWLS = 40;      // a full shift
export const MISTAKES = 5;    // the shift ends at this many
export const PER_BOWL = 5;
export const ENDLESS_RATE = 0.7; // the endless mode pays 30% less (core/city/endless.py)
export const BOWL_MIN = 1.6;  // seconds before a new bowl takes ingredients (the server checks 1.5 a bowl)

// the same as Coins in core/city/ramen.py
export const tipOf = (run) => 2 * Math.min(5, Math.floor(run / 5));
export function coins(log) {
  let total = 0, run = 0;
  for (const c of log) {
    if (c === "O") { total += PER_BOWL + tipOf(run); run += 1; } else run = 0;
  }
  return total;
}

// seconds a bowl takes to cross the belt: faster with your streak and as the shift goes on
export const crossTime = (streak, made) => Math.max(5, 13 - Math.min(5, Math.floor(streak / 5)) * 1.5 - made * 0.06);

const EASY = [
  { name: "Ramen sencillo", items: ["*", "fideos", "cebollino"] },
  { name: "Ramen de cerdo", items: ["blanco", "fideos", "chashu", "cebollino"] },
  { name: "Ramen de luna", items: ["blanco", "fideos", "huevo", "naruto"] },
  { name: "Ramen del puerto", items: ["soja", "fideos", "nori", "naruto"] },
];
const HARD = [
  { name: "Shoyu clásico", items: ["soja", "fideos", "huevo", "naruto", "nori"] },
  { name: "Ramen picante", items: ["picante", "fideos", "huevo", "cebollino", "chile"] },
  { name: "Especial del Sótano", items: ["picante", "fideos", "chashu", "huevo", "nori", "chile"] },
];

// The order for bowl n of the shift with this seed (a mistake gets the same order again).
export function recipe(seed, n) {
  const R = rng((seed * 13 + n * 7919 + 3) >>> 0);
  const pool = n < 5 ? EASY : EASY.concat(HARD, HARD);
  const base = pool[Math.floor(R() * pool.length)];
  const items = base.items.map((i) => (i === "*" ? (R() < 0.5 ? "blanco" : "soja") : i));
  // later on, double toppings
  const toppings = items.filter((i) => !BROTHS.includes(i) && i !== "fideos");
  const doubles = n >= 8 && R() < Math.min(0.6, (n - 6) * 0.04) ? (n >= 22 && R() < 0.4 ? 2 : 1) : 0;
  const extra = [];
  for (let k = 0; k < doubles && toppings.length; k++) {
    const t = toppings.splice(Math.floor(R() * toppings.length), 1)[0];
    extra.push(t);
  }
  return { name: base.name + (extra.length ? " doble" : ""), items: items.concat(extra) };
}

export const count = (list, name) => list.reduce((n, i) => n + (i === name), 0);
