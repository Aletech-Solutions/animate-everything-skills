#!/usr/bin/env python3
"""Idea -> textured 3D character -> auto rig -> text-prompted animations, all on the user's own machines.

  full_character.py "a fox ranger with a green cloak" [--name FoxRanger]
        [--anim "waves its right hand"] [--anim "Attack=swings a sword down"] ...
        [--image concept.png | --mesh model.glb] [--gen pixal3d|trellis2|triposplat]
        [--style stylized|realistic] [--out DIR] [--reps 2] [--cfg 5] [--yaw auto|D] [--no-anim]

Stages (each skipped when its output already exists, so a rerun resumes):
  1 concept   Krea 2 full-body concept on ComfyUI           -> concept.png      (skip: --image / --mesh)
  2 3d        Pixal3D int8 (default) / TRELLIS.2 / TripoSplat -> raw.glb          (skip: --mesh)
  3 prep      weld, floaters, remesh if non-manifold, face +Z, 1.8 m  (GPU box) -> mesh.glb
  4 rig       UniRig skeleton + skin + merge                 (GPU box) -> rigged.glb
  5 names     Mixamo-style bone names from the skeleton      (GPU box) -> <Name>_rigged.glb
  6 unimate   joint labels + cond, then every clip in one model load  (GPU box)
  7 clips     loops cut from chained cyclic takes, one-shots trimmed; best take picked
  8 output    <Name>_animated.glb (all clips), MP4 per clip, rig/view sheets
No prompt given -> one Walk loop.
"""
import argparse, json, os, re, shutil, subprocess, sys, time

SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(SK, "scripts")
HOME = os.path.expanduser("~")
COMFY = os.path.join(HOME, ".agents/bin/comfy.py")
BLENDER = os.path.join(HOME, ".local/bin/blender")
UNIMATE = os.path.join(HOME, ".agents/skills/unimate-animate/scripts/unimate.sh")
MAKE_CLIP = os.path.join(HOME, ".agents/skills/unimate-animate/scripts/make_clip.py")
KREA = os.path.join(HOME, ".agents/skills/krea2/workflows/krea2_t2i.api.json")
TRIPO = os.path.join(HOME, ".agents/skills/triposplat-3d/workflows/image_to_3d.api.json")
PIXAL = os.path.join(SK, "workflows/pixal3d_trellis2.api.json")
BOX = os.environ.get("FULLCHAR_BOX", "oem@192.168.0.15")
BOX_PY = "~/miniconda3/envs/unirig/bin/python -u"
CHAR_FILL = 2.0   # RemeshMesh solid-mode fill for characters (template 20)

CYCLIC = re.compile(r"\b(walk|walks|run|runs|jog|jogs|trot|trots|gallop|gallops|fly|flies|flaps|swim|swims|"
                    r"idle|breath|breathes|march|marches|sneak|sneaks|crawl|crawls|hop|hops|dance|dances)\b", re.I)


def log(*a):
    print("[full-character]", *a, flush=True)


