#!/usr/bin/env python3
"""H3 reference scenes: shot.json -> Blender plates + camera-move video -> (stylize) -> H3 ref2va graph.

  h3scene.py build   shot.json [--draft] [--only stills|move|plan] [--depth]
  h3scene.py stylize shot.json [--plates wide,close] [--style-ref art.png] [--prompt "..."]
  h3scene.py h3      shot.json [--run] [--seconds 5] [--prompt prompt.txt]
  h3scene.py sheet   shot.json          # contact sheet of plates + move strip + plan

Everything lands next to shot.json in <dir>/out/.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
COMFY = os.path.expanduser("~/.agents/bin/comfy.py")
H3_WF = os.path.expanduser("~/.agents/skills/minimax-h3-video/workflows/r2v_gguf_turbo.api.json")
QWEN_EDIT = os.path.expanduser("~/.agents/skills/qwen-image/workflows/edit.api.json")
QWEN_EDIT2 = os.path.expanduser("~/.agents/skills/qwen-image/workflows/edit2.api.json")

STYLE_DEFAULT = ("Repaint Image 1 as a finished frame of a high-quality 2D anime series: clean line art, cel shading, "
                 "painted background, soft atmospheric light. Keep the exact composition, camera angle, perspective, "
                 "layout, object positions, silhouettes and time of day. Replace grey blockout shapes with believable "
                 "detailed architecture and props of the same size and position. Coloured mannequins become generic "
                 "people only if they are present; do not add any people, text, logos or watermarks.")


def load(shot_path):
    shot = json.load(open(shot_path))
    out = os.path.join(os.path.dirname(os.path.abspath(shot_path)), "out")
    os.makedirs(out, exist_ok=True)
    return shot, out


def blender_bin():
    return shutil.which("blender") or os.path.expanduser("~/.local/bin/blender")


def cmd_build(a):
    shot, out = load(a.shot)
    prev_path = os.path.join(out, "render_info.json")
    prev = json.load(open(prev_path)) if os.path.exists(prev_path) else None
    args = [blender_bin(), "-b", "--factory-startup", "--python", os.path.join(HERE, "blender_scene.py"), "--",
            os.path.abspath(a.shot), out]
    if a.draft:
        args.append("--draft")
    if a.only:
        args += ["--only", a.only]
    if a.depth:
        args.append("--depth")
    p = subprocess.run(args, capture_output=True, text=True)
    done = [l for l in p.stdout.splitlines() if l.startswith("H3SCENE_DONE")]
    if p.returncode != 0 or not done:
        sys.stdout.write(p.stdout[-4000:])
        sys.stderr.write(p.stderr[-4000:])
        sys.exit("blender failed (see output above)")
    for l in p.stdout.splitlines():
        if "Error" in l or "Traceback" in l or l.startswith("H3SCENE note"):
            print("  blender:", l)
    info = json.loads(done[-1].split(" ", 1)[1])
    if a.only and prev:
        # partial build: keep what the other stages rendered last time
        if a.only != "stills":
            info["stills"] = prev.get("stills", [])
        if a.only != "move":
            info["move"] = prev.get("move")
    if info.get("move"):
        mp4 = os.path.join(out, "move.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i",
                        os.path.join(info["move"]["dir"], "%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "16", "-r", "24", mp4], check=True)
        info["move"]["mp4"] = mp4
        print("move.mp4  {} frames = {:.2f} s @ 24 fps (H3 grid 17k+5)".format(info["move"]["frames"], info["move"]["seconds"]))
        if info["move"].get("depth_dir"):
            dmp4 = os.path.join(out, "move_depth.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i",
                            os.path.join(info["move"]["depth_dir"], "%04d.png"),
                            # stretch every frame to full black..white like a depth estimator, smoothed over 1 s
                            "-vf", "format=gray,normalize=blackpt=black:whitept=white:smoothing=24",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12", "-r", "24", dmp4], check=True)
            info["move"]["depth_mp4"] = dmp4
            print("depth     " + dmp4 + "  (ControlNet: r2v_gguf_turbo_control_raw, Control Video)")
    for s in info["stills"]:
        print("plate     " + s["path"])
    if os.path.exists(os.path.join(out, "plan.png")):
        print("plan      " + os.path.join(out, "plan.png"))
    print("canvas    {}x{} look={}".format(info["width"], info["height"], info["look"]))
    json.dump(info, open(os.path.join(out, "render_info.json"), "w"), indent=1)


def comfy_run(wf, sets, outdir, timeout=3600, seed=True):
    args = [sys.executable, COMFY, "run", wf, "--out", outdir, "--timeout", str(timeout)]
    for s in sets:
        args += ["--set", s]
    if seed:
        args.append("--random-seed")
    before = set(os.listdir(outdir)) if os.path.isdir(outdir) else set()
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stdout.write(p.stdout[-3000:])
        sys.stderr.write(p.stderr[-3000:])
        sys.exit("comfy run failed")
    new = sorted(set(os.listdir(outdir)) - before)
    return [os.path.join(outdir, n) for n in new]


def cmd_stylize(a):
    shot, out = load(a.shot)
    if a.style_ref:
        a.style_ref = os.path.abspath(os.path.expanduser(a.style_ref))
    elif shot.get("style_ref"):
        a.style_ref = os.path.join(os.path.dirname(os.path.abspath(a.shot)), os.path.expanduser(shot["style_ref"]))
    info = json.load(open(os.path.join(out, "render_info.json")))
    want = set(a.plates.split(",")) if a.plates else None
    sty = os.path.join(out, "styled")
    os.makedirs(sty, exist_ok=True)
    prompt = a.prompt or shot.get("style_prompt") or STYLE_DEFAULT
    key = blockout_key(shot)
    if key:
        prompt += " " + key
    style_ref = a.style_ref or shot.get("style_ref")
    for s in info["stills"]:
        if want and s["name"] not in want:
            continue
        tmp = os.path.join(sty, "_tmp")
        os.makedirs(tmp, exist_ok=True)
        if style_ref:
            ref = os.path.expanduser(style_ref)
            p = prompt + " Match the art style, palette and line quality of Image 2, but take nothing else from Image 2."
            files = comfy_run(QWEN_EDIT2, ["Load Image.image=@" + s["path"], "Load Image 2.image=@" + ref,
                                           "Prompt.prompt=" + p, "Prompt.resolution=1024"], tmp)
        else:
            files = comfy_run(QWEN_EDIT, ["Load Image.image=@" + s["path"], "Prompt.prompt=" + prompt,
                                          "Prompt.resolution=1024"], tmp)
        pngs = [f for f in files if f.endswith(".png")]
        if not pngs:
            sys.exit("no image came back for " + s["name"])
        dst = os.path.join(sty, s["name"] + ".png")
        shutil.move(pngs[0], dst)
        shutil.rmtree(tmp, ignore_errors=True)
        print("styled    " + dst)


def blockout_key(shot):
    """Tell the editor what each grey shape stands for (from set_desc and per-object desc)."""
    parts = []
    if shot.get("set_desc"):
        parts.append("The scene is " + shot["set_desc"].rstrip(".") + ".")
    seen = []
    for ob in shot.get("set", {}).get("objects", []):
        if ob.get("desc") and ob["desc"] not in seen:
            seen.append(ob["desc"])
    if seen:
        parts.append("The blockout shapes are placeholders, each one becomes the real thing at the same size and place: "
                     + "; ".join(seen) + ".")
    return " ".join(parts)


def snap(seconds):
    want = max(5, round(seconds * 24))
    down = ((want - 5) // 17) * 17 + 5
    return down + 17 if (down + 17 - want) < (want - down) else down


def cmd_h3(a):
    shot, out = load(a.shot)
    info = json.load(open(os.path.join(out, "render_info.json")))
    h3 = shot.get("h3", {})
    g = json.load(open(H3_WF))
    del g["11"]
    del g["12"]["inputs"]["ref_images.ref_image_0"]
    sets, ref_lines = [], []

    # images in order: character sheets first, then plates (styled if present)
    images = []
    for c in h3.get("character_refs", []):
        images.append((os.path.join(os.path.dirname(os.path.abspath(a.shot)), os.path.expanduser(c["image"])),
                       "<Subject {n}> is {who} from <Picture {p}> - fully_preserved: same face, hair, outfit, colours and proportions.",
                       c.get("who", c.get("name", "the character"))))
    for pl in h3.get("plates", [s["name"] for s in info["stills"] if s.get("empty")] or [info["stills"][0]["name"]] if info["stills"] else []):
        name = pl if isinstance(pl, str) else pl["name"]
        styled = os.path.join(out, "styled", name + ".png")
        raw = os.path.join(out, "plates", name + ".png")
        role = (pl.get("role") if isinstance(pl, dict) else None) or "environment"
        if role == "environment":
            line = "<Subject {n}> is the environment from <Picture {p}> - fully_preserved: same layout, architecture, props, colours and time of day; the camera may move away from this view."
        else:
            line = "<Picture {p}> is a composition reference for the opening of [Shot 1]: viewpoint, subject placement and framing; the coloured mannequins are placeholders for the characters above."
        images.append((styled if os.path.exists(styled) else raw, line, name))
    if len(images) > 9:
        sys.exit("H3 takes at most 9 reference images")
    subj = 0
    for i, (path, line, who) in enumerate(images):
        nid = str(100 + i)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": "ref.png"}, "_meta": {"title": "Ref Image {}".format(i + 1)}}
        g["12"]["inputs"]["ref_images.ref_image_{}".format(i)] = [nid, 0]
        sets.append("Ref Image {}.image=@{}".format(i + 1, path))
        if "<Subject" in line:
            subj += 1
        ref_lines.append(line.format(n=subj, p=i + 1, who=who))

    use_move = h3.get("use_move", True) and info.get("move")
    if use_move:
        g["13"] = {"class_type": "LoadVideo", "inputs": {"file": "ref_video_1.mp4"}, "_meta": {"title": "Ref Video 1"}}
        g["14"] = {"class_type": "H3PrepareRefVideo",
                   "inputs": {"video": ["13", 0], "start_seconds": 0.0, "max_seconds": 15.0, "megapixels": 0.4,
                              "include_audio": False, "max_frames": ["9", 1]},
                   "_meta": {"title": "Ref Video 1 Prep"}}
        g["12"]["inputs"]["ref_videos.ref_video_0"] = ["14", 0]
        sets.append("Ref Video 1.file=@" + info["move"]["mp4"])
        shown = info["move"].get("characters", [])
        ref_lines.append("<Video 1> (camera movement): partially_preserved - follow its camera path, speed and framing changes"
                         + (" and where the {} mannequin(s) stand and move".format(len(shown)) if shown else "")
                         + "; it is a grey 3D layout render, so take nothing of its look, colours or shapes.")
        if shown:
            print("note      move.mp4 shows {} mannequin(s) ({}): H3 renders one person per mannequin. "
                  "Use move.hide / move.empty for anyone not in this shot.".format(len(shown), ", ".join(shown)))

    seconds = a.seconds or h3.get("seconds") or (info["move"]["seconds"] if info.get("move") else 5)
    sets += ["Duration.value={}".format(seconds), "Size.aspect_ratio={}".format(h3.get("aspect_label", {
        "16:9": "16:9 (Widescreen)", "9:16": "9:16 (Portrait Widescreen)", "1:1": "1:1 (Square)",
        "4:3": "4:3 (Standard)", "3:4": "3:4 (Portrait Standard)", "21:9": "21:9 (Ultrawide)"}.get(shot.get("aspect", "16:9"), "16:9 (Widescreen)"))),
             "Size.megapixels={}".format(h3.get("megapixels", 0.4))]

    wf = os.path.join(out, "h3_run.api.json")
    json.dump(g, open(wf, "w"), indent=1, ensure_ascii=False)
    refs = "REFERENCES\n" + "\n".join(ref_lines) + "\n"
    open(os.path.join(out, "h3_references.txt"), "w").write(refs)
    prompt_file = a.prompt or h3.get("prompt_file")
    if prompt_file:
        prompt_file = os.path.join(os.path.dirname(os.path.abspath(a.shot)), os.path.expanduser(prompt_file))
    print(refs)
    print("graph     " + wf)
    print("frames    {} at 24 fps".format(snap(float(seconds))))
    cmd = [sys.executable, COMFY, "run", wf] + sum([["--set", s] for s in sets], [])
    if prompt_file:
        cmd += ["--set", "Prompt.value=" + open(prompt_file).read()]
    cmd += ["--random-seed", "--out", os.path.join(out, "h3"), "--timeout", "5400"]
    open(os.path.join(out, "h3_run.sh"), "w").write(
        "#!/bin/sh\n" + " ".join("'" + c.replace("'", "'\\''") + "'" for c in cmd) + "\n")
    os.chmod(os.path.join(out, "h3_run.sh"), 0o755)
    print("command   " + os.path.join(out, "h3_run.sh") + ("" if prompt_file else "   (no prompt yet: write one, then pass --prompt)"))
    if a.run:
        if not prompt_file:
            sys.exit("--run needs a prompt (--prompt file or h3.prompt_file)")
        os.makedirs(os.path.join(out, "h3"), exist_ok=True)
        sys.exit(subprocess.call(cmd))


def cmd_sheet(a):
    shot, out = load(a.shot)
    info = json.load(open(os.path.join(out, "render_info.json")))
    tiles = []
    for s in info["stills"]:
        styled = os.path.join(out, "styled", s["name"] + ".png")
        tiles.append(s["path"])
        if os.path.exists(styled):
            tiles.append(styled)
    if info.get("move"):
        d = info["move"]["dir"]
        fr = sorted(os.listdir(d))
        tiles += [os.path.join(d, fr[i]) for i in (0, len(fr) // 2, len(fr) - 1)]
    if os.path.exists(os.path.join(out, "plan.png")):
        tiles.append(os.path.join(out, "plan.png"))
    cols = 3
    inputs, filt = [], []
    for i, t in enumerate(tiles):
        inputs += ["-i", t]
        filt.append("[{}:v]scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2:color=white[t{}]".format(i, i))
    while len(tiles) % cols:
        tiles.append(None)
        filt.append("color=white:s=480x270:d=1[t{}]".format(len(tiles) - 1))
    layout = "|".join("{}_{}".format(480 * (i % cols), 270 * (i // cols)) for i in range(len(tiles)))
    filt.append("".join("[t{}]".format(i) for i in range(len(tiles))) + "xstack=inputs={}:layout={}[o]".format(len(tiles), layout))
    dst = os.path.join(out, "sheet.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(filt), "-map", "[o]",
                    "-frames:v", "1", dst], check=True)
    print("sheet     " + dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("shot")
    b.add_argument("--draft", action="store_true")
    b.add_argument("--only", choices=["stills", "move", "plan"])
    b.add_argument("--depth", action="store_true", help="also render move_depth.mp4 (near=white) for the H3 ControlNet")
    s = sp.add_parser("stylize")
    s.add_argument("shot")
    s.add_argument("--plates")
    s.add_argument("--style-ref")
    s.add_argument("--prompt")
    h = sp.add_parser("h3")
    h.add_argument("shot")
    h.add_argument("--run", action="store_true")
    h.add_argument("--seconds", type=float)
    h.add_argument("--prompt")
    c = sp.add_parser("sheet")
    c.add_argument("shot")
    a = ap.parse_args()
    {"build": cmd_build, "stylize": cmd_stylize, "h3": cmd_h3, "sheet": cmd_sheet}[a.cmd](a)


if __name__ == "__main__":
    main()
