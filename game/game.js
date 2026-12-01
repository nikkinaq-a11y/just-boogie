"use strict";
// Just Boogie: dance along with the coach; the webcam scores how closely your limbs
// match the reference dancer, step by step.
//
// URL options:
//   ?demo   no camera: a simulated player (the reference, a little late and wobbly)
//   ?debug  live numbers in the corner
//   ?sync   debug + arrow keys nudge the song's audioOffset (Shift = bigger steps)

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const DEMO = params.has("demo");
const SYNC = params.has("sync");
const DEBUG = SYNC || params.has("debug");

const LEAD_IN = 3;          // seconds of countdown before the first move
const JUDGE_TAIL = 0.3;     // keep collecting a step's poses this long after it ends (players lag)
const STAR_LEVELS = [0.25, 0.45, 0.6, 0.75, 0.9]; // fraction of max score for 1..5 stars

const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } },
};

const els = {
  body: document.body, songList: $("song-list"), status: $("select-status"), danceBtn: $("dance-btn"),
  portal: $("portal"), portalStage: $("portal-stage"), portalCoach: $("portal-coach"), portalLock: $("portal-lock"),
  selBest: $("sel-best"), selDiff: $("sel-diff"), preview: $("preview"),
  stage: $("stage"), stageImg: $("stage-img"), snow: $("snow"), bokeh: $("bokeh"),
  coach: $("coach-canvas"), moveName: $("move-name"), cam: $("cam-canvas"), camNote: $("cam-note"),
  video: $("cam"), audio: $("song"), pictoNow: $("picto-now"), track: $("track-canvas"), feedback: $("feedback"), rating: $("rating"),
  ring: $("rating-ring"), combo: $("combo"), goBanner: $("go-banner"),
  score: $("score"), meterFill: $("meter-fill"), meterStars: $("meter-stars"), countdown: $("countdown"),
  progress: $("progress-fill"), pause: $("pause-screen"), debug: $("debug"),
};
els.debug.hidden = !DEBUG;

// ---------------------------------------------------------------- screens

function show(screen) {
  els.body.dataset.screen = screen;
  els.debug.hidden = !DEBUG || screen !== "game";
  if (screen === "select") startPreview(); else stopPreview();
  if (screen !== "game") requestAnimationFrame(ambient);
  const first = { title: "title-btn", select: "dance-btn", results: "again-btn" }[screen];
  if (first) $(first).focus({ preventScroll: true });
}

function setColors(song) {
  els.body.style.setProperty("--c1", song.colors[0]);
  els.body.style.setProperty("--c2", song.colors[1]);
}

// ---------------------------------------------------------------- song select

let songIndex = 0;     // index into the current section's list
let section = "main";  // "main" or "scratched" (my own freestyle choreographies)
let lastSong = null;   // what "Dance again" replays

// placeholder row while a section has no songs yet
const SOON = { id: "soon", title: "Coming soon", artist: "My own choreography", year: "", difficulty: 1,
  colors: ["#ff4fa3", "#ffd84a"], ready: false, placeholder: true };

function sectionSongs() {
  const list = SONGS.filter(s => (s.section || "main") === section);
  return list.length ? list : [SOON];
}
const currentSong = () => sectionSongs()[Math.min(songIndex, sectionSongs().length - 1)];

function setSection(name) {
  if (name === section) return;
  section = name;
  songIndex = 0;
  const scratched = section === "scratched";
  els.body.classList.toggle("scratched", scratched);
  $("section-tag").textContent = scratched ? "Scratched Record" : "Main Stage";
  $("record-title").textContent = scratched ? "Main Stage" : "Scratched Record";
  $("record-sub").textContent = scratched ? "Back to all songs" : "My own choreography";
  $("record-btn").setAttribute("aria-pressed", String(scratched));
  Sfx.select();
  renderSelect();
  startPreview();
  els.danceBtn.focus({ preventScroll: true }); // so Enter dances (not toggles the section again)
}
const ROW = 64; // px between list rows
const LOCK_ICON = '<svg viewBox="0 0 24 28" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M6 12V8a6 6 0 0 1 12 0v4"/><rect x="3" y="12" width="18" height="14" rx="3" fill="currentColor"/></svg>';

function bestScore(song) { return parseInt(store.get("gm-best-" + song.id) || "0", 10); }

function renderSelect() {
  els.songList.innerHTML = "";
  sectionSongs().forEach((s, i) => {
    const li = document.createElement("li");
    li.className = s.ready ? "" : s.placeholder ? "placeholder" : "locked";
    li.innerHTML = '<span class="title"></span><span class="artist"></span>';
    li.querySelector(".title").textContent = s.title;
    if (s.lockNote) li.querySelector(".title").dataset.lock = s.lockNote;
    li.querySelector(".artist").textContent = [s.artist, s.year].filter(Boolean).join(" · ");
    li.addEventListener("click", () => { Sfx.unlock(); if (i === songIndex) startSelected(); else selectSong(i); });
    els.songList.appendChild(li);
  });
  updateSelect();
}

