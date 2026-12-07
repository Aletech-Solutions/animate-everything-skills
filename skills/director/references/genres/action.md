# Action — fight, chase, stunt, heist set piece

**Promise:** clear geography, real impact, and momentum that carries across every cut. Bad action
is chaos; good action is the audience always knowing **where everyone is and what they want**.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` (9:16 for a stunt short: vertical falls and climbs) |
| generations | 4–5 × 7–10 s |
| cuts / generation | 3; ASL 2–2.5 s (the shortest of any genre except music video) |
| favoured cuts | **cut on action**, establishing wide (geography), insert (the hand, the foot, the weapon), reaction, match on movement direction |
| forbidden | dialogue scenes longer than one line, crossing the axis mid-fight, slow motion inside a shot |
| camera | lateral track (running, parallel), backward track (charging at camera), locked wide for the hit |
| light | hard, high contrast, rim light separating the figure from the background; dust, sparks, smoke catching light |
| grade | `action` |
| music | driving percussion, taiko / hybrid orchestral or synthwave, 130–150 bpm |
| title | Nimbus Sans Bold, large, white with hard dark border, appears on an impact |
| dialogue rule | **bent**: one-line barks in MCU, never stop the action to talk; quips go in the breath *after* a beat |

## Structure — set piece escalation

| gen | beat | cuts |
|---|---|---|
| G1 geography | wide: who, where, the goal and the obstacle → MCU, the decision (one line) → cut on action, she moves | 2–3 |
| G2 first exchange | lateral track, running → insert, the hand grabs → wide, the hit lands → reaction | 3 |
| G3 reversal | she loses ground: high angle, she's down → CU, the decision → cut on action, she rises | 3 |
| G4 climax | the biggest move: backward track as she charges → insert → wide, it lands | 3 |
| G5 button | the dust settles: held MCU, breath, a quip or silence → freeze or `black` | 1 |

## Directing techniques

- **Geography first.** G1's opening shot is a wide that shows both sides and the space between.
  Every later shot is understood against it. Re-establish with a wide every 2–3 cuts.
- **Screen direction is law.** Hero moves left-to-right, opposition right-to-left — state it in
  every shot: `she runs screen-left to screen-right`. A direction flip reads as retreat.
- **Cut on action.** Start the movement in shot A, finish it in shot B: `cut mid-swing, the swing
  continues into the next shot`. The cut hides the impossible and keeps momentum.
- **Impact on a wide, intent on a close.** The CU shows the decision (eyes), the wide shows the
  consequence (the body). The hit itself is better in medium-wide so the physics read.
- **Insert the small thing.** Feet sliding, a knuckle whitening, a buckle snapping — the 1-second
  inserts make generated action feel choreographed.
- **Speed ramps in post, not in the prompt.** H3's slow motion is unasked-for and inside the shot.
  If you want the hero moment slowed, render it at real speed as its own short generation and slow
  it in post: `ffmpeg -i g.mp4 -filter_complex "[0:v]setpts=2.0*PTS[v];[0:a]atempo=0.5[a]" ...`
  then assemble that file in its slot (measure its new duration).
- **Rim light and particles** make motion readable: `backlit dust kicked up by her feet, rim
  light on her shoulders`.

## Performance & voice

Voice core: clipped, breathy from effort, low. Arc: FOCUS → STRAIN (grunt, breath) → DEFIANCE →
EXHAUSTED CALM. Anti-targets: `NOT a movie-trailer voice, NOT shouting every line`. Efforts are
breaths and grunts, written as such (`a sharp exhale of effort`).

## Sound

Every impact a distinct, close, heavy sound on the frame it lands; whooshes on the cut on action;
cloth, footsteps, debris. A half-second of near-silence before the biggest hit.

## Music (ACE-Step)

```
tags: epic hybrid action score, thundering taiko drums, driving staccato strings, distorted bass synth, brass stabs, relentless, high energy
lyrics: [intro][build][drop - full intensity][drop][outro - hit and stop]
bpm: 140   key: D minor
```
`MUSIC_VOL=0.40` (action can carry more music), `DUCK_RATIO=5` — barks are short, a light duck.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=action; LETTERBOX=1
TAILS=("" "" "" "" "freeze:0.8")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf
TITLE_COLOR=0xFFFFFF; BORDER_COLOR=0x000000; BORDER=6; TITLE_SIZE=110; TITLE_Y=0.40
TITLE_FADE=0.15      # near-hard in/out: titles in action hit, they don't drift
MUSIC_VOL=0.40; DUCK_RATIO=5
```

## Traps & constraints

- Unasked slow motion on every hit → `Every movement at real speed. NO slow motion.` in DIRECTION
  and CONSTRAINTS.
- Limbs merge in contact → keep contact brief, end each shot before or after contact, show
  contact on the cut.
- Extra combatants spawn → count them: `EXACTLY TWO people: THE HERO and THE BRUISER; no one else`.
- Camera shake isn't available → energy comes from cuts, motion in frame and particles, not from
  the camera.
