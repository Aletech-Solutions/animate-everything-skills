---
name: rpg-character
description: >-
  Create a rigged voxel humanoid with a full RPG animation set (idle/walk/run/jump, sword slash/stab/overhead, two-hand chop, mining, spellcasting, block, hit, death, interact, pick-up, sit) from a one-line idea or an existing mesh/.vox — local ComfyUI Krea 2 concept + TripoSplat mesh → voxelizer → headless Blender derives the skeleton from the voxel grid and retargets CC0 KayKit clips onto it → glTF with weapon slots and props. Use when asked to make, rig or animate a character, hero, NPC, player avatar, villager, enemy humanoid, or to give a character sword / mining / chopping / magic animations. Runs fully local (ComfyUI at $COMFY_URL, default 192.168.0.15:8188, plus headless Blender); no fal key needed.
---


# RPG character pipeline

One idea ("a dwarf miner") → a rigged voxel humanoid with 53 game-ready clips, weapon slots on both
hands and voxel props (sword, axe, pickaxe, staff), exported as glTF. The animations are not authored per
character: a CC0 humanoid clip library is **retargeted** onto a skeleton that is **derived from the voxel
grid**, so the same command works on a chibi dwarf and a lanky elf. Four stages, each with a gate.

Exactly ONE gate is a manual user pick — present the material, then stop and wait:
  1. concept selection (stage 1): the user picks one of four generated concept images.
Skip stage 1 entirely when the user already has a mesh (`--glb`) or a MagicaVoxel model (`--vox`).

## Runs locally (default)

Everything runs on this machine and the LAN. No fal key, no credits.

| stage | local backend | fal fallback (only if the user asks) |
|---|---|---|
| 1 concept | Krea 2 Turbo on ComfyUI (`krea2` skill workflow), 4 images in one batch, ~30 s | `--backend fal` (Seedream) |
| 2 mesh | TripoSplat on ComfyUI (`triposplat-3d` skill workflow), image -> vertex-colour GLB + turntable MP4, ~80 s | `--image-url <cdn url>` (Hunyuan-3D) |
| 3 voxelize | C++ voxelizer, prebuilt at `tools/voxelizer/build/voxelizer` | |
| 4 rig | Blender 5.2.2 LTS headless (`~/.local/bin/blender`) | |

ComfyUI server: `$COMFY_URL`, default `http://192.168.0.15:8188` (the RTX 5060 Ti box). To use another
ComfyUI, `export COMFY_URL=http://host:8188`. Check it's up first: `python3 ~/.agents/bin/comfy.py info`.
If it's down, say so and stop; don't fall back to fal on your own.

Tools live at `/home/oem/.agents/opt/animated-asset` (`T` below). Run commands from there or with absolute paths.
Write assets to `--out` in the user's current project (default `./assets`), not inside `T`.

## Layout

```
assets/<Name>/                      (PascalCase name)
  concept/candidate_{1..4}.png      stage 1 + concept_sheet.png + concept.json
  <Name>_mesh.glb                   stage 2: TripoSplat output (+ _turntable.mp4)
  <Name>.vox                        stage 3: 5 cm voxels, standing, facing -Y
  previews/<Name>_vox_{front,side,top}.png     + <Clip>_<i>.png frames with --render
  layout.json, <name>_rules.py      stage 4: derived body plan + exact voxel->bone table (+ leg_mode stiff|bend)
  previews/<Name>_bones.png         stage 4: voxel->bone map, front + side, joint pivots circled -- READ IT
  <Name>_rigged.blend               stage 4: rig, every clip stashed in the NLA
  <Name>_animated.glb               EXPORT: mesh + 19-bone rig + 53 animations + Prop_* meshes on handslotR
  clips.json                        per clip: frames, fps, loop, hit_frame, prop, ground; locomotion: speed_mps, travel
  qa.json                           stage 5: per-clip arm/leg penetration, stretch, sink/float, slide, ground speed
  clip_sheet_*.png                  with --render: close-ups, one row per clip, 5 poses
  report.json, run.log              guards, QA summary + flags, timings, everything that was run
```

