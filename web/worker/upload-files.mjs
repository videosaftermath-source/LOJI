// Uploads the site's art (files.mjs: inKV) from dist/ to Workers KV, where the Worker serves it from.
// Only what changed: each key carries its file's hash (files.mjs: keyOf), so one listing tells what's missing; the
// free plan allows 1,000 writes a day. `npm run deploy:embedded` runs it before the Worker goes up (the new files are
// there first) and again with --prune after, to delete the keys the new Worker no longer reads.
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, extname } from "node:path";
import { NAMESPACE, PREFIX, TYPES, artIn, keyOf } from "./files.mjs";

const Root = new URL("../dist/", import.meta.url).pathname;
const Wrangler = (...args) => execFileSync("npx", ["wrangler", "kv", ...args, "--namespace-id", NAMESPACE, "--remote"], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });

const Now = artIn(Root);
const Want = new Set(Object.entries(Now).map(([u, f]) => keyOf(u, f.hash)));
const Listed = Wrangler("key", "list", "--prefix", PREFIX);
const Had = new Set(JSON.parse(Listed.slice(Listed.indexOf("["))).map((k) => k.name));
const Dir = mkdtempSync(join(tmpdir(), "loji-kv-"));

if (process.argv.includes("--prune")) {
  const Gone = [...Had].filter((k) => !Want.has(k));
  if (Gone.length) {
    writeFileSync(join(Dir, "gone.json"), JSON.stringify(Gone));
    Wrangler("bulk", "delete", join(Dir, "gone.json"), "--force");
  }
  console.log(`KV: removed ${Gone.length} old keys`);
  process.exit(0);
}

const Changed = Object.keys(Now).filter((u) => !Had.has(keyOf(u, Now[u].hash)));
if (!Changed.length) { console.log(`KV: ${Object.keys(Now).length} files, nothing changed`); process.exit(0); }
const Put = Changed.map((u) => ({
  key: keyOf(u, Now[u].hash), value: readFileSync(Now[u].path).toString("base64"), base64: true,
  metadata: { type: TYPES[extname(u)] || "application/octet-stream", hash: Now[u].hash },
}));
writeFileSync(join(Dir, "put.json"), JSON.stringify(Put));
Wrangler("bulk", "put", join(Dir, "put.json"));
console.log(`KV: uploaded ${Changed.length} (of ${Object.keys(Now).length} files)`);
