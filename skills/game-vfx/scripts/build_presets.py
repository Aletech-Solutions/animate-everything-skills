#!/usr/bin/env python3
"""Regenerate the engine copies of presets.json (the single source of truth).

python3 build_presets.py [presets.json]      # default: the skill's presets.json
  -> godot/vfx/vfx_presets.gd   (const DATA := {...}; JSON is a valid GDScript literal, and a .gd is always exported,
                                 unlike a .json file which Godot export silently drops)
  -> threejs/vfx/presets.js     (export default {...})
Also run by add_vfx.py when you pass --presets my_presets.json.
"""
import json
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


def render(data: dict) -> tuple[str, str]:
    body = json.dumps(data, indent=1)
    gd = ("# GENERATED from presets.json by game-vfx/scripts/build_presets.py - edit presets.json, then rebuild.\n"
          "# (or add presets at runtime: VFX.register_preset(\"name\", {...}))\n"
          "extends RefCounted\n\nconst DATA := " + body.replace("\n", "\n") + "\n")
    js = ("// GENERATED from presets.json by game-vfx/scripts/build_presets.py - edit presets.json, then rebuild.\n"
          "// (or add presets at runtime: vfx.registerPreset('name', {...}))\n"
          "export default " + body + ";\n")
    return gd, js


def build(src: Path, gd_out: Path, js_out: Path) -> None:
    data = json.loads(src.read_text())
    for name, p in data.items():
        if name.startswith("_"):
            continue
        for i, L in enumerate(p.get("layers", [])):
            for k in ("tex", "lifetime", "size", "colors"):
                if k not in L:
                    raise SystemExit(f"{src}: preset {name} layer {i} misses '{k}'")
            if p.get("loop") and "rate" not in L:
                raise SystemExit(f"{src}: looping preset {name} layer {i} needs 'rate'")
            if not p.get("loop") and "count" not in L:
                raise SystemExit(f"{src}: one-shot preset {name} layer {i} needs 'count'")
    gd, js = render(data)
    gd_out.write_text(gd)
    js_out.write_text(js)
    print(f"{sum(1 for k in data if not k.startswith('_'))} presets -> {gd_out}, {js_out}")


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL / "presets.json"
    build(src, SKILL / "godot/vfx/vfx_presets.gd", SKILL / "threejs/vfx/presets.js")