Tools (`T` = /home/oem/.agents/opt/animated-asset): `$T/tools/pipeline/concept.py --kind humanoid`, `$T/tools/pipeline/run_character.py`, `$T/tools/biped/`
(`bipedrig.py`, `biped_build.py`, `retarget_lib.py`, `maps/`, `presets/`, `anims/kaykit/Knight.glb`).
Requirements are already installed: Blender 5.2.2 on PATH, voxelizer built, Pillow, ComfyUI reachable.

## Stage 1 — concept (local Krea 2 on ComfyUI)

```
python3 $T/tools/pipeline/concept.py <Name> --kind humanoid --idea "a stout dwarf miner with a braided beard" \
       --height-m 1.5 --colors "rust beard, brown apron, grey shirt" [--anatomy "..."]
```

**Arms glued to the torso (fixed 2026-10-20, on by default).** Upstream welded every voxel corner into one skin. Arm
verts touching the chest were claimed by the chest, so faces stretched into dark ribbons as the arm swung. Now
`--weld body` (default) gives each arm chain its own verts: the arms are rigid parts, and the elbow and wrist stay welded.
`--arm-gap 1` (default) also carves a 1-voxel slit between hanging arms and the trunk (`<Name>_raw.vox` keeps the uncut grid).
`--weld all --arm-gap 0` reproduces upstream.

**Arm pose (tested 2026-10-20).** Keep the default `--arms hang`: arms hanging, a little away from the body. Krea draws
an I-pose whatever you ask (`--arms apose` changed nothing), and that I-pose rigs best. `--arms tpose` works (Krea obeys,
and the body plan reads T-pose arms), but the arm voxels are horizontal slabs glued rigidly to the bone, so they swing
down as flat "wings" in every clip. Use T-pose only when the user asks for it, or when the arms fuse to the torso in every
I-pose candidate. Tabards and skirts that join the legs are handled: the hips fall back to 0.5 H (hang) or 0.3 H (T-pose).

The humanoid template asks for a standing A-pose (arms hanging a little away from the body, legs apart,
feet flat), front three-quarter view, chunky cubes, plain background. **Auto QA first:** reject candidates
whose arms touch the torso or each other, whose legs are fused, that hold objects (props come later), or
that crop the feet. **USER PICK (mandatory):** show `concept_sheet.png`, stop, then pass the picked `candidate_N.png` to `--image`.

## Stages 2-4 — one command

```
python3 $T/tools/pipeline/run_character.py <Name> --image <out>/<Name>/concept/candidate_N.png --height-m 1.5 --render
```

- **Mesh** — TripoSplat on ComfyUI (`--mesh-res 512`), ~80 s, free. Writes `<Name>_mesh_turntable.mp4` too.
- **Voxelize** — the voxelizer cuts the mesh at 5 cm on the vertical axis (`--axis y --long-axis H/0.05`)
  and sweeps the yaw over 0/180/90/270 until the grid stands on two legs, is wider than deep, and the
  toes point -Y. When a yaw stands on two legs but faces backward, it is re-cut with `--flip` (the grid is rotated 180° after cutting, which keeps a one-voxel gap between the feet). **Check `previews/<Name>_vox_side.png`: toes must point LEFT.** Fix a wrong pick by
  running the voxelizer by hand with `--yaw` and passing `--vox`.
- **Body plan** — `bipedrig.py` reads the grid bottom-up: feet (bottom layers that reach forward), legs
  (lowest band with two blobs either side of the midline -- boots touching at the bottom are split and gapped;
  hands merged into the thighs are cut off where a leg blob suddenly widens), torso split 1/6 : 1/3 : 1/2 into
  hips / spine / chest above the crotch, arms (outboard columns; arms fused to the body are found from the legs'
  span and the arm/torso seam; T-pose bands also work), head (a neck within 8% of the height above the shoulders,
  else straight on them), hands (bottom 20% of each arm). Shoulder pivots sit half an arm-width below the arm's
  top (blocky-rig style), hips pivot at the crotch. Legs under 6 voxels crotch-to-ankle are `stiff` (no knee).
  It writes bone heads/tails, an exact per-voxel bone table and `previews/<Name>_bones.png`.
