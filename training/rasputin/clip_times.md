# Rasputin move clips: where each one sits in the original recording

Source: ~/Downloads/Screen Recording 2026-11-27 at 9.56.45 AM.mov (119.3 s, no audio)
Times in seconds. Found by frame matching against "Final Lab/... - N.mov".

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 Hand on Heart   | 20.23  | 31.28  |
| 2    | 02 Wave High       | 31.30  | 46.62  |
| 3    | 03 Kick and Crouch | 46.60  | 54.77  |
| 4    | 04 Arms Wide Squat | 54.77  | 61.90  |
| 5    | 05 Low Arm Swing   | 61.90  | 69.73  |
| 6    | 06 Hands Up        | 69.73  | 73.88  |
| 7    | 07 Punch Lean      | 73.90  | 77.47  |
| 8    | 08 Muscle Flex     | 77.47  | 81.27  |
| 9    | 09 Punch Out       | 81.27  | 85.05  |
| 10   | 10 Preacher        | 85.03  | 88.83  |
| 11   | 11 Hip Swing       | 88.83  | 92.75  |
| 12   | 12 Cossack Hop     | 92.77  | 98.53  |
| 13   | 13 Point Up        | 98.53  | 100.37 |
| 14   | 14 Ra Ra Chorus    | 100.37 | 113.03 |

## Extra recordings (real dancers), added with tools/add_recording.py

Offset = time in the table above minus time in that recording. Found by matching the
coach (10.24.33) or the dancer's motion (10.27.57) against the original, then checked
by eye with side-by-side frames.

| Recording | Tag   | Offset | Used part | Crop (x,y,w,h)  | Moves covered |
|-----------|-------|--------|-----------|-----------------|---------------|
| 10.24.33  | r1024 | 50.95  | 1-27.5 s  | 100,580,812,788 | 03-07         |
| 10.27.57  | r1027 | 13.15  | 2.5-end   | 100,0,912,1118  | 01-12         |
| 10.26.17  | -     | -      | not used  | -               | freestyle, doesn't follow the routine |

Both dancers already face the same way as the coach (mirror view), so no flipping.

    python3 tools/add_recording.py --song rasputin --tag r1024 --offset 50.95 \
        --crop 100,580,812,788 --from 1 --to 27.5 ~/Downloads/"Screen Recording 2026-11-27 at 10.24.33 AM.mov"
    python3 tools/add_recording.py --song rasputin --tag r1027 --offset 13.15 \
        --crop 100,0,912,1118 --from 2.5 ~/Downloads/"Screen Recording 2026-11-27 at 10.27.57 AM.mov"

## Song audio (game/songs/rasputin/song.mp3)

Taken from style_refs/rasputin/"Screen Recording 2026-11-29 at 4.21.24 PM.mov" (131 s, has sound),
the whole audio track from t = 0. That recording shows the same coach routine, so it was
aligned by cross-correlating the coach's motion (centre of frame, 20 fps) against the
9.56.45 original: recording time = routine time + 0.60 (correlation 0.77, next-best lag
-1.30 at 0.67). Checked by eye at routine 50.3, 50.6, 96.1, 96.4 s: same pose, same lyric.
So audioOffset = 0.60 in game/songs.js.
