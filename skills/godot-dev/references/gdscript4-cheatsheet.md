# GDScript 4 cheat sheet (verified on Godot 4.7.2)

Every snippet here ran without errors under `gd.py run` (sources: `~/personal/game-skills-tests/pitfalls/scripts/godot4.gd`,
`recipes.gd`, `mover.gd`). When unsure about a name, run `python3 $G docs Class.member`.

## Script skeleton

```gdscript
extends CharacterBody3D            # the node type this script attaches to
class_name Player                  # optional global name (needs `gd.py import` once after adding it)

signal health_changed(old_value: int, new_value: int)
signal died

enum State { IDLE, WALK, DEAD }

const BULLET := preload("res://scenes/bullet.tscn")   # load at compile time; path must exist

@export var max_health: int = 100                  # shown in the inspector, saved in the .tscn
@export_range(0.0, 10.0, 0.5) var speed := 4.0
@export var target: Node3D                         # node reference set in the editor/.tscn
@onready var label: Label3D = $Label3D             # resolved right before _ready()

var state: State = State.IDLE
var items: Array[String] = []                      # typed array
var stats: Dictionary[String, int] = {"str": 3}    # typed dictionary (4.4+)
var health := 100:                                 # property with setter
	set(value):
		var old := health
		health = clampi(value, 0, max_health)      # assign the member itself, NOT self.health (recursion)
		health_changed.emit(old, health)
		if health == 0:
			died.emit()


func _ready() -> void:            # node and children are in the tree
	pass

func _process(delta: float) -> void:          # every rendered frame (visuals, camera, UI)
	pass

func _physics_process(delta: float) -> void:  # fixed 60 Hz (movement, physics)
	pass

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("jump"):
		print("jump pressed via event")
```

Lifecycle order: `_init()` (no children, @onready vars are null) -> `_enter_tree()` -> children `_ready()` -> own `_ready()`.

## Movement

```gdscript
# 3D character (velocity is a built-in property; move_and_slide() takes no arguments)
extends CharacterBody3D
@export var speed := 5.0
@export var jump_velocity := 4.5
var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")

func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var dir := (global_basis * Vector3(input.x, 0, input.y)).normalized()   # or camera basis
	if dir != Vector3.ZERO:
		velocity.x = dir.x * speed
		velocity.z = dir.z * speed
	else:
		velocity.x = move_toward(velocity.x, 0, speed)
		velocity.z = move_toward(velocity.z, 0, speed)
	move_and_slide()
```
```gdscript
# 2D platformer
extends CharacterBody2D
@export var speed := 260.0
@export var jump_velocity := -480.0          # 2D: -Y is up
var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")

func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
	var dir := Input.get_axis("move_left", "move_right")
	velocity.x = dir * speed if dir != 0.0 else move_toward(velocity.x, 0, speed)
	move_and_slide()
```
Face the movement direction (3D): `visual.rotation.y = lerp_angle(visual.rotation.y, atan2(dir.x, dir.z), 10 * delta)`
(glTF models face +Z). Look at a point: `look_at(target_pos, Vector3.UP)` (-Z faces the target).

## Signals

```gdscript
health_changed.connect(_on_health_changed)               # method reference: typos are compile errors
died.connect(func(): print("lambda: died"), CONNECT_ONE_SHOT)
button.pressed.connect(_on_pressed.bind(3))               # extra bound argument
health_changed.emit(100, 70)
area.body_entered.connect(func(body: Node3D): print("area entered by ", body.name))
await died                                                # wait for a signal
```
Avoid `Callable(self, "_on_hti")` strings: a typo connects silently and never fires.

## Await, timers, tweens

```gdscript
await get_tree().process_frame                   # next frame
await get_tree().physics_frame
await get_tree().create_timer(0.25).timeout      # one-shot delay

var timer := Timer.new()                         # repeating timer node
timer.wait_time = 0.1
timer.timeout.connect(_on_timer)
add_child(timer)
timer.start()

var tween := create_tween()                      # tweens are created, never added as nodes
tween.tween_property(box, "position", Vector3(0, 2, 0), 0.5).set_trans(Tween.TRANS_SINE)
tween.tween_callback(func(): print("tween done"))
await tween.finished
# parallel: create_tween().set_parallel(true); loop: .set_loops(); kill: tween.kill()
```

## Scenes and nodes

