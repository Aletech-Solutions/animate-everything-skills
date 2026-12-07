# Continuity: the last frame of the previous generation is a reference too

Feed the **final frame of generation N-1** as an extra reference image for generation N. It is not
a style reference — it is a *continuity* reference. It carries things a design sheet cannot:
the light at that moment, the colour grade, the background position, and the **state of the
prop** (the half-built deck in generation 2 must look like the deck in generation 3). Without it,
generations are independent generations; with it, they read as one continuous scene.

Within a single generation there is nothing to chain: its cuts already share the same take, the
same light, the same grade and the same prop state. Chain only at the **joins between generations**
— and know that chaining is weaker than a cut, so beats that must look like one take belong in the
same generation, and chaining is for what has to be a new generation (a new composition, a
re-renderable shot, a stinger).

## One background reference only — the rule that breaks episodes

**A generation that carries the continuity frame must not carry the environment sheet as an image
reference.** Both describe the background, and they disagree: the sheet is the *planned* location,
the continuity frame is the location the model actually rendered. H3 does not average them — it
rebuilds the world from whichever it favours, and the result is a location jump between generations:
same character, same colour grade, but different roots, different ferns, different light source, so
the episode stops reading as one take.

Measured on `tamago-anime` (2026-10-19): generations 2 and 3 chained from generation 1 while the
environment sheet was still loaded. Identity and grade survived; the background did not — generation
1 is a dark dense thicket, generation 2 opens in a bright open clearing with a different tree.

The reference set per generation:

| generation | image references | the environment |
|---|---|---|
| the establishing generation (the one that first shows the location) | character sheet + prop sheet + **environment sheet** | the environment sheet, at full strength |
| every generation that carries the continuity frame | character sheet + prop sheet + **continuity frame** | **not an image reference** — a concept in the prompt only |

The environment sheet is re-loaded as an image only when you deliberately move to a *new* location,
and then you do not chain — a new location is a new world, not a continuation of the last frame.
Never load both the environment sheet and the continuity frame in the same generation.

### Keeping the environment as a weak reference

The environment does not have to disappear — it stops being an image and becomes a **concept in the
prompt**, at `reference` strength: the kind of place, its palette, its light source, the elements
that must survive from the previous frame. The world's identity stays in the prompt without giving
the model a second, competing picture of the background.

Write it like this in a chained generation:

> Image 3 is the last frame of the previous generation — it **is** the background of this shot:
> the same roots, the same moss, the same light source, the same colour grade. Do not invent a
> different location. The grove (concept, not an image reference) is the same untouched pocket of
> nature as before — saturated greens, amber sunlight through the canopy, deep violet shadow, the
> same ferns and the same pool already visible in Image 3.

Two things to keep straight:

- The **continuity frame is the image that defines the background**; the environment concept is only
  prose describing it. Say "concept, not an image reference" so the model does not treat the words
  as a second source.
- The concept must agree with what is actually in the continuity frame. If the previous generation
  rendered a dark thicket, the concept says dark thicket: the concept describes the world **as it
  now exists**, not as the sheet originally planned it. Write the concept from the last frame.

## How

```bash
src=shots/gen4.mp4
n=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$src")
ffmpeg -y -i "$src" -vf "select='gte(n,$((n-1)))'" -fps_mode passthrough -frames:v 1 refs/continuity/frame_before_gen5.png
```

Fallback if `-count_frames` is slow or the stream reports no frame count:
`ffmpeg -y -sseof -0.1 -i "$src" -frames:v 1 out.png`. To chain from a frame before the end
(weak last frame), `ffmpeg -y -sseof -0.5 -i "$src" -frames:v 1 out.png` — `CHAIN_AT` in
`render.sh` does this per generation.

`render.sh` does all of this, and refuses to chain from a source that failed or is missing (it
never falls back to "the newest mp4 in the folder", which after a failed render is the previous
generation). After every chained generation it writes `joins/join_genA_genB.png` (last frame of
the source | first frame of the new generation, side by side) and prints a measured grade drift.

Wiring (`ref_images` is `COMFY_AUTOGROW_V3`, up to 9 references):

- `workflows/r2v_gguf_turbo_3ref_continuity.api.json` — character + prop + **continuity only**, no
  environment node. This is the default for chained generations; the continuity frame is `Image 3`.
- `workflows/r2v_gguf_turbo_4ref_continuity.api.json` — four slots, for a **two-hander** chained
  generation: Image 1 = character A, Image 2 = character B, Image 3 = **prop sheet**, Image 4 =
  continuity frame. Its third slot is a plain `Ref Image 3`, so it is tempting to drop the
  environment sheet in there — never do: that is exactly the two-backgrounds bug. In `render.sh`
  set `PROP=` and chained generations switch to it automatically.

## How to describe it in the prompt

Put it in REFERENCES **after** the character and prop, and bound its role:

> Image 3 is the last frame of the previous generation — continuity only: it is the background of
> this shot; match its lighting, colour grade, background and the state/position of the deck. Do not
> copy the character's pose; the character must still match Image 1. Do not invent a different
> location.

The order matters. Image 1 stays the identity lock; the continuity frame is subordinate to it.

## When to use it, when not

- **Use** for a build/sequence run (generations 2→3→4→5) where the prop changes step by step and
  the location stays the same.
- **Skip** the establishing generation (nothing to inherit) and any generation where you want a
  deliberately different composition — a continuity reference pulls framing and camera toward the
  previous shot, so a punchy new angle can get flattened into the last one. Say "do not copy the
  framing" in its role line if you must chain.
