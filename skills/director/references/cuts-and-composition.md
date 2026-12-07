# Directing: cut types, framing, and composition

A cut is not a camera change — it is a **statement**. Cutting from a wide to a face says
"this person matters now"; cutting to an object says "read this"; cutting back to an empty
frame says "wait for it". H3 only performs the statement if the prompt names the cut, the
timing, and what the cut carries. So plan the episode as a director plans a scene: a cut plan
first, then the composition inside each cut.

## Cut types — name them in the prompt

Pick 1–3 per generation, from the cuts your genre favours (`references/genres/<genre>.md` lists
favoured and forbidden cuts — a jump cut is comedy, a held single is horror, an ECU of the eyes is a
western standoff). Every cut needs a reason; if a cut does not change what the audience knows or
feels, do not spend it.

| cut | what it says | use it for | how to write it |
|---|---|---|---|
| **Establishing wide** | where we are, who is in it | opening a scene, or the first frame after a big change | `Opening shot (00:00.000): wide shot, camera locked, THE HOST small in the frame with the bench and the deck.` |
| **Medium / medium close-up (chest-up)** | neutral, working — hands and the prop stay readable | default for action beats | `medium close-up, her hands and THE JUNK DECK in frame` |
| **Close-up (shoulders-up)** | intimacy — the person, not the task | a personal beat, a confession, a punchline | `cut to a close-up of her face` |
| **Tight close-up / ECU** | intensity, or a fact | the hook, the sign-off, the reveal | `tight close-up, face only` — do not crop past chin-to-forehead |
| **Insert cut** | the object *is* the point | prop state, a detail the audience must read | `cut to an insert of the copper coil ring, held` |
| **Cut on action** | energy, and the movement survives the cut | a hand reaching, a spark, a board flipping | `cut on the swing, mid-motion, no pause at the cut` |
| **Match cut** | two things are the same thing | before/after, junk → finished build | `match cut: same framing, same light, the deck now finished` |
| **Jump cut** | time has passed, or the person is unsettled | a build montage, a comic beat | `jump cut, same framing, one beat later, the deck now half wired` |
| **Shot-reverse-shot / OTS** | who is talking to whom | two speakers, a standoff | `cut to her over-the-shoulder, then reverse to the listener` |
| **POV** | we see what they see | hands, a first look | `POV from her hands; NOT a point of view with a body — no hands, no shadow at the lens` |
| **Reaction cut** | the effect of the line | a listener's face after a line lands | `cut to the listener's face, no dialogue, one beat` |
| **Pre-emptive cut-away** | anticipation | the empty destination before the arrival | `cut to the empty doorway a half-beat before she arrives; she enters the frame from the side` |
| **Reveal cut** | information control | the audience knows before the character | `cut to the wide so the audience sees the deck first, then back to her face` |
| **Held single (0 cuts)** | the refusal to cut *is* the tension | dread, a standoff, the poster frame | `One continuous shot, no cuts, locked camera.` |

Rules that hold across all of them:
- **Cuts beat camera moves.** A cut is more reliable than a move inside a shot. Prefer one cut
  over one move; prefer one move per shot, never two.
- **Never cut inside a spoken line.** Cuts go between lines, or after `her lips close`.
- **Bound the count.** `STORY AND SHOTS (10 seconds, three cuts)` plus `Exactly three cuts.`
  in `CONSTRAINTS`. An unbounded count drifts.
- **Every cut gets its own beat.** A shot with no action or no line is a shot the model will
  fill with whatever it wants — usually an extra person.

## Composition rules

- **Golden intersections, three-quarter faces.** Put the face on a third-line crossing, not in
  the dead centre, unless the centre IS the point (a vlog look-to-camera). Angle the face three
  quarters; a straight-on face reads as a mugshot.
- **Negative space carries meaning.** Empty ground between two figures is a subject, not a gap.
  Say what the empty area is doing: `the empty bench on the left third, nothing in it`.
- **Eyeline and the axis.** If two figures are in conversation across cuts, keep them on the same
  side of the axis: `she looks camera-left in shot 2, the listener camera-right in shot 3`.
  Cross the axis and the audience reads it as an error, not as style. For a solo speaker facing
  the lens, state the eyeline: `her eyes land just past the lens, not into it` — or `straight
  into the lens` for the vlog read.
- **Layer the frame.** Foreground occlusion is what makes a generated frame look directed rather
  than flat: `a rope coil soft in the lower foreground, her in focus mid-frame, the field behind`.
  One foreground layer, one mid, one background — no more.
- **Headroom and crop.** Vertical 9:16 already gives the face room. Tight close-ups: chin near the
  lower third, no crop between nose and forehead. A nose-to-forehead crop reads as a mistake, not
  as intensity.
- **Prop legibility.** If the prop is the story, the composition must show it: prop in frame at a
  stated size and place (`THE JUNK DECK leaning against the bench at her side, its coil ring
  visible under the deck edge`). State the state of the prop — build stage, which side is
  visible — because the continuity reference will carry it.
- **Scale to in-frame referents**, not adjectives: `the deck about the length of her forearm`,
  `the hand about twice a human hand`. "Massive" sizes to drama, not to the frame.
- **Light is composition.** Name the light source and where it lands: `warm late-afternoon sun
  through the leaves, dappled on wood and cloth`. Keeping the reference's lighting keeps its look.
- **Vertical frame specifics.** Full height is the asset: a wide shot in 9:16 is a *tall* wide
  (ground, subject, sky in that order); a horizontal pan is a tilt. Keep the horizon high or the
  ground low — a horizon through the middle of a vertical frame kills the subject.

## Camera behaviour ladder (most to least reliable)

1. Locked
2. Slow push-in (complete it **before** dialogue starts)
3. Lateral track at walking pace
4. Backward track ahead of a moving subject
5. Slow drift / slight rotation for a suspended moment

The genre gives each rung its meaning: a slow push-in is dread in horror, falling in romance,
realisation in thriller; a lateral track is a chase in action and a tour in fantasy.

**Lens feel** is a composition choice too: `long lens, compressed background` (documentary
observation, romance, a western heat-shimmer street) vs `wide lens, close to the subject` (comedy
faces, horror distortion, a cramped room).

Orbits and handheld shake are not available — do not ask for them (a product turntable or a
fixed "device" camera gives the equivalent). Every move is a spent
decision: one per shot, and say which elements move at real speed. Close `DIRECTION` with
`NO slow motion.` (fast impacts are where the model inserts it uninvited; tempo changes belong at
cuts, never mid-shot).

## Writing the cut plan

Before writing prompts, lay the plan out as a table — it becomes both `DESIGN.md` and the
`STORY` block:

```
generation | duration | cuts | beats
G1 (10 s)  | 10 s     | 2    | wide establishing → MCU hands on the deck → CU face, hook line
G2 (9 s)   | 9 s      | 2    | insert of the coil (no dialogue) → cut on action, drill beat → reaction CU
G3 (6 s)   | 6 s      | 1    | match cut, deck finished → sign-off tight close-up
```

Then in `STORY`: `Opening shot (00:00.000): ...`, `[Shot 2] At 00:04.500, cut to ...`,
`[Shot 3] At 00:07.500, cut to ...` — strictly increasing timestamps, `00:SS.mmm`, all before
the end of the clip, each shot with its framing, one camera behaviour, what moves, and its line.

Full generation rules: `references/multi-cut-generation.md`. The talking close-up rule:
`references/cut-to-face.md`.
