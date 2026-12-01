# Just Boogie

**Live site:** https://just-boogie-just-boogie-pipsva-d2937e-67-159-76-228.sslip.io (Chrome; allow the camera). How it was made: [PROCESS.md](PROCESS.md)

A webcam dance game in a 2010s motion-camera style. A neon coach dances the routine on the
song's stage; the webcam tracks your skeleton (MoveNet, in the browser) and scores how closely
your limbs match a reference dancer, two beats at a time.

## Play

The camera only works from a server (or HTTPS), not by opening the file:

    cd game
    python3 serve.py

Then open http://localhost:8090 and allow the camera (port 8000 is used by another project).
`serve.py` is a plain local server that tells the browser not to cache, so a normal reload
always shows the latest changes (`python3 -m http.server 8090` works too, but the browser may
keep showing old copies of game.js / style.css until a hard reload, Cmd+Shift+R). Stand back so your whole body is in view.

| URL option | What it does |
|---|---|
| `?demo`  | No camera; a simulated player dances along (for testing screens) |
| `?debug` | Live numbers: song time, tracker fps, match value of the last step |
| `?sync`  | Debug + arrow keys nudge the audio offset (Shift = 1 s steps) |

Keys: Enter = start / dance, ↑/↓ (or ←/→, mouse wheel) = pick song, Esc or Space = pause.

## Song audio and stage

`game/songs/rasputin/song.mp3` is the sound track of `style_refs/rasputin/Screen Recording
2026-11-29 at 4.21.24 PM.mov`. That recording shows the same routine, so its offset was found
by matching the coach's motion against the original (`audioOffset: 0.60`, details at the end of
`training/rasputin/clip_times.md`). `?sync` is still there to fine-tune by ear.

`game/songs/<id>/pictos.json` holds the pictogram poses per move, written as limb angles (see
the notes at the top of the file), modelled on the key poses in the original game's pictograms,
with motion marks (burst, circle, swing arc, shake). The game picks the variant or its mirror image
that matches the reference dancer beat by beat; poses that alternate every beat are shown as a pair.
Moves without an entry fall back to the reference's most typical pose.

`game/songs/<id>/stage.jpg` (with `stage: true` in songs.js) is the backdrop behind the coach;
Rasputin's is my own artwork. `snow: true` adds falling snow, `preview` is the routine time the
song-select portal starts its preview from. Without `song.mp3` the game runs silently.

## How a song is made

Everything is in "routine time": seconds in the original recording the moves were timed against.

1. `training/<song>/clip_times.md`: the move table (name, start, end).
2. A video of a real person dancing the routine, and its offset against that table
   (see the "Extra recordings" section of `clip_times.md` for how offsets were found).
3. Reference skeleton (MoveNet Thunder, run in headless Chrome):

       node tools/make_reference.mjs --song rasputin --offset 13.15 --crop 100,0,912,1118 \
            --from 6.5 --to 85.8 ~/Downloads/"Screen Recording 2026-11-27 at 10.27.57 AM.mov"

4. Move list for the game, limited to what the reference covers:

       python3 tools/make_choreo.py rasputin

5. Set `ready: true` for the song in `game/songs.js`.

If the clean video is a slow breakdown, make tracks with `--out` for it and for a full-speed
run, then time-warp the slow poses onto the full-speed timing with `tools/warp_reference.py`
(Cruisin' for a Bruisin' was made this way; the exact commands are in
`training/cruisin/clip_times.md`).

A choreography made for a different song can be moved onto this one beat for beat with
`tools/retime_reference.py` (Everytime We Touch uses the Applause choreography this way; see
`training/cascada/clip_times.md`).

## Neon coach videos

The coach is the reference dancer's own video, turned into a glowing neon figure: skin and face
glow white (no facial features), clothes keep their colour but brighter, with a neon outline
in the song's colours. `training/<song>/neon.json` says which video, crop and time mapping to
use (several segments are allowed, e.g. a slow video warped to full speed plus a full-speed
ending), then

    python3 tools/make_neon.py training/<song>/neon.json            # ~10x real time
    python3 tools/make_neon.py training/<song>/neon.json --from 30 --to 38   # quick look test

writes `game/songs/<song>/coach.webm` (transparent VP9) and `coach.json`. The game draws it
where the reference skeleton is, kept in sync with the song; songs without one fall back to the
stick figure. Segmentation is MediaPipe's multiclass selfie model (person / hair / skin / face /
clothes) run on a tight crop around the dancer, limited to the area around her skeleton.

Songs with `section: "scratched"` in songs.js appear in the **Scratched Record** section (the
record button at the top right of song select, or the S key): levels made from motion capture of
me freestyling to a song.

Rasputin currently covers moves 1-12 (about 78 s). Point Up and Ra Ra Chorus need a
reference video that includes them.

Requirements for the tools: ffmpeg, Node, Google Chrome, and `npm install` in `tools/pose_check/`.

## Files

    game/index.html, style.css   screens and look
    game/game.js                 game loop, camera, drawing, input
    game/scoring.js              pose comparison and grading (also runs in Node)
    game/songs.js                song list and settings
    game/sfx.js                  menu / rating sounds (Web Audio, no files)
    game/pictos.js               pictograms: builds poses from pictos.json, syncs them to the reference
    game/songs/<id>/             reference.json, choreo.json, pictos.json, song.mp3, stage.jpg
    style_refs/                  look references and source recordings (not part of the game)
    tools/make_reference.mjs     video -> reference skeleton track
    tools/make_choreo.py         clip_times.md -> choreo.json
    tools/warp_reference.py      slow breakdown video + full-speed timing -> reference.json (DTW)
    tools/join_references.py     join references made for consecutive sections
    tools/retime_reference.py    put a choreography danced to one song onto another song's beats
    tools/make_neon.py           reference video -> glowing neon coach video (coach.webm)
    tools/segment_frames.mjs     person / skin / face segmentation for make_neon.py
    tools/extract_frames.py, add_recording.py, pose_check/   earlier Teachable Machine data tools
