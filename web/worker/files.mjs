// Which of the site's files live in Workers KV instead of inside the Worker (the Worker has a 3 MB limit on the free
// plan; KV holds 1 GB). The art (maps, the Plaza, banners, NPCs…) goes to KV; the code, fonts and index.html stay in.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

export const NAMESPACE = "7460cf49ac2946f28537cae35509f3b7";
export const PREFIX = "file:";
// A file's key in KV is PREFIX + path + "@" + hash: a changed file is a new key, so no edge cache can serve the old one.
export const keyOf = (path, hash) => `${PREFIX}${path}@${hash}`;
// The art in dist/: { "/path": { path: file on disk, hash } }
export function artIn(root) {
  const Out = {};
  (function Walk(dir) {
    for (const Name of readdirSync(dir)) {
      const Path = join(dir, Name);
      const Url = "/" + relative(root, Path);
      if (statSync(Path).isDirectory()) Walk(Path);
      else if (inKV(Url)) Out[Url] = { path: Path, hash: createHash("sha256").update(readFileSync(Path)).digest("hex").slice(0, 16) };
    }
  })(root);
  return Out;
}
export const inKV = (path) => !path.startsWith("/assets/") && /\.(png|jpe?g|webp|gif|svg)$/i.test(path);
export const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".gif": "image/gif", ".ico": "image/x-icon", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
  ".woff": "font/woff", ".woff2": "font/woff2",
};
