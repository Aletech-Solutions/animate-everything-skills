#!/usr/bin/env python3
"""Long character swap: put a character into a source clip of any length (up to 45 s).

The source is cut into ~5 s windows (core `Video Slice`), each window becomes one
MiniMaxH3-Easy Context Segment that swaps the character in with the Character
Swap v1.5 LoRA, and Motion Context carries the previous segment into the next so
the joins stay continuous. The source soundtrack is muxed back onto the result.

    swap_long.py SOURCE.mp4 CHARACTER.png [--irl] [--who "the dancer in the white hoodie"]
                 [--start 0] [--seconds 30] [--segment 5] [--mp 0.9] [--seed N] [--out DIR] [--dry-run]

--irl turns an anime/cartoon/game character into a photoreal live-action person first
(Qwen-Image 2.1 edit) and asks H3 for photoreal output: the "characters in real life" look.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = Path.home() / ".agents/skills/minimax-h3-video/workflows"
COMFY = Path.home() / ".agents/bin/comfy.py"
QWEN_EDIT = Path.home() / ".agents/skills/qwen-image/workflows/edit.api.json"
MAX_SEGMENTS = 9  # Context Segments takes at most 9 reference videos

IRL_EDIT = (
    "Turn this character into a real person photographed in real life: a photorealistic live-action "
    "adaptation, as if a well-cast actor wore a perfectly tailored costume. Keep the exact same hairstyle and "
    "hair colour, eye colour, face shape, expression, outfit, colours, accessories and pose. Real skin texture "
    "with pores, real fabric, natural studio lighting, 85mm photo, plain light grey background, full body. "
    "No drawing, no anime, no cel shading, no 3D render look."
)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    return float(info["format"]["duration"]), v["width"], v["height"], has_audio


def comfy(*args):
    p = subprocess.run([sys.executable, str(COMFY), *map(str, args)], capture_output=True, text=True)
    sys.stdout.write(p.stdout[-1500:])
    if p.returncode:
        sys.stderr.write(p.stderr[-3000:])
        sys.exit(f"comfy.py failed ({p.returncode})")
    return p.stdout


def outputs(stdout):
    start = stdout.find("{")
    try:
        return json.loads(stdout[start:])["outputs"]
    except (ValueError, KeyError):
        return []


def segment_plan(total, seg):
    """Visible frames per segment: H3's 17k+5 first, then 17k (Motion Context adds its own head)."""
    first = max(5, round((seg * 24 - 5) / 17) * 17 + 5)
    rest = max(17, round(seg * 24 / 17) * 17)
    frames, t = [], 0
    while t < total * 24 - 12 and len(frames) < MAX_SEGMENTS:
        n = first if not frames else rest
        left = total * 24 - t
        if frames and left < n:  # last segment: shrink to what is left, on the 17-frame grid
            n = max(17, round(left / 17) * 17)
        frames.append(n)
        t += n
    return frames


def aspect_name(w, h):
    r = w / h
    names = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:3": 4 / 3, "3:4": 3 / 4, "3:2": 1.5, "2:3": 2 / 3}
    return min(names, key=lambda k: abs(names[k] - r))


