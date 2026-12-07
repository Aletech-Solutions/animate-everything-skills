# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Pixel art toolkit: OpenPose sprite-sheet poses, ComfyUI generation, sheet slicing.

Local (CPU, instant):
  poses    procedural OpenPose skeleton sheets (walk, run, idle, jump, attacks...) from any view angle
  tile     frames / a video -> one grid image (input for `extract`)
  key      remove a flat background colour (hard alpha)
  slice    sprite sheet -> aligned transparent frames + clean sheet + GIF + meta.json

ComfyUI (GPU box, $COMFY_URL, via ~/.agents/bin/comfy.py; pixelation is the AI Pixel Art Enhancer node):
  gen      text -> pixel art (Z-Image + pixel LoRA, or Qwen-Image 2.1)   [--transparent]
  edit     image + instruction -> pixel art (Qwen-Image 2.1 edit)        [--transparent]
  sprite   character image (or --character-prompt) + action -> animated sprite sheet
  extract  image / video -> OpenPose sheet with SDPose (poses from real footage)

Run with:  uv run ~/.agents/skills/pixel-art/scripts/pixtool.py <command> ...
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parent.parent
WF = SKILL / "workflows"
COMFY = Path.home() / ".agents/bin/comfy.py"


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# =============================================================== skeleton + animation
#
# A tiny 3D skeleton (y up, character faces +z) posed by joint angles in degrees, then projected
# for the camera yaw/tilt. Drawn in OpenPose COCO-18 colours plus DWPose-style feet, so it reads
# like the SDPose sheets the user's Qwen workflows were tuned on.

BUILDS = {
    #          thigh shin  spine shoulder hip  upper fore  head
    "normal": dict(th=2.0, sh=2.0, sp=2.6, shw=0.85, hpw=0.45, ua=1.5, fa=1.3, hs=1.0),
    "chibi": dict(th=0.9, sh=0.8, sp=1.3, shw=0.65, hpw=0.38, ua=0.75, fa=0.65, hs=1.9),
}

