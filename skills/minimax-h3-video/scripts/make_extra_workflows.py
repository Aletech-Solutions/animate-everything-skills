#!/usr/bin/env python3
"""Build the extra H3 API workflows from the base Q4_K Ref2V graphs.

    python3 make_extra_workflows.py      # rewrites the workflows listed at the bottom

All built on r2v_gguf_turbo*.api.json (Q4_K + turbo LoRA, 8 steps), default 0.9 MP:
  r2v_gguf_turbo_upscale(_2ref)  draft at low res for 4 steps -> H3 latent upscaler -> 3 steps at full res
  r2v_gguf_turbo_keyframes1/2    AddGuide stills pinned at chosen seconds (keyframe 1 defaults to the last frame)
  r2v_gguf_turbo_swap            Character Swap v1.5: put Ref Image 1's character into Ref Video 1's performance
  r2v_gguf_turbo_control_pose / _canny / _raw   Fun ControlNet Union 2.0 driven by a control video
  fl2v_orbit360                  frozen-time 360 orbit of one image (FL2VA + orbit LoRA, first = last frame)
"""
import copy
import json
from pathlib import Path

W = Path(__file__).resolve().parent.parent / "workflows"
FRAMES = ["9", 1]  # Frames (17k+5 @24fps) INT output


def load(name):
    return json.loads((W / name).read_text())


def save(g, name):
    (W / name).write_text(json.dumps(g, indent=2) + "\n")
    print("wrote", name)


def node(cls, title, **inputs):
    return {"class_type": cls, "inputs": inputs, "_meta": {"title": title}}


def upscale(src, dst, draft_mp=0.25, g=None, unload=False):
    g = g or load(src)
    g["10"]["_meta"]["title"] = "Draft Size"
    g["10"]["inputs"]["megapixels"] = draft_mp
    g["50"] = node("SplitSigmas", "Draft Split", sigmas=["22", 0], step=4)
    g["24"]["inputs"]["sigmas"] = ["50", 0]
    g["24"]["_meta"]["title"] = "Sample (draft)"
    g["51"] = node("LTXVSeparateAVLatent", "Split AV", av_latent=["24", 1])
    if unload:
        # the ControlNet patch stays in VRAM after the draft and the 0.9 MP pass then runs out of memory
        g["57"] = node("VRAM_Debug", "Unload Draft Models", any_input=["24", 1], empty_cache=True,
                       gc_collect=True, unload_all_models=True)
        g["51"]["inputs"]["av_latent"] = ["57", 0]
    g["52"] = node("MiniMaxH3EasyLatentUpscaler3D", "Upscale",
                   latent=["51", 0], model_name="minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors",
                   mode="megapixels", **{"mode.megapixels": 0.9}, align=32, enable_chunking=True,
                   device="cuda", precision="fp16")
    g["53"] = node("LTXVConcatAVLatent", "Join AV", video_latent=["52", 0], audio_latent=["51", 1])
    g["54"] = node("ManualSigmas", "Final Sigmas", sigmas="0.9035, 0.6316, 0.3158, 0.0000")
    g["55"] = node("SamplerCustomAdvanced", "Sample (final)", noise=["20", 0], guider=["23", 0],
                   sampler=["21", 0], sigmas=["54", 0], latent_image=["53", 0])
    g["25"]["inputs"]["samples"] = ["55", 0]
    g["26"]["inputs"]["samples"] = ["55", 0]
    save(g, dst)


def keyframes(n, dst):
    g = load("r2v_gguf_turbo.api.json")
    g["10"]["inputs"]["megapixels"] = 0.9
    defaults = {1: [5.0], 2: [2.5, 5.0]}[n]
    pos = ["12", 0]
    for k, t in enumerate(defaults, start=1):
        img, sec, idx, guide = (str(60 + 4 * k + j) for j in range(4))
        g[img] = node("LoadImage", f"Keyframe {k}", image=f"keyframe{k}.png")
        g[sec] = node("PrimitiveFloat", f"Keyframe {k} Time", value=t)
        # Seconds -> frame, clamped to the last frame so "= Duration" means "ends on this image".
        g[idx] = node("ComfyMathExpression", f"Keyframe {k} Frame",
                      expression="min(round(a * 24), b - 1)", **{"values.a": [sec, 0], "values.b": FRAMES})
        g[guide] = node("MiniMaxH3AddGuide", f"Add Keyframe {k}", positive=pos, latent=["12", 1],
                        vae=["5", 0], audio_vae=["6", 0], image=[img, 0], frame_idx=[idx, 1])
        # Also a ref image, so the prompt's <Picture k+1> tag binds to it; the guide alone is only a soft
        # hint and an unbound tag was ignored (2026-10-22 test ended far from the keyframe).
        g["12"]["inputs"][f"ref_images.ref_image_{k}"] = [img, 0]
        pos = [guide, 0]
    g["23"]["inputs"]["conditioning"] = pos
    g["7"]["inputs"]["value"] = (
        "REFERENCES\n<Picture 1> defines the main character - fully_preserved: same face, hair and outfit.\n"
        + "".join(f"<Picture {k + 1}> is the keyframe at {t:g} s - fully_preserved: the shot passes exactly "
                  "through this framing, pose and background.\n" for k, t in enumerate(defaults, start=1))
        + "SCENE\nDescribe the place, light and camera.\nSTORY AND SHOTS\nThe shot begins ..., "
        + " ".join(f"at 00:0{t:g} it reaches <Picture {k + 1}>." for k, t in enumerate(defaults, start=1))
        + "\nAUDIO\nDescribe the sound.\nCONSTRAINTS\nNo on-screen text.")
    save(g, dst)