def build(frames, src_name, char_name, who, irl, start, mp, aspect, seed):
    g = json.loads((W / "r2v_gguf_turbo.api.json").read_text())
    keep = {"1", "2", "4", "5", "6", "21"}
    g = {k: v for k, v in g.items() if k in keep}

    def node(cls, title, **inputs):
        return {"class_type": cls, "inputs": inputs, "_meta": {"title": title}}

    g["30"] = node("LoraLoaderModelOnly", "Swap LoRA", model=["2", 0],
                   lora_name="H3/H3_Character_Swap_v1.5.safetensors", strength_model=1.0)
    g["80"] = node("MiniMaxH3EasyModelAdapter", "H3 Bundle", text_encoder=["4", 0], video_vae=["5", 0],
                   audio_vae=["6", 0], ref2va_model=["30", 0])
    g["11"] = node("LoadImage", "Character", image=char_name)
    g["13"] = node("LoadVideo", "Source", file=src_name)
    look = ("photorealistic live-action footage, a real person, real skin and fabric" if irl
            else "the reference character's own art style")
    media = {"media_1": ["11", 0], "media_type_1": "image"}
    blocks, t = [], start
    for k, n in enumerate(frames, start=1):
        sid = str(100 + k)
        g[sid] = node("Video Slice", f"Source {k}", video=["13", 0], start_time=round(t, 4),
                      duration=round(n / 24, 4), strict_duration=False)
        media[f"media_{k + 1}"] = [sid, 0]
        media[f"media_type_{k + 1}"] = "video"
        t += n / 24
        blocks.append(
            f"Replace only {who} in <Video {k}> with the character in <Picture 1>. Keep the character's face, "
            f"hair, outfit and colours from <Picture 1>, rendered as {look}. Follow the performance in <Video {k}> "
            "exactly: pose, gaze, expression, lip movement, timing and every movement. Preserve the source "
            "video's camera, framing, background, lighting, objects and any other people.")
    w, h = {"16:9": (1280, 720), "9:16": (720, 1280)}.get(aspect, (1024, 1024))
    g["81"] = node("MiniMaxH3EasyContextSegments", "Context Segments", h3_bundle=["80", 0],
                   mode="context_segments", audio_mode="generated", prompt="\n---\n".join(blocks),
                   resolution={0.9: "720P", 0.4: "480P", 1.0: "768P"}.get(mp, "720P"), aspect_ratio=aspect,
                   width=w, height=h, seconds=float(sum(frames) / 24),
                   segment_seconds=",".join(f"{n / 24:.3f}" for n in frames), context_length=22,
                   continuity_mode="latent_guide", advanced=True, fps=24.0, keyframe_role="first",
                   ref_image_size="match", reference_mention_mode="index", prompt_optimizer_settings=False,
                   prompt_optimizer_scene_guide="none", context_prompt_optimizer_mode="whole_sequence",
                   context_prompt_optimizer_concurrency=3, **media)
    g["22"] = node("BasicScheduler", "Scheduler", model=["81", 0], scheduler="simple", steps=8, denoise=1.0)
    g["82"] = node("MiniMaxH3EasySegmentRender", "Segment Render", h3_context=["81", 1], model=["81", 0],
                   sampler=["21", 0], sigmas=["22", 0], seed=seed, segment_seeds="default")
    g["83"] = node("MiniMaxH3EasySegmentDecode", "Segment Decode", segments=["82", 0])
    g["28"] = node("SaveVideo", "Save", video=["83", 0], filename_prefix="video/MiniMax_H3_swap_long",
                   format="auto", codec="auto", **{"format.codec": "auto"})
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("character")
    ap.add_argument("--irl", action="store_true", help="photoreal live-action version of the character")
    ap.add_argument("--who", default="the main person", help="which person in the source to replace")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--seconds", type=float, help="how much of the source to use (default: all, max 45)")
    ap.add_argument("--segment", type=float, default=5.0, help="seconds per segment (2-15, default 5)")
    ap.add_argument("--mp", type=float, default=0.9, choices=[0.4, 0.9, 1.0])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="./swap_long")
    ap.add_argument("--no-source-audio", action="store_true", help="keep H3's generated audio instead")
    ap.add_argument("--dry-run", action="store_true", help="write the workflow, don't run")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dur, vw, vh, has_audio = probe(a.source)
    total = min(a.seconds or dur - a.start, dur - a.start, MAX_SEGMENTS * a.segment)
    frames = segment_plan(total, a.segment)
    aspect = aspect_name(vw, vh)
    print(f"source {dur:.1f}s {vw}x{vh} ({aspect}); using {sum(frames) / 24:.1f}s from {a.start}s "
          f"in {len(frames)} segments {frames}")

    char = Path(a.character)
    if a.irl:
        print("making the live-action version of the character (Qwen-Image edit)...")
        so = comfy("run", QWEN_EDIT, "--set", f"Load Image.image=@{char}", "--set", "Prompt.resolution=0",
                   "--set", f"Prompt.prompt={IRL_EDIT}", "--set", f"Sampler.seed={a.seed}",
                   "--out", out / "irl", "--timeout", 900)
        pngs = [p for p in outputs(so) if p.endswith(".png")] or sorted(map(str, (out / "irl").glob("*.png")))
        char = Path(pngs[0])
        print("live-action reference:", char)

    if a.dry_run:
        wf = build(frames, "source.mp4", "character.png", a.who, a.irl, a.start, a.mp, aspect, a.seed)
        (out / "swap_long.api.json").write_text(json.dumps(wf, indent=1))
        print("wrote", out / "swap_long.api.json")
        return
    # The source frames ride through every step as reference tokens: at full 720p they ran out of VRAM
    # (2026-10-22), so the reference copy is cut down to ~0.4 MP; the output size is set separately.
    scale = (0.4e6 / (vw * vh)) ** 0.5
    ref = out / "source_ref.mp4"
    if scale < 1:
        rw, rh = int(vw * scale) // 16 * 16, int(vh * scale) // 16 * 16
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.source, "-vf", f"scale={rw}:{rh}",
                        "-c:v", "libx264", "-crf", "16", "-c:a", "copy", str(ref)], check=True)
    else:
        ref = Path(a.source)
    comfy("free")  # Qwen (--irl) or a previous job must not share the GPU with H3
    wf = build(frames, "source.mp4", "character.png", a.who, a.irl, a.start, a.mp, aspect, a.seed)
    wf_path = out / "swap_long.api.json"
    wf_path.write_text(json.dumps(wf, indent=1))
    # comfy.py uploads @files and points the titled loaders at them
    so = comfy("run", wf_path, "--set", f"Source.file=@{ref}", "--set", f"Character.image=@{char}",
               "--out", out, "--timeout", 3600 * 4)
    # the outputs also list the uploaded source (LoadVideo preview); the render is the SaveVideo prefix
    vids = [p for p in outputs(so) if p.endswith(".mp4") and "MiniMax_H3_swap_long" in p]
    if not vids:
        sys.exit("no video came back; check the server log")
    result = Path(vids[0])
    if has_audio and not a.no_source_audio:
        final = out / (result.stem + "_srcaudio.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(result), "-ss", str(a.start), "-i",
                        a.source, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest",
                        str(final)], check=True)
        print("result (source audio):", final)
    print("result:", result)


if __name__ == "__main__":
    main()
