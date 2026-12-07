"""Build an H3 reference scene from shot.json inside headless Blender and render it.

blender -b --factory-startup --python blender_scene.py -- shot.json OUT_DIR [--draft] [--only stills|move|plan] [--depth]

Writes into OUT_DIR:
  plates/<still>.png        reference stills at the H3 canvas size (no labels, no text)
  move/%05d.png             camera-move frames (24 fps, 17k+5 frames), encoded to move.mp4 by h3scene.py
  move_first.png, move_last.png
  plan.png                  top-down blocking plan with labels (for humans, never an H3 ref)
  scene.blend               the editable scene
  render_info.json          sizes, frame count, cameras
"""

import json
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SHOT_PATH, OUT = argv[0], argv[1]
DRAFT = "--draft" in argv
ONLY = argv[argv.index("--only") + 1] if "--only" in argv else None
SHOT = json.load(open(SHOT_PATH))
DEPTH = "--depth" in argv or bool(SHOT.get("move", {}).get("depth"))
BASE = os.path.dirname(os.path.abspath(SHOT_PATH))
FPS = 24

ASPECTS = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1), "4:3": (4, 3), "3:4": (3, 4), "21:9": (21, 9), "2:3": (2, 3), "3:2": (3, 2)}

# sun elevation, azimuth (deg, 0 = from north, 90 = from east), sun colour, sky colour, sun strength (EEVEE)
TIMES = {
    "dawn": (8, 80, "#ffc89a", "#e9c3a8", 3.0),
    "morning": (30, 110, "#fff1dc", "#a9cdf0", 4.0),
    "noon": (65, 170, "#ffffff", "#9ec9ff", 5.0),
    "afternoon": (35, 230, "#fff0d8", "#a6c8ec", 4.5),
    "golden": (12, 255, "#ffb46e", "#f2b98a", 3.5),
    "dusk": (4, 270, "#ff8a5c", "#c98c9a", 2.0),
    "night": (40, 200, "#9fb4ff", "#10162c", 0.4),
    "overcast": (55, 180, "#e8ecf0", "#b9bec5", 2.0),
    "interior": (60, 150, "#fff4e6", "#2a2a2e", 1.0),
}


def hex_rgb(h, a=None):
    h = h.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    # sRGB -> linear for material/world colours
    lin = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return lin + ((a,) if a is not None else ())


def canvas(aspect, megapixels):
    aw, ah = ASPECTS.get(aspect, (16, 9))
    area = megapixels * 1e6
    w = math.sqrt(area * aw / ah)
    h = w * ah / aw
    return max(32, int(round(w / 32)) * 32), max(32, int(round(h / 32)) * 32)


