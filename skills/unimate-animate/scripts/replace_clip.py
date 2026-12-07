"""Put a UniMate clip into a game GLB as one named animation, without re-exporting the game file.

  uv run --with numpy python3 replace_clip.py SRC.glb GAME.glb OUT.glb --clip Walk [--clips-json clips.json] [--root center|start|keep]

SRC.glb  a UniMate/make_clip.py GLB of the same rig (joint names match the game rig's).
GAME.glb the game character; only the animation named --clip is replaced (added if missing).
         Meshes, materials, other clips and node rests are byte-for-byte kept; the new
         keyframes are appended to the binary chunk.

Retarget: per joint, the source's world rotation relative to its own rest is applied to the
game joint's world rest (both rigs share the rest pose, only scale / canonical frame differ).
Root translation is scaled by the rest hip-height ratio. The motion is turned about the vertical
so the root's mean heading is straight ahead (--no-heading-fix keeps it). Joints the old clip animated but
the source lacks are held at their rest.

--root: where the clip stands, so switching clips never teleports the character. center (default for
cyclic clips: Walk, Run, Idle, Trot, Fly, Swim, ...) shifts the root so its MEAN horizontal position is
the rest pose (in place, sway and bob kept); start (default for one-shots) puts the FIRST frame at the
rest position and keeps the clip's own travel; keep copies the source position as is.

--clips-json updates frames, and for a looping walk/run the planted-foot ground speed
(speed_mps + travel), which the game uses to foot-lock the cycle.
"""
import argparse
import json
import struct

import numpy as np

# ---------- quaternions (x, y, z, w), glTF order ----------


def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], -1)


def qinv(q):
    return q * np.array([-1, -1, -1, 1.0])


def qrot(q, v):
    p = np.concatenate([v, np.zeros(v.shape[:-1] + (1,))], -1)
    return qmul(qmul(q, p), qinv(q))[..., :3]


# ---------- GLB io ----------


def read_glb(path):
    data = open(path, "rb").read()
    magic, _, _ = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, f"{path} is not a GLB"
    jlen, _ = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, _ = struct.unpack_from("<II", data, off)
    return gltf, bytearray(data[off + 8:off + 8 + blen])


def write_glb(path, gltf, binb):
    while len(binb) % 4:
        binb.append(0)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    gltf_len = 12 + 8 + len(js) + 8 + len(binb)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, gltf_len))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(binb), 0x004E4942) + bytes(binb))


NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def accessor(gltf, binb, i):
    a = gltf["accessors"][i]
    assert a["componentType"] == 5126, "only float accessors are supported"
    bv = gltf["bufferViews"][a["bufferView"]]
    n = NCOMP[a["type"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", 4 * n)
    raw = np.frombuffer(bytes(binb[start:start + stride * (a["count"] - 1) + 4 * n]), dtype=np.uint8)
    out = np.empty((a["count"], n), np.float32)
    for k in range(a["count"]):
        out[k] = np.frombuffer(raw[k * stride:k * stride + 4 * n].tobytes(), np.float32)
    return out


def add_accessor(gltf, binb, arr, typ):
    while len(binb) % 4:
        binb.append(0)
    arr = np.ascontiguousarray(arr, np.float32)
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(binb), "byteLength": arr.nbytes})
    binb.extend(arr.tobytes())
    acc = {"bufferView": len(gltf["bufferViews"]) - 1, "componentType": 5126,
           "count": len(arr), "type": typ}
    if typ == "SCALAR":
        acc["min"], acc["max"] = [float(arr.min())], [float(arr.max())]
    gltf["accessors"].append(acc)
    gltf["buffers"][0]["byteLength"] = len(binb)
    return len(gltf["accessors"]) - 1


# ---------- rig sampling ----------


