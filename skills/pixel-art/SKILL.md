---
name: pixel-art
description: >-
  Pixel art on the user's ComfyUI GPU box (192.168.0.15:8188): single images (Z-Image Turbo + pixel-art LoRA,
  or Qwen-Image 2.1), transparent sprites/items (BiRefNet, hard alpha), image-to-pixel-art and pixel edits
  (Qwen-Image 2.1 edit), and animated sprite sheets from an OpenPose pose sheet + a character image. Pose
  sheets are generated locally and procedurally (walk, run, idle, jump, punch, kick, slash, cast, bow, hurt,
  death, crouch; any view angle, 4/8-direction, chibi) or extracted from footage with SDPose. Pixelation is
  the AI Pixel Art Enhancer node; output is true-resolution PNGs (one pixel per art pixel), sliced frames,
  GIF and meta.json. Use when the user asks for pixel art, a sprite, sprite sheet, walk/run/attack cycle,
  game item/icon, 16-bit/8-bit art, "pixelate this", OpenPose sprite sheet, or mentions the "Qwen-Image 2.1 -
  Pose to Sprite Sheet / Sprite Walk Cycle / Single Pose Sprite Sheet / Pixel Art Item Generator" workflows.
---

# Pixel art (ComfyUI + local pose sheets)

One tool, `pixtool.py` (uv script; numpy + Pillow only, no GPU locally):

```bash
P="uv run ~/.agents/skills/pixel-art/scripts/pixtool.py"
```

| need | command | engine | time (measured 2026-10-21) |
|---|---|---|---|
| pixel image from text | `$P gen "a knight with a blue cape, full body"` | Z-Image Turbo + `pixel_art_style_z_image_turbo` LoRA (0.8) | 25-80 s (incl. model load) |
| same, transparent | `$P gen "..." --transparent` | + BiRefNet, alpha thresholded to 0/255 | same |
| a matching SET (portraits, cards) | `$P gen "Pixel art style. ..." --no-style --transparent --seed 11` (see Consistent sets) | Z-Image + pixel LoRA | ~40 s |
| figure held to an exact pose | `$P gen "..." --pose pose.png [--transparent]` | Z-Image + ControlNet Union 2.1 | ~48 s |
| complex prompt / text in image | `$P gen "..." --engine qwen` | Qwen-Image 2.1 t2i | ~2 min |
| photo/drawing -> pixel art, or edit a sprite | `$P edit in.png "Convert this into 16-bit pixel art..." [--transparent]` | Qwen-Image 2.1 edit | ~85 s |
| animated sprite sheet | `$P sprite char.png --action walk --view right` | local poses -> Qwen-Image 2.1 edit (2 refs) | ~150 s per view |
| sheet from text only | `$P sprite --character-prompt "a goblin archer" --action bow` | Z-Image char, then the above | +30 s |
| OpenPose sheet only | `$P poses run --view right --gif -o run.png` | local, instant | <1 s |
| poses from a video/photo | `$P extract clip.mp4 --frames 8` | SDPose wholebody + RT-DETR | ~1 min |
| slice/clean any sheet | `$P slice sheet.png --cols 4 --rows 2` | local | <1 s |

Every ComfyUI command takes `--pixel-size N` (enhancer block size; the final PNG is the render / N),
`--colors K` (palette size, default 16), `--seed`, `-o DIR`.

## Outputs

`gen` / `edit` write `<prefix>_raw` (model render), `<prefix>_preview` (enhancer output, full size),
`<prefix>_palette` and `<prefix>_NNNNN_.png`: the real pixel art (1024 / 8 = 128 px). That last file is the asset.

`sprite` writes into `-o DIR`:
- `<action>_<view>_sheet.png`: transparent, true-pixel sheet with frames re-packed into equal cells, feet on one baseline
- `<action>_<view>_sheet_x4.png`, `<action>_<view>.gif`: nearest-neighbour previews
- `frames/<action>_<view>_NN.png`, `<action>_<view>.json` (frame size, count, cols, fps) for Godot/three.js
- `work/`: the pose sheet (+ GIF of the skeleton), raw render and enhancer output. `sprite_run.json` holds the prompt used.

Look at the `_x4.png` / GIF before reporting. If a cell is empty, the run prints `warning: empty cells`. Re-roll the seed.

## How the sprite sheet works (the user's proven recipe)

This is copied from the user's "Qwen-Image 2.1 - Sprite Walk Cycle Generator" / "Single Pose Sprite Sheet" graphs
(`workflows/qwen_pose_sheet.api.json`):
- **Image 1 = pose sheet** (lanczos to 2048 max; it also sets the output aspect), **Image 2 = character**.
- Prompt = view line + motion + `Put the character in those poses, preserve the character structure, make it a
  spritesheet. high quality pixel art. highest details as possible, solid flat green background`. `--extra` adds
  text ("holding a pistol in the right hand"). `--motion` replaces the motion words.
- 25 steps, cfg 1, euler. Then the AI Pixel Art Enhancer runs with the user's sheet preset (most_frequent,
  threshold 16, AI off, noise 0.5, edge 0.7, 16 colours, median_cut).
- Locally the script detects the enhancer's block grid, downsamples nearest, and keys out the flat green (now a single
  palette colour, so it's exact). It then slices the grid and aligns each frame by its alpha bbox (`--anchor bottom`;
  jump and death use `cell` so height changes survive).

Settings:
- `--pixel-size`: 4 is the default (256 px cell -> ~64 px sprite). 1 = the user's exact graphs (palette clean-up only,
  keeps fake pixels at full res), 2 = big sprites, 8 = chunky.
