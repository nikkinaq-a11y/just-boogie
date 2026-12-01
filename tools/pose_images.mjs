// MoveNet keypoints for still images (e.g. screenshots of key poses).
//
//   node tools/pose_images.mjs training/cascada/poses   -> training/cascada/poses/poses.json
//
// Output: { "<file>": { w, kp: [[x, y, score] x 17] } }, x and y divided by the image height.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, "pose_check", "package.json"));
const puppeteer = require("puppeteer-core");
const dir = path.resolve(process.argv[2]);
const files = fs.readdirSync(dir).filter(f => /\.(png|jpe?g)$/i.test(f)).sort();

const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url);
  const file = url === "/" ? path.join(here, "pose_check", "movenet.html") : path.join(dir, path.basename(url));
  if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": file.endsWith(".html") ? "text/html" : file.endsWith(".png") ? "image/png" : "image/jpeg" });
  fs.createReadStream(file).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise(r => server.on("listening", r));
const browser = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: "networkidle0" });
await page.evaluate("init()");
const out = {};
for (const r of await page.evaluate(p => run(p), files)) out[r.path] = { w: +r.w.toFixed(4), kp: r.kp && r.kp.map(p => p.map(v => +v.toFixed(4))) };
await browser.close();
server.close();
fs.writeFileSync(path.join(dir, "poses.json"), JSON.stringify(out, null, 1));
const weak = Object.entries(out).filter(([, v]) => !v.kp || v.kp.filter(p => p[2] < 0.3).length > 3).map(([k]) => k);
console.log(`${files.length} images -> ${path.join(path.basename(dir), "poses.json")}; unsure: ${weak.join(", ") || "none"}`);