# COCO-18: 0 nose 1 neck 2 Rsho 3 Relb 4 Rwri 5 Lsho 6 Lelb 7 Lwri 8 Rhip 9 Rknee 10 Rank
#          11 Lhip 12 Lknee 13 Lank 14 Reye 15 Leye 16 Rear 17 Lear ; feet 18-20 L, 21-23 R
COLORS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
          (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255),
          (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
         (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
FEET = {18: (170, 255, 0), 19: (255, 255, 0), 20: (85, 255, 0), 21: (255, 0, 0), 22: (255, 85, 0), 23: (255, 170, 0)}
FOOT_LIMBS = [(13, 18), (13, 20), (10, 21), (10, 23)]

DEFAULT_POSE = dict(lift=0.0, rp=0.0, tp=3.0, ty=0.0, hp=0.0, hy=0.0,
                    l_hip=0.0, l_hab=3.0, l_knee=3.0, l_ank=0.0, l_sho=0.0, l_sab=9.0, l_elb=10.0,
                    r_hip=0.0, r_hab=3.0, r_knee=3.0, r_ank=0.0, r_sho=0.0, r_sab=9.0, r_elb=10.0)


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


D = math.radians
DOWN = np.array([0.0, -1.0, 0.0])


def limb_dir(pitch, abduct, side):
    """Down vector swung forward by `pitch` and out to the side by `abduct` (degrees)."""
    return rz(D(side * abduct)) @ rx(D(-pitch)) @ DOWN


def skeleton(p, b):
    """Pose dict -> (24, 3) world keypoints. side: l = +x (character's left), r = -x."""
    P = {**DEFAULT_POSE, **p}
    k = np.zeros((24, 3))
    Rr = rx(D(P["rp"]))
    pelvis = np.array([0.0, b["th"] + b["sh"] + 0.25, 0.0])
    Rt = Rr @ ry(D(P["ty"])) @ rx(D(P["tp"]))
    Rhip = Rr @ ry(D(-0.4 * P["ty"]))
    neck = pelvis + Rt @ np.array([0, b["sp"], 0])
    k[1] = neck
    for s, name, (sho, elb, wri, hip, kne, ank), (toe, small, heel) in (
            (-1, "r", (2, 3, 4, 8, 9, 10), (21, 22, 23)), (1, "l", (5, 6, 7, 11, 12, 13), (18, 19, 20))):
        g = lambda key: P[f"{name}_{key}"]  # noqa: E731
        k[sho] = neck + Rt @ np.array([s * b["shw"], -0.08, 0])
        k[elb] = k[sho] + Rt @ limb_dir(g("sho"), g("sab"), s) * b["ua"]
        k[wri] = k[elb] + Rt @ limb_dir(g("sho") + g("elb"), g("sab"), s) * b["fa"]
        k[hip] = pelvis + Rhip @ np.array([s * b["hpw"], 0, 0])
        k[kne] = k[hip] + Rhip @ limb_dir(g("hip"), g("hab"), s) * b["th"]
        shin_pitch = g("hip") - g("knee")
        shin = Rhip @ limb_dir(shin_pitch, g("hab"), s)
        k[ank] = k[kne] + shin * b["sh"]
        # The foot stays mostly level with the ground (35% coupled to the shin) so a swinging toe
        # never becomes the lowest point; `ank` > 0 points the toes down.
        foot = Rhip @ rx(D(-0.35 * shin_pitch + g("ank"))) @ np.array([0, 0, 1.0])
        fl = 0.32 * b["sh"]
        k[toe] = k[ank] + foot * fl * 1.3 + shin * 0.22
        k[small] = k[ank] + foot * fl * 1.1 + shin * 0.22 + Rhip @ np.array([s * 0.16, 0, 0])
        k[heel] = k[ank] - foot * fl * 0.4 + shin * 0.25
    Rh = Rt @ ry(D(P["hy"])) @ rx(D(-P["hp"]))
    hs = b["hs"]
    k[0] = neck + Rh @ (np.array([0, 0.72, 0.36]) * hs)
    k[14] = neck + Rh @ (np.array([-0.2, 0.9, 0.3]) * hs)
    k[15] = neck + Rh @ (np.array([0.2, 0.9, 0.3]) * hs)
    k[16] = neck + Rh @ (np.array([-0.42, 0.82, -0.05]) * hs)
    k[17] = neck + Rh @ (np.array([0.42, 0.82, -0.05]) * hs)
    k[:, 1] += -k[:, 1].min() + P["lift"]  # stand on the ground, then add jump/flight height
    return k, Rh


def face_visibility(Rh, Rv):
    """Which face points a detector would report for this head orientation and camera."""
    f = (Rv @ Rh @ np.array([0, 0, 1.0]))[2]
    vis = {}
    for idx, side in ((14, -1), (15, 1), (16, -1), (17, 1)):
        e = (Rv @ Rh @ np.array([side, 0, 0.0]))[2]
        vis[idx] = (f > -0.15 and e > -0.8) if idx < 16 else e > -0.5
    vis[0] = f > -0.15
    return vis


# ---- actions: parametric cycles (phase 0..1) and keyframed moves

GUARD = dict(l_hab=11, r_hab=11, l_hip=16, r_hip=-12, l_knee=22, r_knee=14, ty=-18, tp=6,
             r_sho=45, r_elb=115, r_sab=16, l_sho=55, l_elb=110, l_sab=14)


def walk(t):
    a = 2 * math.pi * t
    p = dict(tp=4, ty=7 * math.sin(a), hp=2)
    for side, ph in (("r", a), ("l", a + math.pi)):
        p[f"{side}_hip"] = 24 * math.sin(ph)
        p[f"{side}_knee"] = 5 + 38 * max(0.0, math.cos(ph + 0.15)) ** 1.5
        p[f"{side}_ank"] = 18 * max(0.0, -math.sin(ph))
        p[f"{side}_sho"] = -20 * math.sin(ph)
        p[f"{side}_elb"] = 14 + 16 * max(0.0, -math.sin(ph))
    return p


def run(t):
    a = 2 * math.pi * t
    p = dict(tp=13, ty=12 * math.sin(a), hp=-4, lift=0.22 * max(0.0, math.cos(2 * a - 0.9)))
    for side, ph in (("r", a), ("l", a + math.pi)):
        p[f"{side}_hip"] = 10 + 40 * math.sin(ph)
        p[f"{side}_knee"] = 18 + 85 * max(0.0, math.cos(ph + 0.5)) ** 1.3
        p[f"{side}_ank"] = 25 * max(0.0, -math.sin(ph))
        p[f"{side}_sho"] = -45 * math.sin(ph)
        p[f"{side}_elb"] = 85 + 10 * math.sin(ph)
        p[f"{side}_sab"] = 8
    return p


def idle(t):
    s = math.sin(2 * math.pi * t)
    return dict(tp=2 + 1.5 * s, hp=2 * s, l_knee=5 + 3 * s, r_knee=5 + 3 * s, l_hip=2 + 1.5 * s, r_hip=2 + 1.5 * s,
                l_sho=2 * s, r_sho=2 * s, l_sab=9 + 2 * s, r_sab=9 + 2 * s, l_elb=12 + 4 * s, r_elb=12 + 4 * s)


def combat_idle(t):
    s = math.sin(2 * math.pi * t)
    p = dict(GUARD)
    for side in "lr":
        p[f"{side}_knee"] = GUARD[f"{side}_knee"] + 6 * (s + 1)
        p[f"{side}_hip"] = GUARD[f"{side}_hip"] + 3 * (s + 1)
    p["tp"] = 6 + 2 * s
    return p


ACTIONS = {
    "idle": dict(fn=idle, frames=4, loop=True, desc="breathing idle"),
    "walk": dict(fn=walk, frames=8, loop=True, desc="walk cycle"),
    "run": dict(fn=run, frames=8, loop=True, desc="run cycle with flight phase"),
    "combat-idle": dict(fn=combat_idle, frames=4, loop=True, desc="bouncing fighting stance"),
    "jump": dict(frames=8, loop=False, desc="crouch, launch, apex, fall, land", keys=[
        {},
        dict(l_knee=70, r_knee=70, l_hip=50, r_hip=50, tp=28, l_sho=-35, r_sho=-35, l_ank=-15, r_ank=-15),
        dict(l_ank=35, r_ank=35, l_sho=150, r_sho=150, l_elb=10, r_elb=10, lift=0.9, tp=-4),
        dict(l_knee=70, r_knee=70, l_hip=60, r_hip=60, l_sho=125, r_sho=125, lift=2.0, tp=8),
        dict(l_knee=45, r_knee=45, l_hip=35, r_hip=35, l_sho=110, r_sho=110, l_sab=25, r_sab=25, lift=2.2),
        dict(l_knee=15, r_knee=15, l_hip=12, r_hip=12, l_sho=85, r_sho=85, l_sab=45, r_sab=45, l_ank=25,
             r_ank=25, lift=1.0),
        dict(l_knee=70, r_knee=70, l_hip=50, r_hip=50, tp=24, l_sho=35, r_sho=35, l_sab=25, r_sab=25),
        {}]),
    "punch": dict(frames=6, loop=True, desc="right straight punch from guard", keys=[
        GUARD,
        {**GUARD, "ty": -32, "r_sho": 30, "r_elb": 130},
        {**GUARD, "ty": 28, "tp": 10, "r_sho": 88, "r_elb": 4, "r_sab": 4, "l_hip": 22, "l_knee": 28},
        {**GUARD, "ty": 26, "tp": 10, "r_sho": 86, "r_elb": 8, "r_sab": 4, "l_hip": 22, "l_knee": 28},
        {**GUARD, "ty": 0, "r_sho": 60, "r_elb": 70},
        GUARD]),
    "kick": dict(frames=6, loop=True, desc="right front kick from guard", keys=[
        GUARD,
        {**GUARD, "r_hip": 75, "r_knee": 105, "r_hab": 5, "tp": -4, "l_knee": 12},
        {**GUARD, "r_hip": 88, "r_knee": 4, "r_ank": 25, "r_hab": 4, "tp": -16, "l_knee": 8, "l_sho": 30},
        {**GUARD, "r_hip": 85, "r_knee": 8, "r_ank": 25, "r_hab": 4, "tp": -15, "l_knee": 8, "l_sho": 30},
        {**GUARD, "r_hip": 70, "r_knee": 100, "r_hab": 5, "tp": -4},
        GUARD]),
    "slash": dict(frames=6, loop=True, desc="overhead one-handed weapon slash (right hand)", keys=[
        GUARD,
        {**GUARD, "r_sho": 165, "r_elb": 45, "r_sab": 10, "ty": -22, "tp": -6},
        {**GUARD, "r_sho": 175, "r_elb": 20, "ty": -15, "tp": -8},
        {**GUARD, "r_sho": 55, "r_elb": 5, "ty": 25, "tp": 18, "l_hip": 25, "l_knee": 35},
        {**GUARD, "r_sho": 15, "r_elb": 10, "r_sab": 25, "ty": 30, "tp": 22, "l_hip": 25, "l_knee": 35},
        GUARD]),
    "cast": dict(frames=6, loop=True, desc="two-handed spell: gather, raise, push forward", keys=[
        {},
        dict(l_sho=35, r_sho=35, l_elb=100, r_elb=100, l_sab=5, r_sab=5, l_knee=15, r_knee=15, tp=8),
        dict(l_sho=150, r_sho=150, l_elb=25, r_elb=25, l_sab=25, r_sab=25, tp=-8, hp=-12),
        dict(l_sho=85, r_sho=85, l_elb=5, r_elb=5, l_sab=3, r_sab=3, tp=10, l_hip=18, l_knee=25),
        dict(l_sho=88, r_sho=88, l_elb=3, r_elb=3, l_sab=3, r_sab=3, tp=12, l_hip=18, l_knee=25),
        {}]),
    "bow": dict(frames=6, loop=True, desc="draw and loose a bow (left hand holds the bow)", keys=[
        dict(ty=-60),
        dict(ty=-80, l_sho=80, l_elb=5, l_sab=0, r_sho=80, r_elb=60),
        dict(ty=-85, l_sho=88, l_elb=0, l_sab=0, r_sho=90, r_elb=150, r_sab=-10),
        dict(ty=-85, l_sho=88, l_elb=0, l_sab=0, r_sho=90, r_elb=150, r_sab=-10),
        dict(ty=-85, l_sho=88, l_elb=0, l_sab=0, r_sho=60, r_elb=20, r_sab=40),
        dict(ty=-60)]),
    "hurt": dict(frames=4, loop=False, desc="hit reaction, recoil and recover", keys=[
        {}, dict(tp=-22, hp=-25, l_sho=25, r_sho=25, l_sab=40, r_sab=40, l_knee=20, r_knee=20, r_hip=-10),
        dict(tp=-12, hp=-12, l_sho=15, r_sho=15, l_sab=25, r_sab=25, l_knee=12, r_knee=12), {}]),
    "death": dict(frames=6, loop=False, desc="collapse backwards and lie on the ground", keys=[
        {}, dict(tp=-20, hp=-25, l_sab=40, r_sab=40, l_sho=30, r_sho=30),
        dict(l_knee=70, r_knee=60, l_hip=55, r_hip=45, tp=10, hp=20, l_sab=30, r_sab=30),
        dict(rp=-45, l_knee=60, r_knee=50, l_hip=40, r_hip=30, l_sho=90, r_sho=90, l_sab=40, r_sab=40),
        dict(rp=-80, l_knee=20, r_knee=30, l_hip=10, r_hip=20, l_sho=120, r_sho=110, l_sab=60, r_sab=50),
        dict(rp=-90, l_knee=5, r_knee=10, l_hip=0, r_hip=5, l_sho=150, r_sho=140, l_sab=70, r_sab=60, hp=0)]),
    "crouch": dict(frames=4, loop=False, desc="stand to crouch", keys=[
        {}, dict(l_knee=50, r_knee=50, l_hip=40, r_hip=40, tp=18),
        dict(l_knee=95, r_knee=95, l_hip=75, r_hip=75, tp=30, l_sho=25, r_sho=25, l_elb=40, r_elb=40),
        dict(l_knee=110, r_knee=110, l_hip=90, r_hip=90, tp=35, l_sho=30, r_sho=30, l_elb=50, r_elb=50)]),
}

VIEWS = {"front": 0, "s": 0, "front-right": 45, "se": 45, "right": 90, "side": 90, "e": 90,
         "back-right": 135, "ne": 135, "back": 180, "n": 180, "back-left": -135, "nw": -135,
         "left": -90, "w": -90, "front-left": -45, "sw": -45}


def ease(x):
    return x * x * (3 - 2 * x)


def sample_action(name, n):
    act = ACTIONS[name]
    out = []
    for i in range(n):
        if "fn" in act:
            out.append(act["fn"](i / n))
            continue
        keys = act["keys"]
        t = (i / n if act["loop"] else i / max(1, n - 1)) * (len(keys) - (0 if act["loop"] else 1))
        a = int(math.floor(t)) % len(keys)
        b = (a + 1) % len(keys)
        f = ease(t - math.floor(t))
        ka, kb = {**DEFAULT_POSE, **keys[a]}, {**DEFAULT_POSE, **keys[b]}
        out.append({k: ka[k] + (kb[k] - ka[k]) * f for k in DEFAULT_POSE})
    return out


def parse_view(v):
    return float(VIEWS[v]) if v in VIEWS else float(v)


def project(k, yaw, tilt):
    Rv = rx(D(tilt)) @ ry(D(yaw))
    q = k @ Rv.T
    return np.stack([q[:, 0], -q[:, 1], q[:, 2]], 1), Rv


def draw_skeleton(dr, uv, depth, vis, sw):
    def seg(a, b, col):
        (x1, y1), (x2, y2) = uv[a], uv[b]
        L = math.hypot(x2 - x1, y2 - y1)
        ang = math.atan2(y2 - y1, x2 - x1)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        pts = [(mx + math.cos(ang) * L / 2 * math.cos(t) - math.sin(ang) * sw * math.sin(t),
                my + math.sin(ang) * L / 2 * math.cos(t) + math.cos(ang) * sw * math.sin(t))
               for t in np.linspace(0, 2 * math.pi, 24)]
        dr.polygon(pts, fill=col)

    limbs = [(a, b, COLORS[i]) for i, (a, b) in enumerate(LIMBS) if vis.get(a, True) and vis.get(b, True)]
    limbs += [(a, b, FEET[b]) for a, b in FOOT_LIMBS]
    limbs.sort(key=lambda l: depth[l[0]] + depth[l[1]])  # far limbs first, near ones on top
    for a, b, col in limbs:
        seg(a, b, tuple(int(c * 0.85) for c in col))
    r = sw * 1.1
    for i in sorted(range(24), key=lambda i: depth[i]):
        if not vis.get(i, True):
            continue
        col = COLORS[i] if i < 18 else FEET[i]
        x, y = uv[i]
        dr.ellipse([x - r, y - r, x + r, y + r], fill=col)


def cmd_poses(a):
    if a.list:
        for k, v in ACTIONS.items():
            print(f"{k:12s} {v['frames']} frames {'loop' if v['loop'] else 'once'}  {v['desc']}")
        print("views:", ", ".join(VIEWS), "or any yaw in degrees")
        return
    build = BUILDS[a.build]
    views = [parse_view(v) for v in a.view.split(",")]
    n = a.frames or ACTIONS[a.action]["frames"]
    poses = sample_action(a.action, n)
    cols = a.cols or (n if len(views) > 1 or n <= 4 else math.ceil(n / 2))
    rows_per_view = math.ceil(n / cols)
    rows = rows_per_view * len(views)
    cw, ch = a.cell, a.cell_h or a.cell

    # One scale for every frame and view, so the character keeps its size and the ground stays put.
    frames = []
    for yaw in views:
        for p in poses:
            k, Rh = skeleton(p, build)
            uv, Rv = project(k, yaw, a.tilt)
            frames.append((uv, face_visibility(Rh, Rv)))
    allp = np.concatenate([f[0][:, :2] for f in frames])
    ground_v = max(f[0][:, 1].max() for f in frames)
    top_v = allp[:, 1].min()
    half_w = np.abs(allp[:, 0]).max()
    m = a.margin
    scale = min(ch * (1 - 2 * m) / (ground_v - top_v), cw * (1 - 2 * m) / (2 * half_w))
    sw = max(2.0, ch * 0.018)

    sheet = Image.new("RGB", (cols * cw, rows * ch), (0, 0, 0))
    dr = ImageDraw.Draw(sheet)
    people, gif = [], []
    for idx, (uv, vis) in enumerate(frames):
        vi, fi = divmod(idx, n)
        r, c = vi * rows_per_view + fi // cols, fi % cols
        ox = c * cw + cw / 2
        oy = r * ch + ch * (1 - m) - ground_v * scale
        pts = uv[:, :2] * scale + [ox, oy]
        draw_skeleton(dr, pts, uv[:, 2], vis, sw)
        kp = []
        for i in range(24):
            kp += [round(float(pts[i, 0]), 1), round(float(pts[i, 1]), 1), 1.0 if vis.get(i, True) else 0.0]
        people.append({"pose_keypoints_2d": kp[:54], "foot_keypoints_2d": kp[54:], "cell": [r, c]})
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    meta = dict(action=a.action, views=a.view.split(","), frames=n, cols=cols, rows=rows, cell=[cw, ch],
                loop=ACTIONS[a.action]["loop"], canvas_width=sheet.width, canvas_height=sheet.height, people=people)
    out.with_suffix(".json").write_text(json.dumps(meta))
    if a.gif:
        cells = [sheet.crop(((i % cols) * cw, (i // cols) * ch, (i % cols + 1) * cw, (i // cols + 1) * ch))
                 for i in range(n)]
        cells[0].save(out.with_suffix(".gif"), save_all=True, append_images=cells[1:], duration=1000 // a.fps,
                      loop=0)
    print(json.dumps(dict(sheet=str(out), frames=n, cols=cols, rows=rows, size=sheet.size)))


# ===================================================================== local image ops

def load_rgba(p):
    return np.asarray(Image.open(p).convert("RGBA")).copy()


def border_color(rgb):
    b = np.concatenate([rgb[:3].reshape(-1, 3), rgb[-3:].reshape(-1, 3), rgb[:, :3].reshape(-1, 3),
                        rgb[:, -3:].reshape(-1, 3)])
    vals, counts = np.unique(b, axis=0, return_counts=True)
    return vals[counts.argmax()]


def key_out(arr, color="auto", tol=48.0):
    """Hard-alpha chroma key. After the enhancer the background is one palette colour, so a small
    tolerance removes it exactly; `tol` also eats near-background anti-aliasing."""
    rgb = arr[..., :3].astype(np.int32)
    bg = border_color(arr[..., :3]) if color == "auto" else np.array(
        [int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)])
    dist = np.sqrt(((rgb - bg) ** 2).sum(-1))
    out = arr.copy()
    out[..., 3] = np.where(dist <= tol, 0, out[..., 3])
    # Spill: a pixel that is mostly the key colour's dominant channel and touches the background goes too.
    hard = out[..., 3] == 0
    near = np.zeros_like(hard)
    near[1:] |= hard[:-1]
    near[:-1] |= hard[1:]
    near[:, 1:] |= hard[:, :-1]
    near[:, :-1] |= hard[:, 1:]
    out[..., 3] = np.where(near & (dist <= tol * 1.6), 0, out[..., 3])
    return out, tuple(int(x) for x in bg)


def cmd_key(a):
    out, bg = key_out(load_rgba(a.input), a.color, a.tol)
    Image.fromarray(out).save(a.output)
    print(json.dumps(dict(output=a.output, key=bg, transparent=float((out[..., 3] == 0).mean()))))


def detect_pixel_size(arr, max_p=24):
    """Block size of an enhancer output saved at full size (it paints p x p blocks from the origin)."""
    rgb = arr[..., :3].astype(np.int32)
    dx = (np.abs(np.diff(rgb, axis=1)).sum(-1) > 0).sum(0)
    for p in range(max_p, 1, -1):
        if dx.sum() and dx[np.arange(p - 1, dx.size, p)].sum() >= 0.97 * dx.sum():
            return p
    return 1


def nearest_down(arr, p):
    if p <= 1:
        return arr
    h, w = arr.shape[0] // p, arr.shape[1] // p
    return arr[p // 2::p, p // 2::p][:h, :w]


def slice_sheet(arr, cols, rows, anchor="bottom", pad=1):
    H, W = arr.shape[:2]
    cw, ch = W // cols, H // rows
    cells = [arr[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] for r in range(rows) for c in range(cols)]
    boxes = []
    for cell in cells:
        ys, xs = np.nonzero(cell[..., 3])
        boxes.append(None if xs.size == 0 else (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    if anchor == "cell":
        return cells, [b is not None for b in boxes]
    fw = max(b[2] - b[0] for b in boxes if b) + 2 * pad
    fh = max(b[3] - b[1] for b in boxes if b) + 2 * pad
    frames = []
    for cell, b in zip(cells, boxes):
        f = np.zeros((fh, fw, 4), np.uint8)
        if b:
            x0, y0, x1, y1 = b
            crop = cell[y0:y1, x0:x1]
            # bottom: feet on one baseline, horizontally centred on the bbox (no foot-slide jitter);
            # center: centred both ways (flying / top-down sprites)
            ox = (fw - (x1 - x0)) // 2
            oy = fh - pad - (y1 - y0) if anchor == "bottom" else (fh - (y1 - y0)) // 2
            f[oy:oy + y1 - y0, ox:ox + x1 - x0] = crop
        frames.append(f)
    return frames, [b is not None for b in boxes]


def write_outputs(frames, out, cols, fps, scale, name="sprite"):
    out.mkdir(parents=True, exist_ok=True)
    (out / "frames").mkdir(exist_ok=True)
    fh, fw = frames[0].shape[:2]
    rows = math.ceil(len(frames) / cols)
    sheet = Image.new("RGBA", (cols * fw, rows * fh), (0, 0, 0, 0))
    ims = []
    for i, f in enumerate(frames):
        im = Image.fromarray(f)
        im.save(out / "frames" / f"{name}_{i:02d}.png")
        sheet.paste(im, ((i % cols) * fw, (i // cols) * fh))
        ims.append(im)
    sheet.save(out / f"{name}_sheet.png")
    big = sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
    big.save(out / f"{name}_sheet_x{scale}.png")
    # GIF on a checker-free flat grey so the edges are visible; frames at preview scale
    g = []
    for im in ims:
        bg = Image.new("RGBA", im.size, (40, 40, 48, 255))
        bg.alpha_composite(im)
        g.append(bg.convert("RGB").resize((fw * scale, fh * scale), Image.NEAREST))
    g[0].save(out / f"{name}.gif", save_all=True, append_images=g[1:], duration=1000 // fps, loop=0)
    meta = dict(frame_width=fw, frame_height=fh, frames=len(frames), cols=cols, rows=rows, fps=fps,
                sheet=f"{name}_sheet.png")
    (out / f"{name}.json").write_text(json.dumps(meta, indent=2))
    return meta


def finish_sheet(src, out, cols, rows, key="auto", tol=48.0, pixel="auto", anchor="bottom", fps=10, scale=4,
                 name="sprite"):
    arr = load_rgba(src)
    p = detect_pixel_size(arr) if pixel == "auto" else int(pixel)
    arr = nearest_down(arr, p)
    bg = None
    if key != "none" and arr[..., 3].min() == 255:
        arr, bg = key_out(arr, key, tol)
    frames, found = slice_sheet(arr, cols, rows, anchor)
    meta = write_outputs(frames, Path(out), cols, fps, scale, name)
    meta.update(pixel_size=p, key=bg, empty_cells=[i for i, f in enumerate(found) if not f])
    return meta


def cmd_slice(a):
    meta = finish_sheet(a.sheet, a.out, a.cols, a.rows, a.key, a.tol, a.pixel, a.anchor, a.fps, a.scale, a.name)
    print(json.dumps(meta, indent=2))


def cmd_tile(a):
    tmp = None
    files = [Path(f) for f in a.inputs]
    if len(files) == 1 and files[0].suffix.lower() in (".mp4", ".mov", ".webm", ".mkv", ".gif", ".avi"):
        tmp = Path(tempfile.mkdtemp())
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                             "csv=p=0", str(files[0])]).strip() or 1)
        rate = a.frames / max(dur, 0.01)
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(files[0]), "-vf", f"fps={rate}",
                        "-frames:v", str(a.frames), str(tmp / "f%03d.png")], check=True)
        files = sorted(tmp.glob("f*.png"))
    ims = [Image.open(f).convert("RGB") for f in files]
    cols = a.cols or min(len(ims), 4)
    rows = math.ceil(len(ims) / cols)
    cw = a.cell
    chh = round(cw * ims[0].height / ims[0].width)
    sheet = Image.new("RGB", (cols * cw, rows * chh), (0, 0, 0))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((cw, chh), Image.LANCZOS), ((i % cols) * cw, (i // cols) * chh))
    sheet.save(a.out)
    if tmp:
        shutil.rmtree(tmp)
    print(json.dumps(dict(sheet=a.out, frames=len(ims), cols=cols, rows=rows, size=sheet.size)))


# =========================================================================== ComfyUI

def comfy_run(workflow, sets, out, seed=None, seeded=True):
    cmd = ["python3", str(COMFY), "run", str(workflow), "--out", str(out)]
    for s in sets:
        cmd += ["--set", s]
    if not seeded:
        pass
    elif seed is None:
        cmd.append("--random-seed")
    else:
        cmd += ["--set", f"Sampler.seed={seed}"]
    log("comfy:", Path(workflow).name, *[s[:90] for s in sets])
    r = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    if r.returncode:
        sys.exit(f"ComfyUI run failed ({r.returncode}):\n{r.stdout}")
    res = json.loads(r.stdout[r.stdout.index("{"):])
    by = {}
    for f in res["outputs"]:
        stem = Path(f).name.rsplit("_", 2)[0]
        by[stem] = f
    res["by_kind"] = by
    return res


def pick(res, prefix):
    """Output file whose name is exactly <prefix>_NNNNN_.png (not _raw / _preview / _palette)."""
    return res["by_kind"].get(prefix)


def flatten_on(path, color):
    """Qwen's LoadImage drops alpha, so composite transparent inputs on a flat colour first."""
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands():
        rgba = im.convert("RGBA")
        if rgba.getchannel("A").getextrema()[0] < 255:
            bg = Image.new("RGBA", rgba.size, color + (255,))
            bg.alpha_composite(rgba)
            fd, tmp = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            bg.convert("RGB").save(tmp)
            return tmp
    return str(path)


BG_PHRASE = "solid flat {bg} background"
BG_RGB = {"green": (0, 255, 0), "magenta": (255, 0, 255), "white": (255, 255, 255)}


def gen_sets(a, prompt):
    sets = [f"Pixel Size.value={a.pixel_size}", f"Pixelate.color_quantization={a.colors}"]
    if a.engine == "zimage":
        sets += [f"Prompt.text={prompt}", f"LoRA.strength_model={a.lora}"]
    else:
        sets += [f"Prompt.prompt={prompt}"]
    sets += [f"Size.width={a.width}", f"Size.height={a.height}"]
    return sets


def cmd_gen(a):
    style = "pixel art, 16-bit retro game sprite, crisp hard pixel edges, limited palette, "
    prompt = (style if a.style else "") + a.prompt
    if a.transparent or a.bg:
        prompt += ", " + BG_PHRASE.format(bg=a.bg or "green")
    sets = gen_sets(a, prompt)
    if a.pose:
        # Z-Image held to a pose image (ControlNet Union): the output takes the pose image's size
        if a.engine != "zimage":
            sys.exit("--pose needs --engine zimage")
        wf = WF / f"zimage_pose_controlnet{'_transparent' if a.transparent else ''}.api.json"
        sets = [x for x in sets if not x.startswith("Size.")]
        sets += [f"Pose Image.image=@{a.pose}", f"Apply ControlNet.strength={a.control}"]
    else:
        wf = WF / f"{'zimage_pixel' if a.engine == 'zimage' else 'qwen_t2i_pixel'}" \
                  f"{'_transparent' if a.transparent else ''}.api.json"
    res = comfy_run(wf, sets, a.out, a.seed)
    print(json.dumps(dict(prompt=prompt, outputs=res["outputs"]), indent=2))


def cmd_edit(a):
    img = flatten_on(a.image, BG_RGB["green"])
    prompt = a.prompt
    if a.transparent:
        prompt += " Replace the background with a solid flat green backdrop."
    wf = WF / f"qwen_edit_pixel{'_transparent' if a.transparent else ''}.api.json"
    sets = [f"Image.image=@{img}", f"Prompt.prompt={prompt}", f"Pixel Size.value={a.pixel_size}",
            f"Pixelate.color_quantization={a.colors}", f"Prompt.resolution={a.resolution}"]
    res = comfy_run(wf, sets, a.out, a.seed)
    print(json.dumps(dict(prompt=prompt, outputs=res["outputs"]), indent=2))


VIEW_TEXT = {
    0: "full body front-facing, facing the viewer, looking at viewer (all frames are front view of the character)",
    180: "full body back-facing back view of the character, no face, we're looking at their back "
         "(all frames are back view of the character)",
    90: "full body side view, the character faces right (all frames are side view facing right)",
    -90: "full body side view, the character faces left (all frames are side view facing left)",
}
MOTION_TEXT = {"walk": "walking cycle", "run": "running cycle", "idle": "idle", "jump": "jumping",
               "punch": "punching animation, bare hands", "kick": "kicking animation", "slash": "sword slash attack",
               "cast": "casting a spell", "bow": "shooting a bow", "hurt": "getting hit", "death": "dying, falling",
               "combat-idle": "fighting stance idle", "crouch": "crouching"}
TAIL = ("Put the character in those poses, preserve the character structure, make it a spritesheet. "
        "high quality pixel art. highest details as possible, {bg}")


def view_text(yaw):
    yaw = (yaw + 180) % 360 - 180
    near = min(VIEW_TEXT, key=lambda v: abs(((yaw - v) + 180) % 360 - 180))
    if abs(((yaw - near) + 180) % 360 - 180) > 30:
        return f"full body three-quarter view (camera yaw {yaw:.0f} degrees), consistent across all frames"
    return VIEW_TEXT[near]


def cmd_sprite(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    work.mkdir(exist_ok=True)
    bg_word = a.bg
    # 1. character
    if a.character:
        char = Path(a.character)
    else:
        if not a.character_prompt:
            sys.exit("give a character image or --character-prompt")
        p = ("pixel art, 16-bit retro game sprite, crisp hard pixel edges, full body, standing, front view, "
             f"{a.character_prompt}, {BG_PHRASE.format(bg=bg_word)}")
        ga = argparse.Namespace(pixel_size=8, colors=a.colors, engine="zimage", lora=0.8, width=1024, height=1024)
        res = comfy_run(WF / "zimage_pixel.api.json", gen_sets(ga, p), work, a.seed)
        char = Path(pick(res, "zimage_preview") or res["outputs"][0])
        log("character:", char)
    char_in = flatten_on(char, BG_RGB.get(bg_word, (0, 255, 0)))
    # 2. poses (one view per sheet: the user's workflows render one direction per generation)
    views = a.view.split(",")
    results = {}
    for v in views:
        yaw = parse_view(v)
        tag = f"{a.action}_{v}"
        pose_png = work / f"poses_{tag}.png"
        if a.poses:
            pose_png = Path(a.poses)
            n, cols, rows = a.frames, a.cols, a.rows
        else:
            pa = argparse.Namespace(action=a.action, view=v, frames=a.frames, cols=a.cols, cell=a.cell, cell_h=None,
                                    build=a.build, tilt=a.tilt, margin=0.08, out=str(pose_png), gif=True, fps=a.fps,
                                    list=False)
            cmd_poses(pa)
            meta = json.loads(pose_png.with_suffix(".json").read_text())
            n, cols, rows = meta["frames"], meta["cols"], meta["rows"]
        motion = a.motion or MOTION_TEXT.get(a.action, a.action)
        prompt = f"{view_text(yaw)}, {motion}, consistent character design across frames. " + \
            (a.extra + " " if a.extra else "") + TAIL.format(bg=BG_PHRASE.format(bg=bg_word))
        sets = [f"Pose Sheet.image=@{pose_png}", f"Character.image=@{char_in}", f"Prompt.prompt={prompt}",
                f"Pixel Size.value={a.pixel_size}", f"Pixelate.color_quantization={a.colors}"]
        res = comfy_run(WF / "qwen_pose_sheet.api.json", sets, work, a.seed)
        sheet = pick(res, "sheet_preview")
        # 3. slice: detect the art pixel grid, key out the flat background, align feet, write frames/GIF
        anchor = a.anchor or ("cell" if a.action in ("jump", "death") else "bottom")
        meta = finish_sheet(sheet, out, cols, rows, key="auto", tol=a.tol, pixel=a.art_pixel, anchor=anchor,
                            fps=a.fps, scale=a.scale, name=tag)
        meta.update(prompt=prompt, raw=pick(res, "sheet_raw"), enhanced=sheet, poses=str(pose_png))
        if meta["empty_cells"]:
            log(f"warning: empty cells {meta['empty_cells']} - the model drew fewer figures than poses; re-roll")
        results[v] = meta
    (out / "sprite_run.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


def cmd_extract(a):
    src = a.input
    if Path(src).suffix.lower() in (".mp4", ".mov", ".webm", ".mkv", ".gif", ".avi") or a.frames_from:
        tiled = Path(a.out) / "tiled_frames.png"
        tiled.parent.mkdir(parents=True, exist_ok=True)
        cmd_tile(argparse.Namespace(inputs=[src], frames=a.frames, cols=a.cols, cell=384, out=str(tiled)))
        src = str(tiled)
    res = comfy_run(WF / "sdpose_extract.api.json", [f"Image.image=@{src}"], a.out, seeded=False)
    print(json.dumps(dict(input=src, outputs=res["outputs"]), indent=2))


# =============================================================================== CLI

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("poses", help="procedural OpenPose sprite-sheet skeletons")
    s.add_argument("action", nargs="?", default="walk", choices=list(ACTIONS))
    s.add_argument("--list", action="store_true")
    s.add_argument("--view", default="front", help="front|right|back|left|front-right|... or degrees; "
                                                   "comma list = one row block per view")
    s.add_argument("--frames", type=int)
    s.add_argument("--cols", type=int)
    s.add_argument("--cell", type=int, default=256)
    s.add_argument("--cell-h", type=int)
    s.add_argument("--build", default="normal", choices=list(BUILDS))
    s.add_argument("--tilt", type=float, default=0.0, help="camera looks down by N degrees (top-down RPG: 20-30)")
    s.add_argument("--margin", type=float, default=0.08)
    s.add_argument("--gif", action="store_true")
    s.add_argument("--fps", type=int, default=8)
    s.add_argument("-o", "--out", default="poses.png")
    s.set_defaults(fn=cmd_poses)

    s = sub.add_parser("tile", help="frames or a video -> one grid image")
    s.add_argument("inputs", nargs="+")
    s.add_argument("--frames", type=int, default=8)
    s.add_argument("--cols", type=int)
    s.add_argument("--cell", type=int, default=384)
    s.add_argument("-o", "--out", default="tiled.png")
    s.set_defaults(fn=cmd_tile)

    s = sub.add_parser("key", help="remove a flat background colour")
    s.add_argument("input")
    s.add_argument("output")
    s.add_argument("--color", default="auto")
    s.add_argument("--tol", type=float, default=48.0)
    s.set_defaults(fn=cmd_key)

    s = sub.add_parser("slice", help="sprite sheet -> aligned frames, clean sheet, GIF, meta.json")
    s.add_argument("sheet")
    s.add_argument("--cols", type=int, required=True)
    s.add_argument("--rows", type=int, required=True)
    s.add_argument("--pixel", default="auto", help="art pixel size of the input (auto-detected from the blocks)")
    s.add_argument("--key", default="auto", help="auto | #rrggbb | none")
    s.add_argument("--tol", type=float, default=48.0)
    s.add_argument("--anchor", default="bottom", choices=["bottom", "center", "cell"])
    s.add_argument("--fps", type=int, default=10)
    s.add_argument("--scale", type=int, default=4)
    s.add_argument("--name", default="sprite")
    s.add_argument("-o", "--out", default="sprite_out")
    s.set_defaults(fn=cmd_slice)

    def common(s, pixel):
        s.add_argument("--pixel-size", type=int, default=pixel, help="enhancer block size (art pixel = N px)")
        s.add_argument("--colors", type=int, default=16)
        s.add_argument("--seed", type=int)
        s.add_argument("-o", "--out", default="pixel_out")

    s = sub.add_parser("gen", help="text -> pixel art")
    s.add_argument("prompt")
    s.add_argument("--engine", default="zimage", choices=["zimage", "qwen"])
    s.add_argument("--transparent", action="store_true")
    s.add_argument("--bg", help="force a solid background colour word (green, magenta, white...)")
    s.add_argument("--no-style", dest="style", action="store_false")
    s.add_argument("--lora", type=float, default=0.8)
    s.add_argument("--width", type=int, default=1024)
    s.add_argument("--height", type=int, default=1024)
    s.add_argument("--pose", help="OpenPose image the figure must follow (Z-Image ControlNet); the same pose "
                                  "for a whole set keeps every image framed alike (e.g. a bust for portraits)")
    s.add_argument("--control", type=float, default=0.9, help="ControlNet strength for --pose")
    common(s, 8)
    s.set_defaults(fn=cmd_gen)

    s = sub.add_parser("edit", help="image + instruction -> pixel art")
    s.add_argument("image")
    s.add_argument("prompt")
    s.add_argument("--transparent", action="store_true")
    s.add_argument("--resolution", type=int, default=1024)
    common(s, 4)
    s.set_defaults(fn=cmd_edit)

    s = sub.add_parser("sprite", help="character + action -> animated sprite sheet")
    s.add_argument("character", nargs="?")
    s.add_argument("--character-prompt")
    s.add_argument("--action", default="walk", choices=list(ACTIONS))
    s.add_argument("--view", default="front", help="one or more views, comma-separated (one generation each)")
    s.add_argument("--frames", type=int)
    s.add_argument("--cols", type=int)
    s.add_argument("--rows", type=int)
    s.add_argument("--cell", type=int, default=256)
    s.add_argument("--build", default="normal", choices=list(BUILDS))
    s.add_argument("--tilt", type=float, default=0.0)
    s.add_argument("--poses", help="use this pose sheet instead of generating one (needs --frames/--cols/--rows)")
    s.add_argument("--motion", help="override the motion words in the prompt")
    s.add_argument("--extra", help="extra prompt text (e.g. 'holding a pistol in the right hand')")
    s.add_argument("--bg", default="green")
    s.add_argument("--art-pixel", default="auto", help="art pixel size in the sheet (auto)")
    s.add_argument("--anchor", choices=["bottom", "center", "cell"])
    s.add_argument("--tol", type=float, default=48.0)
    s.add_argument("--fps", type=int, default=10)
    s.add_argument("--scale", type=int, default=4)
    common(s, 1)
    s.set_defaults(fn=cmd_sprite)

    s = sub.add_parser("extract", help="image / video -> OpenPose sheet with SDPose")
    s.add_argument("input")
    s.add_argument("--frames", type=int, default=8)
    s.add_argument("--cols", type=int)
    s.add_argument("--frames-from", action="store_true", help="treat input as a video even without extension")
    s.add_argument("-o", "--out", default="pose_extract")
    s.set_defaults(fn=cmd_extract)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
