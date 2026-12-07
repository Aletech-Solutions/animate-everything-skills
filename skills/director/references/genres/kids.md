# Kids / cartoon — preschool, educational, family animation

**Promise:** big, clear, warm, and every gag readable. Directed for a viewer who reads images
slowly and loves repetition: **fewer cuts, bigger shapes, direct address, and a song**.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 (9:16 for shorts) |
| generations | 3–5 × 8–12 s |
| cuts / generation | 1–2; ASL 4–6 s (slower than adult comedy) |
| favoured cuts | medium wide (the whole character and what they're doing), **direct address** MCU, insert of the thing to learn (a shape, a colour, a number — as an object, not text), reaction |
| forbidden | fast cutting, scary low-key light, threats that aren't resolved in the same generation, sarcasm |
| camera | locked; slow push-in for "look!" moments |
| light | high-key, bright, colourful, soft shadows, sunny |
| grade | `kids` |
| music | cheerful, simple melody — ukulele, xylophone, claps — 100–120 bpm; a short song if the episode teaches |
| title | Quicksand Bold, big, bright colour with thick white border, bouncy (fast fade) |
| dialogue rule | **kept + direct address** — the host looks into the lens and **asks the viewer**, then *waits* |

## Structure — the learning loop

| gen | beat | cuts |
|---|---|---|
| G1 | hello: direct address MCU, the question of the day | 1 |
| G2 | the problem: medium wide, the friend has a problem → insert of the object | 2 |
| G3 | **the call and response**: host asks the viewer, holds 2 s of silence (the kid answers), then confirms | 1 |
| G4 | the solution with repetition (do it three times) → celebration | 2 |
| G5 | goodbye: direct address, the lesson in one line → freeze with title | 0–1 |

## Directing techniques

- **Readable silhouettes.** Characters and props with simple, distinct shapes and colours; one
  character per colour. Frame medium wide so the whole body acts.
- **Direct address with a pause.** `she looks straight into the lens and asks the question, then
  waits, smiling, eyebrows raised, for two full seconds, then nods` — the Dora/Blue's Clues pause.
- **Repetition is the structure.** The same action three times, the same framing each time, one
  thing changing.
- **Centred and symmetrical** for direct address; rule of thirds for the story beats.
- **Big reactions, never scary ones.** Surprise is happy; frustration is brief and resolved.
- **Teach with objects, not text.** Three red apples, not "3" — numbers and letters are overlaid in
  post if needed (`drawtext`), never in the prompt.

## Performance & voice

Voice core: warm, bright, clear, slightly slower than adult speech, generous pauses, smiling.
Arc: EXCITED → CURIOUS → ENCOURAGING → PROUD. Anti-targets: `NOT shrill, NOT sarcastic, NOT
babyish`.

## Sound

Clear and uncluttered: one sound at a time, cartoon-soft (boing, pop, sparkle) only if the style is
cartoon. No sudden loud sounds.

## Music (ACE-Step)

```
tags: cheerful children's music, ukulele, xylophone, hand claps, simple happy melody, bright, playful, preschool tv
lyrics: [instrumental]  — or a 4-line song: [verse]\nOne, two, three, let's count with me...
bpm: 108   key: C major
```
`MUSIC_VOL=0.30`, `DUCK_RATIO=10` (words first).

## Finishing (`assemble.sh`)

```bash
GRADE=kids; LETTERBOX=0
TAILS=("" "" "" "" "freeze:1.5")
TITLE_FONT=/usr/share/fonts/truetype/quicksand/Quicksand-Bold.ttf
TITLE_COLOR=0xFF6B35; BORDER_COLOR=0xFFFFFF; BORDER=10; TITLE_SIZE=110; TITLE_Y=0.38
TITLE_FADE=0.2
MUSIC_VOL=0.30; DUCK_RATIO=10
```

## Traps & constraints

- The pause gets filled → `after the question she says nothing for two seconds; she only smiles
  and waits`.
- Characters look uncanny in close-up → stay medium; keep faces simple in the sheet.
- Scary elements creep in at night/indoors → `bright, safe, friendly; no darkness, no menace`.
