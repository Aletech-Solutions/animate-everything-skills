#!/usr/bin/env python3
"""Swap a person in MANY shots of an edited video (trailer, music video, film scene) and put them back.

  find      -> facekit.py find  (every shot where the person appears; check the --sheet by eye)
  run       SOURCE SHOTS.tsv --char NEW.png --old OLD.png --out DIR
            per shot: cut it (no cuts inside!), pad <2.5 s shots fwd+rev+fwd, swap_long.py, trim back,
            score the face (facekit), reroll the seed if the old face survived, keep the best take.
  assemble  SOURCE SHOTS.tsv --out DIR --video RESULT.mp4
            overlay every DIR/ID/final.mp4 over its full original span, restore letterbox bars, original audio.

SHOTS.tsv: id <TAB> start <TAB> end <TAB> who   (who = swap_long --who text; describe position/clothes,
           and for solo shots say "he is alone in the shot, do not add anyone" or H3 may invent a partner)

Run with: uv run --with opencv-python --with numpy python swap_shots.py ...
"""
import argparse, glob, json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import facekit

SWAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "swap_long.py")
PAD_BELOW = 2.5  # seconds; H3 swap fails (keeps the old face) on short clips (a 2.0 s close-up failed on 3 seeds)


def sh(*cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def duration(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))


def read_shots(path):
    out = []
    for line in open(path):
        if not line.strip() or line.startswith("#"): continue
        p = line.rstrip("\n").split("\t")
        out.append((p[0], float(p[1]), float(p[2]), p[3] if len(p) > 3 else "the main person"))
    return out


def score(F, video, new, old, fps=4):
    sn, so = [], []
    for _, img in facekit.frames(video, fps):
        fs = F.embed_all(img)
        if not fs: continue
        e = max(fs, key=lambda x: max(float(x[0] @ old), float(x[0] @ new)))[0]
        sn.append(float(e @ new)); so.append(float(e @ old))
    if not sn: return dict(new=0.0, old=0.0, n=0, ok=True, verdict="NO-FACE")  # nothing to judge (tiny/dark faces)
    mn, mo = float(np.mean(sn)), float(np.mean(so))
    ok = not (mo >= 0.30 and mo > mn)
    return dict(new=mn, old=mo, n=len(sn), ok=ok, verdict="OK" if ok and mn >= 0.30 else ("WEAK" if ok else "FAIL"))


