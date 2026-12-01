# Just Boogie: handoff (2026-11-30)

Webcam dance game for Proseminar II (final project), personal experimentation. A 2010s
Kinect-style dance game: the webcam tracks the player's skeleton (MoveNet, in the browser)
and scores how closely their limbs match a reference dancer every 2 beats. Formerly
"Groove Machine". README.md has the full how-to; this file is the current state.

## Run it

    cd game
    python3 serve.py            # http://localhost:8090

- Use **Chrome**, not VS Code's built-in browser tab: that one can't show the neon coach
  videos (falls back to stick figures) and can't use the webcam.
- `serve.py` sends no-cache headers and supports byte ranges. Both matter: plain
  `python3 -m http.server` made the browser show stale files AND broke seeking (audio and
  video silently restarted at 0:00).
- index.html loads css/js with `?v=20261130i`. Bump it after changing those files if a
  browser seems stuck on old code.
- Port 8000 belongs to another project. URL options: `?demo` (no camera, simulated
  player), `?debug`, `?sync` (nudge audioOffset with arrow keys).

## Songs (game/songs.js)

All times are "routine time" = seconds in the recording the song's audio came from
(audioOffset 0 except Rasputin 0.60). Each song folder `game/songs/<id>/` has song.mp3,
reference.json (skeleton), choreo.json (moves), stage.jpg (user's own art), and
coach.webm + coach.json (neon coach video).

| id | Song | Routine | Notes |
|---|---|---|---|
| rasputin | Rasputin, Boney M. | 20.23-98.53 s | Moves 1-12 named, hand-posed pictograms (pictos.json). Moves 13-14 (Point Up, Ra Ra Chorus) not in the reference yet. Snow on stage. |
| cruisin | Cruisin' for a Bruisin', Teen Beach Movie | 52.51-72.6 s | Only one 12-bar section plus ending (all the tutorial teaches). 7 provisional moves "Eight 1-7". coachY 0.1. |
| cascada | Everytime We Touch, Cascada, with the Applause choreography | 1.64-116.35 s | Song AND dance sped up 1.15x (pitch kept). 39 provisional moves "Eight 1-39". coachY 0.1. |

Scratched Record section (`section: "scratched"`, record button top right of song select
or the S key; the button turns into a shiny CD inside the section): my own freestyles, all
`ready: true` since 2026-11-30, built from iPhone videos ~/Downloads/IMG_6451/6452/6453.MOV
(upright 1080x1920 working copies in style_refs/scratched/). Audio = the recording's own
sound (song played from a speaker), loudness-normalised, audioOffset 0.

| id | Song | Video | BPM | Routine | Moves |
|---|---|---|---|---|---|
| underneath-the-tree | Underneath the Tree, Kelly Clarkson | IMG_6451 | 159.98 | 19.29-103.0 s | 28 provisional "Eight n" |
| ptpom | PTPOM, Mohead Mike & Big Boogie | IMG_6452 | 166.02 | 21.85-103.0 s | 28 provisional |
| out-the-window | Out the Window, Violent Femmes | IMG_6453 | 191.92 | 14.74-106.5 s | 37 provisional |

No stage.jpg or pictos.json for these yet (pictograms fall back to key poses from the
reference).

Per-song details, sources and exact commands: `training/<id>/clip_times.md`.

## Sources (used with permission, per the user)

- Rasputin: `~/Downloads/Screen Recording 2026-11-27 at 10.27.57 AM.mov` (still in
  Downloads; training/rasputin/neon.json points there). Audio: style_refs/rasputin/ 4.21.24.
- Cruisin: style_refs/cruisin/ 5.27.53 = slow tutorial (MIRRORED, flipped in processing),
  5.29.54 = full-speed split screen (timing + ending), 5.20.58 = game level (audio).
- Cascada: style_refs/cascada/ 7.08.33 = Applause level, right-hand dancer is the motion
  source; 7.23.52 = Cascada lyric video (audio).
- Branding: style_refs/branding/ (logo original); game/logo.png has the "3" removed.

## Pipeline (tools/)

- `make_reference.mjs` video crop -> MoveNet skeleton track (`--out` for raw tracks)
- `warp_reference.py` slow breakdown video time-warped (DTW) onto full-speed timing;
  also writes a per-frame map (`*_map.json`)
- `join_references.py` join section references (re-anchors position and scale)
- `retime_reference.py` put a choreography from one song onto another song's beats
- `make_choreo.py` clip_times.md move table -> choreo.json
- `make_neon.py training/<id>/neon.json` -> neon coach video (about 10x real time; add
  `--from 30 --to 38` for a quick look test, `--keep DIR` to cache frames and masks).
  Uses `segment_frames.mjs` + `pose_check/segment.html` (MediaPipe multiclass selfie
  segmenter on a tight crop around the dancer, limited to the area near her skeleton).
  Look: skin and face glow white (no facial features), clothes saturated and dark areas
  tinted with the song's first colour, white rim light, neon halo in the song colours.
- `clean_logo.py` how the logo was cleaned
- make_neon.py masking (2026-11-30): a clean background plate per segment (per-pixel median
  over frames where the dancer's skeleton is far away) removes masked pixels that match the
  empty room (toys, posters), except right on her skeleton; loose blobs not touching her body
  are dropped. Where the plate can't be trusted (she never leaves, or an animated game stage)
  it falls back to the old behaviour. `"plate": false` in a neon.json segment turns it off.
- Key-pose pictograms from screenshots (Cruisin, Cascada; see their clip_times.md):
  `pose_images.mjs` (MoveNet on stills) -> `find_poses_image.py` (when each pose happens,
  matched against the coach video's glowing skin, also mirrored, song order as a tiebreak)
  -> `make_pose_moves.py` (2-beat steps labelled by pose with a switch penalty, anchored at
  each screenshot; writes the move table + pictos.json; `hand_poses.json` overrides a figure)
  -> `make_choreo.py`; `picto_sheet.py` draws figures next to screenshots for checking.
- `track_overlay.py` skeleton drawn over the source video (training/<song>/tracking_check.mp4)

## Gotchas

- Play-screen bottom (2026-11-30, user's design): bottom left = current move name above its
  pictogram (game.js updatePictoNow); to its right a translucent white "dance track"
  (drawTrack): one little stick man per upcoming move, all dancing IN SYNC with the coach
  (motion capture at the current time), sliding right to left slowly (speed = max(9% of track
  width/s, enough that the two closest key poses don't overlap)). Each is placed by its move's
  key-pose time, so it reaches the waiting slot at the track's left end exactly when the dancer
  hits that pose, matching the darker frozen key-pose figure there; the slot glows as it
  arrives. (User confirmed this design.) The old right-side sliding pictograms are gone.
- Python with numpy: `/Applications/Xcode.app/Contents/Developer/usr/bin/python3`
  (don't pass `-I`, numpy is in the user site).
- macOS screen-recording names have a narrow no-break space before AM/PM: use globs, not
  typed paths.
- This ffmpeg has no `drawtext`. It does have libvpx-vp9 with alpha (`yuva420p`).
- Git: committed 2026-12-01 on branch `just-boogie-update` (not pushed, not merged into main).
  Source videos in style_refs/ (*.mov, *.mp4) and loose screenshots in the project folder are
  gitignored and stay local.
- Rating chimes are intentionally off (they made the beat sound off). Countdown and menu
  sounds remain.
- UI font is Helvetica Neue (system font, not bundled); Anton for big headings. The
  downloaded JustDance/Ubisoft Sans fonts were empty 0-byte files; if re-downloaded, check
  their license before using.

## Known neon-coach imperfections

- Re-rendered 2026-11-30 with the background plate: Rasputin's wall toys mostly gone (a
  sliver of the red mask can remain right behind her hair). Yellow on Rasputin's hands is
  her gloves, not a leak. Old coach videos backed up only in the session scratchpad.

- Scratched songs: feet touch the bottom of the phone frame at times; orange objects on the
  table behind can leak in as specks near the hands.

- Rasputin: a red toy on the wall behind her head leaks in at moments.
- Cascada: an occasional yellow speck near the feet (the original game's pictogram).
- Cruisin: the coach grows and shrinks a little (the instructor moves toward/away from her
  camera).

## Next up: TODO before the final version (as of 2026-12-01)

All six songs are playable with named moves and pictograms. Remaining, in order:

1. **NEW AUDIO.** DONE for Underneath the Tree (2026-12-01: clean track lined up to 1 ms,
   method in training/underneath-the-tree/clip_times.md "Audio"). Out the Window: ask the user
   whether they have a clean file. PTPOM is locked (below), so its audio doesn't matter for now.
   Original method: Current song.mp3 = the phone's
   room recording. With a clean file: cross-correlate it against the recording's own sound
   (game/songs/<id>/song.mp3 or style_refs/scratched/IMG_645x.mp4) to find the offset, then
   trim/pad and write song.mp3 so routine time stays = recording time (audioOffset 0); check
   by ear with `?sync` and re-check bpm (songs.js) against the clean track. Coach video,
   reference and moves don't change.
2. **Playtest with the real camera** and correct anything that's off: scoring thresholds
   (scoring.js GRADES) and move names/timings (fix via training/<id>/poses/names.json, then
   make_pose_moves.py + make_choreo.py with the options listed in each clip_times.md). One
   open question: Underneath the Tree's Punch Skips sits at 77.8 s; its screenshot matched
   98.9 s, but the user's order left no room there. Ask if it should be pinned near the end.
3. **DEPLOYED 2026-12-01:** https://just-boogie-just-boogie-pipsva-d2937e-67-159-76-228.sslip.io (own Dokploy Application; zip from ./deploy-zip.sh, 181 MB, uploaded fine via the dashboard Drop; verified: all 44 files match the zip by sha256, Range requests answer 206, PTPOM media 404). Re-deploy = rebuild zip, Drop onto the same Application. Original plan: Records of the earlier deploys: Proseminar II/Lab 3/ASSIGNMENT-BRIEF.md
   (Deploy steps 9-14: Application -> General -> Drop -> Static -> Deploy -> Domains: dice,
   port 80, HTTPS, Let's Encrypt), Lab 3/CLAUDE.md ("Deploy (once)": VM nikki-splats /
   vcm-55325 / 67.159.76.228, dashboard :3000; one Application per site), Lab 3/deploy-zip.sh
   (zip script to copy: files at zip root, chmod a+r, no .DS_Store), Lab 5 (webcam game, zip in
   Lab 5/deploy/, live link in chicken-courtship/README.md; public repo via git subtree split).
   Earlier zips were 9-21 MB; this one is ~250 MB. Pattern: VCM VM must be
   on; Application -> Drop -> zip with index.html at the zip root (zip the CONTENTS of game/,
   not serve.py-dependent) -> Static -> Deploy -> sslip.io domain, HTTPS (needed for the
   webcam). The zip is large (~6 coach.webm at 35-46 MB + mp3s, roughly 250 MB): check
   Dokploy's upload limit first; if it's too big, re-encode coach.webm at a lower bitrate
   (make_neon.py -b:v) or ship the site from a git repo instead. Check that the static server
   answers HTTP Range requests (seeking breaks without them, as with plain http.server).
   Verify live files by sha256 against the zip. If a public link is needed, publish the game
   as its own repo (git subtree split), keeping Current-Classes private.
   **PTPOM is locked for this deployment** (songs.js `ready: false`, `lockNote: "For DUVB only"`:
   padlock + note in the portal, gold tag in the list, no preview, Dance disabled). Leave
   songs/ptpom/{song.mp3,coach.webm,reference.json,choreo.json,pictos.json} OUT of the deploy zip
   (keep stage.jpg, the locked portal shows it): it saves ~40 MB and the files can't be fetched by URL.
   To unlock later: `ready: true` and delete lockNote.
4. Git: work is on branch `just-boogie-update` (not merged, not pushed). Merge to main /
   push when the user says so.
5. Optional: Rasputin re-render (~50 min) to clear a faint blue squiggle beside her head
   (~64 s) and a speck (~90 s) that survive the loose-blob cleanup (labelled at P > 0.25;
   try a lower threshold). The red wall toy is handled by `"drop_red_above_shoulders"`.
6. Optional: Rasputin moves 13-14 need a reference video covering them.

Pictogram workflow (for any re-do): screenshots -> training/<id>/poses/pose_NN.png ->
`node tools/pose_images.mjs` -> `find_poses_image.py <id> <coach.webm>` (neon screenshots) or
`find_poses.py <id>` (raw-video screenshots) -> times.json (fix by eye, "manual": true) ->
names.json (name -> screenshots; {"from","to"} fixed stretch; {"same_as","after"} renamed
repeat; "sequence": the user's exact order, items may be {"any": [...]}) ->
`make_pose_moves.py <id> [--switch --z --intro-order --min-steps --anchor --any-cost]` ->
`make_choreo.py <id>` -> `picto_sheet.py <id>`; hand_poses.json overrides a figure.

Done 2026-11-30/12-01: Scratched songs recorded and built; all six songs named with
pictograms (Cruisin 8 moves, Cascada 12 names / 32 moves, PTPOM 9 / 19, Underneath the
Tree 15 / 27, Out the Window 15+ / 25); new bottom layout with stick men in sync with the
dancer; bigger "Main Stage" title; Rasputin masking fixes; committed on just-boogie-update.