def swap(dst):
    g = load("r2v_gguf_turbo_video.api.json")
    g["10"]["inputs"]["megapixels"] = 0.9
    g["30"] = node("LoraLoaderModelOnly", "Swap LoRA", model=["2", 0],
                   lora_name="H3/H3_Character_Swap_v1.5.safetensors", strength_model=1.0)
    g["22"]["inputs"]["model"] = ["30", 0]
    g["23"]["inputs"]["model"] = ["30", 0]
    g["14"]["inputs"]["include_audio"] = True
    g["14"]["inputs"]["max_seconds"] = 15.0
    g["12"]["inputs"]["ref_video_audios.ref_video_audio_0"] = ["14", 1]
    g["7"]["inputs"]["value"] = (
        "Replace only the person in the foreground of <Video 1> with the character in <Picture 1>. "
        "Keep the replacement character's face, hair, outfit and art style from <Picture 1>. "
        "Follow the source performance in <Video 1> exactly: pose, gaze, expression, timing and movement. "
        "Preserve the source video's camera, framing, background, lighting, objects and the other people. "
        "Keep the original sound from <Audio 1>.")
    save(g, dst)


def control(kind, dst):
    # int8, not Q4_K: the 11 GB Q4_K loads fully into VRAM and leaves no room for the 4.3 GB ControlNet
    # (OOM even at a 0.4 MP draft, 2026-10-22); the 19.5 GB int8 always loads partially, like the official template.
    g = load("r2v_int8_turbo.api.json")
    g["10"]["inputs"]["megapixels"] = 0.9
    g["70"] = node("LoadVideo", "Control Video", file="control.mp4")
    g["71"] = node("H3PrepareRefVideo", "Control Video Prep", video=["70", 0], start_seconds=0.0,
                   max_seconds=15.0, megapixels=0.4, include_audio=False, max_frames=FRAMES)
    g["72"] = node("ImageScale", "Control Fit", image=["71", 0], upscale_method="lanczos",
                   width=["10", 0], height=["10", 1], crop="center")
    ctrl = ["72", 0]
    if kind == "pose":
        g["73"] = node("UNETLoader", "Person Detector", unet_name="rt_detr_v4-x-hgnet_fp16.safetensors",
                       weight_dtype="default")
        g["74"] = node("CheckpointLoaderSimple", "Pose Model", ckpt_name="sdpose_wholebody_fp16.safetensors")
        g["75"] = node("RTDETR_detect", "Detect People", model=["73", 0], image=ctrl, threshold=0.5,
                       class_name="person", max_detections=2)
        g["76"] = node("SDPoseKeypointExtractor", "Extract Pose", model=["74", 0], vae=["74", 2],
                       image=ctrl, batch_size=16, bboxes=["75", 0])
        g["77"] = node("SDPoseDrawKeypoints", "Draw Pose", keypoints=["76", 0], draw_body=True,
                       draw_hands=True, draw_face=True, draw_feet=True, stick_width=4, face_point_size=2,
                       score_threshold=0.5, draw_head=True)
        ctrl = ["77", 0]
    elif kind == "canny":
        g["73"] = node("Canny", "Edges", image=ctrl, low_threshold=0.2, high_threshold=0.5)
        ctrl = ["73", 0]
    # ControlNet at 0.9 MP runs out of VRAM on 16 GB (tested 2026-10-22), so control drives a 0.4 MP
    # draft and the latent upscaler takes it to 0.9 MP; the final pass runs on the plain turbo model.
    g["78"] = node("ModelPatchLoader", "ControlNet",
                   name="minimax_h3_fun_controlnet_union_2.0_pruned_int8_convrot.safetensors")
    g["79"] = node("MiniMaxH3FunControlNetApply", "Apply ControlNet", model=["2", 0], model_patch=["78", 0],
                   vae=["5", 0], control_video=ctrl, strength=1.0, start_percent=0.0, end_percent=1.0)
    g["22"]["inputs"]["model"] = ["79", 0]
    g["56"] = node("BasicGuider", "Guider (draft)", model=["79", 0], conditioning=g["23"]["inputs"]["conditioning"])
    g["24"]["inputs"]["guider"] = ["56", 0]
    upscale(None, dst, draft_mp=0.4, g=g, unload=True)


