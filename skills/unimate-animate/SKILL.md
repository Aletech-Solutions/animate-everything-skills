---
name: unimate-animate
description: "Animate an already rigged 3D character or creature from text with UniMate (SIGGRAPH Asia 2026, any skeleton: biped, quadruped, bird, fish, robot) on the user's GPU box 192.168.0.15 over SSH. Takes a rigged GLB/glTF/FBX, labels its joints with the local LLM, generates motions from prompts like 'An object walks forward.', and returns the animated GLB + FBX plus skeleton preview MP4s. Every run ends by killing the UniMate processes to free RAM/VRAM. Use when the user asks to animate a rigged model, add a new animation or clip to a character, make a rig walk/run/attack/jump from a text prompt, text-to-animation, text-to-motion for a GLB/FBX, or mentions UniMate. Not for making the character or the rig itself (use animated-asset / rpg-character / scenario-kit for that)."
---

# UniMate: text to animation for a rigged character

UniMate (github.com/Friedrich-M/UniMate) generates a motion clip from a short
caption for **any** rigged skeleton and drives the character's mesh with it.
It is installed on the GPU box and driven from here with one script:

```
~/.agents/skills/unimate-animate/scripts/unimate.sh
```

## Lifecycle (always)

Setup → animate everything needed → kill to free RAM. The box also runs
ComfyUI, so nothing UniMate may stay resident:

1. **Setup** the asset once: `prep` (+ `build` after review).
2. **Animate** every prompt and every character in **one** `animate` call —
   the model (~2 min load: T5 + checkpoint) loads once for the whole batch.
   Don't loop `animate` once per prompt.
3. **Stop**: every `prep` / `build` / `animate` ends with `stop` on exit (even
   on failure), which kills leftover UniMate processes and prints RAM / VRAM.
   Run `unimate.sh stop` yourself after an interrupted run.

## Requirements

- Passwordless SSH to `oem@192.168.0.15`. If the script says it cannot ssh,
  ask the user to run `! ssh-copy-id oem@192.168.0.15` (password `oem` is
  theirs to type; never put it in a file).
- Box layout: repo `~/UniMate`, conda env `unimate` (torch 2.7.1+cu128 for the
  RTX 5060 Ti; upstream pins cu124 which has no sm_120), checkpoint
  `outputs/unimate_uniml3d_f60_v3/checkpoints/checkpoint_step_150000.pt`.
  `~/miniconda3/envs/unimate/bin/blender` is a shim that runs Blender-style
  `blender -b -P script -- args` with the env's pip `bpy` 4.0 (no Blender
  install on the box).
- Joint labels use the local llama.cpp server (`UNIMATE_LLM_URL`, default
  `http://192.168.0.4:8080/v1`, first model listed). If it is down the
  script falls back to offline rule labels (good on Mixamo/Biped/Rigify-like
  rigs, weaker on robots and odd bone names).

## Workflow

```bash
U=~/.agents/skills/unimate-animate/scripts/unimate.sh

# 1. setup: upload + label joints, stops for review (~2–6 min with the LLM)
$U prep path/to/Hero.glb                       # name = file stem → Hero
#    → ./unimate-out/Hero/annotation_preview.png, annotation.json, REVIEW.md
# 2. look at annotation_preview.png (Read it): green arrow = forward. Fix
#    annotation.json labels / face_pair if wrong, then build (~5 s):
$U build Hero                                   # or --annotation ./unimate-out/Hero/annotation.json
#    → ./unimate-out/Hero/preview.png + summary (joints, fits model, notes)
# 3. animate: all prompts × all assets in one process (~2 min load + ~20–40 s/motion)
$U animate Hero Wolf --prompt "An object walks forward." --prompt "An object jumps up." --reps 2
#    → ./unimate-out/animations/<timestamp>/animated/*.glb|*.fbx, animations/*_fk.mp4
```

Other commands: `$U list` (assets prepared on the box), `$U status`,
`$U stop`. `--out DIR` on prep/build/animate picks the local folder.

