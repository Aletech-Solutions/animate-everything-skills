#!/usr/bin/env python3
"""Copy the game-vfx system into a Godot 4 or three.js project (engine detected automatically).

python3 add_vfx.py PROJECT_DIR [--engine godot|threejs] [--dest DIR] [--presets my_presets.json] [--with-test]

Godot   (project.godot found): copies vfx.gd, vfx_trail.gd, vfx_presets.gd, shaders/, textures/ to res://vfx/
        and registers the autoload  VFX="*res://vfx/vfx.gd"  in project.godot. Then:  VFX.spawn("explosion", pos)
three.js (index.html + src/ found, e.g. made by tjs.mjs new): copies vfx.js, presets.js, textures/ to src/vfx/.
        Then in main.js:  import { VFX } from './vfx/vfx.js';  const vfx = new VFX(app);  vfx.spawn('explosion', pos)
Re-running updates the files (your own presets survive if you keep them in a separate --presets JSON).
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
from build_presets import render  # noqa: E402

PARTICLE_TEX = ["soft", "spark", "smoke", "star", "ring", "flare", "drop", "flake", "noise", "scorch", "footprint", "grass"]


def copy_tree(src: Path, dst: Path) -> list[str]:
    out = []
    for f in sorted(src.rglob("*")):
        if f.is_dir() or f.suffix in (".uid", ".import") or "__pycache__" in f.parts:
            continue
        t = dst / f.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, t)
        out.append(str(t.relative_to(dst)))
    return out


def presets_text(path: str | None) -> tuple[str, str] | None:
    if not path:
        return None
    base = json.loads((SKILL / "presets.json").read_text())
    extra = json.loads(Path(path).expanduser().read_text())
    base.update(extra)          # your presets override / extend the shipped ones
    return render(base)


def add_godot(proj: Path, dest_rel: str, presets: str | None, with_test: bool = False) -> None:
    dest = proj / dest_rel
    files = copy_tree(SKILL / "godot" / "vfx", dest)
    (dest / "textures").mkdir(parents=True, exist_ok=True)
    for t in PARTICLE_TEX:
        shutil.copy2(SKILL / "textures" / f"{t}.png", dest / "textures" / f"{t}.png")
        files.append(f"textures/{t}.png")
    pt = presets_text(presets)
    if pt:
        (dest / "vfx_presets.gd").write_text(pt[0])
    if with_test and (proj / "tests").is_dir():
        shutil.copy2(SKILL / "godot" / "tests" / "test_vfx_pool.gd", proj / "tests" / "test_vfx_pool.gd")
        print("godot: tests/test_vfx_pool.gd installed (pool/leak/API test; needs res://scenes/main.tscn)")
    pg = proj / "project.godot"
    text = pg.read_text()
    res = f'VFX="*res://{dest_rel.strip("/")}/vfx.gd"'
    if re.search(r'^VFX=.*$', text, re.M):
        text = re.sub(r'^VFX=.*$', res, text, flags=re.M)
    elif "[autoload]" in text:
        text = text.replace("[autoload]\n", f"[autoload]\n\n{res}\n", 1)
    else:
        # put [autoload] before the first section after [application]
        m = re.search(r'^\[(?!application\])', text, re.M)
        block = f"[autoload]\n\n{res}\n\n"
        text = text[:m.start()] + block + text[m.start():] if m else text + "\n" + block
    pg.write_text(text)
    print(f"godot: copied {len(files)} files to {dest}")
    print(f"godot: autoload registered in project.godot: {res}")
    print("next:  python3 ~/.agents/skills/godot-dev/scripts/gd.py check " + str(proj) +
          "   (imports the textures, must print 0 errors)")
    print('use:   VFX.spawn("explosion", global_position)   VFX.shake(0.4)   VFX.hit_flash(enemy)')


def add_threejs(proj: Path, dest_rel: str, presets: str | None, with_test: bool = False) -> None:
    dest = proj / dest_rel
    files = copy_tree(SKILL / "threejs" / "vfx", dest)
    (dest / "textures").mkdir(parents=True, exist_ok=True)
    for t in ["atlas", "noise", "scorch", "footprint", "grass"]:
        shutil.copy2(SKILL / "textures" / f"{t}.png", dest / "textures" / f"{t}.png")
        files.append(f"textures/{t}.png")
    pt = presets_text(presets)
    if pt:
        (dest / "presets.js").write_text(pt[1])
    if with_test:
        shutil.copy2(SKILL / "examples" / "threejs" / "vfx-playtest.json", proj / "vfx-playtest.json")
        print("three.js: vfx-playtest.json installed (needs window.__game.vfx = vfx and a mesh named 'Ground')")
    idx = proj / "index.html"
    if idx.exists() and '"three/addons/"' not in idx.read_text():
        print("WARNING: index.html import map has no \"three/addons/\" entry; vfx.js imports three/addons (bloom, decals)")
    if not (proj / "vendor" / "three" / "addons" / "postprocessing" / "UnrealBloomPass.js").exists():
        print("WARNING: vendor/three/addons/postprocessing/UnrealBloomPass.js missing (needed only for vfx.enableBloom)")
    rel = Path(dest_rel)
    imp = "./" + str(rel.relative_to("src")) + "/vfx.js" if rel.parts and rel.parts[0] == "src" else "/" + str(rel) + "/vfx.js"
    print(f"three.js: copied {len(files)} files to {dest}")
    print(f"use (in src/main.js):  import {{ VFX }} from '{imp}';  const vfx = new VFX(app);  vfx.spawn('explosion', pos);")
    print("next:  node ~/.agents/skills/threejs-debug/scripts/tdbg.mjs check " + str(proj))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--engine", choices=["godot", "threejs"])
    ap.add_argument("--dest", help="destination folder inside the project (default: vfx for Godot, src/vfx for three.js)")
    ap.add_argument("--presets", help="extra presets JSON merged over the shipped presets.json")
    ap.add_argument("--with-test", action="store_true", help="also install the pool/leak test (Godot tests/test_vfx_pool.gd, three.js vfx-playtest.json)")
    a = ap.parse_args()
    proj = Path(a.project).expanduser().resolve()
    if not proj.is_dir():
        print(f"error: {proj} is not a directory", file=sys.stderr)
        return 2
    engine = a.engine or ("godot" if (proj / "project.godot").exists() else
                          "threejs" if (proj / "index.html").exists() else None)
    if engine is None:
        print("error: no project.godot or index.html in " + str(proj) + " (pass --engine)", file=sys.stderr)
        return 2
    if engine == "godot":
        add_godot(proj, a.dest or "vfx", a.presets, a.with_test)
    else:
        add_threejs(proj, a.dest or "src/vfx", a.presets, a.with_test)
    return 0


if __name__ == "__main__":
    sys.exit(main())
