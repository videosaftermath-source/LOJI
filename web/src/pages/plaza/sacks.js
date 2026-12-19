// Atrapabolsas' rules, the same as the server's (core/city/sacks.py): what each cart throws, and what a game pays.

export const CARTS = 5;
export const GOALS = [15, 20, 25, 30, 35]; // sacks on the shelf to unload each cart
export const LIVES = 3;
export const CARRY = 5;      // a sixth sack on your head knocks you down
export const PEACH_CARTS = [2]; // one peach in the whole game, in the third cart

// each cart: seconds between throws, seconds a throw flies, the things to dodge, how often one comes instead of a sack,
// and how often the cart throws two at once. Throws come faster than they fly, so from the second cart there are
// several things in the air, and a cart speeds up as its shelf fills (RUSH): by the end you dodge sacks too, with five
// on your head.
export const LEVELS = [
  { every: 1.05, fly: 1.45, dodge: ["tetera"], odds: 0.14, double: 0 },
  { every: 0.92, fly: 1.35, dodge: ["tetera", "jarron"], odds: 0.26, double: 0.08 },
  { every: 0.8, fly: 1.25, dodge: ["tetera", "jarron", "maceta"], odds: 0.32, double: 0.14 },
  { every: 0.68, fly: 1.15, dodge: ["tetera", "jarron", "maceta"], odds: 0.36, double: 0.2 },
  { every: 0.58, fly: 1.05, dodge: ["tetera", "jarron", "maceta"], odds: 0.4, double: 0.26 },
];
export const RUSH = 0.25;  // a cart throws this much faster with its shelf full than empty

// where each thing lands, as x (the cart is on the right, the shelf on the left): the things to dodge come down
// anywhere, the shelf too
export const LANDS = { sack: [94, 226], tetera: [120, 226], maceta: [96, 220], jarron: [86, 200], melocoton: [104, 220] };

export const NAMES = { tetera: "una tetera de hierro", jarron: "un jarrón", maceta: "un bonsái" };

// half a coin a sack (rounded down), and a bonus per cart that grows: the later carts pay the most (212 for a whole game)
export const PER_SACK = 0.5;
export const CART_BONUS = [10, 20, 30, 40, 50];
export const MAX_COINS = Math.floor(GOALS.reduce((a, b) => a + b, 0) * PER_SACK) + CART_BONUS.reduce((a, b) => a + b, 0);
// the server's numbers when it gave them (state), these otherwise
// (the endless mode: carts after the fifth pay like the fifth, and the whole pays ENDLESS_RATE of it)
export function coins(log, pay, endless = false) {
  const per = pay?.per_sack ?? PER_SACK, bonus = pay?.cart_bonus ?? CART_BONUS;
  const carts = endless ? count(log, "C") : Math.min(count(log, "C"), CARTS);
  let full = Math.floor(count(log, "B") * per);
  for (let i = 0; i < carts; i++) full += bonus[lv(i)];
  return endless ? Math.floor(full * (pay?.endless_rate ?? ENDLESS_RATE)) : full;
}

// the endless mode (core/city/endless.py): past the fifth, every cart is like the fifth, and a peach every third
export const ENDLESS_RATE = 0.7;
export const lv = (cart) => Math.min(cart, CARTS - 1);
export const hasPeach = (cart, endless) => PEACH_CARTS.includes(cart) || (endless && cart % 3 === 2);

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
