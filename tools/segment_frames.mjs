// Person segmentation for a folder of images (MediaPipe multiclass selfie segmenter in
// headless Chrome, see tools/pose_check/segment.html). Used by tools/make_neon.py.
//
//   node tools/segment_frames.mjs IN_DIR OUT_DIR
//
// For every IN_DIR/*.png writes OUT_DIR/<same name>.png with soft masks in the channels:
//   R = person, G = skin (body + face), B = face skin.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, "pose_check", "package.json"));
const puppeteer = require("puppeteer-core");

const [inDir, outDir] = process.argv.slice(2).map(p => path.resolve(p));
fs.mkdirSync(outDir, { recursive: true });
const files = fs.readdirSync(inDir).filter(f => f.endsWith(".png")).sort()
  .filter(f => !fs.existsSync(path.join(outDir, f)));   // resumable

const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url);
  const file = url === "/" ? path.join(here, "pose_check", "segment.html") : path.join(inDir, path.basename(url));
  if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": file.endsWith(".html") ? "text/html" : "image/png" });
  fs.createReadStream(file).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise(r => server.on("listening", r));

const browser = await puppeteer.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true,
});
const page = await browser.newPage();
page.on("pageerror", e => console.error("page error:", e.message));
await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: "networkidle0" });
await page.waitForFunction(() => window.init);
await page.evaluate(() => init());

for (let i = 0; i < files.length; i += 40) {
  const out = await page.evaluate(p => run(p), files.slice(i, i + 40));
  for (const r of out) fs.writeFileSync(path.join(outDir, r.path), Buffer.from(r.png.split(",")[1], "base64"));
  process.stdout.write(`\rsegmented ${Math.min(i + 40, files.length)}/${files.length}`);
}
console.log();
await browser.close();
server.close();