Skip the review with `prep --auto` when the rig is a standard template
(Mixamo, Biped, Rigify, the animated-asset / rpg-character voxel rigs) — the
labels are near-exact there. Review for robots, creatures with unusual bone
names, or when the preview arrow points the wrong way.

### prep options

| Option | Use |
|---|---|
| `--name N` | asset name (default: file stem, `-`/spaces → `_`) |
| `--face R L` | facing pair by raw bone name, right first (e.g. `--face legR.upper legL.upper`) |
| `--rest-rotation x90` | rig lies on its back (`x-90` front, `x180` upside down; compose `x90,y180`) |
| `--rule` | offline rule labels, no LLM |
| `--auto` | build straight away, no review stop |

### animate options

`--prompt` (repeat), `--reps N` samples per prompt (motions vary — generate
2–3 and pick), `--cfg S` (default 3; 5–7 when the prompt is ignored, lower =
calmer), `--seed N`.
`--chain` turns the prompts into consecutive segments of **one** long motion
per asset (UniMate `--motion_expand`, `--overlap F` frames shared between
segments, default 10); outputs land the same way. Run chained and plain
batches as separate `animate` calls.

## Full clips (loops and complete one-shots)

One generation is a fixed ~2 s window (the checkpoint is trained on 60-frame
windows). That is about **half** a walk cycle, and a one-shot action often
starts mid-move or barely happens. For game-ready clips:

- **Cyclic** (walk, run, trot, idle, fly): chain the same prompt 3–4× so it
  spans several cycles, then cut one seamless cycle out of it locally:
  ```bash
  $U animate Orc --chain --prompt "An object walks forward." --prompt "An object walks forward." --prompt "An object walks forward." --reps 2
  blender -b -P ~/.agents/skills/unimate-animate/scripts/make_clip.py -- long.glb walk.glb loop --min 30 --max 80 --name walk
  ```
  `--min` must be over half a cycle, or it locks onto a single step. Check the
  printed seam ratio: under ~5 is invisible; above ~15, pick another rep.
- Several chains in **one** model load (preferred — follows the one-batch rule):
  `$U animate Orc --chains chains.json --reps 3 --cfg 5` with
  `{"walk": ["An object walks forward.", ...x4], "strike": ["An object stands still.", "...strike...", "An object stands still."]}`.
- **One-shot** (attack, jump, hit, death): chain wind-up → action → recovery
  so it has a start and an end, then trim the still frames:
  ```bash
  $U animate Orc --chain --cfg 6 --prompt "An object stands still." --prompt "An object raises its arm and swings it down to strike." --prompt "An object stands still." --reps 3
  blender -b -P ~/.agents/skills/unimate-animate/scripts/make_clip.py -- long.glb strike.glb trim --name strike
  ```
- A fast hit after a slow wind-up gets cut by `trim` (the threshold is relative
  to the peak): use `--thr 0.015`, or render the raw take, read a numbered
  contact sheet and pin the frames with `--range A B`.
- Expect to pick: on the Orc, 1 of 8 strike takes and 1 of 9 jump takes were
  usable. Run 3–4 phrasings × 2–3 reps in one `--chains` batch. Phrasings that
  worked: `An object punches forward with its right arm.` (gave an overhead
  axe chop), `An object jumps up in place and lands on its feet.`; "swings its
  arm to strike", "chops down with an axe", "hops forward" barely moved.
  Jumps sometimes end lying flat; check that the last frame is upright.
- Then render with `render_video.py` and look before calling it done.

- **Clips are placed on the rest pose** (`--root center`, the default in both `make_clip.py` and
  `replace_clip.py`). A loop is cut from the middle of a take that travelled, so its hips can be metres
  from the origin: a cut taken at frames 98–146 of a fox walk sat 2.8 m forward, and a Wolf trot sat 4.7 m forward. Switching
  idle ↔ walk then teleports the character. Loops are shifted so the mean hips position is the rest
  position (in place, sway and bob kept). One-shots start at the rest position and keep their own travel.
  `--root keep` turns this off. `make_clip` prints `root: Hips moved X m`; `replace_clip` prints `root center (moved X m)`.
  To check an existing game GLB, compare each clip's mean hips position with the rest pose (it should be ~0).

