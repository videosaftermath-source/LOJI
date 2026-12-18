// Small line icons for navigation and UI (24px grid, stroke = currentColor).
const P = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };

export const Icon = {
  tree: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M12 2.8l1 2-1-.4-1 .4z" fill="currentColor" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" /><path d="M12 6l-4 5h2.2L6.5 15.5h3L5.5 20h13l-4-4.5h3L13.8 11H16z" {...P} /><path d="M12 20v2" {...P} /></svg>
  ),
  profile: (p) => (
    <svg viewBox="0 0 24 24" {...p}><circle cx="12" cy="8" r="4" {...P} /><path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6" {...P} /></svg>
  ),
  casino: (p) => (
    <svg viewBox="0 0 24 24" {...p}><rect x="3" y="3" width="18" height="18" rx="4" {...P} /><circle cx="8.5" cy="8.5" r="1.3" fill="currentColor" /><circle cx="15.5" cy="15.5" r="1.3" fill="currentColor" /><circle cx="15.5" cy="8.5" r="1.3" fill="currentColor" /><circle cx="8.5" cy="15.5" r="1.3" fill="currentColor" /></svg>
  ),
  gacha: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.3l6-.7z" {...P} /></svg>
  ),
  pets: (p) => (
    <svg viewBox="0 0 24 24" {...p}><ellipse cx="12" cy="16" rx="4.5" ry="3.8" {...P} /><circle cx="6" cy="10.5" r="1.9" {...P} /><circle cx="9.5" cy="6.5" r="1.9" {...P} /><circle cx="14.5" cy="6.5" r="1.9" {...P} /><circle cx="18" cy="10.5" r="1.9" {...P} /></svg>
  ),
  ranking: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M8 21h8M12 17v4M7 4h10v4a5 5 0 01-10 0V4zM7 6H4a3 3 0 003 4M17 6h3a3 3 0 01-3 4" {...P} /></svg>
  ),
  staff: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" {...P} /><path d="M9 12l2 2 4-4" {...P} /></svg>
  ),
  city: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M3 21h18M5 21V10l4-3v14M9 21V4l6 3v14M15 21v-9l4-2v11" {...P} /><path d="M12 10h.01M12 14h.01" {...P} /></svg>
  ),
  plaza: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M4 9h16M6 9l1-4h10l1 4M7 9v12M17 9v12M4 21h16" {...P} /><path d="M12 13v3" {...P} /><circle cx="12" cy="17.5" r="1.6" {...P} /></svg>
  ),
  vip: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M3 8l4.5 4L12 5l4.5 7L21 8l-2 11H5z" {...P} /><path d="M8 16h8" {...P} /></svg>
  ),
  fun: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M4 20l5-13 8 8z" {...P} /><path d="M7.5 11.5l5 5M14 4c0 1.5 1 2 2 2M20 10c-1.5 0-2 1-2 2M17 3l.01 0M21 7l.01 0" {...P} /></svg>
  ),
  logout: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M15 4h3a2 2 0 012 2v12a2 2 0 01-2 2h-3M10 17l5-5-5-5M15 12H4" {...P} /></svg>
  ),
  shield: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" {...P} /><path d="M9 12l2 2 4-4" {...P} /></svg>
  ),
  back: (p) => (
    <svg viewBox="0 0 24 24" {...p}><path d="M15 18l-6-6 6-6" {...P} /></svg>
  ),
  info: (p) => (
    <svg viewBox="0 0 24 24" {...p}><circle cx="12" cy="12" r="9" {...P} /><path d="M12 11v5M12 8h.01" {...P} /></svg>
  ),
};
