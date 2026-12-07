# Noir — detective, mystery, neo-noir

**Promise:** the shadow knows more than the detective. Noir is **light as morality** — hard light,
deep shadow, venetian-blind stripes — and a world-weary voice telling you it's already too late.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` |
| generations | 4 × 9–12 s |
| cuts / generation | 2; ASL 4–5 s |
| favoured cuts | **low-key CU** half in shadow, insert of the clue, OTS through smoke, the silhouette in a doorway, the reveal cut |
| forbidden | bright fill light, saturated colour (classic noir), comic timing |
| camera | locked, low angles, slow push-in on the clue; lateral track along a rainy street |
| light | hard single source: blinds stripes, a desk lamp, a streetlight through rain; wet reflective streets; smoke catching light |
| grade | `noir` (black and white) — or `tealorange` for neo-noir colour |
| music | smoky jazz — muted trumpet, upright bass, brushed drums, 60–80 bpm |
| title | Nimbus Roman Bold or Courier-like Nimbus Mono PS Bold, white, centred on black |
| dialogue rule | **kept + voiceover** — the detective's `(N1)`-style inner monologue over images, plus clipped lines in shadowy CU |

## Structure — the case

| gen | beat | cuts |
|---|---|---|
| G1 | rain, the city at night (wide) → the office, blinds stripes on his face, VO: the hook | 1–2 |
| G2 | the client in the doorway (silhouette → she steps into the light) → OTS exchange | 2 |
| G3 | the investigation: insert of the clue → his CU, the realisation (push-in completes) | 2 |
| G4 | the twist: reveal cut — who was behind it all, half in shadow → VO closing line → `black` | 1–2 |

## Directing techniques

- **Chiaroscuro.** `one hard light from the left; the right half of his face in deep shadow`. The
  ratio is the genre — at least 8:1.
- **Venetian blinds.** `hard light through venetian blinds throws stripes across the room and his
  face` — the noir signature: the man in a cage of light.
- **Silhouette in the doorway.** Backlit by the corridor, the figure black, smoke curling — then she
  steps forward into the key light. A two-beat reveal inside one shot.
- **Wet streets.** `the street is wet, neon and streetlights reflected in the puddles` — every night
  exterior.
- **Low angles, canted frames** for the corrupt; the detective framed with something in the
  foreground (a bottle, a window frame) — he is always being watched.
- **The inner monologue.** The detective voiceover over the images: in H3 the on-screen character
  can say it `in an off-screen voiceover ... while his lips remain completely closed`. The images
  never illustrate the line literally — they contradict or deepen it.
- **Smoke and haze** give the hard light a shape: `cigarette smoke hangs in the beam of the lamp`
  (or steam from a coffee cup / a grate if you'd rather not have cigarettes).

## Performance & voice

Detective voice core: low, dry, tired, wry, slow; every sentence sounds like he has said it before.
Arc: WEARY → INTRIGUED → BITTER REALISATION. Anti-targets: `NOT a parody, NOT a cartoon gangster
accent, NOT energetic`. The femme fatale / client: composed, low, measured — every line a little
ambiguous.

## Sound

Rain on glass, a distant siren, a neon buzz, a ceiling fan, footsteps on wet pavement. The jazz
feels like it comes from the bar downstairs.

## Music (ACE-Step)

```
tags: film noir jazz, smoky muted trumpet, slow upright bass, brushed drums, late night piano, melancholy, rain, 1940s detective
lyrics: [instrumental]   bpm: 68   key: C minor
```
`MUSIC_VOL=0.30`, `DUCK_RATIO=8`.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=noir; LETTERBOX=1
TAILS=("" "" "" "black:2.5")
TITLE='THE LAST ALIBI'; SUB=''
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusMonoPS-Bold.otf
TITLE_COLOR=0xF2F2F2; BORDER=0; TITLE_SIZE=76; TITLE_Y=0.46
TITLE_GEN=3; TITLE_START=<gen 4 length + 0.4>; TITLE_END=<gen 4 length + 2.4>
MUSIC_VOL=0.30; DUCK_RATIO=8
```
Render in colour and grade to black and white in post (`GRADE=noir`) — asking H3 for black and
white directly works too, but the colour render keeps the option of a neo-noir version.

## Traps & constraints

- H3 adds fill light and the shadows go grey → `deep black shadows, no fill light, the shadow side
  of the face is nearly black`.
- Readable signs in the street (neon text) → `neon signs are abstract shapes of colour, no readable
  letters`.
- Period mismatch → state the era in SCENE and close it in CONSTRAINTS: `1940s: no modern cars,
  no phones, no modern clothing`.
