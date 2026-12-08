// Packs dist/ into worker/assets.generated.js so the Worker can serve the site without the Assets upload
// (used by `npm run deploy:embedded`, e.g. from environments where the Assets upload API is unavailable).
// The art isn't packed: it lives in Workers KV (see files.mjs and upload-files.mjs).
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join, relative, extname } from "node:path";
import { TYPES, inKV } from "./files.mjs";

const Root = new URL("../dist/", import.meta.url).pathname;
const Files = {};
(function Walk(dir) {
  for (const Name of readdirSync(dir)) {
    const Path = join(dir, Name);
    const Url = "/" + relative(Root, Path);
    if (statSync(Path).isDirectory()) Walk(Path);
    else if (!inKV(Url)) Files[Url] = { type: TYPES[extname(Name)] || "application/octet-stream", b64: readFileSync(Path).toString("base64") };
  }
})(Root);
writeFileSync(new URL("./assets.generated.js", import.meta.url), "export default " + JSON.stringify(Files) + ";\n");
console.log(`Embedded ${Object.keys(Files).length} files`);