```gdscript
var ps := load("res://scenes/coin.tscn") as PackedScene
var coin := ps.instantiate() as Node3D          # NOT instance()
coin.position = Vector3(1, 2, 3)
add_child(coin)                                   # from _ready of a parent being built: add_child.call_deferred(coin)
coin.queue_free()                                 # safe delete at end of frame
get_tree().change_scene_to_file("res://scenes/level2.tscn")
get_tree().reload_current_scene()
get_tree().quit()

$Path/To/Node            # == get_node("Path/To/Node"); errors if missing
get_node_or_null("Maybe")  # null instead of error
%UniqueName              # node marked "unique name in owner" (unique_name_in_owner = true in .tscn)
find_child("Player", true, false)   # recursive search by name
add_to_group("enemies"); get_tree().get_nodes_in_group("enemies"); get_tree().get_first_node_in_group("player")
call_deferred("_later", 7); set_deferred("visible", true)
is_instance_valid(node)  # false after free()
```

## Physics queries

```gdscript
var space := get_world_3d().direct_space_state       # inside _physics_process (or after a physics frame)
var q := PhysicsRayQueryParameters3D.create(Vector3(0, 5, 0), Vector3(0, -5, 0))
q.collision_mask = 1
var hit := space.intersect_ray(q)                     # {} when nothing hit
if hit: print(hit.collider, hit.position, hit.normal)
```
Or a `RayCast3D` node: `ray.is_colliding()`, `ray.get_collider()`. Layers: `collision_layer` = what I am,
`collision_mask` = what I hit/detect. Bit N = layer N+1 (`collision_mask = 3` means layers 1 and 2).

## Animation

```gdscript
@onready var anim: AnimationPlayer = $Visual/AnimationPlayer    # GLB instance: player is a child
func _ready() -> void:
	anim.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR   # glTF clips import non-looping
anim.play("Walk")            # exact, case-sensitive clip name (list: anim.get_animation_list())
anim.speed_scale = 1.5
anim.pause(); anim.stop()
anim.current_animation; anim.is_playing()
await anim.animation_finished
```

## Data, files, math

```gdscript
print("Score: %05d  time %.2f  name %s" % [42, 3.14159, "fox"])
print("fmt: {a} and {b}".format({"a": 1, "b": 2}))
var inv := {"apple": 2}; inv["pear"] = inv.get("pear", 0) + 1
nums.sort(); nums.map(func(x): return x * 2); nums.filter(func(x): return x > 1)
JSON.stringify({"hp": 70}); JSON.parse_string(text)          # numbers come back as float
var f := FileAccess.open("user://save.json", FileAccess.WRITE); f.store_string(data); f.close()
var cfg := ConfigFile.new(); cfg.set_value("player", "best", 99); cfg.save("user://settings.cfg")
randf_range(0.0, 1.0); randi_range(1, 6); clampf(v, 0, 1); lerpf(a, b, t); deg_to_rad(180.0); move_toward(v, 0, step)
ProjectSettings.globalize_path("user://save.json")   # -> ~/.local/share/godot/app_userdata/<name>/save.json
```

## UI

```gdscript
var label := Label.new()
label.text = "HP: 3"
var layer := CanvasLayer.new()      # draws on top of the 3D view
layer.add_child(label)
add_child(layer)
```

## Godot 3 -> 4 error messages you will see (exact text from 4.7)

| you wrote | Godot 4.7 says |
|---|---|
| `export var speed = 5` | `The "export" keyword was removed in Godot 4. Use an export annotation ("@export", "@export_range", etc.) instead.` |
| `onready var x = $A` | `The "onready" keyword was removed in Godot 4. Use the "@onready" annotation instead.` |
| `tool` | `The "tool" keyword was removed in Godot 4. Use the "@tool" annotation instead.` |
| `yield(get_tree(), "idle_frame")` | `"yield" was removed in Godot 4. Use "await" instead.` |
| `connect("ready", self, "_on_ready")` | `Invalid argument for "connect()" function: argument 2 should be "Callable" but is ...` |
| `var v setget set_v` | `Expected end of statement after variable declaration, found "Identifier" instead.` |
| `KinematicBody.new()` | `Identifier "KinematicBody" not declared in the current scope. Did you mean to use "CharacterBody3D"?` |
| `Spatial.new()` | `... Did you mean to use "Node3D"?` |
| `deg2rad(90)` / `rand_range` / `str2var` | `Function "deg2rad()" not found in base self. Did you mean to use "deg_to_rad()"?` (`randf_range()`, `str_to_var()`) |
| `PoolStringArray()` | `... Did you mean to use "PackedStringArray()"?` |
| `File.new()` | `Identifier "File" not declared in the current scope.` -> `FileAccess.open(path, FileAccess.WRITE)` |
| `ps.instance()` (untyped) | runtime: `Invalid call. Nonexistent function 'instance' in base 'PackedScene'.` |
| `$Tween.interpolate_property` (untyped) | runtime error; use `create_tween().tween_property(...)` |
