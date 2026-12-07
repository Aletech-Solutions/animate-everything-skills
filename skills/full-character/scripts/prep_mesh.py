"""Clean a generated mesh (TripoSplat / any GLB, OBJ, FBX) into a riggable character mesh.

  blender -b -P prep_mesh.py -- in.glb out.glb [--faces 40000] [--height 1.8] [--yaw 0] [--remesh auto|on|off]
  python prep_mesh.py -- ...          (pip bpy module, e.g. the unirig env on the GPU box)

- joins all meshes, applies transforms
- drops floating debris: loose parts under 2% of the faces (splat floaters)
- remesh: generated meshes are non-manifold soups with internal shells, which stall
  decimation and confuse skinning. auto = voxel remesh into one closed shell when more
  than 0.2% of edges are non-manifold, then vertex colours are re-sampled from the
  original surface. Textured meshes are never auto-remeshed (that would drop the UVs),
  only welded and decimated.
- decimates (collapse) to about --faces triangles
- grounds the lowest point at 0, centres it, scales it to --height metres
- faces it to glTF +Z: --yaw auto (default) picks the side the toes and the snout/nose stick
  out on; --yaw D turns it D degrees about the vertical instead
Prints one PREP summary line.
"""
import os, sys, math, bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

argv = sys.argv[sys.argv.index("--") + 1:]
src, dst = argv[:2]
opt = {argv[i][2:]: argv[i + 1] for i in range(2, len(argv) - 1, 2)}
FACES, HEIGHT, YAW = int(opt.get("faces", 40000)), float(opt.get("height", 1.8)), opt.get("yaw", "auto")
REMESH = opt.get("remesh", "auto")

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = src.lower().rsplit(".", 1)[-1]
if ext in ("glb", "gltf"):
    bpy.ops.import_scene.gltf(filepath=src)
elif ext == "fbx":
    bpy.ops.import_scene.fbx(filepath=src)
elif ext == "obj":
    bpy.ops.wm.obj_import(filepath=src)
else:
    sys.exit(f"unsupported {ext}")


def activate(o):
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


meshes = [o for o in bpy.data.objects if o.type == "MESH"]
activate(meshes[0])
for o in meshes:
    o.select_set(True)
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
for o in list(bpy.data.objects):
    if o is not obj:
        bpy.data.objects.remove(o)
before = len(obj.data.polygons)

# weld first: glTF splits vertices along UV seams, which would look like loose islands and
# open edges (UVs live on face corners, so welding keeps them). Then drop small loose parts
# (floaters) and measure how non-manifold it is.
bm = bmesh.new()
bm.from_mesh(obj.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max(obj.dimensions) * 1e-4)
bm.faces.ensure_lookup_table()
seen, parts = set(), []
for f in bm.faces:
    if f.index in seen:
        continue
    stack, part = [f], []
    seen.add(f.index)
    while stack:
        g = stack.pop()
        part.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen:
                    seen.add(h.index)
                    stack.append(h)
    parts.append(part)
total = len(bm.faces)
small = [p for p in parts if len(p) < 0.02 * total]
bmesh.ops.delete(bm, geom=[f for p in small for f in p], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
nonman = sum(1 for e in bm.edges if not e.is_manifold) / max(len(bm.edges), 1)
bm.to_mesh(obj.data)
bm.free()

colour = obj.data.color_attributes.active_color
textured = any(n.type == "TEX_IMAGE" for sl in obj.material_slots if sl.material and sl.material.use_nodes
               for n in sl.material.node_tree.nodes)
# a remesh drops UVs, so textured meshes (Pixal3D / TRELLIS.2 / artist) are never remeshed on auto
do_remesh = REMESH == "on" or (REMESH == "auto" and nonman > 0.002 and not textured)
if do_remesh:
    # keep the cleaned original as the colour source, remesh a copy
    srcobj = obj
    obj = srcobj.copy()
    obj.data = srcobj.data.copy()
    bpy.context.collection.objects.link(obj)
    activate(obj)
    mod = obj.modifiers.new("remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = max(obj.dimensions) / 300
    mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

# triangles ~= faces; collapse interpolates colour attributes and UVs
for _ in range(4):
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if tris <= FACES * 1.1:
        break
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = FACES / tris
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

if do_remesh and colour is not None:
    # re-sample point colours from the original surface. Cast inward from just outside the
    # new surface so the outer skin wins over internal shells (nearest-point hits those).
    sm = srcobj.data
    obj.data.update()
    reach = max(obj.dimensions) * 0.02
    name, dom = colour.name, colour.domain
    cols = [tuple(c.color) for c in colour.data]
    tree = BVHTree.FromPolygons([v.co for v in sm.vertices], [p.vertices for p in sm.polygons], epsilon=0.0)
    for a in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(a)
    out = obj.data.color_attributes.new(name, "BYTE_COLOR", "POINT")
    for v, c in zip(obj.data.vertices, out.data):
        loc, _n, fi, _d = tree.ray_cast(v.co + v.normal * reach, -v.normal, reach * 2)
        if fi is None:
            loc, _n, fi, _d = tree.find_nearest(v.co)
        poly = sm.polygons[fi]
        idx = list(poly.loop_indices) if dom == "CORNER" else list(poly.vertices)
        w = poly_3d_calc([sm.vertices[i].co for i in poly.vertices], loc)
        c.color = [sum(wi * cols[i][k] for wi, i in zip(w, idx)) for k in range(4)]
    obj.data.color_attributes.active_color = out
    bpy.data.objects.remove(srcobj)

# ground, centre, scale
co = [v.co for v in obj.data.vertices]
lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
s = HEIGHT / max(hi.z - lo.z, 1e-6)
centre = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
obj.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-centre))


