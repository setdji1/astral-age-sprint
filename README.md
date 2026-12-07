# Astral Age Sprint: One Minute of Star Magic

[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/setdji1/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/setdji1/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
made end to end by the program in this repository for
[make.fun's Astral Age Sprint: One Minute of Star Magic bounty](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

## What it is

A hooded traveller stands before a glowing sigil sun, walks a chrome
monolith corridor, crosses a crystal grove, casts a star-spiral spell,
gazes at a floating chrome pyramid beneath a ringed planet, crosses a
bridge of light under aurora ribbons, and is remembered on a mountain peak
beneath the great mandala — "ASTRAL AGE".

Every visual and every sound is generated procedurally by
[`generate_video.py`](generate_video.py) (PIL + numpy + ffmpeg): nebula
skies, chrome geometry, glowing sigils, twinkling stars, and the original
hooded traveller character. The soundtrack is a synthesized ambient pad —
slow Cmaj9 / Am9 / Fmaj9 / Gadd9 chords with a soft pentatonic arpeggio —
computed with numpy, no borrowed music. Nothing in the video is borrowed
footage, art, music, or a character from another property.

## Files

- `video.mp4` — the finished video: 720x1280, 24 fps, 60 s, H.264 + AAC.
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  exact commands in the competition rules.
- `generate_video.py` — the program that renders the video and its audio.
- `main.py` — the entry point: copies `keyframes.jpg` to
  `/output/entry.png` (honours `MAKEFUN_OUTPUT_DIR`) and prints its path.

## Reproduce

```sh
python3 generate_video.py   # writes video.mp4 (and audio.wav)
```

Then make the stills sheet exactly as the rules prescribe:

```sh
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
```