- `--view`: one generation per view, matching the user's graphs. `--view front,right,back,left` = 4 runs for a
  4-direction set.
- Transparent PNG characters are flattened onto green before upload (Qwen's LoadImage drops alpha).
- Measured: knight, walk, right view, pixel 4 -> 8 consistent 56x86 frames on the first try.

## Pose sheets (answer to "is there a local OpenPose sprite-sheet generator?")

Yes. `pixtool.py poses` is a procedural one: a small 3D skeleton driven by joint angles, posed by parametric cycles
or keyframes, projected for any camera yaw and tilt, and drawn in OpenPose COCO-18 colours plus DWPose feet,
the same look as the SDPose sheets the user's workflows were tuned on. It also writes OpenPose JSON keypoints
(`poses.json`, one person per cell) for other ControlNets.

```bash
$P poses --list                                   # actions + views
$P poses walk --view right --gif -o walk.png      # 8 frames, 4x2, 1024x512
$P poses run --view front,right,back,left --cell 192 -o run_4dir.png   # one row per direction
$P poses walk --view front --build chibi --tilt 25 -o rpg.png          # top-down RPG chibi
$P poses slash --view 45 --frames 8 -o slash.png  # any yaw in degrees; more frames = finer interpolation
```

Actions: idle, walk, run, combat-idle, jump, punch, kick, slash, cast, bow, hurt, death, crouch. Attacks are
right-handed from a left-lead guard. Views: front/s, front-right/se, right/side/e, back-right/ne, back/n,
back-left/nw, left/w, front-left/sw, or degrees. Face points follow detector visibility: no nose or eyes from
behind, only the near eye and ear in profile. New action: add a `fn(t)` cycle or a `keys` list to `ACTIONS`.
Angles are degrees. Positive `hip`/`sho` swings the limb forward, `knee`/`elb` bend, `sab`/`hab` raise sideways,
`ty` > 0 brings the right shoulder forward, `tp` leans forward, and `lift` raises the body.

Other local sources of pose sheets:
- `$P extract video.mp4 --frames 8` tiles frames and runs the user's SDPose wholebody + RT-DETR graph
  (`sdpose_extract.api.json`). Good on real people or footage. Costumes that hide the hips (capes, robes) break the legs.
- 3D: animate a rigged character with the `unimate-animate` / `full-character` skills, render the frames, then `extract`.

## Other workflows (`workflows/`, run directly with `~/.agents/bin/comfy.py run`)

`zimage_pixel[_transparent]`, `qwen_t2i_pixel[_transparent]`, `qwen_edit_pixel[_transparent]`,
`pixelate[_transparent]` (any image -> enhancer -> true pixels), `qwen_pose_sheet`, `sdpose_extract`, and
`zimage_pose_controlnet`: Z-Image + ControlNet Union 2.1 (`Pose Image`, strength 0.9). Use it for a character from
text in an exact pose, no reference image (less consistent across frames than the Qwen sheet). Shared
titles: `Prompt`, `Size`, `Sampler`, `Pixel Size`, `Pixelate` (all enhancer inputs), `LoRA`, `Alpha Threshold`.
Regenerate them all with `python3 scripts/build_workflows.py` after editing the builder. Don't hand-edit the JSON.

## Consistent sets (portraits, character cards)

Tested 2026-11-04 on dialogue portraits (villager, elder, wizard, tribal hunter):
- BEST: plain `gen` with `--no-style`, the LoRA trigger **"Pixel art style."** first, one fixed sentence round
  the person ("Detailed 16-bit pixel art RPG dialogue portrait of <person>. Head and shoulders bust, facing the
  viewer, centered, expressive eyes, clean dark outlines, vibrant colours, soft rim light"), the SAME seed for
  every one (11 worked), `--transparent --pixel-size 8 --colors 32`. Same scale, framing and style, crisp faces.
  ~40 s each.
- WORSE: `--pose` (ControlNet Union at 0.9) locks the framing but makes colours muddy and faces flat. Keep it for
  exact body poses, not for portraits.
- OK but softer: Qwen edit of one good portrait as a template ("replace the person..., keep the framing, style,
  background"): consistent, painterly, ~2x slower.
- Changing the style words per image, or a random seed per image, gives a set that mixes anime and western,
  heads and half bodies.
- Transparency: BiRefNet in the graph; never key colours afterwards (a green-dominance key turned a pale face
  blue-white). Only flood-remove screen green that touches the background.
- Avoid "pale porcelain" (white faces) and "blue-black hair" (blue). Unusual skin (red, green) early in the text.

## Gotchas

- Always generate on a **solid green** background (the script adds it). On white, BiRefNet leaves a white fringe
  and cut white parts out of the subject (the knight's pauldrons came out as holes).
- The Z-Image pixel LoRA needs no trigger word. Its fake pixels are ~8-12 px at 1024², so `--pixel-size 8` matches.
- The user's own enhancer settings for single images: pixel 8, threshold 30, AI enhancement on. For sheets/edits:
  threshold 16, AI off. Both are encoded as presets in `build_workflows.py`.
- 6-frame actions lay out 3x2, 8 frames 4x2, 4 frames 4x1. Keep the pose sheet at about 2:1; Qwen renders the
  resolution-1024 latent at that aspect.
- The SDPose UI graphs use `ResizeImageMaskNode`, whose dynamic input doesn't survive UI->API conversion. The
  bundled `sdpose_extract` skips it and runs at the input size (videos are tiled at 384 px per frame).
- Saved user workflows still work by name: `~/.agents/bin/comfy.py run "Qwen-Image 2.1 - Pose to Sprite Sheet"`.
