# Commercial — product spot, brand film, app promo

**Promise:** one product, one feeling, one line — and an end card. A spot is ruthless economy:
15 or 30 seconds, the product legible and beautiful, the benefit felt before it is said.

## Profile card

| knob | value |
|---|---|
| aspect | 9:16 for social, 16:9 for pre-roll / TV |
| generations | 15 s spot: 2 × 7–8 s; 30 s spot: 3–4 × 7–9 s |
| cuts / generation | 2–3; ASL 1.5–3 s |
| favoured cuts | **hero product shot**, macro insert (texture, droplets, the click), problem → solution match cut, a person's delighted reaction, the **end card** |
| forbidden | generated logos or brand text, the product changing shape, more than one message |
| camera | locked hero shot with the **product rotating on a turntable** (the object moves, not the camera), slow push-in, slow lateral track along the product |
| light | studio: seamless background, soft key + strong rim light separating the product, a specular highlight along its edge; lifestyle: bright, airy natural light |
| grade | `commercial` |
| music | upbeat, clean, modern — 100–124 bpm, a lift into the end card |
| title | the tagline and the brand name as an end card in post, clean sans, centred |
| dialogue rule | **one line, maybe two.** A spokesperson line in MCU (cut to face kept), or a voiceover `(N1)` over the product — never both |

## Structure

**15 s:** G1 hook + problem (1.5 s) → product hero → use (insert) | G2 delight (reaction) → hero
again, the line → end card (`freeze:2.5` with the tagline over it).

**30 s:**

| gen | beat | cuts |
|---|---|---|
| G1 | the hook: a striking image in the first second → the everyday problem | 2 |
| G2 | the product enters: hero shot, turntable → macro insert of the key detail | 2 |
| G3 | in use: hands + product → the person's delight, the one line | 2 |
| G4 | hero shot, final, cleanest light → `freeze:2.5` end card | 0–1 |

## Directing techniques

- **The product is a prop sheet.** Image 2 = the product, `fully_preserved`, in every
  generation. State its size against a hand and its orientation (`label side facing the lens` —
  without readable text).
- **Turntable instead of an orbit.** Orbits are unavailable; `the bottle rotates slowly on a
  turntable, camera locked` gives the same reveal.
- **Macro inserts.** `extreme close-up of condensation droplets on the cold can, one droplet runs
  down` — texture is desire.
- **Rim light + seamless.** `on a seamless pale-grey background, soft key from the left, a bright
  rim light outlining the product edge, a soft shadow beneath it`.
- **Problem → solution match cut.** The same framing, the frustrated face/dirty surface → the
  solved one.
- **First-second hook (social).** The very first frame must be the most striking image — not a logo,
  not a slow fade.
- **The end card is post.** Brand name + tagline with `drawtext` on a `freeze:` tail or a
  `black:` tail. Never ask H3 for the logo.

## Performance & voice

Spokesperson voice core: warm, confident, conversational, smiling. VO `(N1)`: close, friendly,
assured — `NOT a hard-sell announcer, NOT a radio ad`. Arc: RELATABLE → DELIGHTED.

## Sound

Hyper-real product sounds, close and clean: the click of a cap, the pour, the fizz, the tap on a
screen. These carry the spot more than the music.

## Music (ACE-Step)

```
tags: upbeat modern commercial pop instrumental, bright plucks, claps, punchy kick, positive, clean mix, uplifting
lyrics: [intro][build][lift - full][outro - button ending]
bpm: 118   key: C major   duration: exactly the spot length
```
`MUSIC_VOL=0.42`, `DUCK_RATIO=8`.

## Finishing (`assemble.sh`)

```bash
GRADE=commercial; LETTERBOX=0
TAILS=("" "" "" "freeze:2.5")                 # end card on the frozen hero shot
TITLE='BRAND'; SUB='The tagline in five words'
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf
SUB_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Regular.otf
TITLE_COLOR=0xFFFFFF; BORDER_COLOR=0x000000; BORDER=0; TITLE_SIZE=100; SUB_SIZE=48; TITLE_Y=0.70
TITLE_GEN=3; TITLE_START=<gen 4 length + 0.1>; TITLE_END=<gen 4 length + 2.5>; TITLE_FADE=0.3
MUSIC_VOL=0.42; DUCK_RATIO=8
```
Only use a real brand name the user owns or has the right to use; never imitate another
company's branding.

## Traps & constraints

- Label text renders as gibberish → `the label is a clean abstract design, no readable text`.
- The product morphs across cuts → keep it the same scale and orientation in consecutive shots;
  macro inserts are where it drifts most.
- Hands holding the product deform → short hand shots, a simple grip, the product in focus.
