---
name: godot-dev
description: "Write, run, see, test and export Godot 4 games entirely from the command line with one tool (gd.py): scaffold a 3D/2D project with an input map, check every script and scene for errors as file:line, import assets (GLB/glTF, textures, audio), run headless for N frames, render real frames to a contact-sheet PNG you can look at, eval GDScript against the running scene, replay scripted input, run headless tests, export to Linux/Windows/Web, and look up the real Godot 4.7 API instead of guessing. Use when the user says make a godot game, build a game in godot, add a player/enemy/level to my godot project, godot 4, gdscript, .tscn, import a glb into godot, show me what the game looks like, screenshot the game, export to windows/linux/web, or when an LLM needs to code a game and verify it works. For errors, crashes and gameplay bugs use godot-debug (same tool)."
---

# godot-dev: code Godot 4 games from the terminal

One script drives everything: `G=~/.agents/skills/godot-dev/scripts/gd.py` (Python 3 stdlib; ffmpeg optional).
Every command below was run on Godot 4.7.2 (Linux, X11). Exit codes: `0` ok, `1` errors or failed checks,
`2` usage/setup problem, `3` timeout or crash.

```bash
G=~/.agents/skills/godot-dev/scripts/gd.py
python3 $G doctor                     # godot path/version, display, ffmpeg, export templates, free RAM
```

## The loop (do this every time you change code)

1. **Write** `.gd` / `.tscn` files (text; formats in `references/project-structure.md`).
2. **Check**: `python3 $G check <proj>` -> every script and scene is loaded, errors print as `res://file.gd:LINE: ...`.
   Fix them all before anything else. `--warnings` also lists unused variables, shadowing, integer division.
3. **Run**: `python3 $G run <proj> --frames 120` -> your `print()` output plus errors with file:line.
4. **Look**: `python3 $G shot <proj> --frames 120` -> open the printed `contact_sheet.png` with your image viewer/Read tool.
   Never claim something "looks right" without looking at the sheet.
5. **Prove**: write a test in `tests/test_*.gd`, run `python3 $G test <proj>` (see godot-debug for playtests).

Fix the FIRST error first: one missing resource produces a cascade of "Node not found" / "null instance" errors below it.

## Commands

| command | what it does | example |
|---|---|---|
| `new DIR [--template 3d\|2d\|empty] [--name N] [--renderer forward_plus\|mobile\|compatibility]` | scaffold project.godot (input map, Jolt physics for 3D), main scene, player, a passing test, folders `scenes/ scripts/ assets/ tests/`; runs the import | `python3 $G new ~/games/demo --template 3d` |
| `check DIR [--warnings] [--scripts-only]` | load every .gd/.tscn/.tres (also scenes the main scene never loads), list ALL errors | `python3 $G check ~/games/demo` |
| `import DIR` | run the editor importer headless. Needed after adding GLB/PNG/WAV/fonts or a new `class_name`. Other commands do it automatically when files changed | `python3 $G import ~/games/demo` |
| `run DIR [--scene S] [--frames N]` | headless run, deterministic `--fixed-fps 60`, summarizes prints/errors | `python3 $G run ~/games/demo --frames 300` |
| `shot DIR [--frames N] [--tiles 12 \| --every K] [--size 640x360] [--video out.mp4]` | REAL rendering to PNG frames + labelled contact sheet | `python3 $G shot ~/games/demo --frames 180` |
| `eval DIR "code" [--frames N]` | run GDScript statements after N frames; `code` can be a `.gd` file or `-` (stdin) | `python3 $G eval ~/games/demo "print(find('Player').position)"` |
| `tree DIR [--scene S] [--depth D]` | dump nodes: type, global position, layers/masks, velocity, mesh size, scripts, animation names | `python3 $G tree ~/games/demo --scene assets/hero.glb` |
| `test DIR [files] [--filter NAME]` | run `tests/test_*.gd` headless; exit 1 on any failure | `python3 $G test ~/games/demo` |
| `export DIR --target linux\|windows\|web [--out F] [--debug]` | create/merge `export_presets.cfg`, export headless, list files + sizes | `python3 $G export ~/games/demo --target web` |
| `docs Class[.member] \| --search term` | the real 4.7 API (signatures + descriptions) from this engine binary | `python3 $G docs CharacterBody3D.move_and_slide` |

Options shared by run/eval/tree/shot: `--scene res://x.tscn` (or a path, or a `.glb`), `--frames N`,
`--inputs "0 hold move_forward 60; 70 tap jump"` (input replay, file or inline), `--expect "<bool expr>"`
(repeatable, exit 1 if false), `--tree`, `--perf`, `--debug-collisions`, `--log FILE`, `--timeout SEC`
(default 120), `--raw` (full Godot output), `--godot-arg X` (pass anything to godot), `--allow-errors`.

