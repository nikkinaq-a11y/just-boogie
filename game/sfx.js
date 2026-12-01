"use strict";
// Menu and rating sound effects, synthesized with Web Audio (no sound files).
// Sfx.unlock() must run from a user gesture (key press / click) before anything plays.

const Sfx = (() => {
  let ctx = null, master = null, noiseBuf = null;

  function unlock() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = 0.5;
      master.connect(ctx.destination);
      noiseBuf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
      const d = noiseBuf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    if (ctx.state === "suspended") ctx.resume();
  }

  // one enveloped oscillator note
  function tone(freq, { at = 0, dur = 0.15, type = "sine", gain = 0.3, slide = 0, attack = 0.005 } = {}) {
    if (!ctx) return;
    const t = ctx.currentTime + at;
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, freq * slide), t + dur);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(master);
    o.start(t);
    o.stop(t + dur + 0.05);
  }

  // filtered-noise sweep ("whoosh")
  function whoosh({ at = 0, dur = 0.35, from = 400, to = 4000, gain = 0.18 } = {}) {
    if (!ctx) return;
    const t = ctx.currentTime + at;
    const src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    src.buffer = noiseBuf;
    f.type = "bandpass";
    f.Q.value = 1.2;
    f.frequency.setValueAtTime(from, t);
    f.frequency.exponentialRampToValueAtTime(to, t + dur);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + dur * 0.35);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(f).connect(g).connect(master);
    src.start(t);
    src.stop(t + dur + 0.05);
  }

  const chord = (notes, opts) => notes.forEach((f, i) => tone(f, { ...opts, at: (opts.at || 0) + i * (opts.step || 0) }));

  return {
    unlock,
    tick() { tone(1900, { dur: 0.05, type: "triangle", gain: 0.12 }); tone(2850, { dur: 0.04, gain: 0.05 }); },
    move() { whoosh({ dur: 0.22, from: 900, to: 3200, gain: 0.08 }); tone(1400, { dur: 0.06, type: "triangle", gain: 0.1 }); },
    select() {
      whoosh({ dur: 0.5, from: 300, to: 6000, gain: 0.16 });
      chord([784, 1175, 1568], { dur: 0.35, type: "triangle", gain: 0.16, step: 0.06 });
    },
    back() { tone(880, { dur: 0.12, type: "triangle", gain: 0.14, slide: 0.6 }); },
    count() { tone(660, { dur: 0.18, type: "square", gain: 0.06 }); tone(1320, { dur: 0.12, gain: 0.08 }); },
    go() {
      whoosh({ dur: 0.8, from: 200, to: 8000, gain: 0.2 });
      chord([523, 659, 784, 1047], { dur: 0.6, type: "sawtooth", gain: 0.05 });
      chord([1047, 1319, 1568], { dur: 0.5, type: "triangle", gain: 0.1, step: 0.05 });
    },
    // rating chimes are kept quiet so they sit under the song
    grade(name) {
      const o = { type: "triangle", gain: 0.09 };
      if (name === "Perfect") { chord([1047, 1319, 1568, 2093], { ...o, dur: 0.35, step: 0.045 }); whoosh({ dur: 0.4, from: 2000, to: 9000, gain: 0.05 }); }
      else if (name === "Great") chord([988, 1245, 1480], { ...o, dur: 0.3, step: 0.05 });
      else if (name === "Good") chord([880, 1109], { ...o, dur: 0.25, step: 0.06 });
      else if (name === "OK") tone(740, { ...o, dur: 0.2 });
      else tone(220, { dur: 0.25, type: "sine", gain: 0.12, slide: 0.6 });
    },
    results() { chord([523, 659, 784, 1047, 1319], { dur: 0.7, type: "triangle", gain: 0.12, step: 0.09 }); },
  };
})();
