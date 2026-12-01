# Just Boogie: process and work log

**Live site:** https://just-boogie-just-boogie-pipsva-d2937e-67-159-76-228.sslip.io (Chrome, allow the camera, stand back so your whole body is in view)

Just Boogie is a webcam dance game in the style of 2010s motion-camera dance games. A glowing
neon coach dances a routine on the song's stage. The webcam tracks my skeleton in the browser,
and every two beats the game scores how closely my limbs match a reference dancer:
Perfect, Great, Good, OK or Miss. It has two sections:

- **Main Stage:** three songs with choreography taken from dance-game recordings
  (Rasputin, Cruisin' for a Bruisin', Everytime We Touch).
- **Scratched Record:** three freestyles I choreographed and danced myself, captured from
  iPhone video (Underneath the Tree, PTPOM, Out the Window). PTPOM is locked in this
  deployment ("For DUVB only").

Everything runs in the browser. There is no server-side code, so the game is deployed as a
static site.

---

## 1. Timeline

| Date | Work |
|---|---|
| Nov 21 | Concept and planning: a webcam dance game building on Lab 5, choosing songs and a 2010s dance-game look |
| Nov 22-23 | Early tests: webcam pose tracking in the browser, trying out the Teachable Machine approach from Lab 5 |
| Nov 24 | First version ("Groove Machine"): song config, screen layout |
| Nov 25-26 | Testing the first version: dancing along, checking tracking, timing and the screens; gathering source recordings |
| Nov 27-28 | Rasputin: cut the routine into 14 named move clips, built Teachable Machine training data, then switched to skeleton matching against a reference dancer (the "new method", below) |
| Nov 29 | Scoring tuned through test runs, Cruisin' for a Bruisin' added (slow tutorial time-warped onto full speed), stage art |
| Nov 30 | Neon coach videos, Everytime We Touch (Applause choreography moved onto Cascada), recorded and built the three Scratched Record freestyles, rebrand to Just Boogie, testing each new level |
| Dec 1 | Move pictograms from key-pose screenshots, new play-screen layout, coach masking fixes, clean audio for Underneath the Tree, PTPOM lock, final playtest, deploy |

## 2. From Teachable Machine to skeleton matching

I started with the Lab 5 approach: a Teachable Machine pose classifier with one class per
move. For Rasputin I cut the source recording into 14 move clips (`training/rasputin/01 Hand on
Heart` ... `14 Ra Ra Chorus`) and extracted frames as training data
(`tools/extract_frames.py`, `tools/add_recording.py`).

It didn't scale. A classifier only says *which* move it thinks you're doing, needs new training
for every song, and confuses moves that share poses. I replaced it with a method closer to how
real dance games work:

1. **Reference skeleton.** Run MoveNet Thunder (TensorFlow.js, in headless Chrome) over a video
   of someone dancing the routine and save the 17 keypoints for every frame
   (`tools/make_reference.mjs` → `reference.json`).
2. **Live tracking.** In the game, MoveNet Lightning tracks the player from the webcam
   (mirrored, so it works like a mirror).
3. **Compare limb directions, not positions** (`game/scoring.js`). Each of 8 limb segments plus
   the torso becomes an angle, so height, distance from the camera and position in the frame
   don't matter. Arms count more than legs, and limbs the reference holds at rest count less.
   A limb 45° or more off scores 0.
4. **Judge in two-beat steps.** All poses during a step are compared with the reference at one
   shared delay (the player may be up to 0.45 s late or 0.15 s early), so a single lucky frame
   doesn't count. The step's average match sets the grade.
   I tuned the thresholds on recordings: a clean dancer averages about 0.87, a sloppy one about
   0.63, and someone standing still about 0.44.

New songs now need only a video of the dance and the song. No training is involved.

## 3. Building a song

Everything is timed in **routine time**: seconds in the recording the moves were timed against.
`audioOffset` in `songs.js` maps that onto the song file. Each song folder holds `reference.json`
(skeleton), `choreo.json` (moves), `pictos.json` (pictograms), `song.mp3`, `stage.jpg` and
`coach.webm`/`coach.json` (neon coach). The exact commands for every song are in
`training/<song>/clip_times.md`.

| Song | Source of the dance | Technique |
|---|---|---|
| Rasputin (Boney M.) | dance-game recording, real dancer | 14 moves timed by frame matching; audio offset (0.60 s) found by matching the coach's motion between two recordings |
| Cruisin' for a Bruisin' (Teen Beach Movie) | slow tutorial + full-speed split screen | The tutorial was **mirrored** (the wall sign reads backwards), so it was flipped first. The slow poses were then **time-warped with DTW** onto the full-speed timing (`warp_reference.py`) and joined with the full-speed ending (`join_references.py`) |
| Everytime We Touch (Cascada) | the Applause choreography (right-hand dancer) | Both songs' beat grids found by onset autocorrelation (139.85 vs 141.90 BPM), aligned chorus to chorus, and the dance **re-timed beat for beat** onto Cascada (`retime_reference.py`). Song and dance then sped up 1.15x with pitch kept, to match the original's energy |
| Underneath the Tree (Kelly Clarkson) | my iPhone video | my own freestyle, 160 BPM, 27 moves |
| PTPOM (Mohead Mike & Big Boogie) | my iPhone video | my own freestyle, 166 BPM (locked in this deployment) |
| Out the Window (Violent Femmes) | my iPhone video | my own freestyle, 192 BPM |

For the Scratched Record songs I filmed myself dancing with the song playing from a speaker
(upright 1080x1920 copies in `style_refs/scratched/`). Tempo comes from fitting a beat comb to the
audio onsets over the dance, and each move is two beats long.

