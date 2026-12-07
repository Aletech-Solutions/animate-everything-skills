# MP4 of an animated GLB on its mesh: blender -b -P render_video.py -- <anim.glb> <out.mp4> [size]
# Fixed 3/4 camera framing the whole motion, ground plane, workbench shading with vertex colours.
# Prop_* meshes are hidden except those named in SHOW_PROPS (comma list, e.g. SHOW_PROPS=Prop_axe).
# CLIP=<name> picks one animation of a multi-clip GLB (a game character), default: all frames of all.
import bpy, sys, os, subprocess, tempfile, mathutils
args = sys.argv[sys.argv.index("--") + 1:]
glb, out = args[0], os.path.abspath(args[1]); size = int(args[2]) if len(args) > 2 else 640
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene
acts = list(bpy.data.actions)
if os.environ.get("CLIP"):
    want = os.environ["CLIP"]
    acts = [a for a in acts if a.name == want or a.name.startswith(want + "_")] or sys.exit(f"no clip {want}")
    for o in sc.objects:
        if o.type == "ARMATURE":
            ad = o.animation_data or o.animation_data_create()
            for t in ad.nla_tracks: t.mute = True
            ad.action = acts[0]; ad.action_slot = acts[0].slots[0]
f0 = int(min(a.frame_range[0] for a in acts)) if acts else 1
f1 = int(max(a.frame_range[1] for a in acts)) if acts else 1
show = set(filter(None, os.environ.get("SHOW_PROPS", "").split(",")))
for o in sc.objects:
    if o.type == "MESH" and o.name.startswith("Prop") and o.name not in show:
        o.hide_render = True
meshes = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("Prop")] or \
         [o for o in sc.objects if o.type == "MESH"]
# bounds over the whole clip so travel stays in frame
dg = bpy.context.evaluated_depsgraph_get()
lo = mathutils.Vector((1e9,) * 3); hi = -lo
for f in range(f0, f1 + 1, max(1, (f1 - f0) // 12)):
    sc.frame_set(f)
    for o in meshes:
        ev = o.evaluated_get(dg)
        for v in ev.to_mesh().vertices:
            p = ev.matrix_world @ v.co
            lo = mathutils.Vector(map(min, lo, p)); hi = mathutils.Vector(map(max, hi, p))
        ev.to_mesh_clear()
ctr = (lo + hi) / 2; ext = (hi - lo).length
bpy.ops.mesh.primitive_plane_add(size=ext * 6, location=(ctr.x, ctr.y, lo.z))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
# glTF +Z forward becomes Blender -Y: view from the front-right, slightly above
cam.location = ctr + mathutils.Vector((ext * 0.6, -ext * 1.05, ext * 0.4))
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
sh = sc.display.shading
sc.render.engine = "BLENDER_WORKBENCH"
sh.light = "STUDIO"; sh.color_type = "VERTEX" if any(o.data.color_attributes for o in meshes) else "MATERIAL"; sh.show_shadows = True; sh.show_cavity = True
sh.background_type = "VIEWPORT"; sh.background_color = (0.62, 0.66, 0.72)
sc.render.resolution_x = sc.render.resolution_y = size
sc.render.fps = 30; sc.frame_start, sc.frame_end = f0, f1
tmp = tempfile.mkdtemp()
sc.render.filepath = os.path.join(tmp, "f_")
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(animation=True)
title = os.path.basename(glb).rsplit(".", 1)[0]
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "30", "-start_number", str(f0),
                "-i", os.path.join(tmp, "f_%04d.png"),
                "-vf", f"drawtext=text='{title}':x=10:y=10:fontsize={size // 32}:fontcolor=white:box=1:boxcolor=black@0.5",
                "-pix_fmt", "yuv420p", out], check=True)
print("wrote", out, "frames", f0, f1)