def snap_frames(seconds):
    want = max(5, int(round(seconds * FPS)))
    down = ((want - 5) // 17) * 17 + 5
    return down + 17 if (down + 17 - want) < (want - down) else down


def resolve(p):
    p = os.path.expanduser(p)
    return p if os.path.isabs(p) else os.path.join(BASE, p)


# ---------------------------------------------------------------- scene setup
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
W, H = canvas(SHOT.get("aspect", "16:9"), float(SHOT.get("megapixels", 0.4)))
if DRAFT:
    W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False

LOOK = SHOT.get("look", "clay")
TIME = TIMES.get(SHOT.get("time", "afternoon"), TIMES["afternoon"])
elev, azim, sun_col, sky_col, sun_power = TIME
sky_col = SHOT.get("sky", sky_col)

world = bpy.data.worlds.new("World")
scene.world = world
world.color = hex_rgb(sky_col)
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = hex_rgb(sky_col, 1.0)
bg.inputs[1].default_value = 1.0 if LOOK == "render" else 0.6

# sun: direction it shines FROM
el, az = math.radians(elev), math.radians(azim)
sun_from = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.color = hex_rgb(sun_col)
sun_data.energy = sun_power
sun_data.angle = math.radians(3 if SHOT.get("time") != "overcast" else 25)
sun = bpy.data.objects.new("Sun", sun_data)
scene.collection.objects.link(sun)
sun.rotation_euler = (-sun_from).to_track_quat("-Z", "Y").to_euler()

if LOOK == "render":
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue
    ee = scene.eevee
    for attr, val in (("taa_render_samples", 16 if DRAFT else 48), ("use_shadows", True), ("use_raytracing", not DRAFT)):
        if hasattr(ee, attr):
            setattr(ee, attr, val)
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
else:
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "FLAT" if LOOK == "toon" else "STUDIO"
    # clay: one clay tone + coloured mannequins; toon/textured: material colours and textures
    sh.color_type = "OBJECT" if LOOK == "clay" else "TEXTURE"
    sh.show_shadows = True
    sh.shadow_intensity = 0.55 if LOOK == "toon" else 0.4
    sh.show_cavity = LOOK != "toon"
    if sh.show_cavity:
        sh.cavity_type = "WORLD"
    sh.show_object_outline = True
    sh.object_outline_color = (0.05, 0.05, 0.07)
    sh.show_specular_highlight = False
    sh.background_type = "WORLD"
    scene.display.light_direction = tuple(sun_from)
    scene.display.shadow_shift = 0.05
    scene.display.render_aa = "8" if DRAFT else "32"
    scene.view_settings.view_transform = "Standard"

MATS = {}


def material(color):
    if color in MATS:
        return MATS[color]
    m = bpy.data.materials.new("m_" + color.lstrip("#"))
    m.diffuse_color = hex_rgb(color, 1.0)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_rgb(color, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.8
    MATS[color] = m
    return m


def paint(obj, color):
    obj.color = hex_rgb(color, 1.0)
    if obj.type == "MESH":
        obj.data.materials.clear()
        obj.data.materials.append(material(color))


def new_collection(name, plan_only=False):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    if plan_only:
        col.hide_render = True
    return col


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def prim(kind, size, at, z=0.0, rot=0.0, color="#9a9a9a", name=None, col=None, smooth=False):
    w, d, h = size
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.scale = (w, d, h)
        o.location = (at[0], at[1], z + h / 2)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.5, depth=1)
        o = bpy.context.object
        o.scale = (w, d, h)
        o.location = (at[0], at[1], z + h / 2)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
        o = bpy.context.object
        o.scale = (w, d, h)
        o.location = (at[0], at[1], z + h / 2)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.5, depth=1)
        o = bpy.context.object
        o.scale = (w, d, h)
        o.location = (at[0], at[1], z + h / 2)
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1)
        o = bpy.context.object
        o.scale = (w, d, 1)
        o.location = (at[0], at[1], z)
    else:
        raise ValueError("unknown object kind " + kind)
    o.rotation_euler[2] = math.radians(rot)
    if smooth:
        bpy.ops.object.shade_smooth()
    if name:
        o.name = name
    paint(o, color)
    if col:
        link(o, col)
    return o


