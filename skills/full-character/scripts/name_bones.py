"""Give an auto-rig's generic joints (UniRig: bone_0..bone_N) standard Mixamo-style names.

  blender -b -P name_bones.py -- rigged.glb named.glb [--map bone_map.json]

Works from the skeleton's own topology and rest positions; the mesh must face glTF +Z
(Blender -Y, prep_mesh does that) so the character's Left is Blender +X.
- spine: from the root, keep taking the child that rises most -> Hips, Spine, Spine1.., Neck, Head, HeadTop_End
- every other branch is classified by where it starts and where it goes:
    leg   starts at the lower spine and reaches the floor     -> LeftUpLeg, LeftLeg, LeftFoot, LeftToeBase, LeftToe_End
    arm   starts at the chest, the widest sideways reach       -> LeftShoulder, LeftArm, LeftForeArm, LeftHand, LeftHandEnd
    tail  starts low and runs behind the body                  -> Tail, Tail1, ...
    cape  starts at the chest/back and hangs behind            -> CapeLeft, CapeLeft1, ... (or Cape for a centre chain)
    other                                                      -> Extra_<n>
Renaming a bone renames its vertex group, so the skin weights follow. Prints the map.
"""
import os, sys, json, bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, dst = argv[:2]
MAP = argv[argv.index("--map") + 1] if "--map" in argv else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm]
zs = [(o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices]
floor, H = min(zs), max(zs) - min(zs)

bones = arm.data.bones
pos = {b.name: arm.matrix_world @ b.head_local for b in bones}
tip = {b.name: arm.matrix_world @ b.tail_local for b in bones}
kids = {b.name: [c.name for c in b.children] for b in bones}
root = next(b.name for b in bones if b.parent is None)


def chain_from(name):
    """Follow a branch down its longest path."""
    def depth(n):
        return 1 + max((depth(c) for c in kids[n]), default=0)
    out = [name]
    while kids[out[-1]]:
        out.append(max(kids[out[-1]], key=depth))
    return out


# spine: keep climbing
spine = [root]
while True:
    up = [c for c in kids[spine[-1]] if pos[c].z > pos[spine[-1]].z and abs(pos[c].x) < 0.08 * H]
    if not up:
        break
    spine.append(max(up, key=lambda c: pos[c].z))

# branches hanging off the spine (and off anything not yet named, handled later)
branches = [(j, c) for j in spine for c in kids[j] if c not in spine]
info = []
for j, c in branches:
    ch = chain_from(c)
    end = tip[ch[-1]]
    start = pos[c]
    info.append(dict(at=j, chain=ch, start=start, end=end,
                     side=1 if (start.x + end.x) > 0 else -1,
                     lateral=max(abs(pos[n].x) for n in ch + [ch[-1]]),
                     floor=min(min(pos[n].z for n in ch), end.z) - floor,
                     back=end.y - pos[spine[0]].y))  # +: behind the hips (front is -Y)

names = {}
spine_idx = {n: i for i, n in enumerate(spine)}
# legs: lowest-attached chains that reach the floor, one per side
legs = {}
for b in info:
    if b["floor"] < 0.12 * H and spine_idx[b["at"]] <= 2:
        s = b["side"]
        if s not in legs or b["floor"] < legs[s]["floor"]:
            legs[s] = b
# arms: of the rest, the widest sideways reach per side, attached above the legs
arms = {}
for b in info:
    if any(b is l for l in legs.values()):
        continue
    if b["lateral"] > 0.15 * H and b["end"].z > 0.2 * H:
        s = b["side"]
        if s not in arms or b["lateral"] > arms[s]["lateral"]:
            arms[s] = b
chest = max((spine_idx[b["at"]] for b in arms.values()), default=max(1, len(spine) - 3))

# spine names
names[spine[0]] = "Hips"
for k, n in enumerate(spine[1:chest + 1]):
    names[n] = "Spine" + (str(k) if k else "")
rest = spine[chest + 1:]
if len(rest) == 1:
    names[rest[0]] = "Head"
elif len(rest) == 2:
    names[rest[0]], names[rest[1]] = "Neck", "Head"
elif rest:
    for k, n in enumerate(rest[:-2]):
        names[n] = "Neck" + (str(k) if k else "")
    names[rest[-2]], names[rest[-1]] = "Head", "HeadTop_End"

side_name = {1: "Left", -1: "Right"}


def name_chain(chain, slots, side, extra, drop_front):
    """slots for a full chain; a shorter chain drops slots from the front (arm without a
    shoulder) or the back (leg without a toe); joints past the slots become extra, extra1.."""
    pre = side_name[side] if side else ""
    if len(chain) < len(slots):
        slots = slots[len(slots) - len(chain):] if drop_front else slots[:len(chain)]
    for k, n in enumerate(chain):
        j = k - len(slots)
        names[n] = pre + (slots[k] if j < 0 else extra + (str(j) if j else ""))


for s, b in legs.items():
    name_chain(b["chain"], ["UpLeg", "Leg", "Foot", "ToeBase"], s, "Toe_End", drop_front=False)
for s, b in arms.items():
    name_chain(b["chain"], ["Shoulder", "Arm", "ForeArm", "Hand"], s, "HandEnd", drop_front=True)
leg_at = min((spine_idx[b["at"]] for b in legs.values()), default=1)
tails = capes = extras = 0
for b in info:
    if b["chain"][0] in names:
        continue
    ch = b["chain"]
    centre = abs(b["start"].x) < 0.03 * H
    # a tail grows from the hips (at or below where the legs branch); higher chains hanging behind are cape
    if b["back"] > 0.1 * H and spine_idx[b["at"]] <= leg_at and centre:
        for k, n in enumerate(ch):
            names[n] = "Tail" + (str(k + tails * 10) if k or tails else "")
        tails += 1
    elif b["back"] > 0 and spine_idx[b["at"]] >= 1 and b["start"].z > 0.4 * H:
        pre = "Cape" + ("" if centre else side_name[b["side"]])
        for k, n in enumerate(ch):
            names[n] = pre + (str(k) if k else "")
        capes += 1
    else:
        for k, n in enumerate(ch):
            names[n] = f"Extra{extras}_{k}"
        extras += 1

# side branches of named chains (fingers, ear tips, ...) and anything left
for b in bones:
    if b.name not in names:
        p = b.parent
        while p and p.name not in names:
            p = p.parent
        base = names[p.name] if p else "Bone"
        i = 1
        while f"{base}_{i}" in names.values():
            i += 1
        names[b.name] = f"{base}_{i}"

# rename (bone renames carry the vertex groups along)
used = set()
for old, new in names.items():
    assert new not in used, new
    used.add(new)
for old, new in names.items():
    bones[old].name = "__" + new  # two passes avoid clashes with existing names
for b in bones:
    b.name = b.name[2:]

print("BONES", json.dumps(names), flush=True)
print(f"SUMMARY spine {len(spine)}, legs {sorted(side_name[s] for s in legs)}, arms {sorted(side_name[s] for s in arms)}, "
      f"tails {tails}, capes {capes}, extras {extras}", flush=True)
if MAP:
    json.dump(names, open(MAP, "w"), indent=1)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_animations=False)
print("wrote", dst, flush=True)
os._exit(0)  # the pip bpy module can segfault on teardown
