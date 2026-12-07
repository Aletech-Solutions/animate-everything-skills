## gdtest.gd - helper + assert base used by `gd.py eval`, `gd.py play` and `gd.py test`.
## `gd.py test` copies this file to <project>/tests/gdtest.gd; test files do:
##     extends "res://tests/gdtest.gd"
##     func test_something() -> void:
##         var s := await load_scene("res://scenes/main.tscn")
##         await hold("move_forward", 60)
##         assert_gt(find("Player").global_position.length(), 1.0, "player moved")
## Every method named test_* runs in file order. before_each()/after_each() are optional.
## No class_name on purpose (works without the editor's global class cache).
extends RefCounted

var tree: SceneTree          ## set by the runner
var scene: Node              ## current scene (set by the runner or by load_scene)
var failures: PackedStringArray = []
var checks := 0


# ---------------------------------------------------------------- frames / time
## Wait n rendered frames (process frames).
func wait_frames(n: int = 1) -> void:
	for i in n:
		await tree.process_frame


## Wait n physics ticks (60 per second by default).
func wait_physics(n: int = 1) -> void:
	for i in n:
		await tree.physics_frame


## Wait game time in seconds (deterministic under --fixed-fps).
func wait_seconds(s: float) -> void:
	await tree.create_timer(s, true, true).timeout


# ---------------------------------------------------------------- input
## Press an InputMap action (goes through Input.parse_input_event, so _input/_unhandled_input
## AND Input.is_action_pressed()/get_vector() both see it).
func press(action: StringName, strength: float = 1.0) -> void:
	if not InputMap.has_action(action):
		push_error("gdtest: unknown input action '%s' (InputMap has: %s)" % [action, ", ".join(InputMap.get_actions().filter(func(a): return not str(a).begins_with("ui_")))])
		return
	var ev := InputEventAction.new()
	ev.action = action
	ev.pressed = true
	ev.strength = strength
	Input.parse_input_event(ev)


func release(action: StringName) -> void:
	var ev := InputEventAction.new()
	ev.action = action
	ev.pressed = false
	Input.parse_input_event(ev)


## Hold an action for n physics ticks, then release it.
func hold(action: StringName, ticks: int, strength: float = 1.0) -> void:
	press(action, strength)
	await wait_physics(ticks)
	release(action)
	await wait_physics(1)


## Press for one tick then release (jump, attack, interact...).
func tap(action: StringName) -> void:
	await hold(action, 2)


## Send a raw key (e.g. key(KEY_SPACE, true)). Prefer actions.
func key(keycode: Key, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.keycode = keycode
	ev.physical_keycode = keycode
	ev.pressed = pressed
	Input.parse_input_event(ev)


## Left click at a viewport position.
func click(pos: Vector2) -> void:
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT
		ev.position = pos
		ev.global_position = pos
		ev.pressed = pressed
		Input.parse_input_event(ev)
		await wait_frames(1)


# ---------------------------------------------------------------- scene helpers
## Instance a scene as the current scene (replacing the previous one) and wait one frame so _ready ran.
func load_scene(path: String) -> Node:
	var ps := load(path) as PackedScene
	if ps == null:
		fail("load_scene: cannot load '%s' as PackedScene" % path)
		return null
	if scene and is_instance_valid(scene):
		scene.queue_free()
		await wait_frames(1)
	scene = ps.instantiate()
	tree.root.add_child(scene)
	tree.current_scene = scene
	await wait_frames(1)
	return scene


## Find a node: by path relative to the scene ("Player/Camera3D"), absolute path, or by name anywhere below the scene.
func find(name_or_path: String, from: Node = null) -> Node:
	var base := from if from else scene
	if base == null:
		base = tree.root
	var n := base.get_node_or_null(NodePath(name_or_path))
	if n == null:
		n = base.find_child(name_or_path, true, false)
	if n == null:
		push_error("gdtest: node '%s' not found under %s" % [name_or_path, base.get_path()])
	return n


## All descendants of a given class (e.g. find_all("AnimationPlayer")).
func find_all(type_name: String, from: Node = null) -> Array[Node]:
	var base := from if from else scene
	return base.find_children("*", type_name, true, false)


func _fmt_v(v) -> String:
	if v is Vector3:
		return "(%.2f, %.2f, %.2f)" % [v.x, v.y, v.z]
	if v is Vector2:
		return "(%.1f, %.1f)" % [v.x, v.y]
	return str(v)


## Print the tree: path [Type] pos visible script, plus animation names for AnimationPlayers.
func dump_tree(node: Node = null, max_depth: int = 12, _depth: int = 0) -> void:
	if node == null:
		node = scene if scene else tree.root
	var line := "  ".repeat(_depth) + "%s [%s]" % [node.name, node.get_class()]
	if node is Node3D:
		line += " pos=" + _fmt_v(node.global_position)
		if not node.visible:
			line += " HIDDEN"
	elif node is Node2D or node is Control:
		line += " pos=" + _fmt_v(node.global_position)
		if not node.visible:
			line += " HIDDEN"
	if node is MeshInstance3D and node.mesh:
		line += " size=" + _fmt_v(node.get_aabb().size * node.global_basis.get_scale())
	if node is CollisionObject3D or node is CollisionObject2D:
		line += " layer=%d mask=%d" % [node.collision_layer, node.collision_mask]
	if node is CharacterBody3D or node is CharacterBody2D or node is RigidBody3D or node is RigidBody2D:
		line += " vel=" + _fmt_v(node.velocity if "velocity" in node else node.linear_velocity)
	if node is AnimationPlayer:
		line += " anims=%s playing=%s" % [node.get_animation_list(), node.current_animation]
	if node is Camera3D or node is Camera2D:
		line += " current=%s" % node.is_current()
	var scr = node.get_script()
	if scr:
		line += " script=" + scr.resource_path
	if node.owner == null and node != scene and _depth > 0 and node.scene_file_path != "":
		line += " (instance of %s)" % node.scene_file_path
	print(line)
	if _depth >= max_depth:
		return
	for c in node.get_children():
		dump_tree(c, max_depth, _depth + 1)


## Engine performance monitors as a Dictionary (and printed).
func perf(do_print: bool = true) -> Dictionary:
	var d := {
		"fps": Performance.get_monitor(Performance.TIME_FPS),
		"process_ms": Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
		"physics_ms": Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0,
		"static_mem_mb": Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0,
		"objects": Performance.get_monitor(Performance.OBJECT_COUNT),
		"nodes": Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
		"orphan_nodes": Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT),
		"draw_calls": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		"primitives": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
		"video_mem_mb": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
		"physics3d_active": Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS),
		"physics3d_pairs": Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS),
		"physics2d_active": Performance.get_monitor(Performance.PHYSICS_2D_ACTIVE_OBJECTS),
	}
	if do_print:
		var parts := []
		for k in d:
			var v = d[k]
			parts.append("%s=%s" % [k, str(int(v)) if is_equal_approx(v, roundf(v)) else "%.2f" % v])
		print("PERF ", " ".join(parts))
	return d


