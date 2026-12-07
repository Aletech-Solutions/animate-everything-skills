#!/usr/bin/env python3
"""Face tools for character swaps (OpenCV YuNet detector + SFace recognizer, CPU, no GPU needed).

  find   VIDEO --ref FACE.png [--ref ...]   every shot where that person appears -> TSV (start end score)
  score  VIDEO --ref NEW.png --other OLD.png did the swap take? per-clip similarity to new vs old face
  grab   VIDEO --at SECONDS --out face.png  save one frame (to use as a --ref of who to find)

Run with: uv run --with opencv-python --with numpy python facekit.py ...
SFace cosine >= ~0.36 means same person (OpenCV's threshold); dark/profile shots score lower, so `find`
defaults to 0.30 and also reports the best score per shot so borderline ones can be eyeballed.
"""
import argparse, json, os, subprocess, sys
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "models")
DET = os.path.join(MODELS, "face_detection_yunet_2023mar.onnx")
REC = os.path.join(MODELS, "face_recognition_sface_2021dec.onnx")


class Faces:
    def __init__(self, det_w=1280):
        self.det_w = det_w
        self.det = cv2.FaceDetectorYN.create(DET, "", (320, 320), 0.6, 0.3, 5000)
        self.rec = cv2.FaceRecognizerSF.create(REC, "")

    def embed_all(self, img):
        """[(embedding, box, det_score)] for every face in a BGR image."""
        s = self.det_w / img.shape[1] if img.shape[1] > self.det_w else 1.0
        small = cv2.resize(img, None, fx=s, fy=s) if s != 1.0 else img
        self.det.setInputSize((small.shape[1], small.shape[0]))
        _, faces = self.det.detect(small)
        out = []
        for f in (faces if faces is not None else []):
            f = f.copy(); f[:14] /= s  # back to full-res coords for a sharper crop
            crop = self.rec.alignCrop(img, f)
            e = self.rec.feature(crop).flatten(); e /= np.linalg.norm(e) + 1e-9
            out.append((e, f[:4].tolist(), float(f[14])))
        return out

    def ref(self, path):
        img = cv2.imread(path)
        if img is None: sys.exit(f"cannot read {path}")
        faces = self.embed_all(img)
        if not faces: sys.exit(f"no face found in {path}")
        return max(faces, key=lambda t: t[1][2] * t[1][3])[0]  # largest face


def frames(video, fps, start=None, dur=None, width=1920):
    """Yield (t, BGR frame) sampled at fps via ffmpeg (robust for webm, no seeking issues)."""
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                               "stream=width,height", "-of", "json", video]))["streams"][0]
    w = min(width, info["width"]); h = int(round(info["height"] * w / info["width"] / 2) * 2)
    cmd = ["ffmpeg", "-nostdin", "-v", "error"] + (["-ss", str(start)] if start else []) + ["-i", video] + \
          (["-t", str(dur)] if dur else []) + ["-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n, size = 0, w * h * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size: break
        yield (start or 0) + n / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        n += 1
    p.wait()


def cuts(video, thr=3.0):
    out = subprocess.run(["ffmpeg", "-nostdin", "-i", video, "-vf", f"scale=320:-2,scdet=threshold={thr}", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return sorted(float(l.split("lavfi.scd.time:")[1].split()[0]) for l in out.splitlines() if "lavfi.scd.time:" in l)


def cmd_find(a):
    F = Faces(); refs = [F.ref(r) for r in a.ref]
    hits, thumbs = [], {}  # (t, best sim); t -> thumbnail with the matched face boxed
    for t, img in frames(a.video, a.fps):
        best, box = -1.0, None
        for e, b, _ in F.embed_all(img):
            sim = max(float(e @ r) for r in refs)
            if sim > best: best, box = sim, b
        hits.append((t, best))
        if best >= a.thr and a.sheet:
            th = cv2.resize(img, (384, int(384 * img.shape[0] / img.shape[1])))
            k = 384 / img.shape[1]; x, y, w, h = [int(v * k) for v in box]
            cv2.rectangle(th, (x, y), (x + w, y + h), (0, 255, 255), 2); thumbs[t] = th
        if a.verbose and best >= a.thr: print(f"{t:8.2f} {best:.3f}", file=sys.stderr)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.video]))
    bounds = [0.0] + [c for c in cuts(a.video, a.cut_thr) if c > 0.05] + [dur]
    shots = []
    for s, e in zip(bounds, bounds[1:]):
        inside = [sim for t, sim in hits if s + a.edge <= t < e - a.edge] or [sim for t, sim in hits if s <= t < e]
        if not inside: continue
        n_hit = sum(sim >= a.thr for sim in inside)
        if n_hit and (n_hit / len(inside) >= a.min_frac or max(inside) >= a.strong):
            shots.append((s, e, max(inside), n_hit / len(inside)))
    # merge neighbours split by false cuts (flashes) when the gap is zero and both are hits
    merged = []
    for s, e, m, fr in shots:
        if merged and abs(merged[-1][1] - s) < 1e-3 and a.merge:
            ps, pe, pm, pf = merged[-1]; merged[-1] = (ps, e, max(pm, m), max(pf, fr))
        else: merged.append((s, e, m, fr))
    with open(a.out, "w") as f:
        for s, e, m, fr in merged: f.write(f"{s:.3f}\t{e:.3f}\t{m:.3f}\t{fr:.2f}\n")
    if a.sheet and merged:
        tiles = []
        for s0, e0, m, fr in merged:
            ts = [t for t, sim in hits if s0 <= t < e0 and t in thumbs]
            t = max(ts, key=lambda t: dict(hits)[t]) if ts else None
            th = thumbs[t].copy() if t is not None else np.zeros((160, 384, 3), np.uint8)
            cv2.rectangle(th, (0, 0), (384, 22), (0, 0, 0), -1)
            cv2.putText(th, f"{s0:.2f}-{e0:.2f} best {m:.2f} {fr:.0%}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            tiles.append(th)
        h = max(t.shape[0] for t in tiles); tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in tiles]
        while len(tiles) % 5: tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)]))
        print("sheet:", a.sheet)
    tot = sum(e - s for s, e, _, _ in merged)
    print(f"{len(merged)} shots, {tot:.1f} s -> {a.out}")
    for s, e, m, fr in merged: print(f"  {s:8.3f} {e:8.3f}  {e-s:5.2f}s  best {m:.3f}  frames {fr:.0%}")


