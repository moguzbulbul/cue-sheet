---
name: cue-sheet
description: Film a working HTML interface as a short product video and put a sound on every action, with optional music. Use when someone wants a UI demo video, a seamless loop of a component or prototype, click and confirm sounds matched to what happens on screen, or new sound or music on an existing silent screen film. Not for talking-head editing, live screen recording or designing the interface itself.
---

# Cue Sheet

Three steps. The page says when something happens, the recorder films it frame by frame, and the sound tool places a sound at each of those moments. Nobody lines up audio by hand.

`<S>` is the folder of this file. Keep working files in the user's project and give every output a new name.

## 0. Check the tools

Node 20+, Python 3.10+, FFmpeg with libx264. In the user's project, not in this folder:

```sh
npm install playwright@1.63.0 && npx playwright install chromium
python3 -m pip install -r <S>/requirements.txt
```

Tell the user what you are about to install and wait for a yes if anything is missing.

## 1. Prepare the page

Read [references/page.md](references/page.md). In short:

- The page plays the demo by itself: a drawn cursor, one task, one clear result.
- Next to each action it calls `window.cue?.('click')`. Without the recorder the call does nothing.
- For a loop it calls `window.cue?.('loop')` where each round starts, and the last frame leads back into the first.

Pick one thing the viewer should understand. Six to twelve seconds is plenty. Never use real names, accounts or client data in the demo. Say so when the data is made up.

[examples/quiet-hours](examples/quiet-hours/index.html) is a complete page to copy the pattern from.

## 2. Film it

```sh
node <S>/scripts/record.mjs demo.html silent.mp4 --loop
node <S>/scripts/record.mjs demo.html silent.mp4 --seconds 9      # plays once
```

This writes `silent.mp4` and `silent.cues.json`. The browser clock is stopped and moved one frame at a time, so nothing stutters. Defaults are 1600 × 1200, 60 fps, captured at double size. Open the cue file and compare it with what the page does before going on.

## 3. Add sound

Ask which of these the user wants if the brief does not say. Suggest the first.

| | command | what it is |
| --- | --- | --- |
| UI sounds only | `--mix native` | short, dry, quiet. Suits serious product work |
| Key moments | `--mix minimal` | only confirm, done, attention and blocked, over faint room tone |
| Still pad | `--mix ambient` | UI sounds over one held chord |
| Generated music | `--mix score --mood warm` | keys, bass and brushes written in code to fit the length. Also `night`, `bright` |
| A real track | `--music track.mp3 --offset 12 --credit "…"` | drums softened, lowered a little at each action |

```sh
python3 <S>/scripts/sound.py silent.mp4 silent.cues.json film.mp4 --mix native
```

The picture is copied, so new sound never costs image quality. Every built-in sound and all the generated music come from this script and need no licence.

Without `--loud` the film stays quiet, which suits a portfolio page. Add `--loud` for phones and social feeds.

For other sounds or a real track read [references/music.md](references/music.md) first. **Use a track only when its licence allows it in a published video.** A song from YouTube or a streaming service does not. If the user hands you one, say so and offer the generated score or a licensed track.

Fine-tune in the cue file, not by moving audio: `{"time": 5.8, "type": "click", "gain_db": -4, "pan": 0.2, "offset": 0.1}`. Repeated actions such as scrubbing should be quieter than single ones. Leave some movements silent.

## 4. Check

```sh
python3 <S>/scripts/check.py film.mp4 silent.cues.json proof.png
```

It checks length, sync, level, peaks and the loop seam, and saves the frame just after each cue. Look at the proof: each frame should show the action its sound belongs to. You cannot hear the film. Ask the user to listen once on speakers and once on a phone, and say that you have not.

Deliver the film, the credits file if there is one, and one line about any made-up data. Publish only when the user asks.