## Putting a clip into a game character

`make_clip.py loop` measures pose height in world space; the hips' local axes
point anywhere (local Z is often forward). Then swap one animation inside the
game GLB (meshes, other clips and rests untouched, keys appended):

```bash
uv run -q --with numpy python3 ~/.agents/skills/unimate-animate/scripts/replace_clip.py \
  walk_loop.glb assets/Orc/Orc_animated.glb assets/Orc/Orc_animated.glb --clip Walk --clips-json assets/Orc/clips.json
CLIP=Walk SHOW_PROPS=none blender -b -P .../render_video.py -- assets/Orc/Orc_animated.glb walk.mp4 360
```

- Same rig required (joint names): prep the game GLB itself with `prep`.
- It turns the motion to face straight ahead (UniMate walks drift/turn,
  up to 60–85°); printed as `heading fix`. Prefer takes with a small fix.
- It writes `frames` and the planted-foot `speed_mps` (the voxel-arena foot
  lock). UniMate walks are slow: 0.2–0.8 m/s vs 0.5–0.8 for the KayKit ones,
  and the chibi rigs (Orc, Dwarf, Goblin) are the slowest.
- Back up the asset first. Pick per character the take with the best speed at
  a seam ratio under ~6; quadruped "walks forward" often stays in place.

## Prompting

Short captions in the training style: start with **"An object"** and describe
**one motion**, not the character.

- Good: `An object walks forward.` `An object swings its arm to strike.`
  `An object flaps its wings.` `An object trots forward.` `An object rears up on its hind legs.`
  `An object swims and turns around.` `An object crouches and then stands up.`
- Bad: `A green orc warrior angrily walks through the forest with his axe.`

## Checking results

- The FK MP4s in `animations/` are skeleton stick renders — quick sanity check.
- To watch it on the mesh, render an MP4 per GLB locally (vertex colours,
  ground, fixed 3/4 camera; `Prop_*` meshes hidden unless listed):
  ```bash
  SHOW_PROPS=Prop_axe blender -b -P ~/.agents/skills/unimate-animate/scripts/render_video.py -- anim.glb anim.mp4 [640]
  ```
  Several clips side by side: `ffmpeg -i a.mp4 -i b.mp4 -filter_complex hstack=2 both.mp4`.
- For a quick still check, render a contact sheet locally (Blender 5.2 at
  `~/.local/bin/blender`):
  ```bash
  blender -b -P ~/.agents/skills/unimate-animate/scripts/render_preview.py -- anim.glb /tmp/x
  ffmpeg -loglevel error -y -i /tmp/x_%d.png -vf tile=4x2 -frames:v 1 sheet.png
  ```
  then Read `sheet.png`. Check the character faces its travel direction, feet
  don't sink, and limbs don't tear.
- Plain clips are short (~48 frames, 2 s) and not loops; see **Full clips**.

## Limits and gotchas

- **Joint budget**: ≤ 70 joints. Full Mixamo rigs with fingers (65) are fine;
  face/finger-heavy game rigs must be simplified first (`summary.json`
  `model_joint_limit.fits: false`).
- **Rotations only**: sliding/stretching bones keep rest length.
- Needs a **skinned mesh** for a GLB to drive; without one only the cond
  (skeleton) is built.
- Output GLB/FBX are in UniMate's canonical frame (faces +Z, height ≈ 2
  units, grounded) — rescale in the game/engine if needed.
- `Draco ... libextern_draco.so` and `Not freed memory blocks` lines from bpy
  are harmless (filtered).
- Checkpoint license is **CC BY-NC 4.0** — non-commercial use only. Code is MIT.
- In-betweening / motion editing exist in `unimate.inference.sample`
  (`--inbetween`, `--motion_edit`) but need clips saved
  with `prep` → rig_preprocess `--save_clips`; run them by hand on the box
  (see `~/UniMate/README.md`), then `unimate.sh stop`.