### Clean audio for Underneath the Tree

The phone video's sound was a room recording, so I replaced it with a clean recording of the
song and lined it up so the dance wouldn't move:

- Cross-correlated the clean file against the video's audio, first with chroma features at
  10 ms, then with onset envelopes at 1 ms in eight 10-second windows.
- Every window agreed: clean time = video time − 13.212 s, with no drift, so the tempo stayed the same.
- Padded the clean file with silence by that amount, normalised it to −14 LUFS, and faded out after the last move.
- Re-checking the final file against the video: 0.000 s off in every window.
- One catch: the m4a's start time made ffmpeg shift it by about 30 ms, so the measured delay
  had to be corrected before the result lined up exactly.

## 4. The neon coach

The coach is the reference dancer's own video turned into a glowing figure
(`tools/make_neon.py`, about 10x real time per song):

- **Segmentation:** MediaPipe's multiclass selfie segmenter (person, hair, skin, face,
  clothes) runs on a tight crop around the dancer, limited to the area near her skeleton.
- **Look:**
  - Skin and face glow white, with no facial features.
  - Clothes stay saturated, and dark areas are tinted with the song's first colour.
  - A white rim light and a neon halo in the song's two colours.
- **Output:** transparent VP9 video (`coach.webm`). The game draws it where the reference
  skeleton is, synced to the song.
- **Cleaning up leaks:** objects in the room (wall toys, posters) kept bleeding into the mask.
  - A **clean background plate** for each segment: a per-pixel median over frames where the
    dancer is far away. Masked pixels that match the empty room are removed, except right on
    her skeleton.
  - Loose blobs that don't touch the body are dropped.
  - A special rule removes a red toy above Rasputin's shoulders.

## 5. Pictograms and the dance track

Each move has a pictogram (a stick figure of its key pose):

- **Choosing the key poses:** I took screenshots of the key poses and ran MoveNet on them
  (`pose_images.mjs`). Each screenshot was matched against the coach video, including its
  mirror image, to find when the pose happens (`find_poses_image.py`, `find_poses.py`).
- **Naming the moves:** I wrote the move names and their order myself (`names.json`).
  `make_pose_moves.py` labels every two-beat step with a pose, using a penalty for switching
  so that names don't flicker between steps.
- **Checking:** `picto_sheet.py` draws each figure next to its screenshot. Where a figure
  looked wrong, I posed it by hand (`hand_poses.json`).

On the play screen:

- **Bottom left:** the current move's name above its pictogram.
- **To its right, the "dance track":** one small stick figure per upcoming move.
  - They all dance in sync with the coach and slide right to left.
  - Each one reaches the waiting slot exactly when the dancer hits that move's key pose,
    and the slot glows as it arrives.

## 6. Look and interface

- **Song select:** a violet starfield, and a round "portal" that previews the coach dancing
  on the song's stage.
- **Section switch:** a record button (or the S key) switches to Scratched Record, and the
  button turns into a shiny CD inside that section.
- **Stage art:** every song has its own (`stage.jpg`), and Rasputin has falling snow.
- **Logo:** "Just Boogie" (`logo.png`). Big headings use the Anton font.
- **Sounds:** menu and countdown sounds are synthesised with Web Audio, so there are no files.
  The rating chimes are turned off because they made the beat sound off.
- **Locked levels:** `ready: false` in `songs.js` locks a song, and `lockNote` sets its label.
  The level shows a padlock and the label, has no preview, and its Dance button is disabled.
  The locked level's media files are also left out of the deployed site.

## 7. Problems worth remembering

- **Python's built-in server broke the game.** `python3 -m http.server` caches files and
  doesn't support byte-range requests. Without range requests the browser can't seek, so audio
  and video silently restarted at 0:00. Fix: `serve.py` (no-cache headers + range requests).
- **VS Code's built-in browser** can't play the transparent coach videos or use the webcam.
  Test in Chrome.
- **Mirrored source video** (Cruisin'): it has to be flipped before tracking, or left and right
  swap.
- **Feet off the frame** in my phone videos: the tracker loses ankles at times. Scoring weights
  legs less, partly for this reason.

## 8. Deployment

The game is deployed the same way as Labs 3 and 5: Dokploy on my Duke VCM VM.

- **Zip:** `deploy-zip.sh` zips the contents of `game/` with `index.html` at the zip root.
  It leaves out the dev server and the locked level's media, which gives a 181 MB zip.
  Earlier labs were 9-21 MB, so I checked Dokploy's upload limits first.
- **Upload:** in Dokploy, a new Application → General → Drop (upload the zip) → Build Type
  Static → Deploy.
- **Domain:** Domains → generated sslip.io domain, port 80, HTTPS with Let's Encrypt.
  HTTPS is required, because browsers only allow the webcam on secure pages.

## 9. Tools and credits

- **Pose tracking:** TensorFlow.js MoveNet (Lightning live, Thunder for references).
- **Segmentation:** MediaPipe selfie segmenter.
- **Audio and video processing:** ffmpeg, Python/NumPy, Node + Puppeteer.
- **Development:** I wrote and debugged the project with Claude Code as a coding assistant.
- **Source material:** the main-stage choreography comes from dance-game recordings used with
  permission. The songs belong to their artists. Stage art is my own. The Scratched Record
  choreographies are mine.

## 10. What's next

- **Playtesting:** more tests with the real camera, to tune the scoring thresholds and the
  timing of the provisional moves.
- **Out the Window:** clean audio.
- **Rasputin:** moves 13-14 (Point Up, Ra Ra Chorus) need a reference video that covers them.
