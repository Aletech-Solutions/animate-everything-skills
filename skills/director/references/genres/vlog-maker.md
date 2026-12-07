# Vlog / maker / explainer — the house default

**Promise:** a person you like shows you something they made, and you watch it come together.
Measured on `solarpunk-s01e01`; every house rule in `SKILL.md` was written for this genre.

## Profile card

| knob | value |
|---|---|
| aspect | 9:16, 1080×1920 |
| generations | 4–5 × 6–12 s, total 35–55 s |
| cuts / generation | 2–3; ASL 3–4 s |
| favoured cuts | establishing wide, MCU hands + prop, CU face for the line, insert, jump cut (build montage), match cut (before/after) |
| forbidden | held singles longer than 6 s, POV with a body, reaction cuts to people who are not there |
| camera | locked and slow push-in; lateral track only for a walk-and-talk |
| light | natural, warm, motivated by one big source (sun, window); soft |
| grade | `warm` |
| music | lo-fi instrumental, 80–90 bpm, ducked hard |
| title | Quicksand Bold, warm yellow on dark border, top 13%, gen 1 before its first cut |
| dialogue rule | **cut to face, kept strictly** — the host talks into the lens |

## Structure — hook → steps → reveal → sign-off

| gen | beat | cuts |
|---|---|---|
| G1 hook | wide establishing → MCU with the prop → tight CU, the hook line | 2 |
| G2 step 1 | insert of the material → cut on action (tool) → CU, the "why" line | 2 |
| G3 step 2 | jump cut, half built → insert, the tricky part → reaction CU (a grin, no line) | 2 |
| G4 reveal | match cut, finished → wide, it works (the payoff in action) | 1 |
| G5 sign-off | tight CU, one-line sign-off, look into the lens | 0–1 |

The hook line lands before 3 s on a vertical feed. The reveal is a **match cut** — same framing as
an earlier shot, the prop transformed — so the audience reads the change without a word.

## Directing techniques

- **Talk to the lens.** `straight into the lens` on the hook and sign-off only; on working beats the
  eyes go to the hands — the audience looks where she looks.
- **Hands are the second face.** Every step gets an insert of the hands doing it. Name what the
  hands do in one verb ("twists the copper wire tight").
- **The jump cut is a time machine.** Same framing, one beat later, the prop a stage further — the
  cheapest montage there is, and it lives inside one generation.
- **State the prop stage in every generation** (`THE JUNK DECK, now with the coil ring fitted but no
  solar strip yet`) — the continuity frame carries it, the prompt has to agree with it.
- **One small failure** (a spark, a wobble) in G3 makes the G4 success land.

## Performance & voice

Voice core template: *age, warmth, pitch, texture, register — casual, upbeat, talking to her own
camera; she made this and is proud of it.* Arc: WARM CONFIDENCE → FOCUS (quieter, mid-task) →
DELIGHT (reveal) → WARM CONFIDENCE. Anti-targets: `NOT a narrator, NOT a news reader, NOT
polished`.

## Sound

Workshop ambience per shot (wind, birds, tool clicks), the prop's signature sound (a hum) as the
continuity thread across generations, dialogue close and dry. Silence never — this genre is cosy.

## Music (ACE-Step)

```
tags: lo-fi hip hop instrumental, warm rhodes, dusty vinyl crackle, soft boom-bap drums, mellow bass, relaxed, sunny afternoon
lyrics: [instrumental]   bpm: 84   key: F major   duration: episode + 4 s
```

## Finishing (`assemble.sh`)

```bash
W=1080; H=1920; GRADE=warm; LETTERBOX=0
TAILS=("" "" "" "" "freeze:0.6")         # tiny hold on the sign-off smile
TITLE_FONT=/usr/share/fonts/truetype/quicksand/Quicksand-Bold.ttf
TITLE_COLOR=0xF7C948; TITLE_Y=0.135; TITLE_GEN=0; TITLE_START=0.35; TITLE_END=<first cut of G1>
MUSIC_VOL=0.34; DUCK=1; DUCK_RATIO=9
```

## Traps & constraints

- Extra people appear in the wide establishing shot → `EXACTLY ONE person; NO other people,
  figures or silhouettes anywhere`.
- Hands mangle on close inserts → keep inserts 1.5–2 s, hands doing one simple action.
- The prop drifts between generations → prop sheet as Image 2 in every generation + the stated stage.
