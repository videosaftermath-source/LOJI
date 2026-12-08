// Uploads the site's art (files.mjs: inKV) from dist/ to Workers KV, where the Worker serves it from.
// Only what changed: each key carries its file's hash (metadata), read back with one listing; the free plan allows
// 1,000 writes a day. Run by `npm run deploy:embedded` before the Worker goes up, so the new files are already there.
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync, statSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative, extname } from "node:path";
import { NAMESPACE, PREFIX, TYPES, inKV } from "./files.mjs";

const Root = new URL("../dist/", import.meta.url).pathname;
const Wrangler = (...args) => execFileSync("npx", ["wrangler", "kv", ...args, "--namespace-id", NAMESPACE, "--remote"], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });

const Now = {};
(function Walk(dir) {
  for (const Name of readdirSync(dir)) {
    const Path = join(dir, Name);
    const Url = "/" + relative(Root, Path);
    if (statSync(Path).isDirectory()) Walk(Path);
    else if (inKV(Url)) Now[Url] = { path: Path, hash: createHash("sha256").update(readFileSync(Path)).digest("hex").slice(0, 16) };
  }
})(Root);

const Listed = Wrangler("key", "list", "--prefix", PREFIX);
const Had = Object.fromEntries(JSON.parse(Listed.slice(Listed.indexOf("["))).map((k) => [k.name.slice(PREFIX.length), k.metadata?.hash]));

const Changed = Object.keys(Now).filter((u) => Had[u] !== Now[u].hash);
const Gone = Object.keys(Had).filter((u) => !Now[u]);
if (!Changed.length && !Gone.length) { console.log(`KV: ${Object.keys(Now).length} files, nothing changed`); process.exit(0); }

const Dir = mkdtempSync(join(tmpdir(), "loji-kv-"));
const Put = Changed.map((u) => ({
  key: PREFIX + u, value: readFileSync(Now[u].path).toString("base64"), base64: true,
  metadata: { type: TYPES[extname(u)] || "application/octet-stream", hash: Now[u].hash },
}));
writeFileSync(join(Dir, "put.json"), JSON.stringify(Put));
Wrangler("bulk", "put", join(Dir, "put.json"));
if (Gone.length) {
  writeFileSync(join(Dir, "gone.json"), JSON.stringify(Gone.map((u) => PREFIX + u)));
  Wrangler("bulk", "delete", join(Dir, "gone.json"), "--force");
}
console.log(`KV: uploaded ${Changed.length}, removed ${Gone.length} (of ${Object.keys(Now).length} files)`);
