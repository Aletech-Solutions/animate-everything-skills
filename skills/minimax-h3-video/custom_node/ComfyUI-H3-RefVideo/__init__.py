"""MiniMax H3 Prepare Reference Video.

Turns any VIDEO (any fps, VFR screen recordings, phone rotation, alpha, huge
resolution, no audio track) into exactly what MiniMaxH3ReferenceToVideo expects
for ref_videos.ref_video_N / ref_video_audios.ref_video_audio_N:

- frames resampled to 24 fps by presentation timestamp (up or down, VFR-safe)
- length clamped to 2-15 s (the model's range) and snapped to 17k+5 frames
- scaled (down only) to a target pixel area, sides multiple of 32
- RGB only, soundtrack trimmed to the same window (None if there is none)

Decoding goes straight through PyAV and resizes each frame as it is decoded,
so a long 1080p clip never sits in RAM as float32.
"""

import math

import av
import numpy as np
import torch

import comfy.utils

FPS = 24
MIN_FRAMES = 5
MAX_SECONDS = 15.0
AUDIO_RATE = 48000
GRID_SLACK = 17 / FPS  # decode one grid step past the window so the length can snap up


def _snap(want, limit):
    """17k+5 frame count (the H3 clip grid) nearest to want, never above limit. 0 if none fits."""
    if limit < MIN_FRAMES:
        return 0
    down = ((min(want, limit) - 5) // 17) * 17 + 5 if min(want, limit) >= MIN_FRAMES else MIN_FRAMES
    up = down + 17
    if up <= limit and abs(up - want) < abs(want - down):
        return up
    return down


def _probe_duration(src):
    if hasattr(src, "seek"):
        src.seek(0)
    with av.open(src) as container:
        if container.duration:
            return container.duration / 1e6
        vs = container.streams.video[0]
        return float(vs.duration * vs.time_base) if vs.duration else 0.0


def _target_size(w, h, megapixels):
    scale = min(1.0, math.sqrt(megapixels * 1e6 / (w * h)))
    tw = max(32, int(round(w * scale / 32)) * 32)
    th = max(32, int(round(h * scale / 32)) * 32)
    return tw, th


def _quadrant(frame):
    rot = getattr(frame, "rotation", 0) or 0
    return int(round(rot // 90)) % 4


def _decode_frames(src, start, window, megapixels):
    """Return (times, frames uint8 [N,H,W,3], src_w, src_h) for frames in [start, start+window]."""
    times, frames = [], []
    size = None
    src_w = src_h = 0
    with av.open(src) as container:
        vs = container.streams.video[0]
        vs.thread_type = "AUTO"
        if start > 0:
            container.seek(int(start / vs.time_base), stream=vs, backward=True)
        guess_fps = float(vs.average_rate or vs.guessed_rate or FPS)
        for i, frame in enumerate(container.decode(vs)):
            t = frame.time if frame.time is not None else i / guess_fps
            if t < start - 1.0 / FPS:
                continue
            if t > start + window + 1.0 / FPS:
                break
            q = _quadrant(frame)
            if size is None:
                src_w, src_h = (frame.height, frame.width) if q % 2 else (frame.width, frame.height)
                size = _target_size(src_w, src_h, megapixels)
            tw, th = size
            # reformat before rotation, so swap the target for 90/270
            rw, rh = (th, tw) if q % 2 else (tw, th)
            img = frame.reformat(width=rw, height=rh, format="rgb24", interpolation="AREA").to_ndarray()
            if q:
                img = np.rot90(img, k=q, axes=(0, 1))
            times.append(t)
            frames.append(np.ascontiguousarray(img))
    if not frames:
        raise ValueError("H3 ref video: no frames decoded after start_seconds={:.2f}".format(start))
    return np.asarray(times, dtype=np.float64), np.stack(frames), src_w, src_h


def _decode_audio(src, start, seconds):
    with av.open(src) as container:
        if not container.streams.audio:
            return None
        ast = container.streams.audio[0]
        if start > 0:
            container.seek(int(start / ast.time_base), stream=ast, backward=True)
        resampler = av.AudioResampler(format="fltp", layout="stereo", rate=AUDIO_RATE)
        chunks, first_t = [], None
        try:
            for frame in container.decode(ast):
                if first_t is None:
                    first_t = frame.time if frame.time is not None else start
                for out in resampler.resample(frame):
                    chunks.append(out.to_ndarray())
                if frame.time is not None and frame.time > start + seconds + 0.5:
                    break
            for out in resampler.resample(None):
                chunks.append(out.to_ndarray())
        except av.error.FFmpegError:
            if not chunks:
                return None
    if not chunks:
        return None
    wave = np.concatenate(chunks, axis=1)
    offset = max(0, int(round((start - first_t) * AUDIO_RATE)))
    length = int(round(seconds * AUDIO_RATE))
    wave = wave[:, offset:offset + length]
    if wave.shape[1] < length:
        wave = np.pad(wave, ((0, 0), (0, length - wave.shape[1])))
    return {"waveform": torch.from_numpy(np.ascontiguousarray(wave)).float().unsqueeze(0), "sample_rate": AUDIO_RATE}


def _components_fallback(video, start, window, megapixels):
    """Videos with no file behind them (built from frames): use their frame list + nominal rate."""
    comp = video.get_components()
    images = comp.images[..., :3]
    fps = float(comp.frame_rate) or FPS
    times = np.arange(images.shape[0], dtype=np.float64) / fps
    keep = (times >= start - 1.0 / FPS) & (times <= start + window + 1.0 / FPS)
    images, times = images[torch.from_numpy(keep)], times[keep]
    if images.shape[0] == 0:
        raise ValueError("H3 ref video: no frames after start_seconds={:.2f}".format(start))
    h, w = images.shape[1], images.shape[2]
    tw, th = _target_size(w, h, megapixels)
    if (tw, th) != (w, h):
        images = comfy.utils.common_upscale(images.movedim(-1, 1), tw, th, "area", "disabled").movedim(1, -1)
    frames = (images.clamp(0, 1) * 255).round().to(torch.uint8).cpu().numpy()
    audio = comp.audio
    if audio is not None:
        sr = audio["sample_rate"]
        a0 = int(round(start * sr))
        audio = {"waveform": audio["waveform"][..., a0:], "sample_rate": sr}
    return times, frames, w, h, audio


class H3PrepareRefVideo:
    CATEGORY = "MiniMax H3"
    FUNCTION = "prepare"
    RETURN_TYPES = ("IMAGE", "AUDIO", "INT", "FLOAT", "STRING")
    RETURN_NAMES = ("frames", "audio", "frame_count", "seconds", "info")
    DESCRIPTION = ("Make any video safe for MiniMax H3 Reference to Video: 24 fps by timestamp (VFR safe), "
                   "2-15 s snapped to 17k+5 frames, scaled down to the target megapixels, RGB, trimmed soundtrack.")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video": ("VIDEO",),
                "start_seconds": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 36000.0, "step": 0.1,
                                            "tooltip": "Where the reference clip starts in the source video."}),
                "max_seconds": ("FLOAT", {"default": 5.0, "min": 0.25, "max": MAX_SECONDS, "step": 0.1,
                                          "tooltip": "Reference length. Every reference frame rides through every "
                                                     "sampling step, so shorter = faster. Model range 2-15 s."}),
                "megapixels": ("FLOAT", {"default": 0.4, "min": 0.05, "max": 1.0, "step": 0.05,
                                         "tooltip": "Pixel area of the reference frames. Keep it at the generation's "
                                                    "size (0.4 = 480p); larger costs VRAM and time."}),
                "include_audio": ("BOOLEAN", {"default": False,
                                              "tooltip": "Output the trimmed soundtrack (None when the file has none). "
                                                         "Only connect it when the prompt uses the clip's sound as an "
                                                         "<Audio N> reference; it shifts the Audio numbering."}),
            },
            "optional": {
                "max_frames": ("INT", {"default": 0, "min": 0, "max": 3600,
                                       "tooltip": "Cap at the generation length (connect the frame count). 0 = no cap."}),
            },
        }

    def prepare(self, video, start_seconds, max_seconds, megapixels, include_audio, max_frames=0):
        window = min(float(max_seconds), MAX_SECONDS)
        src = None
        get_src = getattr(video, "get_stream_source", None)
        if get_src is not None:
            try:
                src = get_src()
            except Exception:
                src = None
        offset = 0.0
        get_trim = getattr(video, "get_active_trim_window", None)
        if get_trim is not None:
            try:
                offset = float(get_trim()[0] or 0.0)
            except Exception:
                offset = 0.0
        start = offset + float(start_seconds)
        note = ""
        if src is not None:
            total = _probe_duration(src)
            if total and start > total - 0.25:
                # start past the end: fall back to the last window instead of failing
                start = max(0.0, total - window)
                note = "  NOTE: start_seconds was past the end, used the last {:.2f} s".format(min(window, total))

        audio = None
        if src is not None:
            if hasattr(src, "seek"):
                src.seek(0)
            times, frames, src_w, src_h = _decode_frames(src, start, window + GRID_SLACK, megapixels)
        else:
            times, frames, src_w, src_h, audio = _components_fallback(video, start, window + GRID_SLACK, megapixels)

        # effective rate from timestamps, so VFR / mislabelled streams resample correctly
        diffs = np.diff(times)
        step = float(np.median(diffs)) if diffs.size else 1.0 / FPS
        step = step if step > 0 else 1.0 / FPS
        available = (times[-1] - start) + step
        limit = int(math.floor(available * FPS + 1e-6))
        if max_frames:
            limit = min(limit, int(max_frames))
        n = _snap(int(round(window * FPS)), min(limit, int(MAX_SECONDS * FPS) + 2))
        if n == 0:
            raise ValueError("H3 ref video: only {:.2f} s of video to use; H3 needs at least 5 frames (0.21 s), "
                             "2 s or more works best".format(available))

        targets = start + np.arange(n) / FPS
        idx = np.clip(np.searchsorted(times, targets), 1, len(times) - 1)
        nearer_prev = (targets - times[idx - 1]) <= (times[idx] - targets)
        idx = np.where(nearer_prev, idx - 1, idx)
        out = torch.from_numpy(frames[idx]).float() / 255.0
        seconds = n / FPS

        if include_audio:
            if src is not None:
                if hasattr(src, "seek"):
                    src.seek(0)
                audio = _decode_audio(src, start, seconds)
            elif audio is not None:
                sr = audio["sample_rate"]
                audio = {"waveform": audio["waveform"][..., :int(round(seconds * sr))], "sample_rate": sr}
        else:
            audio = None

        src_fps = 1.0 / step
        info = ("source {}x{} @ {:.2f} fps, using {:.2f}-{:.2f} s -> {}x{}, {} frames at 24 fps ({:.2f} s), audio: {}{}"
                .format(src_w, src_h, src_fps, start - offset, start - offset + seconds, out.shape[2], out.shape[1],
                        n, seconds, "yes" if audio is not None else "none",
                        "  WARNING: under 2 s, H3 rarely uses refs this short" if seconds < 2 else "") + note)
        print("[H3PrepareRefVideo] " + info)
        return (out, audio, n, seconds, info)


NODE_CLASS_MAPPINGS = {"H3PrepareRefVideo": H3PrepareRefVideo}
NODE_DISPLAY_NAME_MAPPINGS = {"H3PrepareRefVideo": "MiniMax H3 Prepare Reference Video"}
