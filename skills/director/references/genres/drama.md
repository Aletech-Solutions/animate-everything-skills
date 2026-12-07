# Drama — family, relationships, character study

**Promise:** the pause after the line is the scene. Drama lives on faces and subtext: what the
character *doesn't* say, and the shot that holds while they decide not to say it.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 (`LETTERBOX=1` for a film feel); 9:16 for intimate monologue shorts |
| generations | 3–4 × 9–12 s |
| cuts / generation | 1–2; ASL 5–7 s, the longest of the narrative genres |
| favoured cuts | CU, **reaction cut held**, shot-reverse-shot with matched sizes, held single, insert of a meaningful object |
| forbidden | cut on action for energy, jump cuts, fast montage, wide shots during the emotional peak |
| camera | locked; very slow push-in as the emotion rises (complete before the line) |
| light | naturalistic and motivated — window light, a single lamp; soft, with real shadow; contrast follows the mood |
| grade | `drama` |
| music | sparse piano or solo cello, 60–75 bpm, enters late |
| title | P052 Roman or C059, small, off-white, lower third or end card on black |
| dialogue rule | **kept and extended** — CU for the line, then **hold the face after it** (1.5–2 s of silence) |

## Structure — pressure, crack, aftermath

| gen | beat | cuts |
|---|---|---|
| G1 | the room, the distance between them (wide two-shot, she's on the far third) → MCU, the polite surface line | 1 |
| G2 | the subtext: an insert of the object (the letter, the ring, the empty chair) → CU, the line that almost says it | 2 |
| G3 | the crack: slow push-in on her face, the real line, then the held silence | 1 |
| G4 | aftermath: the reaction (S2), held → wide again, the distance changed → `black:1.5`, title | 1 |

## Directing techniques

- **Shot sizes are emotional distance.** Start wide (they are apart, guarded), get tighter as the
  defences drop, return to wide for the aftermath. Plan shot sizes as a curve over the episode.
- **Matched singles.** In a shot-reverse-shot, both singles are the same size and lens — until
  one character gains power, then they get the tighter frame.
- **Hold after the line.** Write `her lips close; she holds his gaze; nothing moves for a full beat
  as the shot holds` — 1.5–2 s of budget per line on top of the line itself.
- **The meaningful insert.** One object carries the subtext; cut to it instead of explaining.
- **Negative space for loneliness.** A single figure small in a large frame, on the edge third.
- **Eyeline just off the lens.** `her eyes land just past the lens` — close, but never confessional
  to the audience.
- **Two speakers, two generations or a strict one-per-shot.** Never both mouths moving in one shot.

## Performance & voice

Voice core: specific, unadorned, quiet. Arc: HELD-IN → STRAINED (a catch in the throat) → BREAK
(the true line, almost too quiet) → STILLNESS. Anti-targets: `NOT theatrical, NOT crying loudly,
NOT a monologue read`. Ask for breath, a catch, a swallowed word — not tears.

## Sound

Room tone with life in it (a clock, a fridge, a distant street) — and it falls away at the crack.
Dialogue very close and dry. Music enters only after the key line.

## Music (ACE-Step)

```
tags: intimate solo piano, sparse, felt piano, soft cello, melancholic, cinematic drama, slow, lots of space between notes
lyrics: [instrumental]   bpm: 66   key: A minor
```
`MUSIC_VOL=0.24`, `MUSIC_FADE_IN=6.0` (the score arrives late, during G2–G3), `DUCK_RATIO=10`.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=drama; LETTERBOX=1
TAILS=("" "" "" "black:2.5")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/C059-Roman.otf
TITLE_COLOR=0xEDE8DF; BORDER=0; TITLE_SIZE=58; TITLE_Y=0.47
TITLE_GEN=3; TITLE_START=<gen 4 length + 0.4>; TITLE_END=<gen 4 length + 2.3>; TITLE_FADE=0.6
MUSIC_VOL=0.24; MUSIC_FADE_IN=6.0; MUSIC_FADE_OUT=2.5
```

## Traps & constraints

- H3 over-acts sadness (sobbing) → `restrained; no tears falling, no sobbing; the emotion stays
  in the eyes and the breath`.
- The silence after a line gets filled with an extra line → `after the line, nobody speaks until
  the end of the shot`.
- Continuity of the room across generations matters more here — chain every generation that
  stays in the room.