Inside `eval`/`--expect` code these names exist: `scene` (current scene), `tree` (SceneTree),
`find("Name" or "Path/To")`, `find_all("ClassName")`, `dump_tree()`, `perf()`, `await wait_frames(n)`,
`await wait_physics(n)`, `await wait_seconds(s)`, `press/release(action)`, `await hold(action, ticks)`,
`await tap(action)`, `assert_true/eq/gt/lt/near(...)`. Snippet errors are reported as `<eval>:LINE`.

### What the output looks like

```
$ python3 $G check ~/games/demo
res://scripts/enemy.gd:3: SCRIPT ERROR: Parse Error: The "onready" keyword was removed in Godot 4. Use the "@onready" annotation instead.
res://scenes/level2.tscn:6: ERROR: res://scenes/level2.tscn:6 - Parse Error: [ext_resource] referenced non-existent resource at: res://scripts/does_not_exist.gd.
checked 9 files: 5 ok, 4 with errors (0.2s)
  FAIL res://scenes/level2.tscn
```
```
$ python3 $G shot ~/games/demo --frames 180 --inputs "20 hold move_forward 70"
frames: 182 PNGs in ~/games/demo/.gdtool/shots/20261021-170000  (frame N = N/60 s)
contact sheet: ~/games/demo/.gdtool/shots/20261021-170000/contact_sheet.png  (12 tiles, every 16 frames)  <- open this image
```

## Seeing the game (`shot`): how it works and limits

- `--headless` CANNOT render (the dummy renderer crashes the movie writer). `shot` runs a normal window with
  `--write-movie`, positioned off-screen (`--position 20000,20000`) so it does not pop up, at `--size` (via a
  temporary `override.cfg` that is removed afterwards). Frames are deterministic (`--fixed-fps 60`).
- Needs `DISPLAY` (X11) or Wayland. With no display it re-runs itself under `xvfb-run` if installed, else
  it stops with a clear message (verified). xvfb is not installed here, so the xvfb path is untested; the real display `:1` works.
- Vulkan (Forward+) works here (AMD 680M). If frames are black or it crashes, try `--renderer compatibility`.
- Only the picked frames are kept (`--keep-frames` keeps all); `--video out.mp4` needs ffmpeg.
- Look at single frames for detail (`last frame:` path is printed). Collision shapes (`--debug-collisions`) are thin
  lines: check a full-size frame, not the thumbnails.
- Headless runs have a 64x64 root viewport: don't test camera projection / UI layout headless; use `shot`.
- RAM: a rendered run uses ~0.4-0.8 GB. Run one Godot at a time; everything has a timeout and is killed after.

## Godot 4 pitfalls (for models trained on Godot 3) - all verified on 4.7

`references/gdscript4-cheatsheet.md` has the long version with working code. The short list:

| Godot 3 (wrong now) | Godot 4 (correct) |
|---|---|
| `onready var x = $A` / `export var s = 5` / `tool` | `@onready var x = $A` / `@export var s := 5` / `@tool` (old keywords are parse errors) |
| `yield(get_tree(), "idle_frame")`, `yield(t, "timeout")` | `await get_tree().process_frame`, `await get_tree().create_timer(0.5).timeout` |
| `KinematicBody`, `Spatial`, `MeshInstance`, `Area`, `Position3D` | `CharacterBody3D`, `Node3D`, `MeshInstance3D`, `Area3D`, `Marker3D` (2D: `CharacterBody2D`...) |
| `velocity = move_and_slide(velocity, Vector3.UP)` | `velocity` is a built-in property: set it, then call `move_and_slide()` (no args). Don't multiply velocity by delta |
| `connect("hit", self, "_on_hit")` / `emit_signal("hit", 1)` | `hit.connect(_on_hit)` / `hit.emit(1)`; lambdas: `hit.connect(func(): print("x"))` |
| `scene.instance()` | `scene.instantiate()` |
| `$Tween.interpolate_property(...); $Tween.start()` | `var t := create_tween(); t.tween_property(node, "position", target, 0.5)`; `await t.finished` |
| `setget set_hp` | `var hp := 3: set(v): hp = clampi(v, 0, 10)` (inside the setter assign `hp`, never `self.hp`) |
| `File.new()`, `to_json()`, `deg2rad`, `rand_range`, `str2var`, `PoolStringArray` | `FileAccess.open()`, `JSON.stringify()`, `deg_to_rad`, `randf_range`, `str_to_var`, `PackedStringArray` |
| untyped everything | typed GDScript: `var speed: float = 5.0`, `var items: Array[String] = []`, `Dictionary[String, int]`, `func f(x: int) -> void:` |

More traps that cost time:
- **Untyped code hides errors until runtime.** `load(...).instance()` passes `check` but fails when run. Type your
  variables (`var ps := load(p) as PackedScene`) so `check` catches it.
