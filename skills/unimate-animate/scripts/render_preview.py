# Contact sheet of an animated GLB: blender -b -P render_preview.py -- <anim.glb> <out_prefix>
# Writes <out_prefix>_0..7.png (8 evenly spaced frames, workbench, 320px); tile with ffmpeg -vf tile=4x2
import bpy, sys, math
glb, out = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene
acts = [a for a in bpy.data.actions]
f0, f1 = (int(min(a.frame_range[0] for a in acts)), int(max(a.frame_range[1] for a in acts))) if acts else (1, 1)
meshes = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("Prop")] or [o for o in sc.objects if o.type == "MESH"]
import mathutils
pts = [o.matrix_world @ mathutils.Vector(c) for o in meshes for c in o.bound_box]
ctr = sum(pts, mathutils.Vector()) / len(pts); size = max((p - ctr).length for p in pts)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = ctr + mathutils.Vector((size*0.9, -size*2.6, size*0.8))
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.rotation_euler = (0.8, 0.2, 0.6); sc.collection.objects.link(sun)
sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.6, 0.6, 0.65)
sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = sc.render.resolution_y = 320
for i, f in enumerate([f0 + (f1 - f0) * k // 7 for k in range(8)]):
    sc.frame_set(f); sc.render.filepath = f"{out}_{i}.png"; bpy.ops.render.render(write_still=True)
print("frames", f0, f1)
