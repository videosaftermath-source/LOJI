// Atrapabolsas' rules, the same as the server's (core/city/sacks.py): what each cart throws, and what a game pays.

export const CARTS = 5;
export const GOAL = 20;      // sacks on the shelf to unload a cart
export const LIVES = 3;
export const CARRY = 5;      // a sixth sack on your head knocks you down
export const PEACH_CARTS = [2, 4];

// each cart: seconds between throws, seconds a throw flies, the things to dodge and how often one comes instead of a sack
export const LEVELS = [
  { every: 1.5, fly: 1.5, dodge: [], odds: 0 },
  { every: 1.35, fly: 1.4, dodge: ["tetera"], odds: 0.28 },
  { every: 1.2, fly: 1.3, dodge: ["tetera", "jarron"], odds: 0.34 },
  { every: 1.05, fly: 1.2, dodge: ["tetera", "jarron", "maceta"], odds: 0.38 },
  { every: 0.9, fly: 1.05, dodge: ["tetera", "jarron", "maceta"], odds: 0.42 },
];

// where each thing lands, as x (the cart is on the right, the shelf on the left)
export const LANDS = { sack: [94, 226], tetera: [190, 226], maceta: [140, 178], jarron: [94, 128], melocoton: [104, 220] };

export const NAMES = { tetera: "una tetera de hierro", jarron: "un jarrón", maceta: "un bonsái" };

// 1 a sack, and a bonus per cart that grows: the later carts pay the most (180 for a whole game)
export const PER_SACK = 1;
export const CART_BONUS = [5, 10, 15, 20, 30];
export function coins(log) {
  const carts = Math.min(count(log, "C"), CARTS);
  return count(log, "B") * PER_SACK + CART_BONUS.slice(0, carts).reduce((a, b) => a + b, 0);
}

export const count = (s, c) => s.split(c).length - 1;

// the same throws for the same game (the server gives the seed)
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
