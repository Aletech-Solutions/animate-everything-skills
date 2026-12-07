# Thriller — suspense, heist, spy, chase-on-foot

**Promise:** the audience knows the clock is running. Thriller is Hitchcock's bomb under the table:
**show the audience the danger, then make them wait** with the character who doesn't know.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` |
| generations | 4–5 × 7–11 s; tempo accelerates towards the end |
| cuts / generation | 2 early → 3 late; ASL drops from ~4 s to ~2.5 s across the episode |
| favoured cuts | **insert** (the clock, the key, the phone), cross-cutting between two lines of action (across generations), OTS, reveal cut (audience first), reaction cut |
| forbidden | wide comfortable masters late in the episode, bright cheerful light |
| camera | slow push-in (the noose tightening), lateral track (following through a space), locked for the insert |
| light | motivated practicals, cool fluorescent or night city, faces half lit; hard |
| grade | `tealorange` |
| music | pulse — ticking synth, ostinato strings, 110–130 bpm, rising |
| title | Nimbus Sans Narrow Bold, all caps, white, wide tracking, lower third |
| dialogue rule | **kept and tightened** — lines are short, CU or OTS, and often *about something else* while the insert shows the real danger |

## Structure — escalating ticking clock

| gen | beat | cuts |
|---|---|---|
| G1 | the objective + the clock: MCU, the plan in one line → **insert** of the clock/timer/target | 2 |
| G2 | entry: lateral track through the space → OTS, the guard / obstacle → CU, held breath | 2 |
| G3 | **the bomb under the table**: reveal cut — the audience sees the threat (insert) → back to her, she doesn't know, casual line | 2 |
| G4 | the near miss: cross-cut beats, insert of the clock again → reaction → cut on action | 3 |
| G5 | escape or twist: a held CU, then the final reveal insert → `black:0.8` | 1–2 |

## Directing techniques

- **Suspense over surprise.** Put the danger on screen *before* the character sees it (a reveal
  cut to the insert, then back to the oblivious face). The audience does the worrying.
- **The recurring insert.** The same object (the timer, the phone with a missed call, the door
  handle) is cut to in G1, G3 and G4, each time worse. Keep it in a prop sheet (Image 2) so it
  stays the same object.
- **Shrinking ASL.** Write longer shots early, shorter late. 2 cuts in 8 s in G1; 3 cuts in 8 s in G4.
- **Cross-cutting across generations.** G3 is her, G4 opens on the pursuer, G5 back to her.
  Chain each generation from the last one in **its own** line of action, with one environment
  sheet per line: in `render.sh`, `CHAIN_FROM=(0 0 1 2 3)` and `ENVS=("$SC" "$SC_PURSUER" ...)`
  for an A B A B cross-cut.
- **Tight OTS.** The foreground shoulder big and dark, the face small and lit — the watcher and
  the watched in one frame.
- **Faces half lit.** `hard side light, half her face in shadow` — moral ambiguity without a word.
- **The push-in completes on the realisation.** Start the slow push-in as she notices; end it as she understands. No line during the move.

## Performance & voice

Voice core: controlled, low, quick, held-back. Arc: COOL → WARY → URGENT (tight, fast) →
CONTROLLED AGAIN (masking it). Anti-targets: `NOT shouting, NOT panicked, NOT a narrator`.
Thriller characters under-react; the audience over-reacts for them.

## Sound

The clock: a tick, a beep, a heartbeat, footsteps — a diegetic rhythm that the music can lock to.
Muffled city or HVAC drone; sudden silence when she's caught. Sharp sync sounds on inserts
(click, beep).

## Music (ACE-Step)

```
tags: tense thriller underscore, pulsing analog synth arpeggio, ticking hi-hat, ostinato low strings, rising tension, dark cinematic, no melody
lyrics: [intro][build][build - more intense][outro - sudden stop]   (instrumental, no sung words)
bpm: 120   key: E minor
```
Use the section tags to build: the track should rise towards G4 and cut out on G5.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=tealorange; LETTERBOX=1
TAILS=("" "" "" "" "black:0.8")
TITLE='ZERO HOUR'; SUB=''
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf
TITLE_COLOR=0xFFFFFF; BORDER=0; TITLE_SIZE=64; TITLE_Y=0.74
MUSIC_VOL=0.32; DUCK_RATIO=7
```

## Traps & constraints

- Readable screens/timers render as gibberish → never ask for digits; `the timer's display glows
  red, no readable digits` — and if numbers matter, overlay them in post with `drawtext`.
- Weapons and violence: imply, cut away; keep it to tension.
- Two characters in OTS → only one speaks per shot; `(S2) is seen from behind and does not speak`.