def rest_trs(node):
    if "matrix" in node:
        raise SystemExit("matrix-form nodes are not supported")
    return (np.array(node.get("translation", [0, 0, 0]), float),
            np.array(node.get("rotation", [0, 0, 0, 1]), float),
            np.array(node.get("scale", [1, 1, 1]), float))


def parents(gltf):
    p = {}
    for i, n in enumerate(gltf["nodes"]):
        for c in n.get("children", []):
            p[c] = i
    return p


def sample_anim(gltf, binb, anim, times):
    """{(node, path): values at `times`} (linear / step sampling, slerp-free nlerp for rotations)."""
    out = {}
    for ch in anim["channels"]:
        s = anim["samplers"][ch["sampler"]]
        t = accessor(gltf, binb, s["input"])[:, 0]
        v = accessor(gltf, binb, s["output"]).astype(float)
        if s.get("interpolation") == "CUBICSPLINE":
            v = v[1::3]
        idx = np.clip(np.searchsorted(t, times, side="right") - 1, 0, len(t) - 1)
        nxt = np.minimum(idx + 1, len(t) - 1)
        span = np.where(t[nxt] > t[idx], t[nxt] - t[idx], 1)
        w = np.clip((times - t[idx]) / span, 0, 1)[:, None]
        if s.get("interpolation") == "STEP":
            w = w * 0
        a, b = v[idx], v[nxt]
        if ch["target"]["path"] == "rotation":
            b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
            r = a * (1 - w) + b * w
            r /= np.linalg.norm(r, axis=-1, keepdims=True)
        else:
            r = a * (1 - w) + b * w
        out[(ch["target"]["node"], ch["target"]["path"])] = r
    return out


def world(gltf, local, F):
    """World (rotation, position, uniform scale) per node, shape (F, ...), from local TRS
    {node: (t, r, s)} where each is (F, n)."""
    par = parents(gltf)
    W = {}

    def get(i):
        if i in W:
            return W[i]
        t, r, s = local[i]
        if i in par:
            pr, pp, ps = get(par[i])
            W[i] = (qmul(pr, r), pp + qrot(pr, t * ps), ps * s)
        else:
            W[i] = (r, t, s)
        return W[i]

    for i in range(len(gltf["nodes"])):
        get(i)
    return W


def local_trs(gltf, anim_vals, F):
    loc = {}
    for i, n in enumerate(gltf["nodes"]):
        t, r, s = rest_trs(n)
        loc[i] = (np.tile(t, (F, 1)), np.tile(r, (F, 1)), np.tile(s, (F, 1)))
        for k, path in enumerate(("translation", "rotation", "scale")):
            if (i, path) in anim_vals:
                lst = list(loc[i])
                lst[k] = anim_vals[(i, path)]
                loc[i] = tuple(lst)
    return loc


