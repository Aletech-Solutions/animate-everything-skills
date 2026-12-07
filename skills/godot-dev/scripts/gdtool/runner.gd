## runner.gd - driven by gd.py (do not run by hand unless you know the config format).
##   godot --path <proj> --script <abs>/runner.gd -- <config.json>
## config keys:
##   mode: "scene" | "test"
##   scene: res path ("" = project main scene)        frames: int (ticks to run before eval/quit)
##   size: [w, h] (window size, only matters when rendering)
##   inputs: [{"tick": int, "action": str, "pressed": bool, "strength": float}]
##   eval_script: absolute path of a script (extends gdtest.gd) with func run()
##   tree: bool (dump scene tree at the end)   perf: bool (print Performance monitors at the end)
##   tests: [res paths]   filter: substring of test names   test_timeout: frames per test
extends SceneTree

const GDTEST := "gdtest.gd"

var cfg := {}
var tick := 0
var errlog = null
var exit_code := 0


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("runner.gd: missing config path after --")
		quit(2)
		return
	var txt := FileAccess.get_file_as_string(args[0])
	var parsed = JSON.parse_string(txt)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("runner.gd: bad config json " + args[0])
		quit(2)
		return
	cfg = parsed
	if ClassDB.class_exists("Logger"):
		errlog = load(get_script().resource_path.get_base_dir().path_join("errlog.gd")).new()
		OS.add_logger(errlog)
	if cfg.has("size") and DisplayServer.get_name() != "headless":
		var s := Vector2i(int(cfg.size[0]), int(cfg.size[1]))
		DisplayServer.window_set_size(s)
	# --debug-collisions etc. are not always applied to a --script main loop: set the hints ourselves
	var cl := OS.get_cmdline_args()
	if cfg.get("debug_collisions", false) or cl.has("--debug-collisions"):
		debug_collisions_hint = true
	if cfg.get("debug_navigation", false) or cl.has("--debug-navigation"):
		debug_navigation_hint = true
	if cfg.get("debug_paths", false) or cl.has("--debug-paths"):
		debug_paths_hint = true
	physics_frame.connect(_on_physics)
	_main.call_deferred()


func _on_physics() -> void:
	for ev in cfg.get("inputs", []):
		if int(ev.tick) == tick:
			var e := InputEventAction.new()
			e.action = ev.action
			e.pressed = bool(ev.pressed)
			e.strength = float(ev.get("strength", 1.0))
			Input.parse_input_event(e)
			print("GDTOOL_INPUT tick=%d %s %s" % [tick, ev.action, "press" if e.pressed else "release"])
	tick += 1


func _err_count() -> int:
	return errlog.errors if errlog else 0


func _main() -> void:
	var mode: String = cfg.get("mode", "scene")
	if mode == "test":
		await _run_tests()
	elif mode == "check":
		_run_check()
	else:
		await _run_scene()
	print("GDTOOL_DONE ticks=%d exit=%d" % [tick, exit_code])
	quit(exit_code)


func _run_scene() -> void:
	var path: String = cfg.get("scene", "")
	if path == "":
		path = ProjectSettings.get_setting("application/run/main_scene", "")
	if path == "":
		push_error("runner.gd: no scene given and application/run/main_scene is not set")
		exit_code = 2
		return
	var ps = load(path)
	if not ps is PackedScene:
		push_error("runner.gd: cannot load scene '%s'" % path)
		exit_code = 2
		return
	var err := change_scene_to_packed(ps)
	if err != OK:
		push_error("runner.gd: change_scene_to_packed failed: %s" % error_string(err))
		exit_code = 2
		return
	var guard := 0
	while current_scene == null and guard < 10:   # change_scene_* is deferred by one frame
		await process_frame
		guard += 1
	print("GDTOOL_SCENE ", path)
	var frames := int(cfg.get("frames", 60))
	for i in frames:
		await process_frame
	var api = null
	if cfg.get("eval_script", "") != "":
		var scr = load(cfg.eval_script)
		if scr == null or not scr.can_instantiate():
			push_error("runner.gd: eval snippet failed to compile (see SCRIPT ERROR above)")
			exit_code = 3
			return
		api = scr.new()
		api.tree = self
		api.scene = current_scene
		print("GDTOOL_EVAL_BEGIN")
		var state := {"done": false}
		var runner := func():
			await api.run()
			state.done = true
		runner.call()
		var waited := 0
		var limit := int(cfg.get("eval_timeout", 36000))
		while not state.done and waited < limit:
			await process_frame
			waited += 1
		print("GDTOOL_EVAL_END")
		if not state.done:
			push_error("runner.gd: eval did not finish (runtime error inside it, or waited > %d frames)" % limit)
			exit_code = 3
		if api.failures.size() > 0:
			exit_code = 1
	if cfg.get("tree", false):
		var t = api if api else load(get_script().resource_path.get_base_dir().path_join(GDTEST)).new()
		t.tree = self
		t.scene = current_scene
		print("GDTOOL_TREE_BEGIN")
		t.dump_tree(current_scene, int(cfg.get("depth", 12)))
		print("GDTOOL_TREE_END")
	if cfg.get("perf", false):
		var t2 = load(get_script().resource_path.get_base_dir().path_join(GDTEST)).new()
		t2.perf()