def cmd_run(a):
    F = facekit.Faces(); new = F.ref(a.char); old = F.ref(a.old)
    os.makedirs(a.out, exist_ok=True); report = os.path.join(a.out, "report.jsonl")
    shots = read_shots(a.shots)
    if a.only: shots = [s for s in shots if s[0] in a.only.split(",")]
    for sid, s, e, who in shots:
        d = os.path.join(a.out, sid); final = os.path.join(d, "final.mp4")
        if os.path.exists(final) and not a.recheck:
            print(f"skip {sid}"); continue
        if os.path.exists(final):
            sc = score(F, final, new, old)
            if sc["ok"]: print(f"keep {sid} {sc}"); continue
            print(f"recheck {sid} failed {sc} -> reroll")
        os.makedirs(d, exist_ok=True)
        clip = os.path.join(d, "clip.mp4"); dur = round(e - s - 0.09, 3)
        sh("ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{s + 0.045}", "-t", f"{dur}", "-i", a.source,
           "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-c:a", "aac", clip)
        src, padded = clip, dur < a.pad_below
        if padded:
            src = os.path.join(d, "clip_pad.mp4")
            sh("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", clip, "-filter_complex",
               "[0:v]split=3[a][b][c];[b]reverse[br];[a][br][c]concat=n=3:v=1:a=0[v];"
               "[0:a]asplit=3[x][y][z];[y]areverse[yr];[x][yr][z]concat=n=3:v=0:a=1[au]",
               "-map", "[v]", "-map", "[au]", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-c:a", "aac", src)
        best = None
        for seed in [int(x) for x in a.seeds.split(",")]:
            od = os.path.join(d, f"seed{seed}"); shutil.rmtree(od, ignore_errors=True)
            print(f"== {sid} {s:.3f}-{e:.3f} d={dur} padded={padded} seed={seed}", flush=True)
            r = subprocess.run(["python3", SWAP, src, a.char, "--who", who, "--seed", str(seed), "--mp", str(a.mp), "--out", od],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True)
            open(os.path.join(d, f"seed{seed}.log"), "w").write(r.stdout + r.stderr)
            outs = sorted(glob.glob(os.path.join(od, "*_srcaudio.mp4")))
            if not outs:
                print(f"   swap failed (see {d}/seed{seed}.log): {(r.stdout + r.stderr).strip().splitlines()[-1:]}"); continue
            take = os.path.join(od, "take.mp4")
            if padded:
                sh("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", outs[0], "-t", f"{duration(outs[0]) / 3}",
                   "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-an", take)
            else: shutil.copy(outs[0], take)
            sc = score(F, take, new, old); print(f"   {sc}", flush=True)
            if best is None or (sc["ok"], sc["new"] - sc["old"]) > (best[1]["ok"], best[1]["new"] - best[1]["old"]):
                best = (take, sc)
            if sc["ok"] and sc["verdict"] != "WEAK": break
        if best:
            shutil.copy(best[0], final)
            with open(report, "a") as f: f.write(json.dumps(dict(id=sid, start=s, end=e, take=best[0], **best[1])) + "\n")
            print(f"-> {sid} final {best[1]['verdict']}", flush=True)
    print("ALL DONE")


def letterbox(source):
    """Height of the black bars (top == bottom) from cropdetect on a few frames; 0 if none."""
    dur = duration(source); hs = []
    for t in np.linspace(dur * 0.1, dur * 0.9, 9):
        out = subprocess.run(["ffmpeg", "-nostdin", "-ss", f"{t:.2f}", "-i", source, "-frames:v", "3", "-vf", "cropdetect=24:2:0",
                              "-f", "null", "-"], capture_output=True, text=True).stderr
        for l in out.splitlines():
            if "crop=" in l: hs.append(int(l.split("crop=")[1].split(":")[3]))
    return int(np.median(hs)) if hs else 0


def cmd_assemble(a):
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                               "stream=width,height", "-of", "json", a.source]))["streams"][0]
    W, H = info["width"], info["height"]; bar = letterbox(a.source) if a.bars < 0 else a.bars
    inputs, fc, last, used = ["-i", a.source], [], "0:v", []
    for sid, s, e, _ in sorted(read_shots(a.shots), key=lambda x: x[1]):
        f = os.path.join(a.out, sid, "final.mp4")
        if not os.path.exists(f): print("missing", sid); continue
        e += 0.02; i = len(used) + 1; used.append(sid); inputs += ["-i", f]
        box = f",drawbox=0:0:{W}:{bar}:black:fill,drawbox=0:{H - bar}:{W}:{bar}:black:fill" if bar else ""
        # stretch by the VIDEO stream length: the take's audio runs ~0.13 s longer, and using the container duration
        # made every take end ~3 frames early so the original face flashed before each cut
        vs = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                                                 "stream=nb_read_packets,r_frame_rate", "-of", "json", f]))["streams"][0]
        n = int(vs["nb_read_packets"]); num, den = map(int, vs["r_frame_rate"].split("/"))
        k = min(a.drop_tail, max(n - 2, 0)); keep = (n - k) * den / num
        cut = f"trim=end_frame={n - k}," if k else ""
        fc.append(f"[{i}:v]{cut}scale={W}:{H},setsar=1{box},setpts=(PTS-STARTPTS)*{(e - s) / keep:.5f}+{s}/TB[s{i}]")
        fc.append(f"[{last}][s{i}]overlay=eof_action=pass:enable='between(t,{s},{e})'[v{i}]"); last = f"v{i}"
    sh("ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "0:a?",
       "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", a.video)
    print(f"wrote {a.video}: {len(used)} shots {used}, letterbox {bar}px")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("source"); r.add_argument("shots"); r.add_argument("--char", required=True)
    r.add_argument("--old", required=True, help="a frame/photo of the person being replaced (for the face check)")
    r.add_argument("--out", required=True); r.add_argument("--seeds", default="42,7,1234"); r.add_argument("--mp", default="0.9")
    r.add_argument("--pad-below", type=float, default=PAD_BELOW); r.add_argument("--only", help="comma list of shot ids"); r.add_argument("--recheck", action="store_true",
                   help="score existing finals too and reroll the failed ones")
    s = sp.add_parser("assemble"); s.add_argument("source"); s.add_argument("shots"); s.add_argument("--out", required=True)
    s.add_argument("--video", required=True); s.add_argument("--bars", type=int, default=-1, help="letterbox px, -1 = detect")
    s.add_argument("--drop-tail", type=int, default=0, help="frames cut from the end of every take (if a take drifts back to the old face at the end)")
    a = ap.parse_args(); {"run": cmd_run, "assemble": cmd_assemble}[a.cmd](a)


if __name__ == "__main__":
    main()
