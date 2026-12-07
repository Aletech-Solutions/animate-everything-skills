"""Render a character GLB from front / right / back / 3-4 into one contact sheet (local Blender 5.2).

  blender -b -P render_views.py -- in.glb out.png [--size 360] [--bones] [--frame N] [--yaw D]
  blender -b -P render_views.py -- anim.glb out.mp4 --video [--size 480] [--loops 2]

- vertex colours (COLOR_0) or the GLB's own textures, flat studio light, grey ground
- --bones draws the armature in front of the mesh (rig check)
- --frame N poses the active animation at frame N first
- --yaw D turns the model D degrees about the vertical first (preview a prop as it will be placed)
- --video renders the whole animation from a 3/4 view to an MP4 (24 fps), --loops repeats it
Front = glTF +Z (Blender -Y), the direction the character should face.
"""
import os, sys, math, subprocess, tempfile, bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, dst = argv[:2]
SIZE = int(argv[argv.index("--size") + 1]) if "--size" in argv else 360
BONES = "--bones" in argv
FRAME = int(argv[argv.index("--frame") + 1]) if "--frame" in argv else None
VIDEO = "--video" in argv
LOOPS = int(argv[argv.index("--loops") + 1]) if "--loops" in argv else 2
YAW = float(argv[argv.index("--yaw") + 1]) if "--yaw" in argv else 0.0

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
sc = bpy.context.scene
if FRAME is not None:
    sc.frame_set(FRAME)
arms = [o for o in sc.objects if o.type == "ARMATURE"]
# the glTF importer adds bone-display shapes (an Icosphere); they are not part of the character
shapes = {pb.custom_shape for a in arms for pb in a.pose.bones if pb.custom_shape}
for o in shapes:
    bpy.data.objects.remove(o)
meshes = [o for o in sc.objects if o.type == "MESH"]
if YAW:
    for o in sc.objects:
        if o.parent is None:
            o.matrix_world = Matrix.Rotation(math.radians(YAW), 4, "Z") @ o.matrix_world

# vertex colours when the mesh has them and no texture
for o in meshes:
    if not o.data.color_attributes:
        continue
    for slot in o.material_slots:
        m = slot.material
        if not m or not m.use_nodes or any(n.type == "TEX_IMAGE" for n in m.node_tree.nodes):
            continue
        vc = m.node_tree.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = o.data.color_attributes[0].name
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            m.node_tree.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
        else:  # unlit / emission graph: plain emission from the colour
            out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
            em = m.node_tree.nodes.new("ShaderNodeEmission")
            m.node_tree.links.new(vc.outputs["Color"], em.inputs["Color"])
            m.node_tree.links.new(em.outputs["Emission"], out.inputs["Surface"])

f0, f1 = sc.frame_start, sc.frame_end
acts = [a for a in bpy.data.actions]
if acts:
    f0 = int(min(a.frame_range[0] for a in acts))
    f1 = int(max(a.frame_range[1] for a in acts))
pts = []
for f in ((f0, (f0 + f1) // 2, f1) if VIDEO else (sc.frame_current,)):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    for o in meshes:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        step = max(1, len(me.vertices) // 4000)
        pts += [e.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]
        e.to_mesh_clear()
lo = Vector([min(p[i] for p in pts) for i in range(3)])
hi = Vector([max(p[i] for p in pts) for i in range(3)])
c, h = (lo + hi) / 2, max(hi - lo)

bpy.ops.mesh.primitive_plane_add(size=h * 6, location=(c.x, c.y, lo.z))
floor = bpy.data.materials.new("floor")
floor.use_nodes = True
floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.35, 0.37, 1)
bpy.context.object.data.materials.append(floor)

world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.75, 0.75, 0.78, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
sc.world = world
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 2.5
sun.rotation_euler = (math.radians(50), 0, math.radians(30))
sc.collection.objects.link(sun)

if BONES:
    # armatures don't render: see-through body + red sticks / yellow joints as real geometry
    ghost = bpy.data.materials.new("ghost")
    ghost.use_nodes = True
    ghost.surface_render_method = "BLENDED"
    gb = ghost.node_tree.nodes["Principled BSDF"]
    gb.inputs["Alpha"].default_value = 0.3
    gvc = ghost.node_tree.nodes.new("ShaderNodeVertexColor")
    ghost.node_tree.links.new(gvc.outputs["Color"], gb.inputs["Base Color"])
    for o in meshes:
        if o.data.color_attributes:
            gvc.layer_name = o.data.color_attributes[0].name
        o.data.materials.clear()
        o.data.materials.append(ghost)
    red, yel = bpy.data.materials.new("bone"), bpy.data.materials.new("joint")
    for m, col in ((red, (0.9, 0.1, 0.1, 1)), (yel, (1, 0.85, 0.1, 1))):
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = col
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3
    r = h * 0.012
    for a in arms:
        for pb in a.pose.bones:
            p0, p1 = a.matrix_world @ pb.head, a.matrix_world @ pb.tail
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r * 1.8, location=p0, segments=8, ring_count=6)
            bpy.context.object.data.materials.append(yel)
            d = p1 - p0
            if d.length > 1e-6:
                bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(p0 + p1) / 2, vertices=6)
                bpy.context.object.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                bpy.context.object.data.materials.append(red)
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x = sc.render.resolution_y = SIZE
sc.render.film_transparent = False

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = h * 1.15
sc.collection.objects.link(cam)
sc.camera = cam
tmp = tempfile.mkdtemp()
if VIDEO:
    a = math.radians(35)
    d = Vector((math.sin(a), -math.cos(a), 0.3)).normalized()
    cam.location = c + d * h * 3
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = h * 1.4
    sc.render.fps = 24
    for i, f in enumerate(range(f0, f1 + 1)):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(tmp, f"f{i:04d}.png")
        bpy.ops.render.render(write_still=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-stream_loop", str(LOOPS - 1), "-framerate", "24",
                    "-i", os.path.join(tmp, "f%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", dst], check=True)
    print("wrote", dst, "frames", f0, f1)
    sys.exit(0)
frames = []
for i, deg in enumerate((0, 90, 180, 45)):  # front, right side, back, 3/4
    a = math.radians(deg)
    d = Vector((math.sin(a), -math.cos(a), 0.25)).normalized()
    cam.location = c + d * h * 3
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(tmp, f"v{i}.png")
    bpy.ops.render.render(write_still=True)
    frames.append(sc.render.filepath)

subprocess.run(["ffmpeg", "-loglevel", "error", "-y"] + sum((["-i", f] for f in frames), [])
               + ["-filter_complex", "hstack=4", dst], check=True)
print("wrote", dst)
