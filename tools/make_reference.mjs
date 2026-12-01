// Build a song's reference skeleton track from a video of someone dancing the routine.
//
//   node tools/make_reference.mjs --song rasputin --offset 13.15 --crop 100,0,912,1118 \
//        --from 6.5 --to 85.8 "~/Downloads/Screen Recording ... 10.27.57 AM.mov"
//
//   --offset S   routine time = this video's time + S   (same as add_recording.py)
//   --crop       x,y,w,h of the dancer in the video
//   --from/--to  part of the video to use (its own seconds)
//   --fps        reference frames per second (default 15)
//   --out FILE   write the track here instead of game/songs/<song>/reference.json
//                (raw material for tools/warp_reference.py)
//
// Writes game/songs/<song>/reference.json:
//   { fps, start, aspect, frames: [[x,y,score] x 17 per frame] }
//   start is in routine time; x,y are divided by the crop height (so x runs 0..aspect).
// Keypoint order is MoveNet's: nose, eyes, ears, shoulders, elbows, wrists, hips, knees, ankles.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, "pose_check", "package.json"));
const puppeteer = require("puppeteer-core");

const args = { fps: 15, offset: 0 };
const rest = process.argv.slice(2);
for (let i = 0; i < rest.length; i++) {
  if (rest[i].startsWith("--")) args[rest[i].slice(2)] = rest[++i];
  else args.source = rest[i].replace(/^~/, os.homedir());
}
const fps = +args.fps;
const [cx, cy, cw, ch] = args.crop.split(",").map(Number);

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ref-"));
execFileSync("ffmpeg", ["-v", "error", "-ss", args.from, "-to", args.to, "-i", args.source,
  "-vf", `fps=${fps},crop=${cw}:${ch}:${cx}:${cy},scale=-2:512`, "-q:v", "3", path.join(tmp, "f_%05d.jpg")]);
const files = fs.readdirSync(tmp).filter(f => f.endsWith(".jpg")).sort();
console.log(`${files.length} frames extracted`);

const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url);
  const file = url === "/" ? path.join(here, "pose_check", "movenet.html") : path.join(tmp, path.basename(url));
  if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": file.endsWith(".html") ? "text/html" : "image/jpeg" });
  fs.createReadStream(file).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise(r => server.on("listening", r));

const browser = await puppeteer.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true,
});
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: "networkidle0" });
console.log("backend:", await page.evaluate("init()"));

const frames = [];
let aspect = 1;
for (let i = 0; i < files.length; i += 60) {
  const out = await page.evaluate(p => run(p), files.slice(i, i + 60));
  for (const r of out) { frames.push(r.kp); aspect = r.w; }
  process.stdout.write(`\r${frames.length}/${files.length}`);
}
console.log();
await browser.close();
server.close();
fs.rmSync(tmp, { recursive: true });

// Fill gaps (missing or low-confidence joints) from neighbours, then smooth lightly.
const J = 17;
for (let j = 0; j < J; j++) {
  let last = null;
  for (let f = 0; f < frames.length; f++) {
    if (!frames[f]) frames[f] = Array.from({ length: J }, () => [0, 0, 0]);
    if (frames[f][j][2] >= 0.3) last = frames[f][j];
    else if (last) frames[f][j] = [last[0], last[1], frames[f][j][2]];
  }
}
const smooth = frames.map((fr, f) => fr.map((p, j) => {
  let sx = 0, sy = 0, n = 0;
  for (let d = -1; d <= 1; d++) {
    const q = frames[f + d]?.[j];
    if (q) { const w = d === 0 ? 2 : 1; sx += q[0] * w; sy += q[1] * w; n += w; }
  }
  return [+(sx / n).toFixed(4), +(sy / n).toFixed(4), +p[2].toFixed(2)];
}));

const ref = { fps, start: +(+args.from + +args.offset).toFixed(3), aspect: +aspect.toFixed(4), frames: smooth };
const outFile = args.out ? path.resolve(args.out.replace(/^~/, os.homedir()))
  : path.resolve(here, "..", "game", "songs", args.song, "reference.json");
fs.mkdirSync(path.dirname(outFile), { recursive: true });
fs.writeFileSync(outFile, JSON.stringify(ref));
const low = smooth.filter(fr => fr.filter(p => p[2] < 0.3).length > 4).length;
console.log(`wrote ${path.basename(outFile)}: ${smooth.length} frames from routine ${ref.start}s, ${low} frames with >4 weak joints`);
