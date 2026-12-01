# Everytime We Touch (Cascada) with the Applause choreography

Routine time = time in style_refs/cascada/"Screen Recording 2026-11-30 at 7.23.52 AM.mov" (Cascada
lyric video). game/songs/cascada/song.mp3 is its whole sound track, so audioOffset = 0.

## Sources (style_refs/cascada/)

| Recording | What it is | Used for |
|-----------|------------|----------|
| 7.23.52 | Cascada "Everytime We Touch" lyric video (145 s) | song.mp3, routine time |
| 7.08.33 | Just Dance "Applause" with a real dancer (LOLA789DANCE) on the right | poses (right-hand dancer only) |

## Beat grids (onset autocorrelation)

- Applause:  139.85 BPM, beats at 0.202 + k * 0.42904 s (video time)
- Cascada:   141.90 BPM, beats at 0.193 + k * 0.42283 s; music starts at beat 4 (1.88 s)

## Alignment: chorus to chorus

Cascada's chorus starts at beat 68 (28.95 s): the lyric "Cause everytime we touch" appears at ~28 s
and the loudness steps up at beat 68 and stays up (the 0:33-0:36 estimate is the second half of the
chorus, "Can't you feel my heart beat fast", which starts ~35 s). Applause's chorus ("I live for
the applause") starts at beat 109 (46.97 s, from the karaoke highlight). So Applause beat k =
Cascada beat k - 41: Applause 17.79 s lines up with Cascada 0:00, and the phrases line up too
(Cascada phrases start at beats 4 + 8n, Applause's at 45 + 8n). The suggested 0:12-0:15 start
would put the Applause chorus moves 3-5 s after the Cascada chorus begins. To try another start,
change --shift (1 beat = 0.43 s).

The Applause dance is sped up x1.0147 so every move stays on the beat.

## How reference.json was made

    node tools/make_reference.mjs --song cascada --crop 1180,120,760,1046 --from 17.0 --to 155.5 \
        --out training/cascada/track_applause_right.json <7.08.33>
    python3 tools/retime_reference.py --song cascada --track training/cascada/track_applause_right.json \
        --src-beats 0.202:0.42904 --dst-beats 0.193:0.42283 --shift 41 --from-beat 4 --to-beat 316

Track check: 2078 frames, no jumps to the coach (hip centre never jumps more than 0.06 between
frames), mean joint confidence 0.83; the two odd-torso stretches (57.7-58.8, 126.3-127.4 s) are deep
forward bends. The dancer is still dancing when her video ends (155.5 s), which limits the routine
to Cascada beat 316 (133.8 s).

## Speed: 1.15x (song and dance)

The game plays the song 15% faster (pitch kept): song.mp3 = the lyric video's audio with
atempo=1.15, so routine time = lyric-video time / 1.15. Beat grid in game time:
0.1678 + k * 0.36768 s (163.2 BPM). The dance is re-mapped onto that grid with the same --shift:

    ffmpeg -i <7.23.52> -vn -af "atempo=1.15,afade=t=out:st=124.4:d=1.5" -b:a 192k game/songs/cascada/song.mp3
    python3 tools/retime_reference.py --song cascada --track training/cascada/track_applause_right.json \
        --src-beats 0.202:0.42904 --dst-beats 0.1678:0.36768 --shift 41 --from-beat 4 --to-beat 316

(The times in the sections above are at normal speed; divide by 1.15 for game time.)

## Moves (from the key-pose screenshots in training/cascada/poses, made by tools/make_pose_moves.py)

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 Toe Raise        |   1.64 |   3.85 |
| 2    | 02 Reach            |   3.85 |   6.79 |
| 3    | 03 Toe Raise        |   6.79 |  10.46 |
| 4    | 04 Sway             |  10.46 |  11.93 |
| 5    | 05 Reach            |  11.93 |  12.67 |
| 6    | 06 Hi to the Crowd  |  12.67 |  14.88 |
| 7    | 07 Windmill         |  14.88 |  23.70 |
| 8    | 08 Hi to the Crowd  |  23.70 |  27.38 |
| 9    | 09 Shoulder Taps    |  27.38 |  31.05 |
| 10   | 10 X Swoop          |  31.05 |  36.94 |
| 11   | 11 Flying Limbs     |  36.94 |  38.41 |
| 12   | 12 Upupdowndowns    |  38.41 |  40.61 |
| 13   | 13 Rock Guitar      |  40.61 |  42.82 |
| 14   | 14 Upupdowndowns    |  42.82 |  47.23 |
| 15   | 15 Rock Guitar      |  47.23 |  48.70 |
| 16   | 16 Cross Punches    |  48.70 |  50.17 |
| 17   | 17 Rock Guitar      |  50.17 |  60.47 |
| 18   | 18 Toe Raise        |  60.47 |  63.41 |
| 19   | 19 Sway             |  63.41 |  65.61 |
| 20   | 20 Toe Raise        |  65.61 |  69.29 |
| 21   | 21 Hi to the Crowd  |  69.29 |  72.97 |
| 22   | 22 Windmill         |  72.97 |  75.91 |
| 23   | 23 Hi to the Crowd  |  75.91 |  86.20 |
| 24   | 24 Shoulder Taps    |  86.20 |  89.88 |
| 25   | 25 X Swoop          |  89.88 |  95.03 |
| 26   | 26 Hi to the Crowd  |  95.03 |  97.97 |
| 27   | 27 Rock Guitar      |  97.97 | 100.91 |
| 28   | 28 Upupdowndowns    | 100.91 | 103.85 |
| 29   | 29 Rock Guitar      | 103.85 | 106.06 |
| 30   | 30 Cross Punches    | 106.06 | 111.21 |
| 31   | 31 Rock Guitar      | 111.21 | 112.68 |
| 32   | 32 Dance Like Nobody's Watching | 112.68 | 116.28 |

## How the moves and pictograms were made (2026-11-30)

Key-pose screenshots (one per distinct move) in training/cascada/poses/pose_NN.png:

    node tools/pose_images.mjs training/cascada/poses                     # MoveNet on the screenshots
    python3 tools/find_poses_image.py cascada <old coach.webm>             # when each pose happens -> times.json
    python3 tools/make_pose_moves.py cascada --switch 0.1 --z   # move table + pictos.json
    python3 tools/make_choreo.py cascada
    python3 tools/picto_sheet.py cascada                                   # poses/pictos_check.png

Moves are named by poses/names.json (move name -> screenshot numbers), else "Pose N"; repeats share the name and figures.
hand_poses.json (if present) replaces a figure with hand-set angles. times.json entries
marked "manual" were picked by eye.
