extends "res://tests/gdtest.gd"
## game-vfx: the pool must not leak. Every preset is spawned 3 times, loops are stopped, and after the longest
## effect has finished: active == 0, the second round reuses instances (built does not grow), no orphan nodes.

func _all_names() -> Array:
	return VFX.names()


func _round() -> void:
	var loops: Array = []
	for n in _all_names():
		for i in 3:
			var h: Node3D = VFX.spawn(n, Vector3(i * 2.0, 1.0, 0.0))
			assert_not_null(h, "spawn %s" % n)
			if bool(VFX.presets[n].get("loop", false)):
				loops.append(h)
	await wait_seconds(0.5)
	for h in loops:
		VFX.stop(h)
	await wait_seconds(10.0)      # longest loop lifetime after stop is ~9 s (snow)


func test_pool_returns_to_baseline() -> void:
	await load_scene("res://scenes/main.tscn")
	var base_orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	await _round()
	var s1: Dictionary = VFX.stats()
	assert_eq(s1["active"], 0, "round 1: all effects finished and returned to the pool")
	var built1: int = s1["built"]
	assert_eq(built1, _all_names().size() * 3, "round 1 built one instance per concurrent spawn")
	await _round()
	var s2: Dictionary = VFX.stats()
	assert_eq(s2["active"], 0, "round 2: active back to 0")
	assert_eq(s2["built"], built1, "round 2 reused pooled instances (no new nodes)")
	assert_eq(s2["pooled"], built1, "everything is idle in the pool")
	var orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	assert_true(orphans <= base_orphans, "no orphan nodes leaked (%d -> %d)" % [base_orphans, orphans])


func test_parented_effect_survives_parent_free() -> void:
	await load_scene("res://scenes/main.tscn")
	var holder := Node3D.new()
	scene.add_child(holder)
	var h := VFX.spawn("heal_aura", Vector3.ZERO, {"parent": holder})
	assert_eq(h.get_parent(), holder, "attached to parent")
	VFX.stop(h)
	await wait_seconds(2.0)
	assert_eq(h.get_parent(), VFX, "returned under VFX after stop")
	var h2 := VFX.spawn("heal_aura", Vector3.ZERO, {"parent": holder})
	holder.queue_free()             # parent dies while the effect is attached
	await wait_frames(3)
	assert_false(is_instance_valid(h2), "instance freed with its parent")
	await wait_frames(2)
	assert_eq(VFX.stats()["by_name"].get("heal_aura", 0), 0, "dead entry dropped from the active list")


func test_unknown_preset_and_screen_api() -> void:
	await load_scene("res://scenes/main.tscn")
	VFX.shake(0.5)
	assert_gt(VFX.stats()["trauma"], 0.0, "shake adds trauma")
	VFX.hitstop(100)
	assert_lt(Engine.time_scale, 0.1, "hitstop slows time")
	await wait_seconds(0.2 * 0.02 + 0.01)   # game time is slowed, real 100 ms passes in ~6 frames
	await wait_frames(10)
	assert_near(Engine.time_scale, 1.0, 0.001, "time scale restored after hitstop")
	await wait_seconds(1.0)
	assert_eq(VFX.stats()["trauma"], 0.0, "trauma decays to 0")
	await VFX.fade_out(0.2)
	await VFX.fade_in(0.2)
	VFX.damage_flash()
	VFX.chromatic_pulse()
	VFX.setup_environment("noir")


func test_mesh_effects_restore_materials() -> void:
	await load_scene("res://scenes/main.tscn")
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.RED
	bm.material = mat
	mi.mesh = bm
	scene.add_child(mi)
	VFX.hit_flash(mi)
	assert_not_null(mi.material_overlay, "flash overlay set")
	VFX.outline(mi)
	VFX.rim(mi)
	await wait_seconds(0.3)
	assert_not_null(mi.material_overlay, "outline+rim remain after the flash ends")
	VFX.clear_outline(mi)
	VFX.clear_rim(mi)
	assert_true(mi.material_overlay == null, "all overlays cleared")
	await VFX.dissolve(mi, 0.3)
	assert_false(mi.visible, "dissolved node hidden")
	assert_true(mi.get_surface_override_material(0) == null, "original (null override) material restored")
	await VFX.dissolve(mi, 0.3, {"reverse": true})
	assert_true(mi.visible and mi.get_surface_override_material(0) == null, "spawn-in restores material")
	VFX.toon(mi)
	assert_true(mi.get_surface_override_material(0) is ShaderMaterial, "toon material applied")
	VFX.restore_materials(mi)
	assert_true(mi.get_surface_override_material(0) == null, "restore_materials undoes toon")


func test_decals_expire() -> void:
	await load_scene("res://scenes/main.tscn")
	for i in 5:
		VFX.decal("scorch", Vector3(i, 0, 0), Vector3.UP, 1.0, 0.5)
	assert_eq(VFX.stats()["decals"], 5, "5 decals live")
	await wait_seconds(0.7)
	assert_eq(VFX.stats()["decals"], 0, "decals expired")


func test_trail_builds_and_shrinks() -> void:
	await load_scene("res://scenes/main.tscn")
	var a := Node3D.new()
	var b := Node3D.new()
	scene.add_child(a)
	scene.add_child(b)
	b.position = Vector3(0, 0.5, 0)
	var t: Node = VFX.trail(a, b, {"length": 10})
	for i in 20:
		a.position.x += 0.1
		b.position.x += 0.1
		await wait_frames(1)
	assert_eq(t.call("sample_count"), 10, "trail keeps `length` samples")
	t.set("emitting", false)
	await wait_frames(12)
	assert_eq(t.call("sample_count"), 0, "trail shrinks to nothing when emitting = false")
	t.queue_free()
