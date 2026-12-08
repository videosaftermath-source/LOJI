// Which of the site's files live in Workers KV instead of inside the Worker (the Worker has a 3 MB limit on the free
// plan; KV holds 1 GB). The art (maps, the Plaza, banners, NPCs…) goes to KV; the code, fonts and index.html stay in.
export const NAMESPACE = "7460cf49ac2946f28537cae35509f3b7";
export const PREFIX = "file:";
export const inKV = (path) => !path.startsWith("/assets/") && /\.(png|jpe?g|webp|gif|svg)$/i.test(path);
export const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".gif": "image/gif", ".ico": "image/x-icon", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
  ".woff": "font/woff", ".woff2": "font/woff2",
};
