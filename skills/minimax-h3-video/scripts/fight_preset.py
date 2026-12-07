#!/usr/bin/env python3
"""Run r2v_gguf_turbo_fight(_2ref) with a fight LoRA preset loaded.

    python3 fight_preset.py --list
    python3 fight_preset.py swords $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./a.png" ...

Everything after the preset name is passed to `comfy.py run`; the preset's
--set arguments go first, so a later --set still overrides a weight.

Each preset fills the three slots (pass 1 weight, pass 2 weight). Unused
slots get weight 0, which LoraLoaderModelOnly treats as "off".
"""
import os
import sys

L = "H3/H3_{}.safetensors"
PRESETS = {
    # name: (description, trigger line, [(lora, pass 1, pass 2), ...])
    "brawl": ("Unarmed street fight / MMA / boxing (the workflow default)",
              "prfight2, Unarmed combat interaction.",
              [("Combat_V2", 0.65, 0.4), ("Fight_Flow_V1", 0.65, 0.25), ("Motion_Repair_V2", 0.5, 0.25)]),
    "finisher": ("Brawl with heavy stunt hits and knockouts",
                 "prfight2, prfin1, Unarmed combat interaction.",
                 [("Combat_V2", 0.65, 0.4), ("Fight_Flow_V1", 0.65, 0.25), ("Motion_Repair_V2", 0.5, 0.25)]),
    "melee": ("Two fighters with blades/staffs, exchange-focused",
              "prfight2, Melee weapon interaction.",
              [("Combat_V2", 0.65, 0.4), ("Fight_Flow_V1", 0.65, 0.25), ("Motion_Repair_V2", 0.5, 0.25)]),
    "swords": ("Weapon Combat alone: sword/spear/axe/shield trajectories, parries (author: do not stack)",
               "BUNNY,",
               [("Weapon_Combat_V1", 0.9, 0.65)]),
    "gunfight": ("Ranged firefight, cover, reloads",
                 "BUNNY,",
                 [("GunFu", 0.9, 0.65), ("Motion_Repair_V2", 0.5, 0.25)]),
    "gunfu": ("John Wick close-quarters gun-fu: shots, strikes, throws in one chain",
              "BUNNY, Gun-fu interaction.",
              [("GunFu", 0.9, 0.65), ("Combat_V2", 0.5, 0), ("Motion_Repair_V2", 0.3, 0.25)]),
    "superhuman": ("Dragon Ball / superhero speed, shockwaves, environment destruction",
                   "prfight2,",
                   [("Combat_V2", 0.65, 0.4), ("Superhuman_Combat", 0.65, 0.3), ("Motion_Repair_V2", 0.35, 0.25)]),
    "wushu": ("Kung fu / wuxia forms and sparring (Wushu r2v v7 + a little Spatial Physics)",
              "wushu_action,",
              [("Wushu_r2v_v7", 0.8, 0.3), ("Spatial_Physics", 0.3, 0.15)]),
    "wushu_v5": ("Older fl2va-trained Wushu v5 (kept for comparison)",
                 "wushu_action,",
                 [("Wushu_Action_v5", 0.5, 0.25)]),
    "brawl_physics": ("Brawl + Spatial Physics for heavier collisions and falls",
                      "prfight2, Unarmed combat interaction.",
                      [("Combat_V2", 0.65, 0.4), ("Fight_Flow_V1", 0.65, 0.25), ("Spatial_Physics", 0.3, 0.15)]),
    "camera": ("Camera Motion LoRA alone: push-in, pull-back, orbit, crane, aerial, handheld follow",
               "camera motion,",
               [("Camera_Motion", 0.9, 0.3)]),
    "kungfu": ("Alternative kung fu LoRA (cinematic wuxia duels, street kung fu)",
               "kungfu combat,",
               [("KungFu_4500", 0.8, 0.3)]),  # weights untested guess; card gives none
}


def args(name):
    _, _, slots = PRESETS[name]
    out = []
    for i in range(3):
        lora, w1, w2 = slots[i] if i < len(slots) else (slots[0][0], 0, 0)
        for title, w in ((f"Fight LoRA {i + 1}", w1), (f"Fight LoRA {i + 1} (pass 2)", w2)):
            out += ["--set", f"{title}.lora_name={L.format(lora)}",
                    "--set", f"{title}.strength_model={w}"]
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "--list"):
        for k, (d, t, s) in PRESETS.items():
            mix = " + ".join(f"{l} {a}/{b}" for l, a, b in s)
            print(f"{k:11} {d}\n            trigger: {t}\n            {mix}")
        sys.exit(0)
    if sys.argv[1] not in PRESETS:
        sys.exit(f"unknown preset {sys.argv[1]!r}; try --list")
    if len(sys.argv) < 3:
        sys.exit("usage: fight_preset.py PRESET WORKFLOW.api.json [comfy.py run args...]")
    comfy = os.path.expanduser("~/.agents/bin/comfy.py")
    cmd = [sys.executable, comfy, "run", sys.argv[2], *args(sys.argv[1]), *sys.argv[3:]]
    os.execv(sys.executable, cmd)
