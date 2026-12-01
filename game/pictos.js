"use strict";
// Pictograms: hand-posed key poses per move (songs/<id>/pictos.json), synced to the dance.
//
// Every 2 beats the game picks the variant (or its mirror image) that best matches the
// reference dancer, so the pictogram shows the right side at the right moment. Consecutive
// steps with the same choice become one pictogram. Needs scoring.js.

const Picto = (() => {
  // pose spec joints on screen: L = screen-left. In MoveNet's labels the person's right side
  // is on the screen's left (they face the camera), so screen-left uses the "right" indices.
  const IDX = {
    head: 0, shoulderR: 5, shoulderL: 6, elbowR: 7, elbowL: 8, wristR: 9, wristL: 10,
    hipR: 11, hipL: 12, kneeR: 13, kneeL: 14, ankleR: 15, ankleL: 16,
  };
  const LEN = { torso: 0.3, head: 0.11, shoulder: 0.085, hip: 0.055, ua: 0.14, fa: 0.13, th: 0.2, sh: 0.2 };

  const dir = a => [Math.sin((a * Math.PI) / 180), Math.cos((a * Math.PI) / 180)];
  const add = (p, d, l) => [p[0] + d[0] * l, p[1] + d[1] * l];

  // angle spec -> 17 MoveNet keypoints [x, y, 1] in a unit box
  function build(p) {
    const lean = p.lean || 0;
    const up = [Math.sin((lean * Math.PI) / 180), -Math.cos((lean * Math.PI) / 180)];
    const right = [-up[1], up[0]];
    const hip = [0.5, 0.55];
    const sh = add(hip, up, LEN.torso);
    const head = add(sh, up, LEN.head);
    const J = {};
    J.shoulderL = add(sh, right, -LEN.shoulder); J.shoulderR = add(sh, right, LEN.shoulder);
    J.hipL = add(hip, right, -LEN.hip); J.hipR = add(hip, right, LEN.hip);
    for (const s of ["L", "R"]) {
      J["elbow" + s] = add(J["shoulder" + s], dir(p["ua" + s] ?? 0), LEN.ua);
      J["wrist" + s] = add(J["elbow" + s], dir(p["fa" + s] ?? 0), LEN.fa);
      J["knee" + s] = add(J["hip" + s], dir(p["th" + s] ?? 0), LEN.th);
      J["ankle" + s] = add(J["knee" + s], dir(p["sh" + s] ?? 0), LEN.sh);
    }
    const kp = Array.from({ length: 17 }, () => [head[0], head[1], 1]);
    for (const [name, i] of Object.entries(IDX)) if (J[name]) kp[i] = [J[name][0], J[name][1], 1];
    return kp;
  }

  const swapSide = name => name && name.replace(/L$/, "#").replace(/R$/, "L").replace(/#$/, "R");

  // useMirror false (pictos.json "mirror": false): show each pose exactly as posed, never flipped
  function candidates(variants, useMirror = true) {
    const out = [];
    for (const v of variants) {
      const kp = build(v.pose);
      const fx = v.fx || [];
      const both = [{ kp, fx }, { kp: Scoring.mirror(kp, 1), fx: fx.map(f => ({ ...f, at: swapSide(f.at) })) }];
      for (const c of useMirror ? both : both.slice(0, 1)) {
        c.dirs = Scoring.directions(c.kp);
        // a symmetric pose's mirror is the same pose: keep just one
        const same = out.some(o => o.dirs.every((d, i) => !d || !c.dirs[i] || d[0] * c.dirs[i][0] + d[1] * c.dirs[i][1] > 0.9995));
        if (!same) out.push(c);
      }
    }
    return out;
  }

  // mean match of a candidate pose with the reference during [t0, t1]
  function fit(ref, c, t0, t1) {
    let sum = 0, n = 0;
    const f0 = Math.round((t0 - ref.start) * ref.fps), f1 = Math.round((t1 - ref.start) * ref.fps);
    for (let f = Math.max(0, f0); f <= Math.min(ref.frames.length - 1, f1); f++) {
      const v = Scoring.similarity(c.dirs, ref.dirs[f], ref.weights[f]);
      if (v !== null) { sum += v; n++; }
    }
    return n ? sum / n : null;
  }

  const CLEAR = 0.08; // a move's poses must beat the runner-up by this much on average to switch per beat

  // -> [{ move, start, end, kp, fx, pair? }] covering the choreography
  function plan(ref, choreo, beat, spec, fallbackPose) {
    const items = [];
    choreo.moves.forEach((m, mi) => {
      const variants = spec && spec.moves && spec.moves[m.name];
      if (!variants || !variants.length) {
        items.push({ move: mi, start: m.start, end: m.end, kp: fallbackPose(mi), fx: [] });
        return;
      }
      const cands = candidates(variants, spec.mirror !== false);
      const nb = Math.max(1, Math.round((m.end - m.start) / beat));
      const len = (m.end - m.start) / nb;
      const beats = [];
      for (let k = 0; k < nb; k++) {
        const s = m.start + k * len;
        const sc = cands.map(c => fit(ref, c, s, s + len) ?? -1);
        const order = sc.map((v, i) => i).sort((a, b) => sc[b] - sc[a]);
        beats.push({ s, e: s + len, best: order[0], margin: cands.length > 1 ? sc[order[0]] - sc[order[1]] : 1, sc });
      }
      const mean = beats.reduce((a, b) => a + b.margin, 0) / beats.length;
      const covered = beats.some(b => b.sc[b.best] >= 0);

      if (!covered || cands.length === 1 || mean < CLEAR) {
        // one pose for the whole move: the one that fits best overall (or the first, past the reference)
        const tot = cands.map((_, i) => beats.reduce((a, b) => a + Math.max(0, b.sc[i]), 0));
        const best = covered ? tot.indexOf(Math.max(...tot)) : 0;
        items.push({ move: mi, start: m.start, end: m.end, ...pick(cands[best]) });
        return;
      }

      // per beat, merging repeats; a beat that disagrees only weakly keeps the previous pose
      const runs = [];
      for (const b of beats) {
        const last = runs[runs.length - 1];
        const c = last && b.best !== last.c && b.margin < CLEAR / 2 ? last.c : b.best;
        if (last && last.c === c) last.e = b.e; else runs.push({ s: b.s, e: b.e, c });
      }
      // A/B/A/B one beat apart is too fast to read one at a time: show the pair together
      for (let i = 0; i < runs.length; ) {
        const short = r => r.e - r.s < beat * 1.5;
        let j = i;
        while (j + 1 < runs.length && short(runs[j]) && short(runs[j + 1]) && (j === i || runs[j + 1].c === runs[j - 1].c)) j++;
        if (j - i >= 2) {
          items.push({ move: mi, start: runs[i].s, end: runs[j].e, ...pick(cands[runs[i].c]), pair: pick(cands[runs[i + 1].c]) });
        } else {
          for (let k = i; k <= j; k++) items.push({ move: mi, start: runs[k].s, end: runs[k].e, ...pick(cands[runs[k].c]) });
        }
        i = j + 1;
      }
    });
    return items;
  }

  const pick = c => ({ kp: c.kp, fx: c.fx });

  // ---- motion marks, drawn over the figure. P(i) -> canvas point of keypoint i; u = 1 body unit in px
  function arrowHead(ctx, x, y, ang, size) {
    ctx.beginPath();
    ctx.moveTo(x + Math.cos(ang) * size, y + Math.sin(ang) * size);
    ctx.lineTo(x + Math.cos(ang + 2.5) * size, y + Math.sin(ang + 2.5) * size);
    ctx.lineTo(x + Math.cos(ang - 2.5) * size, y + Math.sin(ang - 2.5) * size);
    ctx.closePath();
    ctx.fill();
  }

  function drawFx(ctx, fx, P, u, colors) {
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.shadowColor = "rgba(0,0,0,0.5)";
    ctx.shadowBlur = u * 0.03;
    for (const f of fx) {
      const at = f.at === "hips" ? [(P(11)[0] + P(12)[0]) / 2, (P(11)[1] + P(12)[1]) / 2] : P(IDX[f.at] ?? 0);
      if (f.type === "burst") {
        const r = u * 0.075;
        ctx.fillStyle = colors.fx;
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = u * 0.012;
        ctx.beginPath();
        for (let i = 0; i < 16; i++) {
          const a = (i * Math.PI) / 8 - Math.PI / 2, rr = i % 2 ? r * 0.42 : r;
          ctx.lineTo(at[0] - u * 0.03 + Math.cos(a) * rr, at[1] - u * 0.04 + Math.sin(a) * rr);
        }
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else if (f.type === "circle") {
        const r = u * 0.1, a0 = -0.3, a1 = a0 + Math.PI * 1.65;
        ctx.strokeStyle = ctx.fillStyle = colors.fx;
        ctx.lineWidth = u * 0.022;
        ctx.beginPath();
        ctx.arc(at[0], at[1], r, a0, a1);
        ctx.stroke();
        arrowHead(ctx, at[0] + Math.cos(a1) * r, at[1] + Math.sin(a1) * r, a1 + Math.PI / 2, u * 0.045);
      } else if (f.type === "arc") {
        const hx = (P(11)[0] + P(12)[0]) / 2, hy = (P(11)[1] + P(12)[1]) / 2;
        const r = u * 0.24, cy = hy - u * 0.08, a0 = Math.PI * 0.12, a1 = Math.PI * 0.88;
        ctx.strokeStyle = ctx.fillStyle = colors.fx;
        ctx.lineWidth = u * 0.024;
        ctx.beginPath();
        ctx.arc(hx, cy, r, a0, a1);
        ctx.stroke();
        arrowHead(ctx, hx + Math.cos(a0) * r, cy + Math.sin(a0) * r, a0 - Math.PI / 2, u * 0.05);
        arrowHead(ctx, hx + Math.cos(a1) * r, cy + Math.sin(a1) * r, a1 + Math.PI / 2, u * 0.05);
      } else if (f.type === "shake") {
        ctx.strokeStyle = colors.shake;
        ctx.lineWidth = u * 0.014;
        for (const side of [-1, 1]) {
          for (const k of [1, 2]) {
            const r = u * (0.035 + k * 0.03);
            ctx.beginPath();
            ctx.arc(at[0], at[1], r, side > 0 ? -0.6 : Math.PI - 0.6, side > 0 ? 0.6 : Math.PI + 0.6);
            ctx.stroke();
          }
        }
      }
    }
    ctx.restore();
  }

  return { build, plan, drawFx, IDX };
})();
