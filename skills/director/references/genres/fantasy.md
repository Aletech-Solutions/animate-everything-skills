# Fantasy — epic, fairy tale, myth, magic

**Promise:** a world with rules, revealed in layers — and a moment where magic is real. Fantasy is
**world first**: the environment sheet is the star, and the episode is a guided tour of wonder.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` (epic); 9:16 for a fairy-tale short |
| generations | 4–5 × 9–12 s |
| cuts / generation | 2; ASL 4–5 s; one long held vista per episode |
| favoured cuts | **vista wide** (the world), slow reveal cut, insert of the magical object, CU of awe, match cut (ordinary ↔ enchanted) |
| forbidden | modern objects in frame, flat midday light, more than one new creature per generation |
| camera | slow push-in towards the magic, slow lateral track along the vista, a slow rising drift for the "reveal of the kingdom" |
| light | golden hour, god rays through mist, magical light as a motivated source (glow from the object lights the face) |
| grade | `fantasy` |
| music | orchestral — strings, horns, harp, choir; 70–90 bpm; a recognisable motif |
| title | C059 Bold or URW Bookman Demi, gold with dark border, centred on the vista |
| dialogue rule | **kept**, but a narrator `(N1)` often carries the opening ("Long ago…") over the vista — **no face during narration** |

## Structure — the hero's threshold

| gen | beat | cuts |
|---|---|---|
| G1 | narrator over the vista (`(N1)`, no mouth on screen) → the hero, small, in the ordinary world | 1 |
| G2 | the call: insert of the magical object → CU, the hero touches it, the glow lights her face | 2 |
| G3 | the threshold: match cut — the same framing, now the enchanted world → awe CU | 2 |
| G4 | the wonder or the guardian: reveal in layers (shadow → partial → full) | 2 |
| G5 | the choice: held CU, one line → the vista again, she walks into it → `black`, title | 1 |

## Directing techniques

- **The vista shot.** A layered frame: foreground (a cliff edge, branches), midground (the hero
  from behind, small), background (the castle / valley / sky island) in aerial perspective haze.
  `atmospheric haze makes the distant mountains pale blue`.
- **Magic is a light source.** Name its colour and what it lights: `the stone glows pale gold,
  lighting her face from below and the underside of the leaves`. A glow that lights nothing looks
  pasted on.
- **The motif.** One visual motif repeats (a symbol, a colour, a creature) — keep it in a prop sheet.
- **Narrated openings.** `(N1)` in G1 over images that don't dramatise: `The narrator never appears;
  no mouth on screen.` Voice core: old, warm, storyteller — `NOT a movie-trailer voice`.
- **Rising reveal.** H3 can't crane; fake it with a cut from a low-angle CU to a high wide of the
  kingdom, or with `camera drifting slowly upward` for a short move.
- **Low angle for the mythic.** The guardian / dragon / queen from below; the hero from
  slightly above until they earn it.

## Performance & voice

Hero voice core: earnest, young, wondering. Arc: ORDINARY → AWE (a whisper) → FEAR → RESOLVE.
Narrator: `(N1)` grave, warm, unhurried, a little worn. Anti-targets for both: `NOT a news
reader, NOT modern slang, NOT a trailer voice`.

## Sound

Rich nature ambience (wind in high grass, distant birds of prey, a waterfall), magic as a sound
(a soft chime, a low resonant hum rising with the glow), creatures heard before seen.

## Music (ACE-Step)

```
tags: epic orchestral fantasy score, soaring strings, french horns, harp arpeggios, wordless female choir, celtic flute, majestic, wonder, adventure
lyrics: [intro - harp alone][theme - strings][build][climax - full orchestra and choir][outro]
bpm: 76   key: D major
```
`MUSIC_VOL=0.36`, `DUCK_RATIO=8`; keep narration ducking gentle (`DUCK_RATIO=6`) — the score and
the storyteller share the space.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=fantasy; LETTERBOX=1
TAILS=("" "" "" "" "black:2.5")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/C059-Bold.otf
TITLE_COLOR=0xE9C46A; BORDER_COLOR=0x2B1D0E; BORDER=4; TITLE_SIZE=96; TITLE_Y=0.44
TITLE_GEN=4; TITLE_START=<gen 5 length + 0.4>; TITLE_END=<gen 5 length + 2.3>; TITLE_FADE=0.8
MUSIC_VOL=0.36; DUCK_RATIO=6; MUSIC_FADE_OUT=2.5
```

## Traps & constraints

- Creatures change design between generations → creature sheet as its own reference image, kept
  in every generation where it appears.
- Magic effects spread everywhere → `the glow stays around the stone and her hand only`.
- The vista grows modern buildings / roads → `no modern objects, no roads, no power lines`.
