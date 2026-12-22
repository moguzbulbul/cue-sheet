# Cue Sheet

A Claude skill that films a working interface and puts a sound on every action.

Created by **Oğuz** · [@moguzbulbul](https://x.com/moguzbulbul) · [oguz.design](https://oguz.design) · [copytaste.ai](https://copytaste.ai)

Your page says when something happens. Cue Sheet films it frame by frame, then places a click, tick or confirm at exactly those moments. Nobody drags audio around on a timeline.

```js
button.addEventListener('click', () => { window.cue?.('click'); save() })
```

## What you get

- **A clean film.** The browser clock is stopped and moved one frame at a time, so 60 fps stays 60 fps on any computer.
- **A seamless loop.** Picture and sound both run across the seam.
- **Sound that needs no licence.** Every built-in UI sound is made in code. So is the optional music.
- **Your own track, if you have the rights.** Drums are softened, and the music dips a little at each action.

## Install in Claude Code

```sh
git clone https://github.com/moguzbulbul/cue-sheet ~/.claude/skills/cue-sheet
```

You need Node 20+, Python 3.10+ and FFmpeg. Claude asks before it installs anything else.

## Try it

> Use cue-sheet to film this prototype as an 8-second loop. Open the menu, pick a filter, save. UI sounds only.

> Use cue-sheet to put soft generated music and click sounds on this silent demo.

Or run the example by hand from this folder:

```sh
npm install && npx playwright install chromium
python3 -m pip install -r requirements.txt
node scripts/record.mjs examples/quiet-hours/index.html quiet.mp4 --loop
python3 scripts/sound.py quiet.mp4 quiet.cues.json quiet-sound.mp4 --mix score --mood warm
python3 scripts/check.py quiet-sound.mp4 quiet.cues.json proof.png
```

## Sound options

| option | what you hear |
| --- | --- |
| `--mix native` | UI sounds only |
| `--mix minimal` | only the key moments |
| `--mix ambient` | UI sounds over a still pad |
| `--mix score` | UI sounds over music written in code: `warm`, `night` or `bright` |
| `--music track.mp3` | UI sounds over your track |
| `--loud` | the same mix, louder, for phones and social feeds |
| `--samples folder` | your own sound files instead of the built-in sounds |

## Built with, and thanks to

Nothing below is copied into this repository. Each is installed from its own source, under its own licence.

| project | used for | licence |
| --- | --- | --- |
| [Playwright](https://github.com/microsoft/playwright) | filming the page | Apache 2.0 |
| [FFmpeg](https://ffmpeg.org/legal.html) | video and audio encoding | LGPL, or GPL with x264 |
| [NumPy](https://github.com/numpy/numpy), [SciPy](https://github.com/scipy/scipy) | making the sounds | BSD 3-Clause |
| [earshot](https://github.com/Leonxlnx/earshot) by Leon Lin, optional | more sound effects | MIT |
| [Cinetic](https://github.com/Leonxlnx/cinetic) by Leon Lin, optional | finding licensed music | MIT |

Music you add keeps its own licence. Check it before you publish. [How to choose a track](references/music.md).

## From the same maker

- **[copytaste](https://copytaste.ai)**: good taste, made transferable. Give your AI agent a design worth building.
- **[Storyboard](https://github.com/moguzbulbul/storyboard-animation)**: turn an interface into a short film with camera moves.
- **[Blueprint Before/After](https://github.com/moguzbulbul/blueprint-animation)**: explain a redesign step by step.

New work and experiments are on X: [@moguzbulbul](https://x.com/moguzbulbul).

## Licence

[MIT](LICENSE). Films you make with it are yours.