- **Rig + retarget** — `biped_build.py` builds the voxel mesh with rigid weights, a 17-bone rig
  (root, hips, spine, chest, head, arm upper/lower/hand x2, leg upper/lower/foot x2), imports the CC0
  KayKit rig, adds `handslotL/R` from the source's own slot offsets, re-rolls every mapped bone into the
  source's frame convention and copies the source's world rotation per frame (see
  [references/retargeting.md](references/retargeting.md)). Joints are skinned with a 2-voxel blend (no ribbons),
  feet follow the source's ankle->toe tip (flat boots), stiff legs keep the source's foot placement, arms are pushed
  out of the voxel torso (`--arm-clearance`), and the floor is locked on the stance foot from the skinned mesh.
  All of it, with the measurements: [references/quality.md](references/quality.md). Props are voxel meshes from `tools/biped/props/*.py`
  (sword, axe, pickaxe, staff; grip at the slot origin, length along the slot's +y, one cell = height/27),
  bone-parented to `handslotR`. `Chop` carries an additive forward bend (preset `add`) so the axe lands on
  a log at the ground while `Mine` swings at a rock face at chest height.
- **Options:** `--legs auto|bend|stiff` (auto: from the body plan), `--joints blend|rigid`, `--arm-clearance 1|0`,
  `--relax-arms DEG` (pull hanging upper arms in; clearance stops it at the torso), `--weld body|all`,
  `--arm-gap N`. KayKit's `Idle` holds the arms wide for big-shouldered characters; `IdleRelaxed` is calmer.

**QA gate (numeric):** every `CLIP` line in `run.log` must end in `OK` (`dir 0.000 deg` = the maths copied the
source; no NaNs; hips excursion under 60% of the height), AND the `QA:` line must read `clean` -- stage 5 runs
`anim_qa.py` and flags arm-in-torso > 6%, stretch > 6x, sink > 2.5 cm, float > 1.5 cm, leg-in-leg > 5%
(`qa.json` has every clip). A flag names what to fix; references/quality.md maps each to its cause. Then look at
`previews/<Name>_bones.png`: a wrong body plan (arms inside the torso colour, a 3-layer head, legs up to the
wrists) is obvious there and nowhere else. `clips.json` gives loop, the **hit frame** of each attack (peak
weapon-slot speed), the floor mode and, for locomotion, **`speed_mps`**: move the character at that speed (or play
the cycle at `want/speed_mps`, capped) or the feet skate. Close-up sheets: `--render`, or
`blender -b <Name>_rigged.blend --python $T/tools/biped/render_clips.py -- --out s.png --clips Idle,Walk`.

## The clip set (presets/rpg_kaykit.json)

Idle · IdleRelaxed · Walk · WalkBack · Run · StrafeL · StrafeR · JumpStart · JumpLoop · JumpLand · SwordIdle ·
Slash · SlashDiag · Stab · Overhead · Stab2H · Slice2H · Spin · Spinning · Chop (axe) · Mine (pickaxe) · Block ·
BlockHit · BlockAttack · CastRaise · Cast · CastLong · Casting (staff) · AimBow · ShootBow · ReloadBow (crossbow) ·
Punch · Punch2 · Kick · Interact · PickUp · UseItem · Throw · Hit · HitB · Death · DeathB · Cheer · DodgeBack ·
DodgeFwd · DodgeL · DodgeR · SitDown · SitIdle · StandUp · SitChairDown · SitChairIdle · SitChairUp.
Preset keys: `locomotion` (write speed_mps), `ground` (feet|body|clamp), `add` (additive bend), `hit`, `prop`.
Add one by adding a line to the preset (any of the 76 source actions listed in
`anims/kaykit/SOURCE.md`). Other sources: `--source your.fbx --map maps/mixamo.json` for Mixamo
downloads (not redistributable — keep them out of repos), `maps/ual.json` for the Quaternius library.

## Stage 5 — use it

`<Name>_animated.glb` imports into Godot / Unity / Unreal / three.js with named animations; the
`Prop_*` nodes are children of `handslotR` — show the one `clips.json` names for the playing clip, or
attach your own item to the slot. For tiny-voxel's rigid-part runtime, bake with the engine's baker
(not in this repo).

## Scope

Standing humanoids with two arms and two legs. Arms may hang or be in T-pose. Capes, tails, wings,
skirts and held objects in the concept confuse the body plan — keep them out of the concept and add them
as props. No facial animation, no fingers (rigid mitten hands carry the slot).