def label(text, at, z, col, size=0.5):
    cu = bpy.data.curves.new("lbl_" + text, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = "CENTER"
    o = bpy.data.objects.new("lbl_" + text, cu)
    o.location = (at[0], at[1] - size * 0.9, z)
    o.color = (0.02, 0.02, 0.02, 1)
    col.objects.link(o)
    return o


# ---------------------------------------------------------------- set
SET = SHOT.get("set", {})
set_col = new_collection("Set")
plan_col = new_collection("PlanOnly", plan_only=True)

g = SET.get("ground", {"size": 60, "color": "#8c8a80"})
if g:
    gs = g.get("size", 60)
    gs = gs if isinstance(gs, list) else [gs, gs]
    prim("plane", [gs[0], gs[1], 0], [0, 0], color=g.get("color", "#8c8a80"), name="Ground", col=set_col)

for imp in SET.get("import", []):
    imp = {"path": imp} if isinstance(imp, str) else imp
    path = resolve(imp["path"])
    before = set(bpy.data.objects)
    if path.lower().endswith(".blend"):
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [n for n in src.objects]
        new = [o for o in dst.objects if o is not None and o.type not in ("CAMERA",)]
        for o in new:
            set_col.objects.link(o)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            link(o, set_col)
    roots = [o for o in new if o.parent is None]
    s = float(imp.get("scale", 1.0))
    off = imp.get("offset", [0, 0, 0])
    for o in roots:
        o.scale = tuple(v * s for v in o.scale)
        o.location = Vector(o.location) * s + Vector(off)
        o.rotation_euler[2] += math.radians(imp.get("rot", 0))
    for o in new:
        if o.type == "LIGHT" and not imp.get("keep_lights", True):
            bpy.data.objects.remove(o)
        elif o.type == "MESH" and LOOK in ("clay", "toon"):
            o.color = hex_rgb(imp.get("color", SET.get("clay_color", "#b8b4aa")), 1.0)

for ob in SET.get("objects", []):
    o = prim(ob.get("kind", "box"), ob["size"], ob.get("at", [0, 0]), ob.get("z", 0.0), ob.get("rot", 0.0),
             ob.get("color", "#a8a49a"), ob.get("name"), set_col, smooth=ob.get("kind") in ("cylinder", "sphere"))
    for i in range(int(ob.get("repeat", 1)) - 1):
        step = ob.get("step", [ob["size"][0] * 1.5, 0])
        c = o.copy()
        c.data = o.data
        c.location = (o.location[0] + step[0] * (i + 1), o.location[1] + step[1] * (i + 1), o.location[2])
        set_col.objects.link(c)

if LOOK == "render":
    for li in SET.get("lights", []):
        ld = bpy.data.lights.new(li.get("name", "light"), li.get("type", "POINT"))
        ld.energy = li.get("power", 200)
        ld.color = hex_rgb(li.get("color", "#ffe2b0"))
        lo = bpy.data.objects.new(ld.name, ld)
        lo.location = li["at"]
        set_col.objects.link(lo)

# ---------------------------------------------------------------- characters
char_col = new_collection("Characters")
CHARS = {}
PALETTE = ["#d9573b", "#3b7fd9", "#3bb36b", "#d9b53b", "#9b59d0", "#e07ab0"]


def stand_in(name, height, color, pose):
    """Neutral mannequin built from primitives; facing -Y (a small visor marks the front)."""
    root = bpy.data.objects.new(name, None)
    char_col.objects.link(root)
    s = height / 1.75
    parts = []
    sit = pose == "sit"
    hip_z = 0.48 * s if sit else 0.9 * s
    # legs
    for side in (-1, 1):
        if sit:
            thigh = prim("cylinder", [0.15 * s, 0.15 * s, 0.45 * s], [0.11 * s * side, -0.2 * s], hip_z - 0.07 * s, color=color, smooth=True)
            thigh.rotation_euler[0] = math.radians(90)
            thigh.location = (0.11 * s * side, -0.22 * s, hip_z)
            shin = prim("cylinder", [0.13 * s, 0.13 * s, hip_z], [0.11 * s * side, -0.45 * s], 0, color=color, smooth=True)
            parts += [thigh, shin]
        else:
            parts.append(prim("cylinder", [0.15 * s, 0.15 * s, hip_z], [0.11 * s * side, 0], 0, color=color, smooth=True))
    torso = prim("cylinder", [0.42 * s, 0.26 * s, 0.6 * s], [0, 0], hip_z, color=color, smooth=True)
    parts.append(torso)
    for side in (-1, 1):
        parts.append(prim("cylinder", [0.11 * s, 0.11 * s, 0.58 * s], [0.27 * s * side, 0], hip_z + 0.02 * s, color=color, smooth=True))
    head_z = hip_z + 0.62 * s
    parts.append(prim("sphere", [0.24 * s, 0.26 * s, 0.28 * s], [0, 0], head_z, color="#e8d2bc", smooth=True))
    visor = prim("box", [0.16 * s, 0.05 * s, 0.05 * s], [0, -0.13 * s], head_z + 0.13 * s, color="#222222")
    parts.append(visor)
    for p in parts:
        link(p, char_col)
        p.parent = root
    return root


def import_character(name, path, height, action):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arms = [o for o in new if o.type == "ARMATURE"]
    if arms:
        # rigged character: drop stray meshes that aren't skinned to / parented under the rig (helper spheres etc.)
        def attached(o):
            p = o
            while p is not None:
                if p in arms:
                    return True
                p = p.parent
            return any(m.type == "ARMATURE" and m.object in arms for m in getattr(o, "modifiers", []))
        for o in [o for o in new if o.type == "MESH" and not attached(o)]:
            print("H3SCENE note: dropped stray mesh %r from %s" % (o.name, os.path.basename(path)))
            new.remove(o)
            bpy.data.objects.remove(o)
    root = bpy.data.objects.new(name, None)
    char_col.objects.link(root)
    for o in new:
        link(o, char_col)
        if o.parent is None:
            o.parent = root
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    if pts:
        zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
        k = height / max(1e-4, zmax - zmin)
        for o in new:
            if o.parent is root:
                o.location = (o.location[0] * k, o.location[1] * k, (o.location[2] - zmin) * k)
                o.scale = tuple(v * k for v in o.scale)
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    if arm is not None:
        acts = list(bpy.data.actions)
        act = next((a for a in acts if action and action.lower() in a.name.lower()), None) or (acts[0] if acts else None)
        if act is not None:
            ad = arm.animation_data or arm.animation_data_create()
            ad.action = None
            for t in list(ad.nla_tracks):
                ad.nla_tracks.remove(t)
            track = ad.nla_tracks.new()
            start, end = act.frame_range
            strip = track.strips.new(act.name, 1, act)
            strip.repeat = max(1.0, 400.0 / max(1.0, end - start))
    return root


def face_angle(at, face):
    if isinstance(face, (int, float)):
        return math.radians(face)
    if isinstance(face, str):
        face = CHARS[face].location[:2] if face in CHARS else [0, 0]
    dx, dy = face[0] - at[0], face[1] - at[1]
    # model front is -Y; rotate so -Y points at the target
    return math.atan2(dx, -dy)


for i, ch in enumerate(SHOT.get("characters", [])):
    color = ch.get("color", PALETTE[i % len(PALETTE)])
    h = float(ch.get("height", 1.7))
    root = (import_character(ch["name"], resolve(ch["glb"]), h, ch.get("action"))
            if ch.get("glb") else stand_in(ch["name"], h, color, ch.get("pose", "stand")))
    at = ch.get("at", [0, 0])
    root.location = (at[0], at[1], ch.get("z", 0.0))
    CHARS[ch["name"]] = root
    label(ch["name"], at, h + 0.15 + ch.get("z", 0.0), plan_col, size=0.45)

for i, ch in enumerate(SHOT.get("characters", [])):
    root = CHARS[ch["name"]]
    root.rotation_euler[2] = face_angle(ch.get("at", [0, 0]), ch.get("face", 0))
    keys = ch.get("keys")
    if keys:
        n = snap_frames(SHOT.get("move", {}).get("seconds", 5))
        for k in keys:
            f = 1 + round(k["t"] * (n - 1)) if k["t"] <= 1 else 1 + round(k["t"] * FPS)
            if "at" in k:
                root.location = (k["at"][0], k["at"][1], k.get("z", ch.get("z", 0.0)))
                root.keyframe_insert("location", frame=f)
            if "face" in k:
                root.rotation_euler[2] = face_angle(k.get("at", ch.get("at", [0, 0])), k["face"])
                root.keyframe_insert("rotation_euler", index=2, frame=f)


# ---------------------------------------------------------------- cameras
def char_height(name):
    return next((c.get("height", 1.7) for c in SHOT.get("characters", []) if c["name"] == name), 1.7)


def point(v):
    """[x,y,z] | character name (chest height) | {"char": name, "z": h} |
    {"behind": name, "toward": name or [x,y], "dist": 1.4, "side": 0.4, "z": eye height}
    (over-the-shoulder / reverse-shot camera: behind one character looking at another; side > 0 = right shoulder)."""
    if isinstance(v, dict) and "behind" in v:
        a = CHARS[v["behind"]].location
        t = v.get("toward")
        t = CHARS[t].location if isinstance(t, str) else Vector((t[0], t[1], 0))
        d = Vector((t.x - a.x, t.y - a.y, 0))
        d = d.normalized() if d.length > 1e-6 else Vector((0, 1, 0))
        right = Vector((d.y, -d.x, 0))
        p = a - d * v.get("dist", 1.4) + right * v.get("side", 0.4)
        return Vector((p.x, p.y, a.z + v.get("z", char_height(v["behind"]) * 0.95)))
    if isinstance(v, str):
        r = CHARS[v]
        hgt = char_height(v)
        return Vector((r.location[0], r.location[1], r.location[2] + hgt * 0.8))
    if isinstance(v, dict):
        r = CHARS[v["char"]]
        return Vector((r.location[0], r.location[1], r.location[2] + v.get("z", 1.4)))
    return Vector(v)


cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.clip_start, cam_data.clip_end = 0.05, 500
target = bpy.data.objects.new("CamTarget", None)
scene.collection.objects.link(target)
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"

os.makedirs(OUT, exist_ok=True)
info = {"width": W, "height": H, "look": LOOK, "stills": [], "move": None}


def render_to(path):
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def set_cam(pos, look, lens):
    cam.location = point(pos)
    target.location = point(look)
    cam_data.lens = lens


stills = SHOT.get("stills", [])
if ONLY in (None, "stills"):
    os.makedirs(os.path.join(OUT, "plates"), exist_ok=True)
    scene.frame_set(1)
    for st in stills:
        scene.frame_set(int(st.get("frame", 1)))
        set_cam(st["pos"], st["look"], st.get("lens", 35))
        p = os.path.join(OUT, "plates", st["name"] + ".png")
        hide = [CHARS[n] for n in st.get("hide", [])]
        if st.get("empty"):
            hide = list(CHARS.values())
        for r in hide:
            for o in [r] + list(r.children_recursive):
                o.hide_render = True
        render_to(p)
        for r in hide:
            for o in [r] + list(r.children_recursive):
                o.hide_render = False
        info["stills"].append({"name": st["name"], "path": p, "empty": bool(st.get("empty")), "hide": st.get("hide", [])})

mv = SHOT.get("move")
if mv and ONLY in (None, "move"):
    n = snap_frames(float(mv.get("seconds", 5)))
    keys = mv["keys"]
    for k in keys:
        f = 1 + round(k["t"] * (n - 1)) if k["t"] <= 1 else 1 + round(k["t"] * FPS)
        scene.frame_set(f)  # character targets resolve where the character is at this key
        cam.location = point(k["pos"])
        cam.keyframe_insert("location", frame=f)
        target.location = point(k["look"])
        target.keyframe_insert("location", frame=f)
        cam_data.lens = k.get("lens", mv.get("lens", 35))
        cam_data.keyframe_insert("lens", frame=f)
    if mv.get("ease", "smooth") == "linear":
        for ob in (cam, target, cam_data):
            ad = ob.animation_data
            if ad and ad.action:
                for fc in getattr(ad.action, "fcurves", []):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
    scene.frame_start, scene.frame_end = 1, n
    # mannequins in the move become people in the H3 video: hide the ones that shouldn't be there
    mv_hide = list(CHARS.values()) if mv.get("empty") else [CHARS[c] for c in mv.get("hide", [])]
    for r in mv_hide:
        for o in [r] + list(r.children_recursive):
            o.hide_render = True
    fd = os.path.join(OUT, "move")
    os.makedirs(fd, exist_ok=True)
    for old in os.listdir(fd):
        os.remove(os.path.join(fd, old))
    scene.render.filepath = os.path.join(fd, "")
    scene.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
    import shutil
    frames = sorted(os.listdir(fd))
    shutil.copy(os.path.join(fd, frames[0]), os.path.join(OUT, "move_first.png"))
    shutil.copy(os.path.join(fd, frames[-1]), os.path.join(OUT, "move_last.png"))
    depth_dir = None
    if DEPTH:
        # Depth control video for the H3 Fun ControlNet: near = white, far = black, on any look.
        # One emission material overrides everything; distance comes from the camera's view Z.
        cam_keys = [point(k["pos"]) for k in keys]
        corners = [o.matrix_world @ Vector(c) for o in scene.objects
                   if o.type == "MESH" and not o.hide_render and o.name != "Ground" for c in o.bound_box]
        dists = [min((c - p).length for p in cam_keys) for c in corners] or [1.0, 20.0]
        far = float(mv.get("depth_far", min(max(max(dists) * 1.15, 5.0), 120.0)))
        near = float(mv.get("depth_near", max(min(dists) * 0.8, 0.3)))
        dm = bpy.data.materials.new("DepthOverride")
        dm.use_nodes = True
        nt = dm.node_tree
        nt.nodes.clear()
        camd = nt.nodes.new("ShaderNodeCameraData")
        # Inverse depth (like MiDaS / Depth Anything): detail where the action is, background fades to black.
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "DIVIDE"
        inv.inputs[0].default_value = 1.0
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.clamp = True
        rng.inputs["From Min"].default_value = 1.0 / far
        rng.inputs["From Max"].default_value = 1.0 / near
        rng.inputs["To Min"].default_value = 0.0
        rng.inputs["To Max"].default_value = 1.0
        emi = nt.nodes.new("ShaderNodeEmission")
        outn = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(camd.outputs["View Z Depth"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], rng.inputs["Value"])
        nt.links.new(rng.outputs["Result"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], outn.inputs["Surface"])
        saved = (scene.render.engine, scene.view_settings.view_transform, tuple(bg.inputs[0].default_value),
                 bg.inputs[1].default_value)
        for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                scene.render.engine = eng
                break
            except TypeError:
                continue
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 4
        scene.view_settings.view_transform = "Standard"
        bg.inputs[0].default_value = (0, 0, 0, 1)
        sun.hide_render = True
        bpy.context.view_layer.material_override = dm
        depth_dir = os.path.join(OUT, "move_depth")
        os.makedirs(depth_dir, exist_ok=True)
        for old in os.listdir(depth_dir):
            os.remove(os.path.join(depth_dir, old))
        scene.render.filepath = os.path.join(depth_dir, "")
        bpy.ops.render.render(animation=True)
        bpy.context.view_layer.material_override = None
        sun.hide_render = False
        scene.render.engine, scene.view_settings.view_transform = saved[0], saved[1]
        bg.inputs[0].default_value, bg.inputs[1].default_value = saved[2], saved[3]
        print("H3SCENE note depth near {:.1f} m, far {:.1f} m (inverse depth)".format(near, far))
    for r in mv_hide:
        for o in [r] + list(r.children_recursive):
            o.hide_render = False
    info["move"] = {"frames": n, "seconds": round(n / FPS, 3), "dir": fd, "depth_dir": depth_dir,
                    "characters": [c for c in CHARS if CHARS[c] not in mv_hide]}

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "scene.blend"))