def facing_scores(pts):
    """Score for each horizontal direction (Blender +X, -X, +Y, -Y) of being the front:
    how far the toes reach past the shins, plus half of how far the snout/nose reaches past
    the head centre. A front beats its back by the difference."""
    def band(a, b):
        return [p for p in pts if a * HEIGHT <= p.z < b * HEIGHT]
    feet, shin, head = band(0, 0.06), band(0.1, 0.2), band(0.72, 0.9)
    out = {}
    for name, d in (("+X", Vector((1, 0, 0))), ("-X", Vector((-1, 0, 0))), ("+Y", Vector((0, 1, 0))), ("-Y", Vector((0, -1, 0)))):
        def reach(sl, ref, radius):
            # only points within radius of the reference centre: a tail or cape touching the
            # floor behind must not count as toes
            if not sl or not ref:
                return 0.0
            c = sum((Vector((p.x, p.y, 0)) for p in ref), Vector()) / len(ref)
            near = [p for p in sl if math.hypot(p.x - c.x, p.y - c.y) < radius] or sl
            return max((p.x - c.x) * d.x + (p.y - c.y) * d.y for p in near)
        out[name] = reach(feet, shin, 0.2 * HEIGHT) + 0.5 * reach(head, head, HEIGHT)
    return {k: out[k] - out[{"+X": "-X", "-X": "+X", "+Y": "-Y", "-Y": "+Y"}[k]] for k in out}


if YAW == "auto":
    sc = facing_scores([v.co for v in obj.data.vertices])
    front = max(sc, key=sc.get)
    if sc[front] < 0.03 * HEIGHT:
        front = "-Y"  # no clear evidence: keep the generator's own facing (Pixal3D / TRELLIS face +Z)
    yaw = {"-Y": 0, "+X": -90, "+Y": 180, "-X": 90}[front]  # turn the front to Blender -Y (glTF +Z)
    print("FACING scores", {k: round(v / HEIGHT, 3) for k, v in sc.items()}, "front", front, "yaw", yaw, flush=True)
else:
    yaw = float(YAW)
obj.data.transform(Matrix.Rotation(math.radians(yaw), 4, "Z"))
obj.name = obj.data.name = "Body"
for p in obj.data.polygons:
    p.use_smooth = True
if obj.data.color_attributes and not obj.material_slots:
    # vertex-colour material so the GLB shows colour everywhere
    mat = bpy.data.materials.new("Body")
    mat.use_nodes = True
    attr = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = obj.data.color_attributes.active_color.name
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    mat.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    obj.data.materials.append(mat)

col = "vertex colours" if obj.data.color_attributes else ("texture" if obj.data.uv_layers else "none")
print(f"PREP faces {before} -> {len(obj.data.polygons)}, {len(small)} loose parts dropped, "
      f"non-manifold {nonman:.1%}, remesh {'yes' if do_remesh else 'no'}, yaw {yaw:g}, height {HEIGHT} m, colour: {col}", flush=True)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB",
                          export_vertex_color="ACTIVE" if obj.data.color_attributes else "MATERIAL")
print("wrote", dst, flush=True)
os._exit(0)  # the pip bpy module can segfault on teardown
