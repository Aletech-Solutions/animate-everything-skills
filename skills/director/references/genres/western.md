# Western — frontier, spaghetti, neo-western

**Promise:** the land is a character, and the standoff is a held breath. The western is built on
**contrast of scale** — the extreme wide of the empty land, then the extreme close-up of eyes —
and on time stretched until it snaps.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` — the widest frame you can make |
| generations | 4–5 × 8–12 s |
| cuts / generation | 1–2 early, 3 in the standoff; ASL 5 s → 1.5 s at the draw |
| favoured cuts | **extreme wide** (a rider tiny on the horizon), **extreme CU of the eyes**, insert of the holster hand, cross-cut standoff, the held silent wide |
| forbidden | fast cutting before the standoff, modern objects, cool blue light by day |
| camera | locked (the land doesn't move), slow lateral track with a rider, very slow push-in to the eyes |
| light | hard noon sun overhead (squinting, hat-brim shadow over the eyes) or low golden sunset with long shadows; dust and heat shimmer |
| grade | `western` |
| music | lonely whistle / harmonica / twangy guitar / trumpet, 60–80 bpm; silence at the draw |
| title | URW Bookman Demi or C059 Bold, warm sand on dark border, big, centred |
| dialogue rule | **kept but rationed** — few words, long pauses, the line in CU with the hat brim shadow; silence says more |

## Structure — arrival, tension, standoff, aftermath

| gen | beat | cuts |
|---|---|---|
| G1 | extreme wide: the rider tiny on the horizon → lateral track as he passes | 1 |
| G2 | the town: wide street, empty, wind → MCU, the stranger, one line, pause | 2 |
| G3 | the challenge: OTS to the opponent at the far end of the street → his CU, one line | 2 |
| G4 | **the standoff**: cross-cut ECU eyes → insert hand at the holster → ECU the other eyes → wide | 3 |
| G5 | the draw and the aftermath: one cut, the wide, dust drifting → `black` | 1 |

## Directing techniques

- **Extreme wide ↔ extreme close-up.** Leone's grammar: no medium shots in the standoff — the
  land, then the eyes, then the hand, then the land. The jump in scale is the tension.
- **Shrinking shots in the standoff.** G4 holds 3 cuts in ~8 s, each shorter than the last:
  `00:03.000`, `00:05.000`, `00:06.400` — the edit accelerates while nothing moves.
- **Low horizon, big sky** (or the opposite: a high horizon, the land filling the frame). Never
  the horizon through the middle.
- **The hat brim.** `hard noon sun; the brim of his hat shadows his eyes; only the glint of his
  eyes visible`.
- **Wind and dust as action.** In a still standoff, the moving elements are the wind, a
  tumbleweed, dust devils, a creaking sign: `only the dust and his coat move`.
- **Framing through doorways and windows** (the Searchers frame): the dark interior foreground,
  the bright land outside.
- **Silence before the draw.** The music drops out, the wind stops, a single held breath — then
  the shot is a cut, not a move.

## Performance & voice

Voice core: low, slow, gravelly, laconic, long pauses between short sentences. Arc: WARY →
STEADY → COLD → TIRED. Anti-targets: `NOT a cartoon cowboy accent, NOT talkative, NOT shouting`.

## Sound

Wind (the constant), spurs, a creaking sign, horses, cicadas in the heat — and the absolute
silence before the gunshot. The shot itself echoes off the land.

## Music (ACE-Step)

```
tags: spaghetti western score, lonely whistling melody, harmonica, twangy reverb electric guitar, mariachi trumpet, sparse percussion, dusty, epic desolate
lyrics: [intro - whistle alone][theme][build - trumpet][silence][outro]
bpm: 72   key: D minor
```
`MUSIC_VOL=0.34`, `DUCK_RATIO=8`. Make the standoff generation's own ambience the loudest thing
in G4 and let the music thin out there.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=western; LETTERBOX=1
TAILS=("" "" "" "" "black:2.0")
TITLE='DUST AND IRON'; SUB=''
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/URWBookman-Demi.otf
TITLE_COLOR=0xE9C9A0; BORDER_COLOR=0x2A1A0E; BORDER=5; TITLE_SIZE=104; TITLE_Y=0.42
TITLE_GEN=0; TITLE_START=1.0; TITLE_END=<first cut of G1>; TITLE_FADE=0.8   # over the extreme wide
MUSIC_VOL=0.34; DUCK_RATIO=8; MUSIC_FADE_OUT=2.0
```

## Traps & constraints

- Extra townsfolk fill the empty street → `the street is completely empty; no people in windows or
  doorways` — the emptiness is the point.
- Gun violence: keep it to the draw and the aftermath; cut away from the impact.
- Anachronisms (power lines, modern buildings) in the wide → `1870s frontier; no modern objects,
  no power lines, no roads`.