# ---------------------------------------------------------------- asserts
func _where() -> String:
	# file:line of the test code that called the assert (needs Godot 4.5+, debug build/editor binary)
	if Engine.has_method("capture_script_backtraces"):
		for bt in Engine.capture_script_backtraces():
			for i in bt.get_frame_count():
				var f: String = bt.get_frame_file(i)
				if not f.ends_with("gdtest.gd"):
					return "%s:%d" % [f, bt.get_frame_line(i)]
	return "?"


func fail(msg: String) -> void:
	checks += 1
	var line := "%s: %s" % [_where(), msg]
	failures.append(line)
	print("ASSERT FAILED ", line)


func _ok() -> void:
	checks += 1


func assert_true(cond: bool, msg: String = "expected true") -> void:
	if cond: _ok()
	else: fail(msg)


func assert_false(cond: bool, msg: String = "expected false") -> void:
	if not cond: _ok()
	else: fail(msg)


func assert_eq(a, b, msg: String = "") -> void:
	if typeof(a) == typeof(b) and a == b or (a is float or a is int) and (b is float or b is int) and a == b: _ok()
	else: fail("%s expected %s == %s" % [msg, var_to_str(a), var_to_str(b)])


func assert_ne(a, b, msg: String = "") -> void:
	if a != b: _ok()
	else: fail("%s expected %s != %s" % [msg, var_to_str(a), var_to_str(b)])


func assert_gt(a, b, msg: String = "") -> void:
	if a > b: _ok()
	else: fail("%s expected %s > %s" % [msg, str(a), str(b)])


func assert_lt(a, b, msg: String = "") -> void:
	if a < b: _ok()
	else: fail("%s expected %s < %s" % [msg, str(a), str(b)])


func assert_near(a, b, eps: float = 0.01, msg: String = "") -> void:
	var close := false
	if a is Vector2 or a is Vector3:
		close = a.distance_to(b) <= eps
	else:
		close = absf(a - b) <= eps
	if close: _ok()
	else: fail("%s expected %s ~= %s (eps %s)" % [msg, str(a), str(b), str(eps)])


func assert_not_null(v, msg: String = "expected non-null") -> void:
	if v != null and (not (v is Object) or is_instance_valid(v)): _ok()
	else: fail(msg)


func assert_has_node(path: String, msg: String = "") -> void:
	var base := scene if scene else tree.root
	if base.get_node_or_null(NodePath(path)) != null: _ok()
	else: fail("%s node '%s' not found under %s" % [msg, path, base.get_path()])
