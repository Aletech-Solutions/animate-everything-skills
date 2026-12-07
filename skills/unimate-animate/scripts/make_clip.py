"""Turn a UniMate GLB (one long motion) into a clean game clip, in local Blender.

  blender -b -P make_clip.py -- in.glb out.glb loop [--min 24] [--max 90] [--blend 6] [--name walk] [--root center|keep]
  blender -b -P make_clip.py -- in.glb out.glb trim [--pad 4] [--thr 0.08] [--range A B] [--name strike] [--root center|keep]

loop: find frames a < b (min..max apart) where pose AND velocity match best,
      keep a..b, spread the remaining seam difference over the last --blend
      frames so the last frame equals the first -> plays seamlessly on repeat.
      Root drift (slow turn / slide) is spread linearly over the whole cycle.
      Use --min of about one full cycle (a walk cycle = two steps), so it
      doesn't lock onto a half cycle.
trim: drop the still frames at the start/end (motion energy below --thr of
      the peak, default 0.08), keep --pad frames of lead-in/out. A fast hit
      after a slow wind-up needs a lower --thr (0.02), or pin the source
      frames with --range A B after looking at a contact sheet.

--root center (default): put the clip where the rest pose stands, so switching
      idle <-> walk <-> action doesn't teleport the character. A loop is cut
      from the middle of a take that travelled (a walk is metres away from the
      origin by then): its hips are shifted so their MEAN horizontal position
      is the rest-pose hips (in place, the step-to-step sway and bob are kept).
      A trimmed one-shot is shifted so its FIRST frame starts at the rest
      position and keeps its own travel (a lunge still lunges forward).
      --root keep leaves the source position alone.

Prints the chosen range plus seam / mean-step pose distances, so you can see
how clean the loop is (seam close to a normal per-frame step = invisible),
and the root offset that was removed.
"""
import sys

import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from mathutils import Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, dst, mode = argv[:3]
opt, i = {}, 3
while i < len(argv):  # --key value, except --range A B
    k = argv[i][2:]
    n = 2 if k == "range" else 1
    opt[k] = argv[i + 1:i + 1 + n] if n > 1 else argv[i + 1]
    i += 1 + n
MIN, MAX = int(opt.get("min", 24)), int(opt.get("max", 90))
BLEND, PAD = int(opt.get("blend", 6)), int(opt.get("pad", 4))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
act = arm.animation_data.action
fcurves = action_get_channelbag_for_slot(act, arm.animation_data.action_slot).fcurves  # Blender 4.4+ slotted actions
f0, f1 = (int(round(x)) for x in act.frame_range)
scene = bpy.context.scene
bones = list(arm.pose.bones)
for pb in bones:
    pb.rotation_mode = "QUATERNION"
# bones that actually translate (usually only the root/hips)
moving = {pb.name for pb in bones if any(
    fc.data_path == f'pose.bones["{pb.name}"].location' for fc in fcurves)}

# root drift (slow turning / sliding) is spread over the whole loop, so it
# counts less when matching poses
roots = {pb.name for pb in bones if pb.parent is None}

height = []  # moving bones' height: their local axes can point anywhere (often local Z = forward)
# sample every frame: local rotation per bone (+ location of moving bones)
frames = []
for f in range(f0, f1 + 1):
    scene.frame_set(f)
    frames.append({pb.name: (pb.rotation_quaternion.copy(), pb.location.copy()) for pb in bones})
    height.append({n: (arm.matrix_world @ arm.pose.bones[n].head).z for n in moving})  # world Z up
N = len(frames)


def qdist(a, b):
    return 1.0 - abs(a.dot(b))


def pose_d(i, j):
    d = 0.0
    for n in frames[i]:
        d += qdist(frames[i][n][0], frames[j][n][0]) * (0.25 if n in roots else 1.0)
        if n in moving:  # vertical bob + sway only; forward drift is root motion
            d += 4 * (height[i][n] - height[j][n]) ** 2
    return d


