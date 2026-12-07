# Cut to the face when someone is talking

When a character speaks, **cut to a closer shot of the speaker's face** — do not leave dialogue
in a wide shot. A talking head in a wide frame reads flat on a vertical feed; the face is where
the performance and the lip-sync land.

## The rule

Any shot that contains dialogue gets a **close cut to the face of the speaker** for the spoken
line. Choose the framing yourself, per shot, from what the line needs:

- **Medium close-up (chest-up)** — the default. Keeps a bit of the environment, the prop or the
  hands in frame. Use when the prop matters to the line ("out of junk", holding a tool).
- **Close-up (shoulders-up)** — when the line is personal, a confession, a punchline, or an
  emotional beat. Face fills most of the vertical frame.
- **Tight close-up (face only)** — for the one line that must hit hardest: the hook, the
  sign-off, the reveal. Use sparingly, one or two per episode.

Decide *how* using these inputs, in order:

1. **The line.** Short + punchy → tighter. Long or expository → stay one step wider so the mouth
   has room and the shot does not feel cramped.
2. **Speaker count.** Only one speaker per shot (the `CONSTRAINTS` rule). If two characters must
   talk, use a shot-reverse-shot pair — each side a close cut to whoever is speaking — and keep
   the eyeline on the same side of the axis.
3. **Vertical frame.** 9:16 already gives the face room; a face-only framing is closer than it
   would be in 16:9. Do not push tighter than chin-to-forehead — a nose-to-forehead crop reads as
   a mistake, not as intensity.
4. **Where the cut lives.** Inside a generation the cut is free: a wide establishing beat, then
   `At 00:04.500, cut to a close-up of her face`, then the line. That is the default — the face
   and the wide share the same take, so the light and grade match for free.

## How to write it in the prompt

In `STORY`, name the framing and the cut explicitly, with its timestamp:

> Opening shot (00:00.000): medium shot of THE HOST at the workbench, no dialogue, one beat of
> hands moving. [Shot 2] At 00:03.000, cut to a close-up of her face as she speaks.
> Warm, smiling, (S1):
> <d>[English] Solar Day one. Today we build a hoverboard — out of junk.</d>
> Hold the close-up on her face for the whole line; her lips close and the face stays in frame as
> the clip ends.

In `DIRECTION`, say the framing does not wander:

> Shot 1 is the medium shot, then one cut to the close-up of the speaker's face and a hold.
> Camera locked on the face during the line; no pull-back, no rack focus, no slow motion.

In `AUDIO`: `Dialogue close and dry in the mix, continuous across the cuts.` — the mic sits with
the tight framing.

In `CONSTRAINTS`: `Exactly one cut, and no cut inside the spoken line.`

## When the close-up must be its own generation

Keep a talking close-up as a separate render when:

- the line is long enough that the wide beat and the face beat will not both fit in 5–12 s;
- you need the shot re-renderable on its own (hands, a prop in use, a risky face);
- you want a **deliberately different composition** from the previous shot — chaining the
  continuity reference pulls framing back toward the previous, wider shot. If you must chain, add
  "do not copy the framing" to the continuity image's role line (Image 3, or Image 4 in the 4-ref
  workflow).

Otherwise the cut lives inside the generation, and the generation table counts beats, not files.

## Verify

Read the still **just after the cut timestamp** in every dialogue shot. If the face is not in a
close framing, or the line is delivered in a wide shot, that generation fails the rule — re-render
it with the cut written earlier in `STORY`.
