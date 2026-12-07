# Comedy — sketch, sitcom, deadpan

**Promise:** setup, timing, and the reaction that sells the joke. Comedy is a timing genre: the
cut *is* the punchline, so the cut plan is written in beats and pauses, not in shots.

## Profile card

| knob | value |
|---|---|
| aspect | 9:16 for sketches, 16:9 for sitcom |
| generations | 3–4 × 7–12 s; one joke per generation, a callback in the last |
| cuts / generation | 2–3; ASL 2.5–3.5 s, but the reaction shot holds 1.5–2 s on silence |
| favoured cuts | medium two-shot / medium single, **reaction cut**, smash cut, jump cut (deadpan), pre-emptive cut-away (the "cut to: it went badly") |
| forbidden | slow push-ins on a joke (it signals drama), ECU on the punchline (kills the room) |
| camera | **locked**. Comedy is flat, frontal, symmetrical, and still — movement steals the beat |
| light | bright, high-key, even, little shadow; colourful set |
| grade | `bright` |
| music | light, bouncy, pizzicato or ukulele, 100–120 bpm, *stops* for the punchline |
| title | URW Gothic Demi, white with a thick dark border, centred, short |
| dialogue rule | **bent**: the setup line in MCU, the punchline line in medium (body language visible), then **cut to the reaction** — the listener's silent face is the laugh |

## Structure — the rule of three per generation

| gen | beat | cuts |
|---|---|---|
| G1 | establish the normal + the character's want (medium) → the setup line (MCU) → first small escalation | 2 |
| G2 | escalate: the plan (MCU, confident line) → **smash cut** to the plan failing (wide, silent) | 1–2 |
| G3 | the worst version → the deadpan reaction, held, no line | 2 |
| G4 | the callback: the G1 line or prop returns, twisted → **freeze-frame** | 1 |

## Directing techniques

- **"Comedy is a long shot."** Physical comedy plays in medium or wide, frontal, so the whole body
  is readable. Close-ups are for the *reaction*, not the gag.
- **The smash cut.** A confident line ("this will definitely work"), then a hard cut on the last
  word to the disaster, silent. Write it: `[Shot 3] At 00:06.200, immediately after her last word,
  smash cut to a wide shot: ...`. Put the line's last word 0.2 s before the cut.
- **Hold the reaction.** The reaction shot holds 1.5–2 s with **no line, no move, one blink**. Write
  `one beat of silence, a single slow blink, nothing else moves`. That pause is the laugh track.
- **Deadpan symmetry.** Centre the subject, frame perfectly frontal, flat background parallel to
  the lens (Wes Anderson register): `perfectly centred, frontal, symmetrical framing, the wall
  parallel to the lens`. This is the one genre where dead centre is the rule, not the exception.
- **Jump cuts for escalation.** Same framing, three jump cuts, the mess growing each time — the
  rule of three inside one generation.
- **Freeze-frame ending.** `TAILS=(... "freeze:1.2")` on the last generation — the classic "yep,
  that's me" button. Put the title or the episode name on the freeze if it is a series.
- **Props are jokes.** A comedy prop must read at a glance: oversized, wrong colour, wrong place.

## Performance & voice

Voice core: *a specific, exaggerated-but-sincere personality* (pompous, chirpy, exhausted). The
character never knows they are funny. Arc: CONFIDENT → DOUBTFUL → RESIGNED. Anti-targets: `NOT
winking at the camera, NOT laughing at their own line, NOT a sitcom laugh-track read`.

## Sound

Clean, bright room tone. **Silence before the punchline** (`the room goes quiet`). Comic sound is
sharp and specific (a single clang, a slide whistle only if the style is cartoon). No reverb tails
on the punchline.

## Music (ACE-Step)

```
tags: quirky comedic instrumental, pizzicato strings, ukulele, light glockenspiel, bassoon, playful, bouncy, sitcom underscore
lyrics: [instrumental]   bpm: 112   key: C major
```
Duck it harder than the house default (`DUCK_RATIO=12`, `DUCK_THRESHOLD=0.03`) so it almost
vanishes under lines; it "stops" for the punchline because the line ducks it.

## Finishing (`assemble.sh`)

```bash
GRADE=bright; LETTERBOX=0
TAILS=("" "" "" "freeze:1.2")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf
TITLE_COLOR=0xFFFFFF; BORDER_COLOR=0x111111; BORDER=8; TITLE_Y=0.42
TITLE_GEN=3; TITLE_START=<gen 4 length>; TITLE_END=<gen 4 length + 1.2>   # title on the freeze
MUSIC_VOL=0.30; DUCK_RATIO=12; DUCK_THRESHOLD=0.03
```

## Traps & constraints

- H3 adds slow motion to pratfalls → `The fall happens at real speed, NO slow motion.`
- The reaction shot gets an unwanted line or laugh → `(S2) does not speak and does not laugh in
  shot 3; only a blink.`
- Characters mug at the lens → `nobody looks at the camera` (unless the style is mockumentary —
  see `documentary.md`).
- Pace is everything: previz at 0.4 MP and **time the reaction hold** in the still sequence before
  committing to 0.9 MP.