function updateSelect() {
  const song = currentSong();
  [...els.songList.children].forEach((li, i) => {
    const d = i - songIndex;
    li.classList.toggle("selected", d === 0);
    li.style.transform = `translateY(${d * ROW}px)`;
    li.style.opacity = d === 0 ? 1 : Math.max(0.12, 0.62 - Math.abs(d) * 0.16);
  });
  setColors(song);
  els.portalStage.style.backgroundImage = song.stageImage ? `url("${song.stageImage}")` : "none";
  els.portalLock.hidden = song.ready;
  els.portalLock.textContent = song.lockNote || "Coming soon";
  if (song.lockNote) els.portalLock.insertAdjacentHTML("afterbegin", LOCK_ICON);
  els.portalLock.classList.toggle("note", !!song.lockNote);
  els.selDiff.innerHTML = `Difficulty <b>${"●".repeat(song.difficulty)}${"○".repeat(3 - song.difficulty)}</b>`;
  const best = bestScore(song);
  const stars = STAR_LEVELS.filter(l => best / 10000 >= l).length;
  els.selBest.innerHTML = best
    ? `<b>Your best</b>${best.toLocaleString()}<br><span class="stars">${"★".repeat(stars)}${"☆".repeat(5 - stars)}</span>`
    : song.placeholder ? "<b>Scratched Record</b>Freestyle levels from my own dancing, coming soon"
    : song.lockNote ? `<b>Locked</b>${song.lockNote}`
    : `<b>${song.ready ? "New song" : "Coming soon"}</b>${song.ready ? "No score yet" : ""}`;
  els.danceBtn.disabled = !song.ready;
  setStatus("");
}

function selectSong(i) {
  const n = sectionSongs().length;
  const next = (i + n) % n;
  if (next === songIndex) return;
  songIndex = next;
  Sfx.move();
  updateSelect();
  startPreview();
}

function setStatus(text, error = false) {
  els.status.textContent = text;
  els.status.classList.toggle("error", error);
}

// Song preview in the portal: a slice of the song with the coach dancing along.
const PREVIEW_LEN = 20;
const preview = { song: null, data: null, since: 0, token: 0 };

async function startPreview() {
  const song = currentSong();
  const token = ++preview.token;
  els.preview.pause();
  if (preview.data && preview.data.previewCoach) preview.data.previewCoach.pause();
  preview.song = song;
  preview.data = null;
  if (!song.ready) return;
  try {
    const data = await loadSong(song);
    if (token !== preview.token) return;
    preview.data = data;
    preview.since = performance.now();
    if (data.hasAudio) {
      els.preview.src = song.audio;
      els.preview.currentTime = previewStart(song, data) + song.audioOffset;
      els.preview.volume = 0;
      els.preview.play().catch(() => {});
    }
  } catch (e) { /* the Dance button will report it */ }
}

function stopPreview() {
  preview.token++;
  if (preview.data && preview.data.previewCoach) preview.data.previewCoach.pause();
  preview.data = null;
  els.preview.pause();
}

function previewStart(song, data) {
  const s = song.preview ?? data.choreo.start;
  return Math.max(data.choreo.start, Math.min(s, data.choreo.end - PREVIEW_LEN));
}

// routine time the portal coach shows, following the preview audio when it plays
function previewTime() {
  const { song, data } = preview;
  const t0 = previewStart(song, data);
  if (data.hasAudio && !els.preview.paused) {
    let t = els.preview.currentTime - song.audioOffset;
    if (t > t0 + PREVIEW_LEN) { els.preview.currentTime = t0 + song.audioOffset; t = t0; }
    const into = t - t0;
    els.preview.volume = Math.max(0, Math.min(0.7, into / 1.2, (PREVIEW_LEN - into) / 1.5));
    return t;
  }
  return t0 + (((performance.now() - preview.since) / 1000) % PREVIEW_LEN);
}

function drawPortal() {
  const ctx = fitCanvas(els.portalCoach);
  const { width: W, height: H } = els.portalCoach;
  ctx.clearRect(0, 0, W, H);
  if (!preview.data) return;
  const { ref, previewCoach } = preview.data;
  const t = previewTime();
  const s = H * 0.78, ox = (W - ref.aspect * s) / 2, oy = H * 0.14;
  if (previewCoach) {
    previewCoach.sync(t, true);
    if (previewCoach.draw(ctx, ox, oy, s)) return;
  }
  const kp = Scoring.frameAt(ref, t);
  drawFigure(ctx, kp, (x, y) => [ox + x * s, oy + y * s], s * 0.05, coachColors(preview.song), s * 0.05);
}

// ---------------------------------------------------------------- menu backdrop

const bokeh = Array.from({ length: 46 }, () => ({
  x: Math.random(), y: Math.random(), r: 0.004 + Math.random() ** 2.5 * 0.05,
  vx: (Math.random() - 0.5) * 0.004, vy: -0.002 - Math.random() * 0.006,
  hue: [275, 290, 310, 200][Math.floor(Math.random() * 4)], a: 0.05 + Math.random() * 0.22, ph: Math.random() * 6.3,
}));
let ambientLast = 0, ambientOn = false;

