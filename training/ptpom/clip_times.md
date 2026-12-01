# ptpom: my own freestyle (Scratched Record)

Source: ~/Downloads/IMG_6452.MOV (iPhone, 4K portrait, 30 fps, song played from a speaker).
Working copy: style_refs/scratched/IMG_6452.mp4 (upright 1080x1920, same timing and audio):

    ffmpeg -i ~/Downloads/IMG_6452.MOV -map 0:v:0 -map 0:a:0 -vf scale=1080:1920 -c:v libx264 -crf 16 -c:a aac -b:a 256k style_refs/scratched/IMG_6452.mp4

Routine time = time in the recording. game/songs/ptpom/song.mp3 is the recording's own sound, so audioOffset = 0.
Tempo 166.02 BPM (onset comb fit over the dance); beats at 0.163 + k * 0.3614 s.
I'm in place from 20.5 s; the routine runs 21.85-103.0 s.

## How reference.json was made

    node tools/make_reference.mjs --song ptpom --crop 40,220,900,1700 --from 20.5 --to 103.5 style_refs/scratched/IMG_6452.mp4
    python3 tools/make_choreo.py ptpom
    python3 tools/make_neon.py training/ptpom/neon.json

## Moves (from the key-pose screenshots in training/ptpom/poses, made by tools/make_pose_moves.py)

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 Cross Bobs       |  21.85 |  29.08 |
| 2    | 02 Hip Steps        |  29.08 |  34.14 |
| 3    | 03 Move an' Shake   |  34.14 |  42.09 |
| 4    | 04 Hammy Fingers    |  42.09 |  44.98 |
| 5    | 05 Rodeo            |  44.98 |  48.59 |
| 6    | 06 Hip Steps        |  48.59 |  50.76 |
| 7    | 07 Jive             |  50.76 |  52.21 |
| 8    | 08 Hip Steps        |  52.21 |  53.65 |
| 9    | 09 Move an' Shake   |  53.65 |  59.44 |
| 10   | 10 Twist Steps      |  59.44 |  65.22 |
| 11   | 11 Hip Steps        |  65.22 |  69.56 |
| 12   | 12 No No            |  69.56 |  75.34 |
| 13   | 13 TAIH             |  75.34 |  78.23 |
| 14   | 14 Hip Steps        |  78.23 |  79.67 |
| 15   | 15 Move an' Shake   |  79.67 |  82.57 |
| 16   | 16 No No            |  82.57 |  88.35 |
| 17   | 17 Cross Bobs       |  88.35 |  91.24 |
| 18   | 18 Hip Steps        |  91.24 |  92.68 |
| 19   | 19 Jive             |  92.68 | 103.00 |

## How the moves and pictograms were made (2026-12-01)

Key-pose screenshots (one per move, where it first appears) in training/ptpom/poses/pose_NN.png:

    node tools/pose_images.mjs training/ptpom/poses
    python3 tools/find_poses_image.py ptpom game/songs/ptpom/coach.webm      # -> times.json
    python3 tools/make_pose_moves.py ptpom --switch 0.08 --intro-order --min-steps 2
    python3 tools/make_choreo.py ptpom
    python3 tools/picto_sheet.py ptpom

times.json: Rodeo (pose 5, 46.27 s) and TAIH (pose 9, 76.5 s) picked by eye ("manual").
--intro-order: a move can't appear more than 4 s before its own screenshot (taken at first
appearance). --min-steps 2: moves shorter than 2 steps fold into the one before.