if ONLY in (None, "plan"):
    # top-down plan: labels + camera markers visible, ortho camera framing everything
    plan_col.hide_render = False
    world.color = (1, 1, 1)
    bg.inputs[0].default_value = (1, 1, 1, 1)
    for st in stills:
        p, l = point(st["pos"]), point(st["look"])
        m = prim("cone", [0.6, 0.6, 0.9], [p.x, p.y], 0.02, color="#111111", col=plan_col)
        m.rotation_euler = (math.radians(90), 0, math.atan2(l.x - p.x, -(l.y - p.y)) + math.pi)
        label(st["name"], [p.x, p.y - 0.4], 0.05, plan_col, size=0.4)
    if mv:
        for k in mv["keys"]:
            p = point(k["pos"])
            prim("sphere", [0.35, 0.35, 0.35], [p.x, p.y], 0.02, color="#ff2d55", col=plan_col)
    gnd = bpy.data.objects.get("Ground")
    gx, gy = (gnd.scale.x / 2, gnd.scale.y / 2) if gnd else (1e9, 1e9)
    inside = [o for o in set_col.objects if o.name != "Ground" and abs(o.location.x) <= gx and abs(o.location.y) <= gy]
    xs = [o.location.x for o in inside] + [r.location.x for r in CHARS.values()] + [point(s["pos"]).x for s in stills]
    ys = [o.location.y for o in inside] + [r.location.y for r in CHARS.values()] + [point(s["pos"]).y for s in stills]
    if gnd:
        xs += [-gx, gx]
        ys += [-gy, gy]
    if mv:
        xs += [point(k["pos"]).x for k in mv["keys"]]
        ys += [point(k["pos"]).y for k in mv["keys"]]
    xs, ys = xs or [0], ys or [0]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.12 + 1
    cam.constraints.remove(con)
    cam.animation_data_clear()
    cam_data.animation_data_clear()
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = span
    cam.location = (cx, cy, 80)
    cam.rotation_euler = (0, 0, 0)
    scene.render.resolution_x = scene.render.resolution_y = 768 if not DRAFT else 384
    scene.frame_set(1)
    render_to(os.path.join(OUT, "plan.png"))

json.dump(info, open(os.path.join(OUT, "render_info.json"), "w"), indent=1)
print("H3SCENE_DONE", json.dumps(info))
