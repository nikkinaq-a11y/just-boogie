# Cruisin' for a Bruisin': move timing

Routine time = time in style_refs/cruisin/"Screen Recording 2026-11-29 at 5.20.58 PM.mov" (the game
level). game/songs/cruisin/song.mp3 is that recording's whole sound track, so audioOffset = 0.
Tempo 163.75 BPM (onset autocorrelation of the song); beats at 20.174 + k * 0.3664 s.

## Sources (style_refs/cruisin/)

| Recording | What it is | Used for |
|-----------|------------|----------|
| 5.20.58 | the game level (song audio) | song.mp3, routine time |
| 5.27.53 | slow breakdown, MIRRORED (wall sign reads backwards), dancer facing camera | poses |
| 5.29.54 | full speed, split screen Front / Back; the dancer turns at ~20.6 s | timing |

The tutorial teaches one 12-bar section of the song (48 beats, 17.58 s) plus a short ending, not the
whole level. Full-speed audio matched against the game audio (32-band spectra, 5 s windows):

- full-speed 3.0-20.6 s (Front panel faces her)  -> routine = t + 49.51
- full-speed 20.6-40.8 s (Back panel faces her) -> routine = t + 31.94  (same music, run again)

The slow video runs the section twice (slow 12.9-37.8 and 41.6-62.9 s, each matching at 0.77),
then turns around (63-66 s) and teaches the ending.

## How reference.json was made

    # skeleton tracks (MoveNet Thunder, 15 fps)
    node tools/make_reference.mjs --song cruisin --crop 0,0,1040,1166    --from 3 --to 41 --out training/cruisin/track_full_left.json  <5.29.54>
    node tools/make_reference.mjs --song cruisin --crop 1040,0,1040,1166 --from 3 --to 41 --out training/cruisin/track_full_right.json <5.29.54>
    node tools/make_reference.mjs --song cruisin --crop 480,60,1120,1106 --from 7.5 --to 77.9 --out training/cruisin/track_slow.json   <5.27.53>

    # slow run 2 (flipped to a camera view), time-warped onto both full-speed runs
    python3 tools/warp_reference.py --song cruisin --slow training/cruisin/track_slow.json --slow-range 38:78 --flip-slow \
        --timing training/cruisin/track_full_left.json:49.51:3.0:20.6 \
        --timing training/cruisin/track_full_right.json:31.94:20.6:40.8
    cp game/songs/cruisin/reference.json training/cruisin/part_main.json

    # the ending (69.4-72.7) didn't warp (the slow ending doesn't line up; match 0.54), so it uses
    # the full-speed Back panel directly; then join
    python3 tools/join_references.py --song cruisin \
        training/cruisin/part_main.json:52.51:69.4 training/cruisin/part_ending_fullspeed.json:69.4:72.7

Warp quality (training/cruisin/warp.json): mean match 0.74 with the full-speed dancer (the two
full-speed runs agree with each other at 0.76), 0.73-0.90 from 54.5 s on; the first 2 s (52.5-54.5,
the tutorial's "Full Speed" title) match only ~0.5. Flipping the slow video matters: unflipped 0.60.

## Moves (from the key-pose screenshots in training/cruisin/poses, made by tools/make_pose_moves.py)

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 High/Low Clap    |  52.51 |  55.44 |
| 2    | 02 Shuffle Snaps    |  55.44 |  58.37 |
| 3    | 03 Hip Flicks       |  58.37 |  60.57 |
| 4    | 04 Cross and Snaps  |  60.57 |  64.24 |
| 5    | 05 X Thrusts        |  64.24 |  66.43 |
| 6    | 06 Jolly Knees      |  66.43 |  67.90 |
| 7    | 07 Flick and Turns  |  67.90 |  69.36 |
| 8    | 08 Rock Out         |  69.36 |  72.60 |

## How the moves and pictograms were made (2026-11-30)

Key-pose screenshots (one per distinct move) in training/cruisin/poses/pose_NN.png:

    node tools/pose_images.mjs training/cruisin/poses                     # MoveNet on the screenshots
    python3 tools/find_poses_image.py cruisin <old coach.webm>             # when each pose happens -> times.json
    python3 tools/make_pose_moves.py cruisin --switch 0.05   # move table + pictos.json
    python3 tools/make_choreo.py cruisin
    python3 tools/picto_sheet.py cruisin                                   # poses/pictos_check.png

Moves are named by poses/names.json (move name -> screenshot numbers), else "Pose N"; repeats share the name and figures.
hand_poses.json (if present) replaces a figure with hand-set angles. times.json entries
marked "manual" were picked by eye.
