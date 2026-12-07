# Sci-fi — space, cyberpunk, near-future, first contact

**Promise:** scale and wonder — a human small against a system, a ship, a city, an idea. The genre
alternates **vast** and **intimate**: the scale shot makes the face shot matter.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` |
| generations | 4–5 × 8–12 s |
| cuts / generation | 2; ASL 4–5 s, with one long scale shot per episode |
| favoured cuts | **scale wide** (tiny figure, huge structure), CU lit by an interface, insert of tech, reveal cut, match cut (organic ↔ machine) |
| forbidden | showing the alien/AI fully in the first generation, readable UI text |
| camera | slow push-in towards the impossible thing, slow lateral track along the structure, slow drift in zero-g |
| light | motivated by the tech: screen glow on faces, neon (cyberpunk), hard white sun with black shadows (space), volumetric beams |
| grade | `scifi` (cool) or `tealorange` (cyberpunk with neon) |
| music | analog synth pads, deep pulses, choir pad, 70–100 bpm |
| title | URW Gothic Book, wide-tracked caps, thin, white, centred |
| dialogue rule | **kept** — CU for lines, the face lit by the tech it is talking about |

## Structure — the wonder curve

| gen | beat | cuts |
|---|---|---|
| G1 | the human, small, at work (MCU, interface light) → the scale wide: the structure dwarfs them | 1–2 |
| G2 | the anomaly: insert of a reading / a signal / a glow → CU, she notices, one line | 2 |
| G3 | approach: lateral track along the structure → POV of the thing, partly hidden | 2 |
| G4 | the reveal: push-in completes, the thing in full (or nearly) → reaction CU, awe | 2 |
| G5 | consequence / the question: held wide, figure tiny → `black` | 0–1 |

## Directing techniques

- **Scale against a referent.** A figure the size of a fingernail beside a door the height of a
  building: `she is tiny at the bottom of frame, the hull rising out of frame above her`. In 9:16
  this is the vertical frame's best shot.
- **Interface light as key light.** `the blue glow of the console is the only light on her face`
  — it ties the human to the machine. Never ask for readable text on screens.
- **Practicals and haze.** `volumetric light beams through haze`, `neon reflected in wet ground`
  (cyberpunk) — the atmosphere sells the world more than the props.
- **Symmetry for the institutional.** Corridors, hangars and control rooms framed dead centre,
  one-point perspective — the system is ordered, the human is not.
- **Reveal in layers.** Silhouette → partial → full across generations; each generation shows
  more. Keep the reveal object in a prop sheet so it is the same thing.
- **Match cut organic ↔ machine.** An eye → a lens, a planet → a pupil; same framing across the cut.
- **Zero-g** is a slow drift with hair and loose objects floating: `her hair floats, a pen drifts
  past the lens; camera drifting slowly`.

## Performance & voice

Voice core: precise, calm, professional — cracking into awe. Arc: ROUTINE → CURIOSITY → AWE
(slower, softer) → RESOLVE. Anti-targets: `NOT a robotic voice, NOT a movie-trailer voice`. For an
AI or ship's voice use `(N1)` off-screen: `calm, even, synthetic warmth, slight processed sheen`.

## Sound

Hums, life support, servo whirs, the hollow room tone of metal spaces; in space exteriors — the
classic choice is near-silence plus the suit's breathing.

## Music (ACE-Step)

```
tags: cinematic sci-fi ambient, analog synth pads, deep pulsing bass, shimmering arpeggios, distant choir pad, vast, awe, slow build
lyrics: [intro][build][swell - full][outro]   (instrumental)
bpm: 80   key: C minor
```
Cyberpunk variant: `dark synthwave, gated drums, saw bass, neon noir` at 100 bpm.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=scifi; LETTERBOX=1
TAILS=("" "" "" "" "black:2.0")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/URWGothic-Book.otf
TITLE='S I G N A L'; TITLE_COLOR=0xE6F1FF; BORDER=0; TITLE_SIZE=70; TITLE_Y=0.47
MUSIC_VOL=0.32; DUCK_RATIO=8
```
(Fake letter-spacing with spaces in the text — drawtext has no tracking option.)

## Traps & constraints

- Screens fill with fake text → `screens glow with abstract shapes and light, no readable text or
  digits`.
- Space exteriors gain an atmosphere (blue sky, clouds) → `black sky, no atmosphere, hard sunlight,
  pin-sharp stars`.
- The structure changes shape across generations → put it on an environment sheet for the
  establishing generation, then chain from its last frame (sheet out, structure named in `SCENE`).