def sh(cmd, quiet=True, check=True, timeout=None):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        raise SystemExit(f"failed: {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
    if not quiet:
        print(r.stdout[-2000:])
    return r.stdout + r.stderr


def lines(out, tag):
    return [l for l in out.splitlines() if l.startswith(tag)]


def free_comfy_vram():
    import urllib.request
    url = os.environ.get("COMFY_URL", "http://192.168.0.15:8188").rstrip("/") + "/free"
    body = json.dumps({"unload_models": True, "free_memory": True}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=30)
        time.sleep(3)
    except Exception as e:
        log("   could not free ComfyUI VRAM:", e)


def comfy_run(workflow, sets, outdir, timeout=1800):
    args = [sys.executable, COMFY, "run", workflow, "--random-seed", "--out", outdir, "--timeout", str(timeout)]
    for s in sets:
        args += ["--set", s]
    out = sh(args, timeout=timeout + 120)
    res = json.loads(out[out.index("{"):out.rindex("}") + 1])
    if res.get("status") != "success" or not res.get("outputs"):
        raise SystemExit(f"ComfyUI run gave no output: {res}")
    return res["outputs"]


def caption(p):
    """UniMate wants short training-style captions: 'An object <verb>s ...'."""
    p = p.strip().rstrip(".")
    if not p.lower().startswith(("an object", "a object")):
        p = "An object " + p[0].lower() + p[1:]
    return p + "."


def clip_name(p):
    words = re.findall(r"[A-Za-z]+", p.lower())
    skip = {"an", "object", "a", "the", "its", "it", "and", "then", "up", "forward", "down", "in", "place", "with"}
    w = next((x for x in words if x not in skip), "clip")
    w = re.sub(r"(ies)$", "y", w) if w.endswith("ies") else re.sub(r"(es|s)$", "", w) if len(w) > 4 else w
    return w.capitalize()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("idea", nargs="?", default="")
    ap.add_argument("--name")
    ap.add_argument("--anim", action="append", default=[], help='prompt, or "Name=prompt"; repeat')
    ap.add_argument("--image")
    ap.add_argument("--mesh")
    ap.add_argument("--gen", default="pixal3d", choices=["pixal3d", "trellis2", "triposplat"])
    ap.add_argument("--style", default="stylized", choices=["stylized", "realistic"])
    ap.add_argument("--out")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--cfg", type=float, default=5)
    ap.add_argument("--yaw", help="prep facing: auto, or degrees (default 0 for pixal3d/trellis2, auto otherwise)")
    ap.add_argument("--no-anim", action="store_true")
    a = ap.parse_args()
    if not (a.idea or a.image or a.mesh):
        ap.error("give an idea, --image or --mesh")

    name = a.name or "".join(w.capitalize() for w in re.findall(r"[A-Za-z0-9]+", a.idea)[:3]) or "Character"
    out = os.path.abspath(a.out or os.path.join(os.getcwd(), "full-character-out", name))
    os.makedirs(out, exist_ok=True)
    P = lambda *x: os.path.join(out, *x)
    t0 = time.time()

    # 1 concept
    concept = a.image and os.path.abspath(a.image)
    if not a.mesh and not concept:
        concept = P("concept.png")
        if not os.path.exists(concept):
            look = ("stylized 3D game character render, clean shapes, soft even lighting" if a.style == "stylized"
                    else "realistic 3D character render, detailed materials, soft even studio lighting")
            prompt = (f"full body 3D character of {a.idea}, standing straight facing the viewer, arms held slightly away "
                      f"from the body, legs slightly apart, whole body visible from head to feet, centered, plain light "
                      f"grey studio background, {look}")
            log("1 concept (Krea 2):", prompt)
            o = comfy_run(KREA, [f"Prompt.text={prompt}"], P("concept_raw"), 600)
            shutil.copy(os.path.abspath(o[0]), concept)
        log("1 concept:", concept)

    # 2 3d
    raw = a.mesh and os.path.abspath(a.mesh)
    if not raw:
        raw = P("raw.glb")
        if not os.path.exists(raw):
            log(f"2 3d ({a.gen})")
            if a.gen == "triposplat":
                o = comfy_run(TRIPO, [f"Load Image.image=@{concept}"], P("gen"))
                o = [x for x in o if x.endswith(".glb")]
            else:
                # characters are closed bodies: cap big openings too (fill 20 only closes cracks; Pixal3D once left the
                # whole back of a frog-samurai skull open). Lower fill = larger openings get a lid.
                wf = json.load(open(PIXAL))
                wf["241"]["inputs"]["sign_mode.fill"] = CHAR_FILL
                os.makedirs(P("gen"), exist_ok=True)
                char_wf = P("gen/pixal3d_trellis2_char.api.json")
                json.dump(wf, open(char_wf, "w"))
                o = comfy_run(char_wf, [f"Load Image.image=@{concept}",
                                      f"Boolean (Switch to Trellis2).value={'true' if a.gen == 'trellis2' else 'false'}"],
                              P("gen"))
            shutil.copy(os.path.abspath(o[0]), raw)
        log("2 3d:", raw)

    # 3-5 on the GPU box
    rigged = P(f"{name}_rigged.glb")
    if not os.path.exists(rigged):
        bd = f"~/fullchar/{name}"
        sh(["ssh", BOX, f"mkdir -p {bd}"])
        sh(["scp", "-q", raw, f"{BOX}:fullchar/{name}/raw.glb"])
        sh(["scp", "-q", os.path.join(S, "prep_mesh.py"), os.path.join(S, "name_bones.py"), f"{BOX}:fullchar/"])
        faces = 40000 if a.gen == "triposplat" and not a.mesh else 50000
        # Pixal3D / TRELLIS.2 always face glTF +Z; the toe/snout guess is only for TripoSplat and user meshes
        # (chunky boots fooled it once and turned a robot knight backwards)
        yaw = a.yaw if a.yaw is not None else ("auto" if a.mesh or a.gen == "triposplat" else "0")
        log(f"3 prep (box), yaw {yaw}")
        o = sh(["ssh", BOX, f"cd ~/fullchar && {BOX_PY} prep_mesh.py -- $HOME/fullchar/{name}/raw.glb "
                            f"$HOME/fullchar/{name}/mesh.glb --faces {faces} --yaw {yaw}"])
        for l in lines(o, "FACING") + lines(o, "PREP"):
            log("   ", l)
        log("4 rig (UniRig, box)")
        free_comfy_vram()   # ComfyUI keeps Pixal3D/Krea resident (~13 GB) and UniRig then dies with CUDA OOM
        F = f"$HOME/fullchar/{name}"
        sh(["ssh", BOX, "source ~/miniconda3/etc/profile.d/conda.sh && conda activate unirig && cd ~/UniRig && "
                        f"rm -rf {F}/mesh {F}/skeleton {F}/skeleton.fbx {F}/skin.fbx && "
                        f"bash launch/inference/generate_skeleton.sh --input {F}/mesh.glb --output {F}/skeleton.fbx > {F}/skel.log 2>&1 && "
                        f"bash launch/inference/generate_skin.sh --input {F}/skeleton.fbx --output {F}/skin.fbx > {F}/skin.log 2>&1 && "
                        f"bash launch/inference/merge.sh --source {F}/skin.fbx --target {F}/mesh.glb --output {F}/rigged.glb > {F}/merge.log 2>&1 && "
                        f"test -s {F}/rigged.glb"], timeout=1800)
        log("5 bone names (box)")
        o = sh(["ssh", BOX, f"cd ~/fullchar && {BOX_PY} name_bones.py -- {F}/rigged.glb {F}/named.glb --map {F}/bone_map.json"])
        for l in lines(o, "SUMMARY"):
            log("   ", l)
        sh(["scp", "-q", f"{BOX}:fullchar/{name}/named.glb", rigged])
        sh(["scp", "-q", f"{BOX}:fullchar/{name}/bone_map.json", P("bone_map.json")])
        sh([BLENDER, "-b", "-P", os.path.join(S, "render_views.py"), "--", rigged, P("views.png")])
        sh([BLENDER, "-b", "-P", os.path.join(S, "render_views.py"), "--", rigged, P("rig.png"), "--bones"])
    log("5 rigged:", rigged, "| check", P("views.png"), P("rig.png"))
    if a.no_anim:
        log(f"done in {time.time() - t0:.0f}s")
        return

    # 6 unimate: prep (labels), fix accessory labels, build, animate everything in one load
    U = P("unimate")
    clips = {}
    for spec in a.anim or ["Walk=walks forward"]:
        n, p = spec.split("=", 1) if "=" in spec and not spec.lower().startswith("an object") else (None, spec)
        p = caption(p)
        n = n or clip_name(p)
        clips[n] = p
    chains = {}
    for n, p in clips.items():
        chains[n] = [p] * 4 if CYCLIC.search(p) else ["An object stands still.", p, "An object stands still."]
    take_dir = os.path.join(U, "animated")
    need = [n for n in clips if not os.path.exists(P(f"{n}.glb"))]
    if need:
        if not os.path.exists(os.path.join(U, "built.ok")):
            shutil.copy(rigged, P(f"{name}.glb"))
            log("6 unimate prep (joint labels)")
            sh([UNIMATE, "prep", P(f"{name}.glb"), "--out", U], timeout=1800)
            ann = os.path.join(U, "annotation.json")
            j = json.load(open(ann))
            kids = {x["parent"] for x in j["joints"]}
            for x in j["joints"]:
                m = re.match(r"(Cape|Tail)(Left|Right)?\d*$", x["raw"])
                if m:
                    x["label"] = (f"{m.group(2)} " if m.group(2) else "") + m.group(1) + ("" if x["raw"] in kids else " End")
                    x["check"] = False
            json.dump(j, open(ann, "w"), indent=1)
            flagged = [x["raw"] for x in j["joints"] if x.get("check")]
            if flagged:
                log("    still flagged (check annotation_preview.png):", flagged)
            sh([UNIMATE, "build", name, "--annotation", ann, "--out", U], timeout=900)
            open(os.path.join(U, "built.ok"), "w").write("ok")
        cj = P("chains.json")
        json.dump({n: chains[n] for n in need}, open(cj, "w"), indent=1)
        log(f"6 unimate animate {need} x{a.reps} takes (cfg {a.cfg})")
        sh([UNIMATE, "animate", name, "--chains", cj, "--reps", str(a.reps), "--cfg", str(a.cfg), "--out", U], timeout=3600)

        # 7 cut and pick
        for n in need:
            cyc = CYCLIC.search(clips[n])
            cands = []
            for r in range(a.reps):
                take = os.path.join(take_dir, f"{name}-{n}-rep_{r}-0.glb")
                if not os.path.exists(take):
                    continue
                cut = P("takes", f"{n}_r{r}.glb")
                os.makedirs(P("takes"), exist_ok=True)
                mode = ["loop", "--min", "30", "--max", "80"] if cyc else ["trim"]
                o = sh([BLENDER, "-b", "-P", MAKE_CLIP, "--", take, cut] + mode + ["--name", n], check=False)
                if not os.path.exists(cut):
                    continue
                if cyc:
                    m = re.search(r"ratio ([\d.]+)", o)
                    score = -float(m.group(1)) if m else -99
                else:
                    o = sh([BLENDER, "-b", "-P", os.path.join(S, "clip_stats.py"), "--", cut])
                    score = float(lines(o, "STATS")[0].split()[-1])
                cands.append((score, cut))
                log(f"7 {n} take {r}: {'seam ratio ' + str(-score) if cyc else 'motion ' + str(score)}")
            if not cands:
                log(f"7 {n}: no usable take")
                continue
            best = max(cands)[1]
            shutil.copy(best, P(f"{n}.glb"))
            log(f"7 {n}: picked {os.path.basename(best)}")

    # 8 combine + render
    have = [n for n in clips if os.path.exists(P(f"{n}.glb"))]
    final = P(f"{name}_animated.glb")
    sh([BLENDER, "-b", "-P", os.path.join(S, "combine_clips.py"), "--", final] + [f"{n}={P(n + '.glb')}" for n in have])
    for n in have:
        sh([BLENDER, "-b", "-P", os.path.join(S, "render_views.py"), "--", P(f"{n}.glb"), P(f"{n}.mp4"),
            "--video", "--size", "480", "--loops", "3" if CYCLIC.search(clips[n]) else "1"], timeout=1800)
    log(f"done in {time.time() - t0:.0f}s ->", final)
    for n in have:
        log(f"    {n}: {clips[n]} -> {P(n + '.mp4')}")


if __name__ == "__main__":
    main()