func _run_check() -> void:
	var bad := 0
	for path in cfg.get("files", []):
		var before := _err_count()
		var res = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REUSE)
		var ok := res != null
		if ok and res is Script:
			ok = res.can_instantiate() or res.is_abstract() if res.has_method("is_abstract") else res.can_instantiate()
		elif ok and res is PackedScene and cfg.get("instantiate", true):
			var inst = res.instantiate()
			if inst == null:
				ok = false
			else:
				inst.free()
		if ok and _err_count() > before:
			ok = false
		if not ok:
			bad += 1
		print("GDTOOL_CHECK %s %s" % ["ok" if ok else "FAIL", path])
	exit_code = 1 if bad > 0 else 0


func _release_all() -> void:
	for a in InputMap.get_actions():
		Input.action_release(a)


func _run_tests() -> void:
	var total := 0
	var failed := 0
	var filter: String = cfg.get("filter", "")
	var timeout := int(cfg.get("test_timeout", 3600))
	var fail_lines := PackedStringArray()
	for path in cfg.get("tests", []):
		var scr = load(path)
		if scr == null or not scr.can_instantiate():
			print("GDTOOL_TEST FAIL %s::<load> script failed to compile (see SCRIPT ERROR above)" % path)
			fail_lines.append("%s: does not compile" % path)
			total += 1
			failed += 1
			continue
		var names := []
		for m in scr.get_script_method_list():
			var n: String = m.name
			if n.begins_with("test_") and not names.has(n) and (filter == "" or n.contains(filter) or path.contains(filter)):
				names.append(n)
		for n in names:
			total += 1
			var t = scr.new()
			t.tree = self
			var errs_before := _err_count()
			if t.has_method("before_each"):
				await t.before_each()
			var state := {"done": false}
			var runner := func():
				await t.call(n)
				state.done = true
			runner.call()
			var waited := 0
			while not state.done and waited < timeout:
				await process_frame
				waited += 1
			if t.has_method("after_each"):
				await t.after_each()
			var why := ""
			if not state.done:
				why = "did not finish within %d frames (runtime error in an awaited test, or an endless wait)" % timeout
			elif t.failures.size() > 0:
				why = "; ".join(t.failures)
			elif _err_count() > errs_before:
				why = "engine/script error during test: " + (errlog.last if errlog else "")
			if why == "":
				print("GDTOOL_TEST PASS %s::%s (%d checks)" % [path, n, t.checks])
			else:
				failed += 1
				print("GDTOOL_TEST FAIL %s::%s -> %s" % [path, n, why])
				fail_lines.append("%s::%s -> %s" % [path, n, why])
			# cleanup between tests
			_release_all()
			if t.scene and is_instance_valid(t.scene):
				t.scene.queue_free()
			if current_scene and is_instance_valid(current_scene):
				current_scene.queue_free()
			await process_frame
			await process_frame
	print("GDTOOL_TESTS total=%d passed=%d failed=%d" % [total, total - failed, failed])
	exit_code = 1 if failed > 0 or total == 0 else 0
