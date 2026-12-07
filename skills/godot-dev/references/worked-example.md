# Worked example: Fox Ranger (3D, animated GLB character)

Result: `~/personal/game-skills-tests/godot-fox/` - a fox (FoxRanger GLB, 30-joint Mixamo-style rig) walks on a
floor with a follow camera, plays its `Walk` clip while moving, is blocked by a crate, and is chased by an enemy
that damages it. 7 headless tests pass, a contact sheet shows it, and a Linux build runs.
Every command below was run in this order. `G=~/.agents/skills/godot-dev/scripts/gd.py`.

## 1. Scaffold

```bash
cd ~/personal/game-skills-tests
python3 $G new godot-fox --template 3d --name "Fox Ranger"
# created 3d project 'Fox Ranger' ... [import] done in 3.1s (0 errors)
python3 $G test godot-fox          # template tests pass before you change anything
```

## 2. Add the model and learn its real structure

```bash
mkdir -p godot-fox/assets/characters
cp ~/personal/full-character-test/unimate-out/animated/FoxRanger_animated.glb godot-fox/assets/characters/
python3 $G import godot-fox        # [import] done in 19.8s (0 errors)
python3 $G tree godot-fox --scene assets/characters/FoxRanger_animated.glb
```
```
FoxRanger_animated [Node3D] pos=(0.00, 0.00, 0.00)
  Armature [Node3D] pos=(0.00, 0.00, 0.00)
    Skeleton3D [Skeleton3D] pos=(0.00, 0.00, 0.00)
      Body [MeshInstance3D] pos=(0.00, 0.00, 0.00) size=(1.21, 1.84, 1.99)
  AnimationPlayer [AnimationPlayer] anims=["Walk", "Wave"] playing=
```
So: AnimationPlayer is a direct child of the model root, clips are `Walk` and `Wave`. Check loop modes and
where the feet are (to place the collider):
```bash
python3 $G eval godot-fox --scene assets/characters/FoxRanger_animated.glb "var ap: AnimationPlayer = find('AnimationPlayer')
for n in ap.get_animation_list():
	print(n, ' length=', ap.get_animation(n).length, ' loop=', ap.get_animation(n).loop_mode)
var sk: Skeleton3D = find('Skeleton3D')
for b in ['Hips', 'LeftToeBase', 'Head']:
	print(b, ' ', sk.global_transform * sk.get_bone_global_pose(sk.find_bone(b)).origin)"
# Walk length=2.0 loop=0     <- 0 = LOOP_NONE: must be set to loop in code
# Hips (0.0, 0.59, 0.0)  LeftToeBase (0.16, 0.0, 0.23)  Head (0.0, 1.26, -0.02)   -> feet at y=0, faces +Z, ~1.4 m
```

## 3. Player scene: collider + model instance + camera (`scenes/player.tscn`)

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

[node name="CameraPivot" type="Node3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.5, 0)
top_level = true

[node name="Camera3D" type="Camera3D" parent="CameraPivot"]
transform = Transform3D(1, 0, 0, 0, 0.906, 0.423, 0, -0.423, 0.906, 0, 2.5, 5)
current = true
```

## 4. Player script (`scripts/player.gd`, key parts)

```gdscript
extends CharacterBody3D
@export var speed := 3.0
@export var jump_velocity := 4.5
@export var turn_speed := 10.0
@export var max_health := 100
signal health_changed(value: int)
signal died
var health := max_health
var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
@onready var visual: Node3D = $Visual
@onready var anim: AnimationPlayer = $Visual/AnimationPlayer
@onready var camera_pivot: Node3D = $CameraPivot

func _ready() -> void:
	add_to_group("player")
	anim.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR   # glTF clips import non-looping

func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var dir := camera_pivot.global_basis * Vector3(input.x, 0, input.y)
	dir.y = 0
	dir = dir.normalized()
	if dir != Vector3.ZERO:
		velocity.x = dir.x * speed
		velocity.z = dir.z * speed
		visual.rotation.y = lerp_angle(visual.rotation.y, atan2(dir.x, dir.z), turn_speed * delta)
	else:
		velocity.x = move_toward(velocity.x, 0, speed)
		velocity.z = move_toward(velocity.z, 0, speed)
	move_and_slide()
	var moving := Vector2(velocity.x, velocity.z).length() > 0.1
	if moving and is_on_floor():
		if anim.current_animation != "Walk":
			anim.play("Walk")
		anim.speed_scale = Vector2(velocity.x, velocity.z).length() / speed
	elif anim.is_playing():
		anim.pause()

func _process(_delta: float) -> void:
	camera_pivot.global_position = global_position + Vector3(0, 1.5, 0)

func is_walking() -> bool:            # handy for tests
	return anim.is_playing() and anim.current_animation == "Walk"

func take_damage(amount: int) -> void:
	if health <= 0:
		return
	health = maxi(health - amount, 0)
	health_changed.emit(health)
	if health == 0:
		died.emit()
```
The level (`scenes/main.tscn`) is the 3D template's: WorldEnvironment + sun with shadows + 40x40 floor
(StaticBody3D) + a crate (StaticBody3D with BoxShape3D) + the Player instance + `scenes/enemy.tscn` (a red sphere
CharacterBody3D that walks to the "player" group and calls `take_damage(10)` through an Area3D hitbox).

## 5. Check, test, look

```bash
python3 $G check godot-fox     # checked 8 files: 8 ok, 0 with errors
python3 $G test godot-fox      # 7 PASS lines, === total=7 passed=7 failed=0 ===
python3 $G shot godot-fox --frames 240 --inputs godot-fox/tests/replays/walk_to_crate.txt \
    --out godot-fox/.gdtool/shots/walk --video godot-fox/.gdtool/shots/walk/walk.mp4
# contact sheet: .../.gdtool/shots/walk/contact_sheet.png  (12 tiles, every 21 frames)
```
The sheet shows: the fox idle facing the camera (f0), walking away (f22-f88, Walk playing), turning right and
stopping against the crate (f110+), the red enemy closing in. `tests/replays/walk_to_crate.txt`:
```
20  hold move_forward 70
90  hold move_right   60
150 tap  jump
```
Numeric proof of the same replay (deterministic: two runs print the identical final position):
```bash
python3 $G run godot-fox --frames 150 --inputs godot-fox/tests/replays/walk_to_crate.txt \
    --expect "find('Player').global_position.x < 1.2"      # blocked by the crate at x=2 -> stops at 1.1
```

## 6. Export

```bash
python3 $G export godot-fox --target linux
#   build/linux/Fox_Ranger.pck  31.06 MB
#   build/linux/Fox_Ranger.x86_64  70.11 MB
godot-fox/build/linux/Fox_Ranger.x86_64 --headless --quit-after 120; echo $?    # 0
```

## What went wrong on the way (and how it was found)

The first copy of the GLB had a `Walk` clip whose Hips translation sat ~2.8 m in front of the rest pose, so the
fox mesh drifted away from its collider while walking. Seen on the contact sheet (fox shrinking when walking away
from the camera although the camera follows it), confirmed numerically with `eval` (Hips global position in
rest vs Walk), locked down with `test_mesh_stays_on_collider_while_walking`. The asset was then rebuilt with
centred clips and the test passes without any workaround. See godot-debug `references/errors.md`
("character jumps/teleports when switching animations").
