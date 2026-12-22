# The page

Any HTML page works if it plays its demo without help. Filming adds one line per action.

```js
window.cue?.('click')                      // now
window.cue?.('confirm', { offset: 0.2 })   // the sound lands 0.2 s later
window.cue?.('loop')                       // a new round starts here (only with --loop)
```

## Cue types

| type | also accepted | for |
| --- | --- | --- |
| `click` | `tap` `press` | a press |
| `select` | `toggle` | a choice moves |
| `tick` | `hover` `scrub` | hover, each step of a drag |
| `open` `close` | `in` `out` | a menu, popover or panel |
| `confirm` | `send` `save` | the action went through |
| `resolve` | `done` `success` | something is finished |
| `attention` | `alert` | someone is needed |
| `blocked` | `error` | something failed |

Options: `offset` seconds, `gain_db`, `pan` from −1 to 1, `voice` to borrow another type's sound.

## Time

The recorder replaces the clock. `setTimeout`, `requestAnimationFrame`, `performance.now()`, `Date`, CSS transitions, CSS animations and WAAPI all move one frame at a time.

- Take the elapsed time from `performance.now()`. Do not count frames.
- Avoid `<video>`, GIFs, Lottie players with their own worker, and network calls during the demo. They run on real time.
- Load fonts and images from local files. The recorder waits for fonts.
- Set random values once with a fixed seed.

## A loop without a visible seam

- The first round is a rehearsal. The second is filmed, up to the start of the third.
- End in the state you started from, cursor included. Undo changes while the cursor travels home.
- Keep about 0.4 s still before the seam.
- Sounds near the end continue over the start on their own.

## Cursor and pace

- Move in 400 to 600 ms with a slight arc, wait about 90 ms between press and release.
- Give the result more time than the action. Hold the last state for about a second.
- Aim the cursor with `getBoundingClientRect()`, so it still hits after a layout change.
- Fill half to three quarters of the frame with the component. Small text disappears on a phone.
