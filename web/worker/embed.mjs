// Packs dist/ into worker/assets.generated.js so the Worker can serve the site without the Assets upload
// (used by `npm run deploy:embedded`, e.g. from environments where the Assets upload API is unavailable).
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join, relative, extname } from "node:path";

const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".ico": "image/x-icon", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
};
const Root = new URL("../dist/", import.meta.url).pathname;
const Files = {};
(function Walk(dir) {
  for (const Name of readdirSync(dir)) {
    const Path = join(dir, Name);
    if (statSync(Path).isDirectory()) Walk(Path);
    else Files["/" + relative(Root, Path)] = { type: TYPES[extname(Name)] || "application/octet-stream", b64: readFileSync(Path).toString("base64") };
  }
})(Root);
writeFileSync(new URL("./assets.generated.js", import.meta.url), "export default " + JSON.stringify(Files) + ";\n");
console.log(`Embedded ${Object.keys(Files).length} files`);
