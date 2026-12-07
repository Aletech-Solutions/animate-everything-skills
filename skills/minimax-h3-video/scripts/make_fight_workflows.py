#!/usr/bin/env python3
"""Build the fight-scene API workflows from r2v_gguf_turbo.api.json.

Adds a three-slot fight LoRA stack on top of the turbo LoRA and the two-pass
sampling the H3 combat LoRAs were tuned with (JOKER141's REF2VA workflow):
pass 1 runs the high sigmas with the stack at full weight, pass 2 finishes the
last 25% of the schedule, without fresh noise, at lower weights.

    python3 make_fight_workflows.py      # rewrites workflows/r2v_gguf_turbo_fight*.api.json
"""
import copy
import json
from pathlib import Path

W = Path(__file__).resolve().parent.parent / "workflows"

# (title, file in models/loras, pass-1 weight, pass-2 weight). A weight of 0
# turns a slot off: LoraLoaderModelOnly returns the model untouched.
STACK = [
    ("Fight LoRA 1", "H3/H3_Combat_V2.safetensors", 0.65, 0.4),
    ("Fight LoRA 2", "H3/H3_Fight_Flow_V1.safetensors", 0.65, 0.25),
    ("Fight LoRA 3", "H3/H3_Motion_Repair_V2.safetensors", 0.5, 0.25),
]

PROMPT = """prfight2, Unarmed combat interaction.
REFERENCES
<Picture 1> defines Fighter A - fully_preserved: same face, hair, outfit and colours.
SCENE
A rain-soaked concrete parking garage at night, sodium lights, puddles on the floor. Medium-wide shot, camera at chest height.
STORY AND SHOTS
The shot begins with Fighter A squared up against a masked thug in a black hoodie. The thug throws a right hook; Fighter A slips under it, drives a short elbow into his ribs and the thug staggers sideways into a pillar. He rebounds with a front kick; Fighter A catches the leg, sweeps the standing foot and the thug crashes onto his back, spraying water. The video ends with Fighter A stepping back into guard, breathing hard.
DIRECTION
Every strike lands with visible weight and a clear reaction; no move resets to a neutral pose. Handheld camera follows the exchange, short push-in on the takedown.
AUDIO
Heavy breathing, cloth snaps, dull body impacts, a grunt on the elbow, a wet slam on the takedown, rain dripping and a distant engine hum. No music.
CONSTRAINTS
Two people only. No on-screen text. No weapons."""


def build(src, dst):
    g = json.loads((W / src).read_text())
    g = copy.deepcopy(g)

    def lora(title, name, w, prev):
        return {"class_type": "LoraLoaderModelOnly",
                "inputs": {"lora_name": name, "strength_model": w, "model": prev},
                "_meta": {"title": title}}

    prev1, prev2 = ["2", 0], ["2", 0]
    for i, (title, name, w1, w2) in enumerate(STACK):
        a, b = str(30 + i), str(35 + i)
        g[a] = lora(title, name, w1, prev1)
        g[b] = lora(f"{title} (pass 2)", name, w2, prev2)
        prev1, prev2 = [a, 0], [b, 0]

    g["10"]["inputs"]["megapixels"] = 0.9
    g["22"]["inputs"]["model"] = prev1
    g["23"]["inputs"]["model"] = prev1
    g["40"] = {"class_type": "ExtendIntermediateSigmas",
               "inputs": {"sigmas": ["22", 0], "steps": 3, "start_at_sigma": 0.65,
                          "end_at_sigma": 0.28, "spacing": "sine"},
               "_meta": {"title": "Extend Sigmas"}}
    g["45"] = {"class_type": "SplitSigmasDenoise",
               "inputs": {"sigmas": ["40", 0], "denoise": 0.25},
               "_meta": {"title": "Pass Split"}}
    g["24"]["inputs"]["sigmas"] = ["45", 0]
    g["46"] = {"class_type": "DisableNoise", "inputs": {}, "_meta": {"title": "No Noise"}}
    g["47"] = {"class_type": "BasicGuider",
               "inputs": {"model": prev2, "conditioning": ["12", 0]},
               "_meta": {"title": "Guider (pass 2)"}}
    g["48"] = {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["46", 0], "guider": ["47", 0], "sampler": ["21", 0],
                          "sigmas": ["45", 1], "latent_image": ["24", 0]},
               "_meta": {"title": "Sample (pass 2)"}}
    g["25"]["inputs"]["samples"] = ["48", 0]
    g["26"]["inputs"]["samples"] = ["48", 0]

    g["7"]["inputs"]["value"] = PROMPT if "ref_image_1" not in json.dumps(g["12"]) else PROMPT.replace(
        "<Picture 1> defines Fighter A - fully_preserved: same face, hair, outfit and colours.",
        "<Picture 1> defines Fighter A - fully_preserved: same face, hair, outfit and colours.\n"
        "<Picture 2> defines the masked thug - fully_preserved: same build, mask and clothes.")
    (W / dst).write_text(json.dumps(g, indent=2) + "\n")
    print("wrote", dst)


if __name__ == "__main__":
    build("r2v_gguf_turbo.api.json", "r2v_gguf_turbo_fight.api.json")
    build("r2v_gguf_turbo_2ref.api.json", "r2v_gguf_turbo_fight_2ref.api.json")
