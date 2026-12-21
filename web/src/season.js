// Christmas on the website: the snowy Plaza (pages/plaza/engine.js) and its songs (music.js) until 5 January 2027,
// then everything goes back by itself. The date is the one on the visitor's own clock.
export const XMAS_UNTIL = new Date(2027, 0, 5);
export const isXmas = (now = new Date()) => now < XMAS_UNTIL;
