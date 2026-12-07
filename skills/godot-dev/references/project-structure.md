# Project structure and hand-written Godot 4 files

## Layout (what `gd.py new` creates)

```
mygame/
  project.godot            # engine config: name, main scene, input map, renderer, physics
  scenes/main.tscn         # main scene (run/main_scene)
  scenes/player.tscn       # one scene per reusable thing (player, enemy, pickup, level, ui)
  scripts/player.gd        # scripts, same base name as the scene they drive
  assets/                  # models/ textures/ audio/ fonts/ (imported by Godot)
  tests/gdtest.gd          # test base class (copied by gd.py)
  tests/test_player.gd     # headless tests: gd.py test mygame
  .gitignore               # .godot/ .gdtool/ build/
  .godot/                  # import cache - generated, never edit, never commit
  .gdtool/                 # gd.py temp files and shots (ignored by Godot and git)
  build/                   # exports (has .gdignore)
```
Conventions: snake_case file names, PascalCase node names, one script per scene root, small scenes
instanced into bigger ones, `res://` paths only (never absolute paths). Moving/renaming a file breaks every
`path="res://..."` that points at it: grep for the old path and fix it, then `gd.py check`.

## project.godot essentials

```ini
config_version=5

[application]
config/name="Fox Ranger"
run/main_scene="res://scenes/main.tscn"
config/features=PackedStringArray("4.7", "Forward Plus")

[autoload]
Game="*res://scripts/game.gd"          ; global singleton node, reachable as `Game` from any script

[display]
window/size/viewport_width=1280
window/size/viewport_height=720
window/stretch/mode="canvas_items"     ; 2D/UI games: scale with the window

[input]
move_left={
"deadzone": 0.2,
"events": [Object(InputEventKey,"physical_keycode":65), Object(InputEventKey,"physical_keycode":4194319), Object(InputEventJoypadMotion,"axis":0,"axis_value":-1.0)]
}
jump={
"deadzone": 0.2,
"events": [Object(InputEventKey,"physical_keycode":32), Object(InputEventJoypadButton,"button_index":0)]
}
attack={
"deadzone": 0.2,
"events": [Object(InputEventMouseButton,"button_index":1)]
}

[physics]
3d/physics_engine="Jolt Physics"
common/physics_ticks_per_second=60

[rendering]
renderer/rendering_method="forward_plus"     ; forward_plus | mobile | gl_compatibility
```
The minimal `Object(InputEventKey,"physical_keycode":N)` form is accepted (Godot fills the rest).
Keycodes: A-Z = 65-90, Space 32, Enter 4194309, Escape 4194305, Shift 4194325, Left 4194319, Up 4194320,
Right 4194321, Down 4194322 (`OS.get_keycode_string(k)` / `KEY_*` constants in code).
Actions created by `gd.py new`: move_left, move_right, move_forward, move_back, jump, attack, interact, sprint, pause.
Read a setting in code: `ProjectSettings.get_setting("physics/3d/default_gravity")`.

## .tscn format (write it by hand)

```ini
[gd_scene load_steps=4 format=3]

[ext_resource type="Script" path="res://scripts/player.gd" id="1_script"]
[ext_resource type="PackedScene" path="res://assets/characters/FoxRanger_animated.glb" id="2_fox"]

[sub_resource type="CapsuleShape3D" id="shape"]
radius = 0.4
height = 1.8

[node name="Player" type="CharacterBody3D"]
script = ExtResource("1_script")

[node name="CollisionShape3D" type="CollisionShape3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.9, 0)
shape = SubResource("shape")

[node name="Visual" parent="." instance=ExtResource("2_fox")]

[node name="Camera3D" type="Camera3D" parent="Visual"]
current = true
```
Rules:
- Header first, then all `[ext_resource]` (files), then `[sub_resource]` (inline resources), then `[node]`s.
  `load_steps` = resources + 1 (only a hint; a wrong number still loads).
- The first node has no `parent`. Direct children use `parent="."`, deeper ones `parent="Visual"` or
  `parent="Visual/Arm"` (path from the root, without the root's name).
- Instanced scenes: `[node name="X" parent="." instance=ExtResource("id")]` (no `type`).
- `Transform3D(a, b, c, d, e, f, g, h, i, ox, oy, oz)`: the 9 basis numbers are the basis **rows** (row-major),
  then the origin. A 25° ramp rising along +X is `Transform3D(0.906, -0.423, 0, 0.423, 0.906, 0, 0, 0, 1, x, y, z)`;
  check with `gd.py eval ... "print(find('Ramp').global_transform)"`. Identity
  rotation at (0, 0.9, 0) is `Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.9, 0)`. 2D uses `position = Vector2(x, y)`.
- Signal connections: `[connection signal="body_entered" from="Hitbox" to="." method="_on_hitbox_body_entered"]` at the end.
- Groups: `[node name="Enemy" type="CharacterBody3D" groups=["enemies"]]`.
- `uid="uid://..."` attributes are optional; Godot adds them when the editor saves. Paths win when both exist.
- Easier than writing big scenes: build nodes in `_ready()` from code, or write a small scene and instance it.

## Autoload (global singleton)

```gdscript
# scripts/game.gd, registered in [autoload] as Game="*res://scripts/game.gd"
extends Node
var score := 0
signal score_changed(v: int)
func add_score(n: int) -> void:
	score += n
	score_changed.emit(score)
```
Any script: `Game.add_score(10)`. Autoloads exist in `gd.py run/eval/test` too.

## Where things live at runtime (Linux)

- `user://` -> `~/.local/share/godot/app_userdata/<config/name>/` (saves, `logs/godot.log`).
- Exported game reads `res://` from the `.pck` next to the binary.
