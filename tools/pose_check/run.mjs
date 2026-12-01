// Run PoseNet (Teachable Machine's settings) on every training frame of a song.
// Usage: node tools/pose_check/run.mjs rasputin
// Writes training/<song>/_poses.json  ({ "<class>/<file>.jpg": {score, kp:[[part,score,x,y],...]} })
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const here = path.dirname(fileURLToPath(import.meta.url));
const song = process.argv[2] || "rasputin";
const root = path.resolve(here, "../../training", song);
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const files = fs.readdirSync(root, { withFileTypes: true })
  .filter(d => d.isDirectory() && !d.name.startsWith("_"))
  .flatMap(d => fs.readdirSync(path.join(root, d.name)).filter(f => f.endsWith(".jpg")).map(f => `${d.name}/${f}`))
  .sort();

const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url);
  let file;
  if (url === "/") file = path.join(here, "page.html");
  else if (url.startsWith("/img/")) file = path.join(root, url.slice(5));
  if (!file || !file.startsWith(here) && !file.startsWith(root) || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": file.endsWith(".html") ? "text/html" : "image/jpeg" });
  fs.createReadStream(file).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise(r => server.on("listening", r));
const port = server.address().port;

const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--use-angle=metal"] });
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: "networkidle0" });
await page.evaluate("init()");

const results = {};
const BATCH = 50;
for (let i = 0; i < files.length; i += BATCH) {
  const out = await page.evaluate(p => run(p), files.slice(i, i + BATCH));
  for (const r of out) results[r.path] = { score: +r.score.toFixed(3), kp: r.kp };
  process.stdout.write(`\r${Math.min(i + BATCH, files.length)}/${files.length}`);
}
console.log();
fs.writeFileSync(path.join(root, "_poses.json"), JSON.stringify(results));
await browser.close();
server.close();
console.log(`wrote ${path.join(root, "_poses.json")}`);
