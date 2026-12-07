"""How much a clip moves: the largest distance any joint travels from its first-frame position,
as a fraction of the rig height (0.3+ is a clear action; under 0.05 barely moves).

  blender -b -P clip_stats.py -- a.glb [b.glb ...]      -> prints "STATS <file> <motion>" per file
"""
import sys, bpy

for path in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    sc = bpy.context.scene
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    act = arm.animation_data.action
    f0, f1 = (int(x) for x in act.frame_range)
    sc.frame_set(f0)
    first = {pb.name: (arm.matrix_world @ pb.head).copy() for pb in arm.pose.bones}
    h = max(v.z for v in first.values()) - min(v.z for v in first.values())
    best = 0.0
    for f in range(f0, f1 + 1, 2):
        sc.frame_set(f)
        for pb in arm.pose.bones:
            best = max(best, ((arm.matrix_world @ pb.head) - first[pb.name]).length)
    print(f"STATS {path} {best / max(h, 1e-6):.3f}", flush=True)
