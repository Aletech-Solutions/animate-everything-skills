"""Merge several single-clip GLBs of the same rig into one GLB with every clip as a named animation.

  blender -b -P combine_clips.py -- out.glb walk=walk.glb wave=wave.glb ...

The first file gives the mesh, materials and skeleton; from the others only the action is
taken (bone names must match, which they do for clips of one character). Each clip becomes an
action with that name, exported as its own glTF animation.
"""
import sys, bpy

argv = sys.argv[sys.argv.index("--") + 1:]
dst, clips = argv[0], [a.split("=", 1) for a in argv[1:]]

bpy.ops.wm.read_factory_settings(use_empty=True)
main_arm = None
for i, (name, path) in enumerate(clips):
    before = set(bpy.data.objects)
    acts_before = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    new_objs = set(bpy.data.objects) - before
    arm = next(o for o in new_objs if o.type == "ARMATURE")
    act = (arm.animation_data and arm.animation_data.action) or next(iter(set(bpy.data.actions) - acts_before))
    act.name = name
    act.use_fake_user = True
    if i == 0:
        main_arm = arm
        continue
    for o in new_objs:  # keep only the action
        bpy.data.objects.remove(o, do_unlink=True)

# one NLA track per clip so the exporter writes each action as its own animation
ad = main_arm.animation_data or main_arm.animation_data_create()
ad.action = None
for tr in list(ad.nla_tracks):  # the importer stashes the first clip in a track of its own
    ad.nla_tracks.remove(tr)
for name, _ in clips:
    act = bpy.data.actions[name]
    tr = ad.nla_tracks.new()
    tr.name = name
    tr.strips.new(name, int(act.frame_range[0]), act)
    tr.mute = True
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.parent is None and not o.data.vertices:
        bpy.data.objects.remove(o)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_animation_mode="NLA_TRACKS",
                          export_force_sampling=True)
print("wrote", dst, "clips", [n for n, _ in clips])
