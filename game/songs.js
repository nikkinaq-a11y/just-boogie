// The songs. Everything song-specific lives here.
//
// Each playable song folder (songs/<id>/) holds:
//   reference.json  the reference dancer's skeleton over time   (tools/make_reference.mjs)
//   choreo.json     move names and times                        (from training/<id>/clip_times.md)
//   song.mp3        the audio. Without it the game runs silently.
//   stage.jpg       optional backdrop for the dance (set stage: true). Without it: the violet space.
//
// Times in reference.json and choreo.json are "routine time": seconds in the original
// recording the moves were timed against. audioOffset converts that to song.mp3 time:
//   song.mp3 time = routine time + audioOffset
// Find it by playing with ?sync and nudging with the arrow keys until the coach is on the beat.
//
// ready: false locks a song (no preview, can't be played); lockNote replaces "Coming soon" on the lock.
//
// section: "scratched" puts a song in the Scratched Record section (my own freestyle
// choreographies, made from motion capture of me dancing). Leave it out for the main list.

const SONGS = [
  {
    id: "rasputin",
    title: "Rasputin",
    artist: "Boney M.",
    year: 1978,
    bpm: 126,            // background pulse and step length
    audioOffset: 0.60,   // found by matching the coach in the recording song.mp3 came from (see clip_times.md)
    difficulty: 2,       // 1-3, shown on the song card
    colors: ["#ff3d9a", "#3df5ff"],   // coach / pictogram neon
    stage: true,         // songs/rasputin/stage.jpg (own artwork)
    snow: true,          // falling snow over the stage
    preview: 54.8,       // routine time where the song-select preview starts (Arms Wide Squat)
    ready: true,
  },
  {
    id: "cruisin",
    title: "Cruisin' for a Bruisin'",
    artist: "Teen Beach Movie Cast",
    year: 2013,
    bpm: 163.75,
    audioOffset: 0,      // song.mp3 is the level recording's own audio (see training/cruisin/clip_times.md)
    difficulty: 2,
    colors: ["#ff4fa3", "#41f0ff"],
    stage: true,         // songs/cruisin/stage.jpg (own artwork: tiki bar)
    coachY: 0.1,         // move the coach down (fraction of screen height) so it dances on the floor
    preview: 58.3,
    ready: true,
  },
  {
    id: "cascada",
    title: "Everytime We Touch",
    artist: "Cascada · Applause choreography",
    year: 2005,
    bpm: 163.19,         // 141.9 sped up 1.15x (song and dance)
    audioOffset: 0,      // song.mp3 is the lyric video's audio at 1.15x (see training/cascada/clip_times.md)
    difficulty: 3,
    colors: ["#ff5fd2", "#5fd9ff"],
    stage: true,         // songs/cascada/stage.jpg (own artwork: Cameron Indoor Stadium)
    coachY: 0.1,         // stand on the court
    preview: 25.17,      // the chorus (28.95 s at normal speed / 1.15)
    ready: true,
  },
  // ---- Scratched Record: my own freestyle choreographies (motion capture of me dancing) ----
  {
    id: "underneath-the-tree",
    title: "Underneath the Tree",
    artist: "Kelly Clarkson",
    year: 2013,
    bpm: 159.98,         // my recording IMG_6451 (see training/underneath-the-tree/clip_times.md)
    audioOffset: 0,      // song.mp3 = clean audio (style_refs/scratched/underneath-clean.m4a) lined up to the recording
    difficulty: 1,
    colors: ["#ff4f6e", "#5fffb0"],
    preview: 55.29,
    stage: true,         // songs/underneath-the-tree/stage.jpg (own artwork: Neon Christmas Tree Foyer)
    section: "scratched",
    ready: true,
  },
  {
    id: "ptpom",
    title: "PTPOM",
    artist: "Mohead Mike & Big Boogie",
    year: "",
    bpm: 166.02,         // my recording IMG_6452 (see training/ptpom/clip_times.md)
    audioOffset: 0,
    difficulty: 1,
    colors: ["#ffd84a", "#c86bff"],
    preview: 56.54,
    stage: true,         // songs/ptpom/stage.jpg (own artwork: Neon Glow Modern Kitchen)
    section: "scratched",
    ready: false,        // locked in this deployment (set true to play it again)
    lockNote: "For DUVB only",
  },
  {
    id: "out-the-window",
    title: "Out the Window",
    artist: "Violent Femmes",
    year: "",
    bpm: 191.92,         // my recording IMG_6453 (see training/out-the-window/clip_times.md)
    audioOffset: 0,
    difficulty: 2,
    colors: ["#41f0ff", "#ff8f3d"],
    preview: 44.75,
    stage: true,         // songs/out-the-window/stage.jpg (own artwork: Neon Twilight Suburban House)
    section: "scratched",
    ready: true,
  },
];

for (const s of SONGS) {
  const dir = `songs/${s.id}/`;
  s.audio = dir + "song.mp3";
  s.reference = dir + "reference.json";
  s.choreo = dir + "choreo.json";
  s.pictos = dir + "pictos.json";   // optional hand-posed pictograms
  s.stageImage = s.stage ? dir + "stage.jpg" : null;
}
