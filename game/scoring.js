// Pose comparison and grading. No DOM, so it also runs in Node for testing.
//
// Keypoints are MoveNet's 17, as [x, y, score]. Coordinates can be in any units as long
// as x and y use the same scale, because only limb directions are compared. That makes
// the score independent of the player's height, distance from the camera, and position.
//
// How a step is judged: during each step (about two beats) the player's poses are
// collected, then compared with the reference dancer's poses at one shared delay (the
// player is allowed to be up to 0.45 s behind or 0.15 s ahead). The step's score is the
// average match at the best delay, so a lucky single frame doesn't count.
(function (root) {
  // [from, to, weight] for each limb; the 9th entry is the torso (hips -> shoulders).
  const SEGMENTS = [
    [5, 7, 1.3], [7, 9, 1.1],     // left upper arm, forearm
    [6, 8, 1.3], [8, 10, 1.1],    // right upper arm, forearm
    [11, 13, 0.7], [13, 15, 0.5], // left thigh, shin
    [12, 14, 0.7], [14, 16, 0.5], // right thigh, shin
  ];
  const WEIGHTS = SEGMENTS.map(s => s[2]).concat(0.6);
  // Direction of each segment when standing relaxed (y points down the screen).
  const REST = [[0, 1], [0, 1], [0, 1], [0, 1], [0, 1], [0, 1], [0, 1], [0, 1], [0, -1]];

  const TOLERANCE = 45;   // degrees: a limb this far off the reference scores 0
  const REST_WEIGHT = 0.3; // limbs the reference holds at rest count less than moving ones
  const MIN_SCORE = 0.3;   // keypoint confidence needed to use a joint
  const LOOK_BACK = 0.45, LOOK_AHEAD = 0.15;

  // Tuned against the reference: a clean dancer averages ~0.87, a sloppy one ~0.63,
  // someone standing still ~0.44. With the live (Lightning) tracker on her own video
  // most steps land 0.70-0.85. Adjust after playtesting (?debug shows live values).
  const GRADES = [
    { min: 0.77, name: "Perfect", points: 100 },
    { min: 0.65, name: "Great", points: 75 },
    { min: 0.55, name: "Good", points: 50 },
    { min: 0.45, name: "OK", points: 20 },
    { min: -Infinity, name: "Miss", points: 0 },
  ];

  const SWAP = [[1, 2], [3, 4], [5, 6], [7, 8], [9, 10], [11, 12], [13, 14], [15, 16]];

  // Flip a pose left-right (as if seen in a mirror) and swap left/right labels to match.
  function mirror(kp, width) {
    const out = kp.map(([x, y, s]) => [width - x, y, s]);
    for (const [a, b] of SWAP) [out[a], out[b]] = [out[b], out[a]];
    return out;
  }

  function unit(ax, ay, bx, by) {
    const dx = bx - ax, dy = by - ay, n = Math.hypot(dx, dy);
    return n > 1e-6 ? [dx / n, dy / n] : null;
  }

  // Unit direction of every scored segment, or null where a joint isn't visible.
  function directions(kp) {
    const ok = i => kp[i][2] >= MIN_SCORE;
    const out = SEGMENTS.map(([a, b]) => (ok(a) && ok(b) ? unit(kp[a][0], kp[a][1], kp[b][0], kp[b][1]) : null));
    out.push(ok(5) && ok(6) && ok(11) && ok(12)
      ? unit((kp[11][0] + kp[12][0]) / 2, (kp[11][1] + kp[12][1]) / 2, (kp[5][0] + kp[6][0]) / 2, (kp[5][1] + kp[6][1]) / 2)
      : null);
    return out;
  }

  const angle = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1]))) * 180 / Math.PI;

  // Per-segment weights for a reference pose: moving limbs count more than resting ones.
  function refWeights(refDirs) {
    return refDirs.map((d, i) => (d ? WEIGHTS[i] * (REST_WEIGHT + Math.min(angle(d, REST[i]), 90) / 90) : 0));
  }

  // 0..1 match between a player's limb directions and a reference frame; null if the
  // player isn't visible enough to judge (less than half of the weighted body in view).
  function similarity(playerDirs, refDirs, refW) {
    let sum = 0, w = 0, total = 0;
    for (let i = 0; i < refDirs.length; i++) {
      if (!refDirs[i]) continue;
      total += refW[i];
      if (!playerDirs[i]) continue;
      sum += refW[i] * Math.max(0, 1 - angle(playerDirs[i], refDirs[i]) / TOLERANCE);
      w += refW[i];
    }
    return w > 0 && w >= total / 2 ? sum / w : null;
  }

  // Reference track: { fps, start, aspect, frames }.
  function prepare(ref) {
    ref.dirs = ref.frames.map(directions);
    ref.weights = ref.dirs.map(refWeights);
    ref.end = ref.start + (ref.frames.length - 1) / ref.fps;
    return ref;
  }

  const frameIndex = (ref, t) => Math.round((t - ref.start) * ref.fps);

  function frameAt(ref, t) {
    const f = Math.max(0, Math.min(ref.frames.length - 1, (t - ref.start) * ref.fps));
    const i = Math.floor(f), j = Math.min(i + 1, ref.frames.length - 1), u = f - i;
    const a = ref.frames[i], b = ref.frames[j];
    return a.map((p, k) => [p[0] + (b[k][0] - p[0]) * u, p[1] + (b[k][1] - p[1]) * u, Math.min(p[2], b[k][2])]);
  }

  // Quick live value for one pose (used to colour the player's skeleton).
  function liveMatch(ref, playerKp, t) {
    const pd = directions(playerKp);
    let best = null;
    for (let f = frameIndex(ref, t - LOOK_BACK); f <= frameIndex(ref, t + LOOK_AHEAD); f++) {
      if (f < 0 || f >= ref.frames.length) continue;
      const s = similarity(pd, ref.dirs[f], ref.weights[f]);
      if (s !== null && (best === null || s > best)) best = s;
    }
    return best;
  }

  // Score one step from the player's samples [{t, kp}] (null if they weren't visible).
  function judgeStep(ref, samples) {
    const dirs = samples.map(s => ({ t: s.t, d: directions(s.kp) }));
    let best = null;
    for (let lag = -LOOK_AHEAD; lag <= LOOK_BACK + 1e-9; lag += 1 / ref.fps) {
      let sum = 0, n = 0;
      for (const s of dirs) {
        const f = frameIndex(ref, s.t - lag);
        if (f < 0 || f >= ref.frames.length) continue;
        const v = similarity(s.d, ref.dirs[f], ref.weights[f]);
        if (v !== null) { sum += v; n++; }
      }
      // Need the player in view for at least a third of the step.
      if (n >= Math.max(2, dirs.length / 3) && (best === null || sum / n > best)) best = sum / n;
    }
    return best;
  }

  function grade(value) {
    return GRADES.find(g => (value ?? -1) >= g.min);
  }

  // Split each move into judged steps of about stepLen seconds.
  function buildSteps(choreo, stepLen) {
    const steps = [];
    choreo.moves.forEach((m, mi) => {
      const n = Math.max(1, Math.round((m.end - m.start) / stepLen));
      for (let k = 0; k < n; k++) {
        steps.push({ move: mi, start: m.start + (k * (m.end - m.start)) / n, end: m.start + ((k + 1) * (m.end - m.start)) / n });
      }
    });
    return steps;
  }

  // The most typical pose of a stretch of the reference, used for the move's pictogram.
  function keyPose(ref, start, end) {
    const f0 = Math.max(0, frameIndex(ref, start)), f1 = Math.min(ref.frames.length - 1, frameIndex(ref, end));
    const idx = [];
    for (let f = f0; f <= f1; f += 2) idx.push(f);
    let best = idx[0], bestSum = -1;
    for (const a of idx) {
      let sum = 0;
      for (const b of idx) sum += similarity(ref.dirs[a], ref.dirs[b], ref.weights[b]) || 0;
      if (sum > bestSum) { bestSum = sum; best = a; }
    }
    return ref.frames[best];
  }

  root.Scoring = { mirror, directions, similarity, prepare, frameAt, liveMatch, judgeStep, grade, buildSteps, keyPose, GRADES };
})(typeof window !== "undefined" ? window : globalThis);
