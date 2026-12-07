---
name: full-character
description: "Make ANY 3D character (not only voxel) from a one-line idea, an image or an existing mesh, auto-rig it and animate it from text, fully local: Krea 2 concept -> Pixal3D int8 (PBR textured mesh; TRELLIS.2 or TripoSplat optional) on the ComfyUI box -> mesh prep -> UniRig skeleton + skinning -> Mixamo-style bone names -> UniMate text-to-motion clips -> one game-ready GLB with every clip + MP4 previews. Default animation is a seamless walk loop; any other motion comes from the prompt (wave, attack, jump, dance, idle...). Use when the user asks for a full character, a rigged/animated 3D character or creature that is not voxel, to rig an existing GLB/FBX/OBJ automatically, image to animated 3D, or 'make X walk' for a character that has no rig yet. For voxel characters use rpg-character / animated-asset; to only add clips to an already rigged model use unimate-animate."
---

# Full character: idea -> textured mesh -> rig -> animations

Everything runs on the user's machines: ComfyUI + UniRig + UniMate on the GPU box
(`oem@192.168.0.15`, RTX 5060 Ti 16 GB, 58 GB RAM), renders in local Blender 5.2
(`~/.local/bin/blender`). This laptop has ~13 GB RAM: heavy mesh work runs on the box.

```bash
F=~/.agents/skills/full-character/scripts/full_character.py
python3 $F "a fox ranger with a green cloak"                         # walk loop only
python3 $F "a steampunk robot knight" --anim "waves its right hand" --anim "Attack=swings a sword down"
python3 $F --image hero.png --name Hero                              # skip the concept
python3 $F --mesh model.glb --name Hero --anim "jumps up in place and lands on its feet"   # rig an existing mesh
python3 $F "an orc" --no-anim                                        # stop after the rig
```

Output in `./full-character-out/<Name>/` (or `--out`):

| File | What |
|---|---|
| `<Name>_animated.glb` | **the deliverable**: textured mesh + skeleton + every clip as a named animation |
| `<Name>_rigged.glb` | rigged, no animation (Mixamo-style names: Hips, Spine.., LeftArm, LeftUpLeg, Tail, CapeLeft..) |
| `<Clip>.glb`, `<Clip>.mp4` | each clip alone + a 3/4 textured preview video (loops play 3x) |
| `views.png`, `rig.png` | front/right/back/3-4 sheet, and the same with the skeleton over a see-through body |
| `concept.png`, `raw.glb`, `takes/`, `unimate/` | intermediates (resume uses them) |

Reruns skip finished stages, so after a bad stage delete its output and rerun (e.g.
delete `raw.glb` for a new 3D gen, `<Name>_rigged.glb` for a new rig, `<Clip>.glb` for
new takes of one clip). Add clips later by rerunning with more `--anim`, then the final
GLB is rebuilt with all of them.

**Always look before calling it done**: Read `views.png` and `rig.png`, and a contact
sheet of each clip:
`ffmpeg -i Walk.mp4 -vf "select='not(mod(n\,6))',scale=230:-1,tile=8x1" -frames:v 1 walk.png`.

## Stages and timings (fox ranger, 2026-10-21)

| # | Stage | Where | Time |
|---|---|---|---|
| 1 | Krea 2 concept: full body, facing viewer, arms slightly out, grey background | ComfyUI | ~30 s |
| 2 | Pixal3D int8: MoGe camera + shape + texture, solid remesh, 50k decimate, UV unwrap, 2K PBR bake | ComfyUI | ~4–5 min |
| 3 | `prep_mesh.py`: weld, drop floaters, remesh only non-manifold untextured meshes, face +Z, 1.8 m | box (unirig python) | ~5 s (TripoSplat raw: ~45 s) |
| 4 | UniRig skeleton -> skin -> merge onto the textured mesh | box | ~1 min |
| 5 | `name_bones.py`: classify branches (spine, legs, arms, tail, cape) and rename | box | ~3 s |
| 6 | UniMate prep (labels) + build + animate all clips in **one** model load | box | ~6 min for 2 clips x 2 takes |
| 7 | `make_clip.py` loop / trim, pick best take (`clip_stats.py`) | local | ~10 s per take |
| 8 | `combine_clips.py` + `render_views.py --video` | local | ~1 min per clip |

## Prompts for `--anim`

Short UniMate captions, one motion, no character description. The script turns
`waves its right hand` into `An object waves its right hand.` and names the clip from
the first verb (`Wave`); use `Name=prompt` to choose the name.

- Cyclic verbs (walk, run, jog, trot, fly, flap, swim, idle, march, sneak, crawl, hop,
  dance) -> the prompt is chained 4x and a seamless loop is cut (seam ratio under ~5 is
  invisible, ~7.5 is OK; above ~15 the take is dropped in favour of the other).
- Anything else is a one-shot: `stands still -> action -> stands still`, trimmed, and the
  take that moves most wins.
- Phrasings that work (from the unimate-animate skill): `punches forward with its right
  arm` (gives a chop), `jumps up in place and lands on its feet`, `waves its right hand`.
  Weak: "swings its arm to strike", "hops forward". If a one-shot barely moves, rerun
  that clip with `--cfg 6 --reps 3`.