def vel_d(i, j):
    # compare frame-to-frame change at i and j (direction of motion matters)
    d = 0.0
    for n in frames[i]:
        qi = frames[i + 1][n][0] @ frames[i][n][0].inverted()
        qj = frames[j + 1][n][0] @ frames[j][n][0].inverted()
        d += qdist(qi, qj)
    return d


step = sum(pose_d(i, i + 1) for i in range(N - 1)) / max(N - 1, 1)

if mode == "loop":
    best = None
    for a in range(0, N - MIN - 1):
        for b in range(a + MIN, min(a + MAX, N - 2) + 1):
            c = pose_d(a, b) + 2 * vel_d(a, b)
            if best is None or c < best[0]:
                best = (c, a, b)
    if best is None:
        sys.exit(f"motion has {N} frames, too short for a loop of >= {MIN}")
    _, a, b = best
    seam = pose_d(a, b)
    keep = frames[a:b + 1]
    # distribute the a-vs-b difference over the last BLEND frames
    L = len(keep) - 1
    for n in keep[0]:
        dq = keep[0][n][0] @ keep[L][n][0].inverted()
        if dq.w < 0:
            dq.negate()
        dl = keep[0][n][1] - keep[L][n][1]
        # root: linear over the whole cycle (no twitch at the seam);
        # limbs: smoothstep over the last BLEND frames
        span = L if n in roots else BLEND
        for k in range(span + 1):
            i = L - span + k
            t = k / span
            w = t if n in roots else t * t * (3 - 2 * t)
            q, l = keep[i][n]
            keep[i][n] = (Quaternion().slerp(dq, w) @ q, l + dl * w)
    print(f"loop frames {a + f0}..{b + f0} ({b - a} frames, {(b - a) / scene.render.fps:.2f}s) "
          f"seam {seam:.4f} vs mean step {step:.4f} (ratio {seam / step if step else 0:.1f})")
elif mode == "trim":
    energy = [pose_d(i, i + 1) for i in range(N - 1)]
    if "range" in opt:
        a, b = int(opt["range"][0]) - f0, min(int(opt["range"][1]) - f0, N - 1)
    else:
        thr = float(opt.get("thr", 0.08)) * max(energy)
        active = [i for i, e in enumerate(energy) if e > thr]
        a = max(0, active[0] - PAD)
        b = min(N - 1, active[-1] + 1 + PAD)
    keep = frames[a:b + 1]
    print(f"trim frames {a + f0}..{b + f0} ({b - a} frames, {(b - a) / scene.render.fps:.2f}s) of {N}")
else:
    sys.exit(f"unknown mode {mode}")

# root placement: measured in world space (a root bone's local axes can point anywhere), applied
# back as a bone-local location offset. Only horizontal (world X/Y); height is left alone.
if opt.get("root", "center") == "center":
    for n in moving:
        b = arm.data.bones[n]
        if b.parent is not None:  # UniMate keys location on every bone; only the root places the body
            continue
        to_world = arm.matrix_world @ b.matrix_local          # pose location l -> head at to_world @ l
        rest = to_world.translation
        heads = [to_world @ pose[n][1] for pose in keep]
        ref = heads[0] if mode == "trim" else sum(heads, Vector()) / len(heads)
        dw = Vector((rest.x - ref.x, rest.y - ref.y, 0.0))
        dl = to_world.to_3x3().inverted() @ dw
        for pose in keep:
            q, l = pose[n]
            pose[n] = (q, l + dl)
        print(f"root: {n} moved {dw.length:.3f} m to the rest position "
              f"({'first frame' if mode == 'trim' else 'cycle mean'} was {ref.x - rest.x:+.3f}, {ref.y - rest.y:+.3f})")

# rewrite the action with the kept frames, starting at frame 0
fcurves.clear()
for f, pose in enumerate(keep):
    for pb in bones:
        q, l = pose[pb.name]
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=f)
        if pb.name in moving:
            pb.location = l
            pb.keyframe_insert("location", frame=f)
act.name = opt.get("name", act.name)
scene.frame_start, scene.frame_end = 0, len(keep) - 1
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_animations=True,
                          export_force_sampling=True, export_frame_range=False)
print(f"wrote {dst}")
