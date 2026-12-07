# Multiple cuts in a single generation

One generation is not one shot. A single H3 render can contain **K cuts → K+1 shots**
(`STORY AND SHOTS (10 seconds, three cuts)`), and that is the default way to build an episode:
plan 3–5 **generations** of 6–12 s, each holding 2–3 cuts, instead of one render per shot.

## Why this is better

- **Continuity inside a generation is free.** Cuts in the same generation share the same take:
  the same identity, the same light, the same colour grade, the same prop state. That is exactly
  what the last-frame continuity reference is trying to fake between generations.
- **Fewer renders.** Five 6 s generations ≈ 85 min at 0.9 MP; one 10 s generation with three
  cuts ≈ 34 min and gives you three shots.
- **The cut lands.** Timestamped cuts land within ~0.12 s of what you ask for, so a cut plan is
  actually executable.
- **Dialogue stays in one voice.** The voice core carries across cuts when you say
  `continuous across the cuts` in the dialogue lock.

## What you trade

- **You cannot re-render one cut alone.** A bad cut costs the whole generation. Previz the cut
  plan at 0.4 MP (~half the cost or less), read the still at each cut point, then re-run only the
  generations that passed at 0.9 MP.
- **The duration grid snaps.** `Duration` is `17k + 5` frames at 24 fps (5, 5.7, 6.4, 7.1, 7.8,
  8.5, 9.2, 9.9, 10.6, 11.3, 12 s …), min 5 s, trained range 5–15 s. Plan beats in whole seconds
  and leave ~1 s of slack at the end.
- **Prompt length grows with cuts** — the whole prompt must stay around 7,000 characters. Trim
  adjectives before cutting rules.

## Per-cut time budget

| beat | seconds |
|---|---|
| silent beat (a look, a hand, an insert) | 1–2 |
| one spoken line (~10 words) | 2.5–4 |
| cut itself | 0 (cuts do not cost time; the beat after them does) |

So: 1 cut → 5–6 s, 2 cuts → 7–9 s, 3 cuts → 10–12 s. Never let a line cross a cut.

## Cost at 0.9 MP (measured)

| duration | time |
|---|---|
| 5 s | ~17 min |
| 7 s | ~26 min |
| 9 s | 31–36 min |
| 10 s | ~34 min |
| 12 s | ~40 min |

Run multi-cut generations in the background with `--timeout 3600`.

## Prompt wording for a multi-cut generation

```
STORY AND SHOTS (10 seconds, three cuts)

Opening shot (00:00.000): wide shot of THE SOLARPUNK FIELD from Image 3, THE HOST small in the
lower third at the workbench, THE JUNK DECK leaning against it. Camera locked. One beat of hands.

[Shot 2] At 00:04.500, cut to a medium close-up, her hands and the coil ring in frame, a rope
coil soft in the lower foreground. Slow push-in, finished before she speaks. Warm, smiling, (S1):
<d>[English] Solar Day one. Today we build a hoverboard — out of junk.</d>
Her lips close.

[Shot 3] At 00:08.000, cut to a tight close-up of her face, chin on the lower third, camera
locked. Quiet, certain, (S1):
<d>[English] Every part of it is already someone else's mistake.</d>
Hold her face as the clip ends.
```

`DIRECTION` restates it, one sentence per shot, and `CONSTRAINTS` closes with
`Exactly three cuts. No cuts inside a spoken line.` plus the usual identity, count, dialogue,
performance, and text locks.

## Continuity: inside vs between generations

- **Inside** a generation: nothing to chain. The cuts inherit the take automatically. Say
  `continuous across the cuts` only for the audio.
- **Between** generations: still chain the last frame of the previous generation as the
  continuity image — Image 3 by default, Image 4 only in the 4-ref two-hander workflow
  (`references/continuity-last-frame.md`). Read a still at each cut point of the previous
  generation before chaining — a bad frame propagates.
- Do **not** chain into a generation whose composition is deliberately different (a new angle, a
  tighter face): the continuity reference pulls framing back toward the previous shot. If you
  must chain, add "do not copy the framing" to its role line.

## Assembly consequences

- Each generation arrives as **one file already containing its cuts** — concat generations in
  timeline order and do not try to split or trim the cuts out.
- The title card goes on **generation 1 only**, over its opening shot.
- The music bed still spans the whole episode and is ducked under dialogue; within a generation
  the dialogue is continuous across cuts, so the duck must ride through the cuts, not restart.
- Total duration = sum of generation durations, measured with `ffprobe` (the grid snap means the
  file is usually a few frames longer than the number you asked for — use the measured value, not
  the planned one).

## When to keep a single-cut generation

- A 2–4 s stinger, a poster frame, or a held single where the refusal to cut is the point.
- A shot with a risky element you need re-renderable on its own (hands, a prop in use).
- A cut that must be a **match cut** with an exact framing you already have — generate it
  separately from a still, then own the match in the edit.

## Verify a multi-cut generation

1. `ffprobe` duration ≈ the planned duration (grid snap, ±1 s).
2. Read a still **just after every cut timestamp** — the framing must match the plan, not the
   previous shot.
3. Count the cuts: K in the prompt, K in the file. A merged or extra cut means re-render.
4. Every spoken line is inside its own shot, and the voice is the same across all cuts.