- **glTF animations import with `loop_mode = NONE`.** Walk cycles stop after one loop unless you set
  `anim.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR` (or set loop in the import settings).
- **Imported model names**: the AnimationPlayer of an instanced GLB is a child: `$Visual/AnimationPlayer`. Get the
  real node and clip names with `python3 $G tree <proj> --scene assets/model.glb` before writing code. Names are case-sensitive (`"Walk"` != `"walk"`).
- `JSON.parse_string` returns numbers as float (`{"hp": 70.0}`).
- `@onready` vars are null in `_init()` and in setters run before `_ready()`.
- `get_parent().add_child(x)` inside `_ready()` fails ("Parent node is busy"): use `add_child.call_deferred(x)`.
- `user://` = `~/.local/share/godot/app_userdata/<project name>/` on Linux (logs in `logs/`).
- Physics: a body only collides with bodies whose layer is in its `collision_mask`. Areas detect, they don't block.
- Look up anything you're unsure of: `python3 $G docs Tween.tween_property`, `python3 $G docs --search look_at`.
  `docs KinematicBody` answers "Godot 3 API. In Godot 4 use: CharacterBody3D".

## Assets

- Copy assets into the project (`assets/characters/x.glb`), then `python3 $G import <proj>` (a 27 MB GLB took 14-20 s).
  Never reference files outside the project folder.
- Instance a GLB in a .tscn: `[ext_resource type="PackedScene" path="res://assets/characters/x.glb" id="2"]` then
  `[node name="Visual" parent="." instance=ExtResource("2")]`.
- Find scale/orientation before placing: `python3 $G eval <proj> --scene assets/x.glb "dump_tree()"` prints mesh `size=`;
  glTF characters face +Z. Bone positions: `sk.global_transform * sk.get_bone_global_pose(i).origin`.
- Characters from the full-character / unimate skills have a Mixamo-style rig (Hips, Spine, LeftArm...) and clips
  named as generated (e.g. `Walk`, `Wave`).

## Export

```bash
python3 $G export <proj> --target linux     # build/linux/<Name>.x86_64 + .pck   (verified: 70 MB + pck, runs)
python3 $G export <proj> --target windows   # build/windows/<Name>.exe + .pck    (verified: file produced)
python3 $G export <proj> --target web       # build/web/index.html + .wasm + .pck (no-threads build)
python3 -m http.server 8000 -d <proj>/build/web    # then open http://localhost:8000
```
- Needs export templates in `~/.local/share/godot/export_templates/<version>/` (the error message says exactly
  where to get them). `doctor` lists what's installed.
- Presets are appended to `export_presets.cfg` (existing presets are kept) with `exclude_filter="tests/*, .gdtool/*, build/*"`.
  `build/` gets a `.gdignore` so Godot never imports the exported files.
- Web always uses the Compatibility renderer (`rendering_method.web`), so check web visuals with `shot --renderer compatibility`.
  The web build was exported and file-checked here, not opened in a browser.
- Run `check` and `test` before exporting; export does not fail on script errors.

## Worked example (all of it was run): Fox Ranger

Project left at `~/personal/game-skills-tests/godot-fox/` (CharacterBody3D fox with Walk animation, camera, floor,
crate with collision, a chasing enemy, 7 passing tests, Linux build). Step-by-step with the exact files in
`references/worked-example.md`. Short version:

```bash
python3 $G new ~/personal/game-skills-tests/godot-fox --template 3d --name "Fox Ranger"
cp ~/personal/full-character-test/unimate-out/animated/FoxRanger_animated.glb godot-fox/assets/characters/
python3 $G import godot-fox
python3 $G tree godot-fox --scene assets/characters/FoxRanger_animated.glb   # -> AnimationPlayer anims=["Walk", "Wave"]
# edit scenes/player.tscn (instance the GLB as "Visual") and scripts/player.gd (play "Walk" while moving, loop it)
python3 $G check godot-fox                  # checked 8 files: 8 ok
python3 $G test godot-fox                   # total=7 passed=7 failed=0
python3 $G shot godot-fox --frames 240 --inputs godot-fox/tests/replays/walk_to_crate.txt
python3 $G export godot-fox --target linux
```

## Files

- `scripts/gd.py` - the CLI. `scripts/gdtool/runner.gd` (SceneTree driver used by run/eval/shot/test/check),
  `scripts/gdtool/gdtest.gd` (helpers + asserts; copied to `<proj>/tests/gdtest.gd`), `scripts/gdtool/errlog.gd`.
- `references/gdscript4-cheatsheet.md` - GDScript 4 syntax and common node recipes (movement, signals, tweens, timers, scenes, saving).
- `references/project-structure.md` - folder layout, project.godot, .tscn format you can write by hand, input map, autoloads.
- `references/worked-example.md` - the Fox Ranger build, file by file.
- Debugging, error catalogue, playtest bots, hang/crash handling: the **godot-debug** skill.
