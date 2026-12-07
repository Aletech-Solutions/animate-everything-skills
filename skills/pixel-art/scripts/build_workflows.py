"""Regenerate ../workflows/*.api.json. Every graph ends in the same pixel chain:

  image -> AIPixelArtEnhancer ("Pixelate", block size = "Pixel Size") -> [BiRefNet cutout, hard alpha]
        -> nearest downscale by 1/"Pixel Size" -> "Save Pixel" (one PNG pixel per art pixel)

plus "Save Raw" (the model output) and "Save Preview" (the enhancer output at full size).
Run:  python3 build_workflows.py
"""
import copy
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "workflows"


def node(cls, title, **inputs):
    return {"class_type": cls, "_meta": {"title": title}, "inputs": inputs}


def zimage(nodes, prompt="pixel art, a knight with a blue cape, full body, solid flat green background"):
    nodes.update({
        "1": node("UNETLoader", "Model", unet_name="z_image_turbo_bf16.safetensors", weight_dtype="default"),
        "2": node("LoraLoaderModelOnly", "LoRA", lora_name="pixel_art_style_z_image_turbo.safetensors",
                  strength_model=0.8, model=["1", 0]),
        "3": node("ModelSamplingAuraFlow", "Shift", shift=3, model=["2", 0]),
        "4": node("CLIPLoader", "Text Encoder", clip_name="qwen_3_4b.safetensors", type="lumina2", device="default"),
        "5": node("CLIPTextEncode", "Prompt", text=prompt, clip=["4", 0]),
        "6": node("ConditioningZeroOut", "Negative", conditioning=["5", 0]),
        "7": node("EmptySD3LatentImage", "Size", width=1024, height=1024, batch_size=1),
        "8": node("KSampler", "Sampler", seed=42, steps=8, cfg=1, sampler_name="res_multistep", scheduler="simple",
                  denoise=1, model=["3", 0], positive=["5", 0], negative=["6", 0], latent_image=["7", 0]),
        "9": node("VAELoader", "VAE", vae_name="ae.safetensors"),
        "10": node("VAEDecode", "Decode", samples=["8", 0], vae=["9", 0]),
    })
    return ["10", 0]


def qwen(nodes, images=(), prompt="", latent=None):
    """Qwen-Image 2.1: no images = t2i (Size node), images = edit (output aspect follows image 1)."""
    nodes.update({
        "1": node("UNETLoader", "Model", unet_name="qwen_image_2.1_int8_convrot.safetensors", weight_dtype="default"),
        "2": node("CLIPLoader", "Text Encoder", clip_name="qwen3vl_8b_int8_convrot.safetensors", type="qwen_image",
                  device="default"),
        "3": node("VAELoader", "VAE", vae_name="qwen_image_2.1_vae_bf16.safetensors"),
        "4": node("QwenImage21Cache", "Cache", model=["1", 0], device="auto", dtype="default"),
    })
    enc = dict(clip=["2", 0], prompt=prompt, negative_prompt="", resolution=1024, vae=["3", 0])
    for i, (nid, title) in enumerate(images, 1):
        nodes[nid] = node("LoadImage", title, image="example.png")
        enc[f"images.image_{i}"] = [nid, 0]
    nodes["5"] = node("TextEncodeQwenImage21", "Prompt", **enc)
    if images:
        latent = ["5", 2]
    else:
        nodes["6"] = node("EmptyLatentImage", "Size", width=1024, height=1024, batch_size=1)
        latent = ["6", 0]
    nodes["7"] = node("KSampler", "Sampler", seed=42, steps=25, cfg=1.0, sampler_name="euler", scheduler="simple",
                      denoise=1.0, model=["4", 0], positive=["5", 0], negative=["5", 1], latent_image=latent)
    nodes["8"] = node("VAEDecode", "Decode", samples=["7", 0], vae=["3", 0])
    return ["8", 0]


# Enhancer settings copied from the user's working workflows: "gen" from Z-Image Text to Pixel Art,
# "sheet" from the Qwen-Image 2.1 Sprite Walk Cycle / Single Pose / Item Generator graphs.
PRESETS = {
    "gen": dict(color_similarity_threshold=30, enable_ai_enhancement=True, noise_reduction=0.3,
                edge_enhancement=0.5),
    "sheet": dict(color_similarity_threshold=16, enable_ai_enhancement=False, noise_reduction=0.5,
                  edge_enhancement=0.7),
}