- **Check first.** Read a still from the previous generation before chaining — from **every cut**,
  not just the last frame: an artifact, a bad hand, or a stray object in the last frame propagates
  into the next generation. If the last frame is weak, chain from an earlier frame, or drop the
  continuity ref for that generation.
- **Then check the join.** Read the first frame of generation N against the last frame of generation
  N-1. Same character, same grade, but a different place means the environment sheet was still in
  the reference list.

## Best practices — keeping the world the same across joins

A join between generations is an **edit**, not a continuation: the audience reads it as a cut, so
it must obey the same rules a film editor's cut does, and it must not show anything a cut in a
real take would not change.

### 1. Keep a continuity sheet (in `DESIGN.md`) and write prompts from it

One row per generation, filled in **from the stills after each render**, not from the plan:

| gen | wardrobe / hair / marks | hand props (which hand) | prop state | light (key side, time of day) | screen direction / eyeline | where the character ends |
|---|---|---|---|---|---|---|
| 2 | grey hoodie, hood down, smear of glue on left cheek | drill in right hand | deck: 3 of 6 slats | key from camera-left window, late afternoon | walks screen-left to right, looks right | kneeling, frame right third |

Copy the row of generation N-1 into the `SCENE` of generation N as plain state sentences ("the
glue smear on his left cheek is still there; the deck has three slats"). The continuity frame shows
it, but H3 only *keeps* what the prompt also names — anything unnamed is negotiable. Typical
losses when unnamed: which hand holds the tool, a smear/wound/dirt, sleeves rolled up, glasses,
a door left open, how much of the prop is built, the time of day.

### 2. Plan the join as a cut

- **Change the shot size or angle at the join** (≥ a full size step, or ≥30°): wide → medium, medium
  → close, or a new side of the room. A chained generation that opens on the same framing as the
  source frame ends reads as a **jump cut** — the character shifts a few pixels and the background
  wobbles. Name the opening framing explicitly in the first shot of the new generation; the
  continuity frame pulls the camera back toward the old framing otherwise.
- The deliberate exception is a **match continuation** (same framing, the action carries on, e.g.
  a held horror single split across two generations): then say so — "the first shot continues
  Image 3 exactly: same framing, same pose" — and accept that it shows a tiny jump; hide it with a
  sound hit or a music downbeat at the join.
- **Keep the 180° line across joins.** If the character faced/walked screen-right at the end of
  gen N-1, they face/walk screen-right at the start of gen N unless a shot shows them turning.
  Two-handers: A stays left, B stays right. Write it: "S1 stays on the left of frame, facing
  right."
- **Cut on action or on rest, never mid-gesture.** End each generation on a beat that is *clean
  to chain from*: face visible, eyes open, hands clear of the face, no motion blur, prop in a
  readable state. Script that beat as the last 0.5–1 s of the generation ("he sets the drill
  down and looks at the deck"). If the render still ends badly, chain from earlier with
  `CHAIN_AT` rather than feeding a bad frame forward.

### 3. Limit drift down the chain

- Every hop re-renders the world from a rendered frame, so errors **compound**: a slightly
  warmer grade in gen 2 is warmer again in gen 3. Chains longer than ~4 hops drift visibly.
- Image 1 (the character sheet) is the identity anchor in every generation; the continuity frame
  never replaces it, and the character is always described as "must still match Image 1".
- To re-anchor a long chain, chain from an **earlier, cleaner generation in the same place**
  (`CHAIN_FROM` can point at any earlier generation, not only the previous one), or end the
  sequence with a deliberate location change (new environment sheet, no chain).
- Watch the measured drift printed by `render.sh` for each join; a growing `dLuma` across the
  chain is compounding grade drift even when each single join looks fine.

### 4. Re-render cascade

Every generation chained from gen N was conditioned on gen N's **old** last frame. Re-rendering gen
N (a better take, a fixed hand) invalidates all of its descendants in the chain graph — re-render
them too, in order, or the join you just fixed breaks the next one. `render.sh` prints the chain
graph at the end. Corollary: **never chain a 0.9 MP final from a 0.4 MP previz frame** — the final
pass re-renders the whole chain at 0.9 (it reads from `shots/`, previz reads from `previz/`).

### 5. Read the joins — what to look for

Read `joins/join_genA_genB.png` for every chained generation. A join passes when, on the right side:

- **same place** — same background objects in plausible positions for the new angle (a different
  tree, wall colour or window = the environment sheet leaked in, or the concept prose disagrees
  with the frame);
- **same light** — the key still comes from the same side, same time of day;
- **same grade** — `dLuma` ≲ 15 and `dChroma` ≲ 8 are starting thresholds, not hard limits: a
  real cut from a bright wide to a dark close-up legitimately moves luma. Treat a flagged join as
  "read carefully", and an unflagged one as "still read it";
- **same state** — wardrobe, marks, hand props in the same hand, prop as built so far;
- **same direction** — screen direction and eyeline on the same side of the axis;
- **not a jump cut** — the framing actually changed (unless it is a planned match continuation).

Fix in this order: wrong place → remove the environment sheet / rewrite the concept from the last
frame; wrong state → name it in `SCENE`; jump cut → name a different opening framing; bad source
frame → `CHAIN_AT`; still wrong → re-roll the seed (the prompt is not always the problem).

Cost: one extra reference image per generation adds a little time and VRAM; on the 16 GB box a
4-reference 0.9 MP generation is still comfortably inside the usual 17–20 min, and a multi-cut
generation costs time by duration, not by cut count. Dropping the environment sheet from a chained
generation is also slightly cheaper — one fewer reference.