def joints(gltf):
    js = set()
    for s in gltf.get("skins", []):
        js.update(s["joints"])
    return js


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("game")
    ap.add_argument("out")
    ap.add_argument("--clip", default="Walk")
    ap.add_argument("--clips-json")
    ap.add_argument("--fps", type=float, default=24)
    ap.add_argument("--no-heading-fix", action="store_true", help="keep the source's facing drift")
    ap.add_argument("--root", choices=["center", "start", "keep"],
                    help="horizontal root placement (default: center for cyclic clips, start for one-shots)")
    args = ap.parse_args()
    cyclic = args.clip.lower().split("_")[0] in {"walk", "run", "idle", "trot", "gallop", "fly", "swim", "jog",
                                                   "march", "sneak", "crawl", "hover", "breathe"}
    root_mode = args.root or ("center" if cyclic else "start")

    sg, sb = read_glb(args.src)
    tg, tb = read_glb(args.game)
    sanim = sg["animations"][0]
    st = np.unique(np.concatenate([accessor(sg, sb, s["input"])[:, 0] for s in sanim["samplers"]]))
    F = int(round((st.max() - st.min()) * args.fps)) + 1
    times = st.min() + np.arange(F) / args.fps

    s_names = {n.get("name"): i for i, n in enumerate(sg["nodes"]) if i in joints(sg)}
    t_names = {n.get("name"): i for i, n in enumerate(tg["nodes"]) if i in joints(tg)}
    common = sorted(set(s_names) & set(t_names))
    missing = sorted(set(t_names) - set(s_names))
    if len(common) < 0.6 * len(t_names):
        raise SystemExit(f"only {len(common)}/{len(t_names)} joints match by name; not the same rig")

    # source: animated and rest worlds
    s_rest = world(sg, local_trs(sg, {}, 1), 1)
    s_anim = world(sg, local_trs(sg, sample_anim(sg, sb, sanim, times), F), F)
    t_rest_local = local_trs(tg, {}, 1)
    t_rest = world(tg, t_rest_local, 1)

    # root = common joint with no common-joint ancestor
    par_t = parents(tg)

    def anc(i, names_idx):
        while i in par_t:
            i = par_t[i]
            if i in names_idx:
                return i
        return None

    t_common_idx = {t_names[n] for n in common}
    roots = [n for n in common if anc(t_names[n], t_common_idx) is None]
    root = roots[0]
    ri_s, ri_t = s_names[root], t_names[root]
    k = t_rest[ri_t][1][0, 1] / max(s_rest[ri_s][1][0, 1], 1e-6)   # hip-height ratio (y up)

    # face straight ahead: undo the root's mean heading change (UniMate walks often drift / turn),
    # by rotating the whole motion about the vertical axis
    fwd = qrot(qmul(s_anim[ri_s][0], qinv(s_rest[ri_s][0])), np.array([[0, 0, 1.0]]))
    yaw = float(np.arctan2(fwd[:, 0].mean(), fwd[:, 2].mean()))
    if args.no_heading_fix:
        yaw = 0.0
    fix = np.array([[0, np.sin(-yaw / 2), 0, np.cos(-yaw / 2)]])

    # target worlds, top-down
    def depth(i):
        d = 0
        while i in par_t:
            i, d = par_t[i], d + 1
        return d

    order = sorted(t_common_idx, key=depth)
    root_shift = 0.0
    tw_rot = {}
    new_local = {}
    for ti in order:
        name = tg["nodes"][ti]["name"]
        si = s_names[name]
        delta = qmul(fix, qmul(s_anim[si][0], qinv(s_rest[si][0])))  # source world rotation vs rest
        gr = qmul(delta, t_rest[ti][0])                            # target world rotation
        tw_rot[ti] = gr
        p = par_t.get(ti)
        pr = tw_rot[p] if p in tw_rot else (t_rest[p][0] if p is not None else np.array([[0, 0, 0, 1.0]]))
        pr = np.broadcast_to(pr, gr.shape)
        lr = qmul(qinv(pr), gr)
        lr /= np.linalg.norm(lr, axis=-1, keepdims=True)
        # keep quaternion sign continuous
        for f in range(1, F):
            if (lr[f] * lr[f - 1]).sum() < 0:
                lr[f] = -lr[f]
        lt = np.tile(t_rest_local[ti][0][0], (F, 1))
        if ti == ri_t:
            dpos = qrot(np.broadcast_to(fix, (F, 4)), s_anim[si][1] - s_rest[si][1]) * k  # world displacement, scaled
            # horizontal placement (glTF y is up): loops cut mid-take sit metres away from the origin
            if root_mode != "keep":
                ref = dpos[:, [0, 2]].mean(0) if root_mode == "center" else dpos[0, [0, 2]]
                dpos[:, [0, 2]] -= ref
                root_shift = float(np.linalg.norm(ref))
            prw = t_rest[p][0] if p is not None else np.array([[0, 0, 0, 1.0]])
            psc = t_rest[p][2] if p is not None else np.ones((1, 3))
            lt = lt + qrot(np.broadcast_to(qinv(prw), (F, 4)), dpos) / psc
        new_local[ti] = (lt, lr)

    # replace / add the animation
    anims = tg.setdefault("animations", [])
    old = next((a for a in anims if a.get("name") == args.clip), None)
    old_targets = set()
    if old:
        old_targets = {(c["target"]["node"], c["target"]["path"]) for c in old["channels"]}
    t_in = add_accessor(tg, tb, times - times[0], "SCALAR")
    anim = {"name": args.clip, "channels": [], "samplers": []}

    def add(node, path, vals):
        o = add_accessor(tg, tb, vals, "VEC4" if path == "rotation" else "VEC3")
        anim["samplers"].append({"input": t_in, "output": o, "interpolation": "LINEAR"})
        anim["channels"].append({"sampler": len(anim["samplers"]) - 1, "target": {"node": node, "path": path}})

    for ti, (lt, lr) in new_local.items():
        add(ti, "rotation", lr)
        if ti == ri_t or (ti, "translation") in old_targets:
            add(ti, "translation", lt)
    for (node, path) in sorted(old_targets):
        if node in new_local and path in ("rotation", "translation"):
            continue
        t, r, s = rest_trs(tg["nodes"][node])
        add(node, path, np.tile({"translation": t, "rotation": r, "scale": s}[path], (F, 1)))
    if old:
        anims[anims.index(old)] = anim
    else:
        anims.append(anim)
    write_glb(args.out, tg, tb)

    # planted-foot speed in the game rig (for foot lock)
    new_vals = {}
    for ti, (lt, lr) in new_local.items():
        new_vals[(ti, "rotation")] = lr
        new_vals[(ti, "translation")] = lt
    tw = world(tg, local_trs(tg, new_vals, F), F)
    rest_h = {i: t_rest[i][1][0, 1] for i in t_common_idx}
    hmin, hmax = min(rest_h.values()), max(rest_h.values())
    feet = [i for i, h in rest_h.items() if h <= hmin + 0.08 * (hmax - hmin)]
    vs = []
    for i in feet:
        p = tw[i][1]
        lo = p[:, 1].min()
        for f in range(F - 1):
            if p[f, 1] < lo + 0.01 * (hmax - hmin) and p[f + 1, 1] < lo + 0.01 * (hmax - hmin):
                vs.append((p[f + 1] - p[f])[[0, 2]] * args.fps)
    v = np.median(np.array(vs), axis=0) if vs else np.zeros(2)
    speed = float(np.linalg.norm(v))
    print(f"{args.clip}: {F - 1} frames {(F - 1) / args.fps:.2f}s, {len(common)} joints retargeted, "
          f"{len(missing)} held at rest {missing}, root {root} scale {k:.3f}, heading fix {np.degrees(-yaw):+.0f} deg, "
          f"planted-foot speed {speed:.3f} m/s (feet: {[tg['nodes'][i]['name'] for i in feet]}), "
          f"root {root_mode} (moved {root_shift:.3f} m)")
    if args.clips_json:
        cj = json.load(open(args.clips_json))
        e = cj.setdefault(args.clip, {"fps": int(args.fps), "loop": True, "hit_frame": None, "prop": None, "ground": "feet"})
        e["frames"] = F - 1
        e["fps"] = int(args.fps)
        if "speed_mps" in e or args.clip in ("Walk", "Run"):
            e["speed_mps"] = round(speed, 3)
            # travel in the clips.json convention (Blender XY, forward = -Y = glTF +Z)
            # clips.json travel is Blender XY (= glTF x, -z) and opposite to the planted foot
            e["travel"] = ([round(float(-v[0] / speed), 3), round(float(v[1] / speed), 3)]
                           if speed else [0.0, -1.0])
        json.dump(cj, open(args.clips_json, "w"), indent=2)
        print(f"updated {args.clips_json}: {args.clip} = {json.dumps(e)}")


if __name__ == "__main__":
    main()