def pixel_chain(nodes, src, prefix, transparent, pixel_size=8, colors=16, preset="gen"):
    nodes.update({
        "50": node("PrimitiveInt", "Pixel Size", value=pixel_size),
        "51": node("AIPixelArtEnhancer", "Pixelate", image=src, pixel_size=["50", 0],
                   conversion_method="most_frequent", color_quantization=colors, dithering_strength=0.0,
                   palette_extraction="median_cut", color_matching_space="rgb", contrast_boost=1.0,
                   saturation_boost=1.0, preserve_details=True, anti_aliasing=False, batch_processing=True,
                   **PRESETS[preset]),
        "52": node("ComfyMathExpression", "Inverse Pixel Size", expression="1 / a", **{"values.a": ["50", 0]}),
        "53": node("SaveImage", "Save Raw", filename_prefix=f"pixel/{prefix}_raw", images=src),
        "54": node("SaveImage", "Save Preview", filename_prefix=f"pixel/{prefix}_preview", images=["51", 0]),
        "55": node("SaveImage", "Save Palette", filename_prefix=f"pixel/{prefix}_palette", images=["51", 2]),
    })
    out = ["51", 0]
    if transparent:
        nodes.update({
            "60": node("LoadBackgroundRemovalModel", "Load RMBG", bg_removal_name="birefnet.safetensors"),
            # BiRefNet sees the raw render (smoother edges than the blocky one); the hard threshold keeps
            # alpha binary, and the nearest downscale samples it on the same grid as the colors.
            "61": node("RemoveBackground", "Remove Background", bg_removal_model=["60", 0], image=src),
            "62": node("ThresholdMask", "Alpha Threshold", value=0.5, mask=["61", 0]),
            "63": node("InvertMask", "Invert Mask", mask=["62", 0]),
            "64": node("JoinImageWithAlpha", "Join Alpha", image=out, alpha=["63", 0]),
        })
        out = ["64", 0]
    nodes["56"] = node("ImageScaleBy", "Downscale", image=out, upscale_method="nearest-exact", scale_by=["52", 0])
    nodes["57"] = node("SaveImage", "Save Pixel", filename_prefix=f"pixel/{prefix}", images=["56", 0])


def build():
    graphs = {}
    for transparent in (False, True):
        sfx = "_transparent" if transparent else ""
        g = {}
        pixel_chain(g, zimage(g), "zimage" + sfx, transparent)
        graphs[f"zimage_pixel{sfx}"] = g

        g = {}
        pixel_chain(g, qwen(g, prompt="16-bit pixel art game sprite of ..."), "qwen" + sfx, transparent)
        graphs[f"qwen_t2i_pixel{sfx}"] = g

        g = {}
        src = qwen(g, images=[("10", "Image")],
                   prompt="Convert this image into clean 16-bit pixel art. Keep the subject, pose and colors.")
        pixel_chain(g, src, "edit" + sfx, transparent, pixel_size=4, preset="sheet")
        graphs[f"qwen_edit_pixel{sfx}"] = g

        g = {"10": node("LoadImage", "Image", image="example.png")}
        pixel_chain(g, ["10", 0], "pixelate" + sfx, transparent, pixel_size=4)
        graphs[f"pixelate{sfx}"] = g

    # Sprite sheet: Image 1 = pose sheet (sets the output aspect), Image 2 = character.
    # No cutout in-graph: BiRefNet on a sheet of 8 figures drops some, so the flat background
    # is keyed out locally after the enhancer has quantized it to one palette colour.
    g = {}
    src = qwen(g, images=[("12", "Pose Sheet Scaled"), ("11", "Character")], prompt="")
    g["10"] = node("LoadImage", "Pose Sheet", image="example.png")
    g["12"] = node("ImageScaleToMaxDimension", "Pose Sheet Scaled", upscale_method="lanczos", largest_size=2048,
                   image=["10", 0])
    pixel_chain(g, src, "sheet", False, pixel_size=1, preset="sheet")
    graphs["qwen_pose_sheet"] = g

    # Z-Image + ControlNet Union 2.1 driven by a pose image: character from text only. The transparent
    # one (BiRefNet cutout) is `pixtool gen --pose`: the same pose for a whole set (e.g. portraits) keeps
    # every image framed the same.
    for transparent in (False, True):
        sfx = "_transparent" if transparent else ""
        g = {}
        src = zimage(g)
        g["20"] = node("LoadImage", "Pose Image", image="example.png")
        g["21"] = node("ModelPatchLoader", "ControlNet", name="Z-Image-Turbo-Fun-Controlnet-Union-2.1.safetensors")
        g["22"] = node("QwenImageDiffsynthControlnet", "Apply ControlNet", strength=0.9, model=["2", 0],
                       model_patch=["21", 0], vae=["9", 0], image=["20", 0])
        g["3"]["inputs"]["model"] = ["22", 0]
        g["23"] = node("GetImageSize", "Pose Size", image=["20", 0])
        g["7"]["inputs"].update(width=["23", 0], height=["23", 1])
        pixel_chain(g, src, "zpose" + sfx, transparent, pixel_size=4 if not transparent else 8)
        graphs[f"zimage_pose_controlnet{sfx}"] = g

    graphs["sdpose_extract"] = {
        "1": node("LoadImage", "Image", image="example.png"),
        "2": node("UNETLoader", "Detector", unet_name="rt_detr_v4-x-hgnet_fp16.safetensors", weight_dtype="default"),
        "3": node("RTDETR_detect", "Detect", threshold=0.2, class_name="person", max_detections=64,
                  model=["2", 0], image=["1", 0]),
        "4": node("CheckpointLoaderSimple", "SDPose", ckpt_name="sdpose_wholebody_fp16.safetensors"),
        "5": node("SDPoseKeypointExtractor", "Keypoints", batch_size=16, model=["4", 0], vae=["4", 2],
                  image=["1", 0], bboxes=["3", 0]),
        "6": node("SDPoseDrawKeypoints", "Draw", draw_body=True, draw_hands=True, draw_face=False, draw_feet=True,
                  stick_width=4, face_point_size=3, score_threshold=0.3, draw_head=True, keypoints=["5", 0]),
        "7": node("SaveImage", "Save", filename_prefix="pixel/pose_extract", images=["6", 0]),
    }

    for old in OUT.glob("*.api.json"):
        old.unlink()
    for name, g in graphs.items():
        (OUT / f"{name}.api.json").write_text(json.dumps(g, indent=2) + "\n")
        print(name)


if __name__ == "__main__":
    build()