## Generators (`--gen`)

- **pixal3d** (default): Pixal3D int8 via the official ComfyUI template, pixel-aligned to
  the concept, PBR textured, already faces +Z. Best quality.
- **trellis2**: same template with the TRELLIS.2 int8 model (no MoGe camera step).
- **triposplat**: splat-derived mesh with vertex colours; non-manifold with internal
  shells, so prep voxel-remeshes it and resamples colours. Its back side is often
  near-black in the source colours (measured 79% of back hits) — only for a quick look.

Low-poly variant / LOD / collider: run `lato2-mesh` in mesh mode on `raw.glb` (RoboKnight: 3.3K verts in 28 s, shape
kept). Its output is untextured and hasn't been rigged with UniRig yet. See that skill.

Workflow file: `workflows/pixal3d_trellis2.api.json` (converted from the template
`3d_pixal3d_trellis2_image_to_model`, hand-fixed: RemeshMesh `sign_mode` dynamic combo
as `sign_mode`/`sign_mode.fill`/`sign_mode.qef`; DecimateMesh `placement_mode`;
ImageCropToMask `background`; crop mask taken from switch 248 because MaskPreview has no
passthrough output on this ComfyUI; preview nodes dropped; decimate 50k so the bake lands
on the final mesh). `workflows/pixal3d_trellis2.json` is the original UI template.
DecimateMesh runs in `qem` placement (line quadric 1.0, feature edges 10.0 at 30°, clamp to edge), not the template's
`midpoint`: from the multi-million-face remesh down to a game budget, midpoint collapses punched see-through triangle
holes all over large flat-ish surfaces (verified 2026-10-23 on a thatched house: raw TRELLIS and remesh clean, midpoint
decimate at 9k and 30k full of holes). Keep qem. RemeshMesh runs at resolution 512 with `band` 2.0 (template 768 / 1.0):
the coarser grid and wider closing radius keep thin shells thick enough to survive decimation. Same house, non-manifold
edges after decimate: 768/band1/30k 204-273, 768/band2/30k 86, 512/band1/30k 55, 384/band1/30k 29, 512/band2/50k 16.
Models (all in `/mnt/data_drive/ComfyUI/models`): `diffusion_models/pixal3d_int8_convrot`,
`trellis_2_int8_convrot`, `vae/trellis_2_{shape,texture}_vae_bf16`, `clip_vision/dino_v3_L_naf_fp32`,
`geometry_estimation/moge_2_vitl_normal_fp16`, `background_removal/birefnet`.

## Rig details and gotchas

- UniRig names joints `bone_0..N`; UniMate's LLM can't label those (everything became
  "Bone"), so `name_bones.py` renames from geometry first. The mesh must face glTF +Z,
  character Left = Blender +X. Legs = chains from the lower spine reaching the floor;
  arms = widest sideways chains from the chest; tail = centre chain from the hips going
  back; cape = chains from higher up hanging behind. `bone_map.json` keeps old -> new.
- Cape/Tail joints get UniMate labels `Left Cape` / `Tail` (+ `End`) automatically;
  anything still flagged is printed — then Read `unimate/annotation_preview.png`, fix
  `unimate/annotation.json`, delete `unimate/built.ok` and rerun.
- UniRig often gives no tail bones (the fox tail follows the hips) and adds cape chains
  for cloaks. A bad skeleton: delete `<Name>_rigged.glb` and rerun (prediction is seeded
  from the mesh, so also try `prep_mesh --faces 45000` to vary it).
- `prep_mesh.py` facing: toes past the shins + snout past the head centre, with a 0.03 H
  confidence floor (below it keeps the generator's facing). A tail or cape touching the
  floor behind is excluded by only counting foot points near the shins.
- UniMate checkpoint is **CC BY-NC 4.0** (non-commercial). UniRig is MIT.
- Joint budget ≤ 70 (UniRig gives ~25–40).

## Box setup (already done; to rebuild)

```bash
scp -r ~/.agents/skills/full-character/box oem@192.168.0.15:fullchar/
ssh oem@192.168.0.15 'bash ~/fullchar/box/setup_unirig.sh'      # idempotent, ends with UNIRIG-READY
```

UniRig lives in `~/UniRig`, conda env `unirig` (python 3.11, torch 2.7.1+cu128, bpy 4.2,
spconv-cu126). Local patches, all applied by the script (checkpoints download to the HF
cache on first run):
1. `flash_attn` stand-in on torch SDPA (`box/flash_attn_shim`, + dist-info) — no flash-attn
   build exists for sm_120; same maths and parameter names, so the checkpoints load.
2. skeleton model config `_attn_implementation: sdpa` (was flash_attention_2).
3. `run.py` allowlists `box.Box` for torch ≥ 2.6 `weights_only` checkpoint loads.
4. `clean_bpy()` in merge/extract resets to an empty scene (it deleted while iterating
   bpy.data and could leave objects that skew the bbox used to place the skeleton).

UniMate setup and lifecycle: see the unimate-animate skill (`unimate.sh` kills its
processes after every call). Nothing from this skill stays resident on the box.