def orbit(dst):
    g = load("i2v_fl2va_int8.api.json")
    g["2"] = node("LoraLoaderModelOnly", "Orbit LoRA", model=["1", 0],
                  lora_name="H3/H3_360_Orbit_fl2va.safetensors", strength_model=1.0)
    g["22"]["inputs"]["model"] = ["2", 0]
    g["23"]["inputs"]["model"] = ["2", 0]
    g["22"]["inputs"]["steps"] = 28
    g["13"]["inputs"]["megapixels"] = 0.59  # 768x768 for a square image, the LoRA's training size
    g["12"]["inputs"]["last_frame"] = ["13", 0]
    g["8"]["inputs"]["value"] = 3.0  # 73 frames
    g["7"]["inputs"]["value"] = (
        "One frozen instant. Only the camera moves. In a continuous 360 orbit. Preserve every person and "
        "object in exactly the same world position, orientation, shape and pose throughout the shot. "
        "Airborne objects remain suspended at the captured height and angle: no wobbling, shaking, spinning, "
        "drifting, falling or continued action. Keep faces, hands, clothing, liquids and the background "
        "motionless while retaining their natural appearance. Camera parallax is the only source of apparent "
        "movement. No cuts, zoom, morphing or added objects.")
    save(g, dst)


def segments(dst):
    """Long video in connected segments (MiniMaxH3-Easy Context Segments) on the Q4_K Ref2V model.

    Prompt blocks are separated by a line containing only ---; `Segment Seconds`
    gives one duration per block. <Picture N> tags are global (Ref Image N) and a
    segment only receives the pictures it names.
    """
    base = load("r2v_gguf_turbo_2ref.api.json")
    g = {k: base[k] for k in ("1", "2", "4", "5", "6", "7", "11", "41", "20", "21", "22")}
    g["80"] = node("MiniMaxH3EasyModelAdapter", "H3 Bundle", text_encoder=["4", 0], video_vae=["5", 0],
                   audio_vae=["6", 0], ref2va_model=["2", 0])
    g["84"] = node("PrimitiveString", "Segment Seconds", value="5,5,5")
    g["81"] = node("MiniMaxH3EasyContextSegments", "Context Segments", h3_bundle=["80", 0],
                   mode="context_segments", audio_mode="generated", prompt=["7", 0], resolution="720P",
                   aspect_ratio="16:9", width=1280, height=720, seconds=15.0, segment_seconds=["84", 0],
                   context_length=22, continuity_mode="latent_guide", advanced=True, fps=24.0,
                   keyframe_role="first", ref_image_size="1k", reference_mention_mode="index",
                   prompt_optimizer_settings=False, prompt_optimizer_scene_guide="none",
                   context_prompt_optimizer_mode="whole_sequence", context_prompt_optimizer_concurrency=3,
                   media_1=["11", 0], media_type_1="image", media_2=["41", 0], media_type_2="image")
    g["22"]["inputs"]["model"] = ["81", 0]
    g["82"] = node("MiniMaxH3EasySegmentRender", "Segment Render", h3_context=["81", 1], model=["81", 0],
                   sampler=["21", 0], sigmas=["22", 0], seed=42, segment_seeds="default")
    g["83"] = node("MiniMaxH3EasySegmentDecode", "Segment Decode", segments=["82", 0])
    g["28"] = node("SaveVideo", "Save", video=["83", 0], filename_prefix="video/MiniMax_H3_long",
                   format="auto", codec="auto", **{"format.codec": "auto"})
    del g["20"]
    g["7"]["inputs"]["value"] = (
        "<Picture 1> defines Character A - fully_preserved. <Picture 2> defines Character B - fully_preserved.\n"
        "Segment 1: describe the first 5 s.\n---\n"
        "<Picture 1> is Character A - fully_preserved. Segment 2 continues the action...\n---\n"
        "<Picture 1> is Character A, <Picture 2> is Character B - both fully_preserved. Segment 3 ends the scene...")
    save(g, dst)


if __name__ == "__main__":
    segments("r2v_long_segments.api.json")
    upscale("r2v_gguf_turbo.api.json", "r2v_gguf_turbo_upscale.api.json")
    upscale("r2v_gguf_turbo_2ref.api.json", "r2v_gguf_turbo_upscale_2ref.api.json")
    keyframes(1, "r2v_gguf_turbo_keyframes1.api.json")
    keyframes(2, "r2v_gguf_turbo_keyframes2.api.json")
    swap("r2v_gguf_turbo_swap.api.json")
    for k in ("pose", "canny", "raw"):
        control(k, f"r2v_gguf_turbo_control_{k}.api.json")
    orbit("fl2v_orbit360.api.json")
