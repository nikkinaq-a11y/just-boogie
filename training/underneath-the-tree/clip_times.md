# underneath-the-tree: my own freestyle (Scratched Record)

Source: ~/Downloads/IMG_6451.MOV (iPhone, 4K portrait, 30 fps, song played from a speaker).
Working copy: style_refs/scratched/IMG_6451.mp4 (upright 1080x1920, same timing and audio):

    ffmpeg -i ~/Downloads/IMG_6451.MOV -map 0:v:0 -map 0:a:0 -vf scale=1080:1920 -c:v libx264 -crf 16 -c:a aac -b:a 256k style_refs/scratched/IMG_6451.mp4

Routine time = time in the recording. audioOffset = 0.

## Audio (2026-12-01): clean track

song.mp3 is no longer the phone's room sound. Clean audio from the user: ~/Downloads/"New Recording 109.m4a"
(copy: style_refs/scratched/underneath-clean.m4a, 134.9 s, mono). Cross-correlation (chroma at 10 ms, then onset
envelope at 1 ms, eight 10 s windows over 20-100 s) against IMG_6451's audio: clean time = recording time - 13.212 s,
no drift, so bpm 159.98 stays. The m4a has start_time 0.044 and ffmpeg's filter graph shifts it ~30 ms, so the delay
that lands it exactly is 13182 ms (checked: final song.mp3 vs the video's audio = 0.000 s in every window):

    PRE="adelay=13182:all=1,apad,atrim=0:107,afade=t=out:st=104.5:d=2.5"
    # pass 1: loudnorm=I=-14:TP=-1:LRA=11:print_format=json  -> measured_*; pass 2 with linear=true
    ffmpeg -i style_refs/scratched/underneath-clean.m4a -af "$PRE,loudnorm=I=-14:TP=-1:LRA=11:measured_I=-17.41:measured_TP=-0.26:measured_LRA=6.60:measured_thresh=-27.77:offset=0.36:linear=true,aresample=44100" -ac 2 -c:a libmp3lame -b:a 192k game/songs/underneath-the-tree/song.mp3

Result: 107.0 s, -14.4 LUFS, silence until 13.18 s (play starts at 16.29 s = routine start - 3 s countdown).
Tempo 159.98 BPM (onset comb fit over the dance); beats at 0.163 + k * 0.3750 s.
I'm in place from 16.0 s; the routine runs 19.29-103.0 s.

## How reference.json was made

    node tools/make_reference.mjs --song underneath-the-tree --crop 60,300,960,1620 --from 16.29 --to 103.5 style_refs/scratched/IMG_6451.mp4
    python3 tools/make_choreo.py underneath-the-tree
    python3 tools/make_neon.py training/underneath-the-tree/neon.json

## Moves (from the key-pose screenshots in training/underneath-the-tree/poses, made by tools/make_pose_moves.py)

| Clip | Move folder        | Start  | End    |
|------|--------------------|--------|--------|
| 1    | 01 Intro Bops       |  19.29 |  20.79 |
| 2    | 02 Pump Skips       |  20.79 |  23.04 |
| 3    | 03 Snow Shimmy      |  23.04 |  24.54 |
| 4    | 04 See My Breath    |  24.54 |  26.04 |
| 5    | 05 No Nos           |  26.04 |  32.04 |
| 6    | 06 Give the Presents |  32.04 |  35.79 |
| 7    | 07 No Nos           |  35.79 |  36.54 |
| 8    | 08 Brrrr            |  36.54 |  38.79 |
| 9    | 09 Step Pumps       |  38.79 |  44.79 |
| 10   | 10 Shake Downs      |  44.79 |  50.04 |
| 11   | 11 Boop             |  50.04 |  51.54 |
| 12   | 12 Step Pumps       |  51.54 |  52.29 |
| 13   | 13 Square Steps     |  52.29 |  54.54 |
| 14   | 14 Step Pumps       |  54.54 |  55.29 |
| 15   | 15 See My Breath    |  55.29 |  56.04 |
| 16   | 16 Double Point     |  56.04 |  58.29 |
| 17   | 17 Brrrr            |  58.29 |  67.30 |
| 18   | 18 Swingin'         |  67.30 |  71.05 |
| 19   | 19 Snow Shimmy      |  71.05 |  71.80 |
| 20   | 20 Step Slides      |  71.80 |  73.30 |
| 21   | 21 Double Point     |  73.30 |  77.05 |
| 22   | 22 Snow Shimmy      |  77.05 |  77.80 |
| 23   | 23 Punch Skips      |  77.80 |  80.05 |
| 24   | 24 Snow Shimmy      |  80.05 |  81.55 |
| 25   | 25 Square Steps     |  81.55 |  86.05 |
| 26   | 26 Brrrr            |  86.05 | 101.80 |
| 27   | 27 Give the Presents | 101.80 | 103.00 |

## How the moves and pictograms were made (2026-12-01)

17 key-pose screenshots of the raw video (training/underneath-the-tree/poses/pose_NN.png, in
time order); grouping into 15 names in poses/names.json (from the user's step list):

    node tools/pose_images.mjs training/underneath-the-tree/poses
    python3 tools/find_poses.py underneath-the-tree          # skeleton match is enough for real-camera frames
    (times.json = best match per screenshot; pose 11 picked at 50.96 s, "manual")
    python3 tools/make_pose_moves.py underneath-the-tree --switch 0.08 --z --anchor 0.5 --any-cost 0.03
    (names.json "sequence" = the user's exact order; the ending is {"any": [Brrrr, Snow Shimmy, Give the Presents]})
    python3 tools/make_choreo.py underneath-the-tree
    python3 tools/picto_sheet.py underneath-the-tree