def cmd_score(a):
    F = Faces(); new = F.ref(a.ref); old = F.ref(a.other) if a.other else None
    rows = []
    for v in a.video:
        sn, so = [], []
        for t, img in frames(v, a.fps):
            fs = F.embed_all(img)
            if not fs: continue
            if old is not None:  # the face most like the OLD person is the one that should have been swapped
                e = max(fs, key=lambda x: max(float(x[0] @ old), float(x[0] @ new)))[0]
                so.append(float(e @ old))
            else: e = max(fs, key=lambda x: float(x[0] @ new))[0]
            sn.append(float(e @ new))
        mn = float(np.mean(sn)) if sn else float("nan"); mo = float(np.mean(so)) if so else float("nan")
        if not sn: verdict = "NO-FACE"
        elif old is not None and mo >= a.thr and mo > mn: verdict = "FAIL (old face kept)"
        elif mn >= a.thr: verdict = "OK"
        else: verdict = "WEAK (check by eye)"
        rows.append((v, mn, mo, len(sn), verdict))
        print(f"{verdict:22s} new {mn:.3f}  old {mo:.3f}  faces {len(sn):3d}  {v}")
    if a.json: json.dump([dict(video=v, new=mn, old=mo, n=n, verdict=vd) for v, mn, mo, n, vd in rows], open(a.json, "w"), indent=1)


def cmd_grab(a):
    for t, img in frames(a.video, 1, start=a.at, dur=0.5):
        cv2.imwrite(a.out, img); print("wrote", a.out); return


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("find"); f.add_argument("video"); f.add_argument("--ref", action="append", required=True)
    f.add_argument("--fps", type=float, default=4); f.add_argument("--thr", type=float, default=0.30)
    f.add_argument("--strong", type=float, default=0.42, help="one frame this similar marks the shot even if most frames miss")
    f.add_argument("--min-frac", type=float, default=0.25, help="share of sampled frames that must match")
    f.add_argument("--cut-thr", type=float, default=3.0); f.add_argument("--merge", action="store_true", help="join touching hit shots (off: keeps exact cuts)")
    f.add_argument("--out", default="person_shots.tsv"); f.add_argument("--sheet", help="JPG: best matching frame per shot, face boxed, for a quick eyeball pass")
    f.add_argument("--edge", type=float, default=0.08, help="ignore samples this close to a cut (frame bleed across the cut)"); f.add_argument("-v", "--verbose", action="store_true")
    s = sp.add_parser("score"); s.add_argument("video", nargs="+"); s.add_argument("--ref", required=True)
    s.add_argument("--other"); s.add_argument("--fps", type=float, default=4); s.add_argument("--thr", type=float, default=0.30)
    s.add_argument("--json")
    g = sp.add_parser("grab"); g.add_argument("video"); g.add_argument("--at", type=float, required=True); g.add_argument("--out", required=True)
    a = ap.parse_args(); {"find": cmd_find, "score": cmd_score, "grab": cmd_grab}[a.cmd](a)


if __name__ == "__main__":
    main()
