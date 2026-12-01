# out-the-window: my own freestyle (Scratched Record)

Source: ~/Downloads/IMG_6453.MOV (iPhone, 4K portrait, 30 fps, song played from a speaker).
Working copy: style_refs/scratched/IMG_6453.mp4 (upright 1080x1920, same timing and audio):

    ffmpeg -i ~/Downloads/IMG_6453.MOV -map 0:v:0 -map 0:a:0 -vf scale=1080:1920 -c:v libx264 -crf 16 -c:a aac -b:a 256k style_refs/scratched/IMG_6453.mp4

Routine time = time in the recording. game/songs/out-the-window/song.mp3 is the recording's own sound, so audioOffset = 0.
Tempo 191.92 BPM (onset comb fit over the dance); beats at 0.047 + k * 0.3126 s.
I'm in place from 14.0 s; the routine runs 14.74-106.5 s.

## How reference.json was made

    node tools/make_reference.mjs --song out-the-window --crop 80,220,1000,1700 --from 14.0 --to 107.0 style_refs/scratched/IMG_6453.mp4
    python3 tools/make_choreo.py out-the-window
    python3 tools/make_neon.py training/out-the-window/neon.json

## Moves (from the key-pose screenshots in training/out-the-window/poses, made by tools/make_pose_moves.py)

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 Ukulele          |  14.74 |  19.74 |
| 2    | 02 Fiddle           |  19.74 |  22.24 |
| 3    | 03 Ukulele          |  22.24 |  27.25 |
| 4    | 04 Fiddle           |  27.25 |  32.25 |
| 5    | 05 Go Wild          |  32.25 |  37.25 |
| 6    | 06 Punch Skips      |  37.25 |  39.75 |
| 7    | 07 Step Ups         |  39.75 |  42.25 |
| 8    | 08 Boogies          |  42.25 |  43.50 |
| 9    | 09 Circle Jacks     |  43.50 |  53.51 |
| 10   | 10 Raise Jacks      |  53.51 |  54.76 |
| 11   | 11 Excited Ukulele  |  54.76 |  57.26 |
| 12   | 12 Baby Hops        |  57.26 |  62.89 |
| 13   | 13 Reach Hops       |  62.89 |  67.89 |
| 14   | 14 Boogies          |  67.89 |  68.51 |
| 15   | 15 Circle Pumps     |  68.51 |  69.76 |
| 16   | 16 Jive             |  69.76 |  72.26 |
| 17   | 17 Circle Pumps     |  72.26 |  74.77 |
| 18   | 18 Jive             |  74.77 |  76.02 |
| 19   | 19 Oogie Woogie     |  76.02 |  84.77 |
| 20   | 20 Movin' and Groovin' |  84.77 |  87.90 |
| 21   | 21 Oogie Woogie     |  87.90 |  92.27 |
| 22   | 22 Excited Ukulele  |  92.27 |  94.77 |
| 23   | 23 Baby Hops        |  94.77 |  96.65 |
| 24   | 24 Freeze!          |  96.65 |  99.78 |
| 25   | 25 Really Go Crazy! |  99.78 | 106.50 |

## How the moves and pictograms were made (2026-12-01)

16 raw-video screenshots in training/out-the-window/poses (they arrived in reverse time order,
except pose 1 = Ukulele at the start). poses/names.json maps names -> screenshots, plus:
- "Excited Ukulele": {"same_as": "Ukulele", "after": 54} (a renamed repeat, Ukulele figure)
- "Freeze!": {"from": 96.6, "to": 99.6} (no screenshot; the stretch where the dancer is still)
- "sequence": the user's exact 25-move order, fitted to the steps in order (best match)

    node tools/pose_images.mjs training/out-the-window/poses
    python3 tools/find_poses.py out-the-window          # -> matches.json; times.json from it (pose 1 at 15.47 s, manual)
    python3 tools/make_pose_moves.py out-the-window --switch 0.08 --z
    python3 tools/make_choreo.py out-the-window
    python3 tools/picto_sheet.py out-the-window