// runs while a menu screen is showing: bokeh, plus the portal on song select
function ambient(now) {
  if (els.body.dataset.screen === "game") { ambientOn = false; return; }
  if (ambientOn && now !== undefined && ambientLast === now) return;
  ambientOn = true;
  const dt = Math.min(0.05, (now - ambientLast) / 1000 || 0);
  ambientLast = now;
  const ctx = fitCanvas(els.bokeh);
  const { width: W, height: H } = els.bokeh;
  const m = Math.max(W, H);
  ctx.clearRect(0, 0, W, H);
  ctx.globalCompositeOperation = "lighter";
  for (const b of bokeh) {
    b.x += b.vx * dt; b.y += b.vy * dt;
    if (b.y < -0.1) { b.y = 1.1; b.x = Math.random(); }
    if (b.x < -0.1) b.x = 1.1; else if (b.x > 1.1) b.x = -0.1;
    const r = b.r * m, a = b.a * (0.75 + 0.25 * Math.sin(now / 900 + b.ph));
    const g = ctx.createRadialGradient(b.x * W, b.y * H, 0, b.x * W, b.y * H, r);
    g.addColorStop(0, `hsla(${b.hue}, 90%, 80%, ${a})`);
    g.addColorStop(0.7, `hsla(${b.hue}, 90%, 70%, ${a * 0.6})`);
    g.addColorStop(1, `hsla(${b.hue}, 90%, 60%, 0)`);
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(b.x * W, b.y * H, r, 0, Math.PI * 2); ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over";
  if (els.body.dataset.screen === "select") drawPortal();
  requestAnimationFrame(ambient);
}

// ---------------------------------------------------------------- dance backdrop: snow

let flakes = [];
function resetSnow() {
  flakes = Array.from({ length: 160 }, () => ({
    x: Math.random(), y: Math.random(), z: 0.3 + Math.random() * 0.7, ph: Math.random() * 6.3,
  }));
}

function drawSnow(dt, t) {
  const ctx = fitCanvas(els.snow);
  const { width: W, height: H } = els.snow;
  ctx.clearRect(0, 0, W, H);
  if (!G.song.snow) return;
  const unit = H / 900;
  ctx.fillStyle = "#fff";
  for (const f of flakes) {
    f.y += dt * 0.05 * (0.4 + f.z);
    f.x += dt * 0.012 * Math.sin(t * 0.8 + f.ph) * f.z;
    if (f.y > 1.02) { f.y = -0.02; f.x = Math.random(); }
    if (f.x < -0.02) f.x = 1.02; else if (f.x > 1.02) f.x = -0.02;
    ctx.globalAlpha = 0.35 + f.z * 0.55;
    ctx.beginPath();
    ctx.arc(f.x * W, f.y * H, (0.8 + f.z * 2.6) * unit, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}

// ---------------------------------------------------------------- loading

const loaded = {}; // song id -> { ref, choreo, steps, keyPoses, hasAudio }

// Neon coach video (songs/<id>/coach.webm + coach.json, made by tools/make_neon.py). Its frame
// covers the reference skeleton's box plus `pad` on each side, so it draws exactly where the
// skeleton would. Kept at routine time by seeking when it drifts.
class CoachVideo {
  constructor(src, meta) {
    this.meta = meta;
    this.v = Object.assign(document.createElement("video"), { src, muted: true, playsInline: true, preload: "auto" });
  }
  get duration() { return this.meta.frames / this.meta.fps; }
  sync(t, playing) {
    const { v, meta } = this;
    const inside = t >= meta.start && t < meta.start + this.duration;
    const vt = Math.max(0, Math.min(this.duration - 0.05, t - meta.start));
    if (playing && inside) { if (v.paused) v.play().catch(() => {}); }
    else if (!v.paused) v.pause();
    if (!v.seeking && Math.abs(v.currentTime - vt) > (playing && inside ? 0.15 : 0.04)) v.currentTime = vt;
  }
  pause() { this.v.pause(); }
  // ox, oy, s: where the reference box (x 0..aspect, y 0..1) goes on the canvas, in px
  draw(ctx, ox, oy, s) {
    const { v, meta } = this;
    if (v.readyState < 2) return false;
    const h = (1 + 2 * meta.pad) * s, w = (meta.width / meta.height) * h;
    ctx.drawImage(v, ox + (meta.aspect * s) / 2 - w / 2, oy - meta.pad * s, w, h);
    return true;
  }
}

async function loadCoachVideo(song) {
  try {
    const r = await fetch(`songs/${song.id}/coach.json`);
    if (!r.ok) return null;
    const meta = await r.json();
    return () => new CoachVideo(`songs/${song.id}/coach.webm`, meta);
  } catch { return null; }
}

async function loadSong(song) {
  if (loaded[song.id]) return loaded[song.id];
  const [ref, choreo] = await Promise.all([
    fetch(song.reference).then(r => { if (!r.ok) throw new Error("reference.json missing"); return r.json(); }),
    fetch(song.choreo).then(r => { if (!r.ok) throw new Error("choreo.json missing"); return r.json(); }),
  ]);
  Scoring.prepare(ref);
  const beat = 60 / song.bpm;
  const steps = Scoring.buildSteps(choreo, 2 * beat);
  const keyPoses = choreo.moves.map(m => Scoring.keyPose(ref, m.start, m.end));
  let pictoSpec = null;
  try { const r = await fetch(song.pictos); if (r.ok) pictoSpec = await r.json(); } catch { /* use key poses */ }
  const pictoItems = Picto.plan(ref, choreo, beat, pictoSpec, mi => keyPoses[mi]);
  let hasAudio = false;
  try { hasAudio = (await fetch(song.audio, { method: "HEAD" })).ok; } catch { /* no audio */ }
  const makeCoach = await loadCoachVideo(song);
  const coach = makeCoach && makeCoach();          // the dance
  const previewCoach = makeCoach && makeCoach();   // the song-select portal
  return (loaded[song.id] = { ref, choreo, steps, keyPoses, pictoItems, hasAudio, coach, previewCoach });
}

const tracker = { stream: null, detector: null };

async function initTracking() {
  if (DEMO) return;
  if (!tracker.stream) {
    setStatus("Starting camera…");
    tracker.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" }, audio: false,
    });
    els.video.srcObject = tracker.stream;
    await els.video.play();
  }
  if (!tracker.detector) {
    setStatus("Loading the pose tracker…");
    await tf.setBackend("webgl");
    await tf.ready();
    tracker.detector = await poseDetection.createDetector(poseDetection.SupportedModels.MoveNet, {
      modelType: poseDetection.movenet.modelType.SINGLEPOSE_LIGHTNING,
    });
  }
}

async function startSelected() {
  const song = currentSong();
  if (!song.ready || els.danceBtn.dataset.busy) return;
  els.danceBtn.dataset.busy = "1";
  try {
    setStatus("Loading routine…");
    const data = await loadSong(song);
    try {
      await initTracking();
    } catch (e) {
      const why = e.name === "NotAllowedError" ? "Camera access was blocked. Allow it in the address bar and try again."
        : e.name === "NotFoundError" ? "No camera found."
        : location.protocol === "file:" ? "Open the game through a local server (see README), not as a file."
        : "Couldn't start the camera or pose tracker: " + e.message;
      setStatus(why + "  (Add ?demo to the URL to try without a camera.)", true);
      return;
    }
    setStatus("");
    startGame(song, data);
  } catch (e) {
    setStatus("Couldn't load this song: " + e.message, true);
  } finally {
    delete els.danceBtn.dataset.busy;
  }
}

// ---------------------------------------------------------------- clock

// Game time is "routine time" (see songs.js). It runs from performance.now(); when the
// song is playing, the audio becomes the master and the clock follows it.
const clock = {
  base: 0, since: 0, running: false,
  now() { return this.running ? this.base + (performance.now() - this.since) / 1000 : this.base; },
  set(t) { this.base = t; this.since = performance.now(); },
  start() { this.since = performance.now(); this.running = true; },
  stop() { this.base = this.now(); this.running = false; },
};

// ---------------------------------------------------------------- game state

let G = null;

function audioOffset(song) {
  const saved = SYNC ? store.get("gm-offset-" + song.id) : null;
  return saved !== null ? parseFloat(saved) : song.audioOffset;
}

function startGame(song, data) {
  stopGame();
  lastSong = song;
  setColors(song);
  G = {
    song, ...data,
    offset: audioOffset(song),
    stepIdx: 0, samples: [], points: 0, maxPoints: data.steps.length * 100,
    combo: 0, bestCombo: 0, counts: {}, live: null, lastPose: null,
    tracking: false, raf: 0, finished: false, fps: 0,
  };
  for (const g of Scoring.GRADES) G.counts[g.name] = 0;

  $("game-title").textContent = song.title;
  $("game-artist").textContent = song.artist;
  els.score.textContent = "0";
  els.meterFill.style.width = "0%";
  els.meterStars.innerHTML = STAR_LEVELS.map(l => `<i style="left:${l * 100}%">★</i>`).join("");
  els.combo.textContent = "";
  els.camNote.textContent = DEMO ? "Demo: simulated player" : "";
  els.rating.removeAttribute("data-grade");
  els.feedback.textContent = "";
  els.countdown.textContent = "";
  els.stageImg.style.backgroundImage = song.stageImage ? `url("${song.stageImage}")` : "none";
  els.stage.classList.toggle("no-art", !song.stageImage);
  resetSnow();
  G.lastCount = null;
  G.lastFrame = performance.now();
  buildPictos();

  els.audio.pause();
  if (G.hasAudio) { els.audio.src = song.audio; els.audio.load(); } else els.audio.removeAttribute("src");

  show("game");
  els.pause.hidden = true;
  clock.set(G.choreo.start - LEAD_IN);
  clock.start();
  G.tracking = true;
  trackLoop(G);
  G.raf = requestAnimationFrame(frame);
}

function stopGame() {
  if (!G) return;
  G.tracking = false;
  cancelAnimationFrame(G.raf);
  clock.stop();
  els.audio.pause();
  if (G.coach) G.coach.pause();
  G = null;
}

function setPaused(p) {
  if (!G || G.finished) return;
  els.pause.hidden = !p;
  if (p) { clock.stop(); els.audio.pause(); if (G.coach) G.coach.pause(); $("resume-btn").focus(); }
  else clock.start();
}
const isPaused = () => !els.pause.hidden;

// ---------------------------------------------------------------- pose tracking

async function trackLoop(g) {
  let last = performance.now();
  while (g.tracking) {
    await new Promise(r => requestAnimationFrame(r));
    if (!g.tracking || isPaused()) continue;
    const t = clock.now();
    let kp = null;
    if (DEMO) {
      kp = demoPose(g, t);
    } else if (els.video.readyState >= 2) {
      try {
        const poses = await tracker.detector.estimatePoses(els.video);
        if (poses[0]) {
          const raw = poses[0].keypoints.map(k => [k.x, k.y, k.score]);
          kp = Scoring.mirror(raw, els.video.videoWidth); // mirror view, like the coach
        }
      } catch (e) { console.warn(e); }
    }
    const now = performance.now();
    g.fps = g.fps * 0.9 + (1000 / Math.max(1, now - last)) * 0.1;
    last = now;
    if (!g.tracking) break;
    g.lastPose = kp;
    g.live = kp ? Scoring.liveMatch(g.ref, kp, t) : null;
    if (kp) {
      g.samples.push({ t, kp });
      while (g.samples.length && g.samples[0].t < t - 4) g.samples.shift();
    }
  }
}

// Simulated player for ?demo: the reference a little late, with wobble, in camera pixels.
function demoPose(g, t) {
  const kp = Scoring.frameAt(g.ref, t - 0.25);
  const s = 480 * 0.95, ox = (640 - g.ref.aspect * s) / 2, oy = 480 * 0.03;
  const w = Math.sin(t * 1.7) * 6;
  return kp.map(([x, y, c], i) => [ox + x * s + w + Math.sin(t * 9 + i) * 5, oy + y * s + Math.cos(t * 7 + i) * 5, c]);
}

// ---------------------------------------------------------------- judging

function judge(step) {
  const samples = G.samples.filter(s => s.t >= step.start && s.t <= step.end + JUDGE_TAIL);
  const value = Scoring.judgeStep(G.ref, samples);
  const grade = Scoring.grade(value);
  G.counts[grade.name]++;
  G.points += grade.points;
  if (grade.points >= 75) { G.combo++; G.bestCombo = Math.max(G.bestCombo, G.combo); } else G.combo = 0;
  G.lastJudged = value;

  els.feedback.textContent = grade.name === "Perfect" ? "Perfect!" : grade.name;
  els.rating.dataset.grade = grade.name;
  for (const el of [els.feedback, els.ring]) {
    el.classList.remove("show");
    void el.offsetWidth; // restart the animation
    el.classList.add("show");
  }
  // no rating chime: it played over the music on the beat and made the timing sound off
  els.combo.textContent = G.combo >= 3 ? `${G.combo}× combo` : "";

  const frac = G.points / G.maxPoints;
  els.score.textContent = Math.round(frac * 10000).toLocaleString();
  els.meterFill.style.width = Math.min(100, frac * 100) + "%";
  [...els.meterStars.children].forEach((star, i) => star.classList.toggle("lit", frac >= STAR_LEVELS[i]));
}

// ---------------------------------------------------------------- drawing

const BONES = { // [from, to] grouped so each side gets its own colour
  left: [[5, 7], [7, 9], [11, 13], [13, 15]],
  right: [[6, 8], [8, 10], [12, 14], [14, 16]],
};

function fitCanvas(c) {
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const w = Math.round(c.clientWidth * dpr), h = Math.round(c.clientHeight * dpr);
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  return c.getContext("2d");
}

// Draw a pictogram-style figure. kp in any units; map(x, y) -> canvas point; size = limb thickness.
function drawFigure(ctx, kp, map, size, colors, glow = 0) {
  const P = kp.map(([x, y]) => map(x, y));
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (colors.halo) {
    // neon outline: the whole silhouette, wider, blurred, behind the figure
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = colors.halo;
    ctx.shadowColor = colors.halo;
    ctx.shadowBlur = glow || size;
    ctx.lineWidth = size * 1.9;
    ctx.beginPath();
    for (const [a, b] of [...BONES.left, ...BONES.right]) { ctx.moveTo(P[a][0], P[a][1]); ctx.lineTo(P[b][0], P[b][1]); }
    [P[5], P[6], P[12], P[11], P[5]].forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    ctx.stroke();
    ctx.restore();
  }
  if (glow) { ctx.shadowColor = colors.left; ctx.shadowBlur = glow; }

  // torso
  const torso = [P[5], P[6], P[12], P[11]];
  ctx.fillStyle = colors.body;
  ctx.strokeStyle = colors.body;
  ctx.lineWidth = size;
  ctx.beginPath();
  torso.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // limbs: outline first, then colour
  for (const side of ["left", "right"]) {
    for (const pass of [0, 1]) {
      ctx.strokeStyle = pass ? colors[side] : colors.outline;
      ctx.lineWidth = pass ? size : size * 1.35;
      ctx.beginPath();
      for (const [a, b] of BONES[side]) { ctx.moveTo(P[a][0], P[a][1]); ctx.lineTo(P[b][0], P[b][1]); }
      ctx.stroke();
    }
  }

  // head: between the face points, sized from the shoulders
  const face = [0, 1, 2, 3, 4].filter(i => kp[i][2] >= 0.2);
  const hx = face.length ? face.reduce((s, i) => s + P[i][0], 0) / face.length : (P[5][0] + P[6][0]) / 2;
  const hy = face.length ? face.reduce((s, i) => s + P[i][1], 0) / face.length : (P[5][1] + P[6][1]) / 2 - size * 2;
  const sw = Math.hypot(P[5][0] - P[6][0], P[5][1] - P[6][1]);
  const r = Math.max(size * 1.1, Math.min(sw * 0.42, size * 2.6));
  ctx.fillStyle = colors.body;
  ctx.strokeStyle = colors.outline;
  ctx.lineWidth = size * 0.3;
  ctx.beginPath();
  ctx.arc(hx, hy, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function coachColors(song = G.song) {
  return { left: song.colors[0], right: song.colors[1], body: "#ffffff", outline: "rgba(20,5,50,0.9)", halo: "rgba(255,255,255,0.9)" };
}

function drawCoach(t) {
  const ctx = fitCanvas(els.coach);
  const { width: W, height: H } = els.coach;
  ctx.clearRect(0, 0, W, H);
  const s = H * 0.9, ox = (W - G.ref.aspect * s) / 2, oy = H * (0.05 + (G.song.coachY || 0));
  if (G.coach) {
    G.coach.sync(t, clock.running && !isPaused());
    if (G.coach.draw(ctx, ox, oy, s)) return;
  }
  const tt = Math.max(G.ref.start, Math.min(G.ref.end, Math.max(t, G.choreo.start)));
  const kp = Scoring.frameAt(G.ref, tt);
  drawFigure(ctx, kp, (x, y) => [ox + x * s, oy + y * s], s * 0.05, coachColors(), s * 0.05);
}

function matchColor(v) {
  if (v === null || v === undefined) return "#888";
  const g = Scoring.grade(v).name;
  return { Perfect: "#3dffb0", Great: "#7cd6ff", Good: "#ffe066", OK: "#ffa24d", Miss: "#ff5b6e" }[g];
}

function drawPlayer() {
  const ctx = els.cam.getContext("2d");
  const W = els.cam.width, H = els.cam.height;
  ctx.fillStyle = "#0c0820";
  ctx.fillRect(0, 0, W, H);
  if (!DEMO && els.video.readyState >= 2) {
    // mirror the camera image so it moves like a mirror (and like the coach)
    const vw = els.video.videoWidth, vh = els.video.videoHeight, sc = Math.max(W / vw, H / vh);
    ctx.save();
    ctx.translate(W, 0);
    ctx.scale(-1, 1);
    ctx.globalAlpha = 0.85;
    ctx.drawImage(els.video, (W - vw * sc) / 2, (H - vh * sc) / 2, vw * sc, vh * sc);
    ctx.restore();
  }
  const kp = G.lastPose;
  if (kp) {
    const vw = DEMO ? 640 : els.video.videoWidth, vh = DEMO ? 480 : els.video.videoHeight;
    const sc = Math.max(W / vw, H / vh), ox = (W - vw * sc) / 2, oy = (H - vh * sc) / 2;
    const c = matchColor(G.live);
    drawFigure(ctx, kp.map(p => [p[0], p[1], p[2]]), (x, y) => [ox + x * sc, oy + y * sc], 10,
      { left: c, right: c, body: "rgba(255,255,255,0.85)", outline: "rgba(0,0,0,0.6)" });
    if (!DEMO) els.camNote.textContent = "";
  } else if (!DEMO) {
    els.camNote.textContent = "Step back so your whole body is in view";
  }
  els.cam.parentElement.classList.toggle("matched", !!kp);
  els.cam.parentElement.style.setProperty("--match", kp ? matchColor(G.live) : "#fff");
}

// Pictograms: hand-posed key poses (pictos.js), one per stretch of the same pose.
// A pair (two poses alternating every beat) is drawn as two smaller figures side by side.
function drawPicto(canvas, item, song) {
  const ctx = canvas.getContext("2d");
  const size = canvas.width;
  const figs = item.pair ? [[item, size * 0.29, 0.6], [item.pair, size * 0.71, 0.6]] : [[item, size / 2, 1]];
  for (const [fig, cx, scale] of figs) {
    const kp = fig.kp;
    const body = kp.filter((_, j) => j >= 5);
    const xs = body.map(p => p[0]), ys = body.map(p => p[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys) - 0.12, maxY = Math.max(...ys);
    // same scale for every pose so a squat looks lower than a stand; feet on a shared floor
    const sc = (size * 0.72 * scale) / 0.85;
    const ox = cx - ((minX + maxX) / 2) * sc, oy = size * 0.86 - maxY * sc;
    const map = (x, y) => [ox + x * sc, oy + y * sc];
    const col = song.colors[1];
    drawFigure(ctx, kp, map, sc * 0.055, { left: col, right: col, body: col, outline: "rgba(0,20,40,0.75)", halo: "rgba(255,255,255,0.9)" }, sc * 0.06);
    Picto.drawFx(ctx, fig.fx, i => map(kp[i][0], kp[i][1]), sc, { fx: song.colors[0], shake: "#ffd84a" });
  }
}

function buildPictos() {
  G.pictoShown = null;
  // when (in routine time) each move's key pose happens: the frozen figure in the waiting slot
  G.keyTimes = G.keyPoses.map((kp, i) => {
    const f = G.ref.frames.indexOf(kp);
    return f >= 0 ? G.ref.start + f / G.ref.fps : G.choreo.moves[i].start;
  });
  G.minGap = G.keyTimes.reduce((g, k, i, a) => (i ? Math.min(g, k - a[i - 1]) : g), Infinity);
  // the dancer's typical height (nose to ankles) and hip height, to size the track's stick men
  const med = a => a.sort((x, y) => x - y)[a.length >> 1];
  const fr = G.ref.frames;
  G.bodyH = med(fr.map(k => (k[15][1] + k[16][1]) / 2 - k[0][1])) || 0.7;
  G.hipToFeet = med(fr.map(k => (k[15][1] + k[16][1]) / 2 - (k[11][1] + k[12][1]) / 2)) || 0.35;
}

// bottom left: the current move's pictogram (or the first one, dimmed, before the dance starts)
function updatePictoNow(t) {
  const items = G.pictoItems;
  let item = items.find(m => t >= m.start && t < m.end);
  if (!item) item = items.find(m => m.start > t) || items[items.length - 1];
  if (item === G.pictoShown) return;
  G.pictoShown = item;
  const c = els.pictoNow, ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);
  if (item) drawPicto(c, item, G.song);
  c.style.opacity = t < item.start ? 0.55 : 1;
}

// The dance track: one little stick man per upcoming move, all dancing in sync with the coach
// (the motion capture at the current moment) and sliding right to left. Each is placed by its
// move's key-pose time, so it reaches the waiting slot exactly when the dancer hits that pose,
// landing on the darker frozen figure there, which shows that key pose.
const TRACK_LIT = 0.35;   // seconds the slot glows after a move begins
function drawTrack(t) {
  const c = els.track, ctx = fitCanvas(c);
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const moves = G.choreo.moves, ref = G.ref;
  const fig = H * 0.7;                           // typical figure height, nose to ankles
  const sc = fig / G.bodyH;                      // canvas px per reference unit
  const slotX = H * 0.62;                        // centre of the waiting slot
  const figW = fig * 0.6;
  // slow, but the two closest moves never overlap
  const perSec = Math.max(W * 0.09, (figW * 1.1) / Math.max(G.minGap, 0.3));
  const size = fig * 0.06;
  const hipY = H * 0.86 - G.hipToFeet * sc;      // hips here = feet on the track's floor
  const place = kp => {                          // centre each figure on its hips
    const hx = (kp[11][0] + kp[12][0]) / 2, hy = (kp[11][1] + kp[12][1]) / 2;
    return (x0) => (x, y) => [x0 + (x - hx) * sc, hipY + (y - hy) * sc];
  };

  // waiting slot: a soft glow, brighter as a stick man arrives
  const keys = G.keyTimes;
  const nextIdx = keys.findIndex(k => k > t);
  const lastHit = keys.reduce((h, k) => (k <= t ? k : h), -Infinity);
  const arriving = nextIdx >= 0 ? Math.max(0, 1 - (keys[nextIdx] - t) / 0.4) : 0;
  const lit = Math.max(arriving, t - lastHit < TRACK_LIT ? 1 - (t - lastHit) / TRACK_LIT : 0);
  const slotGrad = ctx.createRadialGradient(slotX, H / 2, 0, slotX, H / 2, H * 0.6);
  slotGrad.addColorStop(0, `rgba(255,255,255,${0.1 + lit * 0.35})`);
  slotGrad.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = slotGrad;
  ctx.fillRect(slotX - H * 0.6, 0, H * 1.2, H);

  // frozen next move, darker than the dancers
  if (nextIdx >= 0) {
    const kp = G.keyPoses[nextIdx];
    drawFigure(ctx, kp, place(kp)(slotX), size,
      { left: "#3a3166", right: "#3a3166", body: "#4a4180", outline: "rgba(255,255,255,0.55)" });
  }

  // dancers, all in the same pose (the coach's, right now); far ones first so near ones draw on top
  const dancer = coachColors();
  const kp = Scoring.frameAt(ref, Math.max(ref.start, Math.min(t, G.choreo.end)));
  for (let i = moves.length - 1; i >= 0; i--) {
    const x = slotX + (keys[i] - t) * perSec;
    if (keys[i] <= t || x > W + figW) continue;
    const near = Math.max(0, 1 - (x - slotX) / (figW * 1.2));     // light up as it reaches the slot
    ctx.globalAlpha = 0.75 + near * 0.25;
    drawFigure(ctx, kp, place(kp)(x), size, near > 0.6 ? { ...dancer, halo: "rgba(255,255,255,0.9)" } : dancer, near * size * 2);
    ctx.globalAlpha = 1;
  }
}

// ---------------------------------------------------------------- main loop

function frame() {
  if (!G) return;
  G.raf = requestAnimationFrame(frame);
  if (isPaused()) return;

  // audio: start it when its time comes, then let it drive the clock
  if (G.hasAudio) {
    const at = clock.now() + G.offset;
    if (els.audio.paused) {
      if (at >= 0 && (!els.audio.duration || at < els.audio.duration)) {
        els.audio.currentTime = at;
        els.audio.play().catch(() => {});
      }
    } else if (!els.audio.seeking) {
      const t = els.audio.currentTime - G.offset;
      if (Math.abs(t - clock.now()) > 0.05) clock.set(t);
    }
  }
  const t = clock.now();
  const { choreo } = G;

  // beat pulse for the backdrop
  const beat = ((t - choreo.start) * G.song.bpm) / 60;
  const phase = beat - Math.floor(beat);
  els.body.style.setProperty("--pulse", t >= choreo.start - LEAD_IN ? Math.max(0, 1 - phase * 3).toFixed(3) : 0);

  // countdown: 3, 2, 1, then the banner
  const toGo = choreo.start - t;
  const count = toGo > 0 && toGo <= LEAD_IN ? Math.ceil(toGo) : toGo <= 0 && toGo > -1.4 ? 0 : null;
  if (count !== G.lastCount) {
    if (count > 0) { els.countdown.innerHTML = `<span>${count}</span>`; Sfx.count(); }
    else els.countdown.textContent = "";
    if (count === 0) { els.goBanner.classList.remove("show"); void els.goBanner.offsetWidth; els.goBanner.classList.add("show"); Sfx.go(); }
    G.lastCount = count;
  }

  const mi = choreo.moves.findIndex(m => t >= m.start && t < m.end);
  // move name above the pictogram; before the dance starts, the first move dimmed
  const shown = mi >= 0 ? choreo.moves[mi] : choreo.moves.find(m => m.start > t);
  const label = shown ? shown.name + (mi < 0 ? "|soon" : "") : "";
  if (label !== G.moveLabel) {
    G.moveLabel = label;
    els.moveName.textContent = shown ? shown.name : "";
    els.moveName.classList.toggle("upcoming", mi < 0);
  }

  const nowMs = performance.now();
  drawSnow(Math.min(0.05, (nowMs - G.lastFrame) / 1000), nowMs / 1000);
  G.lastFrame = nowMs;

  drawCoach(t);
  drawPlayer();
  updatePictoNow(t);
  drawTrack(t);

  // judge every step whose collection window has closed
  while (G.stepIdx < G.steps.length && t >= G.steps[G.stepIdx].end + JUDGE_TAIL) judge(G.steps[G.stepIdx++]);

  els.progress.style.width = Math.max(0, Math.min(100, ((t - choreo.start) / (choreo.end - choreo.start)) * 100)) + "%";

  if (DEBUG) {
    els.debug.textContent =
      `routine t   ${t.toFixed(2)}\n` +
      `audio       ${G.hasAudio ? (t + G.offset).toFixed(2) + "  offset " + G.offset.toFixed(2) : "none (silent)"}\n` +
      `tracker     ${G.fps.toFixed(0)} fps${G.lastPose ? "" : "  (no person)"}\n` +
      `live match  ${G.live === null ? "-" : G.live.toFixed(2)}\n` +
      `last step   ${G.lastJudged == null ? "-" : G.lastJudged.toFixed(2)}\n` +
      `step        ${G.stepIdx}/${G.steps.length}` +
      (SYNC ? `\n\n←/→ nudge offset 0.05s (Shift: 1s)\nthen set audioOffset: ${G.offset.toFixed(2)}\nin songs.js` : "");
  }

  if (t > choreo.end + JUDGE_TAIL + 1) finish();
}

// ---------------------------------------------------------------- results

function finish() {
  const g = G;
  g.finished = true;
  stopGame();
  const frac = g.points / g.maxPoints;
  const score = Math.round(frac * 10000);
  const stars = STAR_LEVELS.filter(l => frac >= l).length;
  $("results-song").textContent = `${g.song.title} · ${g.song.artist}`;
  $("results-stars").innerHTML = "<b>" + "★".repeat(stars) + "</b>" + "★".repeat(5 - stars);
  $("results-score").textContent = score.toLocaleString();
  const key = "gm-best-" + g.song.id;
  const best = parseInt(store.get(key) || "0", 10);
  if (score > best) store.set(key, String(score));
  $("results-best").textContent = score > best && best > 0 ? "New best!" : best ? `Best: ${Math.max(best, score).toLocaleString()}` : "";
  $("results-heading").textContent = ["Keep practising", "Nice start", "Good moves", "Great dancing", "Amazing", "Superstar!"][stars];
  $("results-breakdown").innerHTML = Scoring.GRADES.map(gr =>
    `<li><b style="color:var(--${gr.name.toLowerCase()})">${g.counts[gr.name]}</b><span>${gr.name}</span></li>`).join("");
  show("results");
  Sfx.results();
}

// ---------------------------------------------------------------- input

const toSelect = () => { renderSelect(); show("select"); };
$("title-btn").addEventListener("click", () => { Sfx.unlock(); Sfx.select(); toSelect(); });
$("dance-btn").addEventListener("click", () => { Sfx.unlock(); startSelected(); });
$("pause-btn").addEventListener("click", () => { Sfx.back(); setPaused(true); });
$("resume-btn").addEventListener("click", () => { Sfx.tick(); setPaused(false); });
$("restart-btn").addEventListener("click", () => { Sfx.select(); const s = G.song; startGame(s, loaded[s.id]); });
$("quit-btn").addEventListener("click", () => { Sfx.back(); stopGame(); els.pause.hidden = true; toSelect(); });
$("again-btn").addEventListener("click", () => { Sfx.select(); const s = lastSong || currentSong(); startGame(s, loaded[s.id]); });
$("record-btn").addEventListener("click", () => { Sfx.unlock(); setSection(section === "main" ? "scratched" : "main"); });
$("record-btn").addEventListener("pointerenter", () => Sfx.tick());
$("songs-btn").addEventListener("click", () => { Sfx.back(); toSelect(); });
document.addEventListener("pointerdown", () => Sfx.unlock());
document.querySelectorAll("button").forEach(b => b.addEventListener("pointerenter", () => { if (!b.disabled) Sfx.tick(); }));

let wheelAt = 0;
els.songList.addEventListener("wheel", e => {
  e.preventDefault();
  if (performance.now() - wheelAt < 180 || Math.abs(e.deltaY) < 4) return;
  wheelAt = performance.now();
  selectSong(songIndex + Math.sign(e.deltaY));
}, { passive: false });

document.addEventListener("keydown", e => {
  Sfx.unlock();
  const screen = els.body.dataset.screen;
  if (screen === "title" && e.key === "Enter") { e.preventDefault(); $("title-btn").click(); }
  else if (screen === "select") {
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") { e.preventDefault(); selectSong(songIndex - 1); }
    else if (e.key === "ArrowDown" || e.key === "ArrowRight") { e.preventDefault(); selectSong(songIndex + 1); }
    else if (e.key === "Enter" && document.activeElement !== $("record-btn")) { e.preventDefault(); if (currentSong().ready) Sfx.select(); startSelected(); }
    else if (e.key === "s" || e.key === "S") setSection(section === "main" ? "scratched" : "main");
    else if (e.key === "Escape") { Sfx.back(); show("title"); }
  } else if (screen === "game" && G) {
    if (e.key === "Escape" || e.key === " " || e.key === "p") { e.preventDefault(); Sfx.back(); setPaused(!isPaused()); }
    else if (SYNC && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
      const d = (e.key === "ArrowRight" ? 1 : -1) * (e.shiftKey ? 1 : 0.05);
      G.offset = Math.round((G.offset + d) * 100) / 100;
      store.set("gm-offset-" + G.song.id, String(G.offset));
      const at = clock.now() + G.offset;
      if (G.hasAudio && at >= 0) els.audio.currentTime = at;
    }
  }
});

setColors(SONGS[0]);
show("title");
