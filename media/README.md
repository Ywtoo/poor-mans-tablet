# Demo clips

None of these files exists yet, so the READMEs carry no media. Each clip is a
short loop (3–6 s, ≤ ~2 MB) of the gesture named in the file, recorded on the
machine this runs on (KDE Plasma 6 / Wayland, single monitor).

Once they are recorded, the first thing a visitor should see after the title is
one clip — `power-sweep-on-off.gif` or `draw-double-tap.gif` — and the rest go
next to the gesture table. Drop the files here with these exact names and add:

```html
<p align="center"><img src="media/draw-double-tap.gif" alt="Drawing with two quick taps" width="480"></p>
```

| File | What the clip has to prove |
|---|---|
| `pointer-and-click-drag.gif` | One finger slides and the system cursor follows it inside the blue area; then a click-drag with the pad's left button moves a window or selects text — and it is plainly **not** a stroke. |
| `draw-double-tap.gif` | In Krita (or GIMP): two light taps, the finger stays down, a line is drawn while it moves; lift and the stroke ends. |
| `draw-shift-capslock.gif` | The keyboard-driven clip: hold Shift (like for a capital letter) and every tap draws while held; release, it stops. CapsLock on does the same continuously. |
| `eraser-mode.gif` | One finger parked still, the other taps twice → the "ERASER MODE" notification appears and what is drawn next erases; the same taps again go back to writing. |
| `scroll-two-finger.gif` | The swipe clip on a page: two fingers slide together in a browser/PDF and the content follows them, vertically and horizontally, in the direction of the system's own 2-finger setting. |
| `pinch-zoom.gif` | In a browser: spread zooms in, pinch zooms out, hands never leaving the pad. Show the zoom percentage changing, because the point is that the daemon pressed Ctrl itself. |
| `resize-area-three-finger.gif` | With the overlay in frame: one finger parked in a pad corner, two others spreading → the blue rectangle grows and shrinks with its aspect locked; sliding them together moves it. |
| `undo-tap.gif` | A few strokes drawn, a quick three-finger tap, the last stroke disappears — Ctrl+Z reaching the focused app without a keyboard. |
| `power-sweep-on-off.gif` | The on/off swipe: two fingers parked on one edge, a third sweeps down → the blue overlay disappears and the pad is a normal touchpad again; the same sweep brings it back. |
| `four-finger-off.gif` | The emergency exit: the tablet is ON, four fingers go down → it turns itself off through its own shutdown path (buttons released, pad ungrabbed, overlay gone), so the touchpad answers immediately, with no signal and no kill. |

Recording notes:

- `kooha` or any Wayland recorder; capture only the region the mapped area
  covers, so the pointer motion is still readable at 200 px wide.
- Keep the blue overlay in frame wherever it exists: it is what shows the
  pad's edges on screen.
- No sound, no cursor-highlight tricks — the gestures are the point.
- Convert with something like
  `ffmpeg -i in.mkv -vf "fps=15,scale=400:-1:flags=lanczos" -b:v 0 -crf 30 out.gif`.
