extends Node3D
## VFX gallery: triggers every game-vfx effect on a timeline so ONE `gd.py shot --every 60` gives a labelled
## contact sheet. Slot i is captured at frame (i+1)*60; each effect has its own station (16 m apart) so leftovers
## never leak into the next tile. Prints "PERF <slot> ..." at every capture (draw calls, GPU/CPU ms, effects active).
##   python3 gd.py shot vfx-godot --scene res://scenes/gallery_particles.tscn --frames 1500 --every 60

@export var section := "particles"   # particles | meshes | screen

const SLOT := 60
const GAP := 16.0

var frame := 0
var slots: Array = []
var cam: Camera3D
var hud: Label
var info: Label
var vp_rid: RID
var ctx := {}          # per-slot objects
var perf_rows: Array = []
var fox_scene: PackedScene


func _ready() -> void:
	vp_rid = get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp_rid, true)
	fox_scene = load("res://assets/FoxRanger.glb") as PackedScene
	_build_world()
	match section:
		"particles": _particles()
		"meshes": _meshes()
		"screen": _screen()
		"tune": _tune()
	if section != "screen":
		VFX.setup_environment(String(ctx.get("tune_grade", "glow")))
	print("GALLERY %s: %d slots, run --frames %d --every %d" % [section, slots.size(), (slots.size() + 1) * SLOT, SLOT])


func _process(_delta: float) -> void:
	frame += 1
	for i in slots.size():
		var s: Dictionary = slots[i]
		var cap := (i + 1) * SLOT
		if frame == maxi(1, cap - int(s.get("lead", 5))):
			(s["start"] as Callable).call()
		if frame == i * SLOT + 2:
			var st: Vector3 = s["pos"]
			cam.global_position = st + (s.get("cam", Vector3(0, 1.7, 4.2)) as Vector3)
			cam.look_at(st + (s.get("look", Vector3(0, 1.0, 0)) as Vector3))
			hud.text = "%02d  %s" % [i + 1, s["label"]]
		if frame == cap:
			_record(s["label"])
		if s.has("after") and frame == cap + int(s.get("after_delay", 2)):
			(s["after"] as Callable).call()
	var vs := VFX.stats()
	info.text = "frame %d   draws %d   gpu %.2f ms   active fx %d   time_scale %.2f   cam offset %.3f,%.3f" % [frame,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		RenderingServer.viewport_get_measured_render_time_gpu(vp_rid), vs["active"], Engine.time_scale, cam.h_offset, cam.v_offset]
	if frame == (slots.size() + 1) * SLOT - 1:
		print("GALLERY DONE %s  stats=%s" % [section, VFX.stats()])


func _record(label: String) -> void:
	var dc := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
	var prims := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
	var gpu := RenderingServer.viewport_get_measured_render_time_gpu(vp_rid)
	var cpu := RenderingServer.viewport_get_measured_render_time_cpu(vp_rid)
	print("PERF %-28s draws=%4d prims=%7d gpu_ms=%.2f cpu_ms=%.2f active_fx=%d" % [label, dc, prims, gpu, cpu, VFX.active_count()])


func add(label: String, lead: int, start: Callable, extra: Dictionary = {}) -> Vector3:
	var pos := Vector3(slots.size() * GAP, 0, 0)
	var s := {"label": label, "lead": lead, "start": start, "pos": pos}
	s.merge(extra, true)
	slots.append(s)
	return pos


# ------------------------------------------------------------------ world

func _build_world() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.13, 0.15, 0.2)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.55, 0.6, 0.7)
	env.ambient_light_energy = 0.6
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -35, 0)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(1200, 60)
	ground.mesh = pm
	ground.position = Vector3(560, 0, 0)
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.42, 0.43, 0.46)
	gm.albedo_texture = _grid_texture()
	gm.uv1_triplanar = true
	gm.uv1_scale = Vector3(0.5, 0.5, 0.5)
	gm.roughness = 0.95
	ground.material_override = gm
	add_child(ground)
	cam = Camera3D.new()
	cam.fov = 60
	add_child(cam)
	cam.make_current()
	var layer := CanvasLayer.new()
	layer.layer = 10
	add_child(layer)
	hud = Label.new()
	var ls := LabelSettings.new()
	ls.font_size = 30
	ls.outline_size = 8
	ls.outline_color = Color.BLACK
	hud.label_settings = ls
	hud.position = Vector2(64, 6)
	layer.add_child(hud)
	info = Label.new()
	var ls2 := LabelSettings.new()
	ls2.font_size = 15
	ls2.outline_size = 5
	ls2.outline_color = Color.BLACK
	info.label_settings = ls2
	info.position = Vector2(64, 46)
	layer.add_child(info)


func _grid_texture() -> ImageTexture:
	var img := Image.create(64, 64, true, Image.FORMAT_RGB8)
	img.fill(Color(0.85, 0.85, 0.85))
	for i in 64:
		for j in [0, 1]:
			img.set_pixel(i, j, Color(0.6, 0.6, 0.62))
			img.set_pixel(j, i, Color(0.6, 0.6, 0.62))
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _box(at: Vector3, size: Vector3, color: Color) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	mi.material_override = null
	bm.material = m
	mi.position = at
	add_child(mi)
	return mi


func _prim(mesh: PrimitiveMesh, at: Vector3, color: Color) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	mesh.material = m
	mi.mesh = mesh
	mi.position = at
	add_child(mi)
	return mi


func _capsule(at: Vector3, color := Color(0.8, 0.5, 0.3)) -> MeshInstance3D:
	var c := CapsuleMesh.new()
	c.radius = 0.3
	c.height = 1.7
	return _prim(c, at + Vector3(0, 0.85, 0), color)


func _fox(at: Vector3, clip := "Walk") -> Node3D:
	var f := fox_scene.instantiate() as Node3D
	f.position = at
	add_child(f)
	var aps := f.find_children("*", "AnimationPlayer", true, false)
	if not aps.is_empty():
		var ap := aps[0] as AnimationPlayer
		if ap.has_animation(clip):
			ap.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
			ap.play(clip)
	return f


# ------------------------------------------------------------------ particles section

func _particles() -> void:
	var p: Vector3
	p = add("hit_spark", 4, func() -> void: VFX.spawn("hit_spark", slots[0]["pos"] + Vector3(0, 1, 0)))
	_box(p + Vector3(0, 1, -0.4), Vector3(2, 2, 0.2), Color(0.5, 0.5, 0.55))
	p = add("hit_flash (stylised hit)", 5, func() -> void: VFX.spawn("hit_flash", slots[1]["pos"] + Vector3(0, 1, 0)))
	_capsule(p + Vector3(0, 0, -0.5))
	p = add("dust_puff (footsteps/landing)", 14, func() -> void:
		var q: Vector3 = slots[2]["pos"]
		VFX.spawn("dust_puff", q + Vector3(-0.8, 0.05, 0))
		VFX.spawn("dust_puff", q + Vector3(0.8, 0.05, 0.3), {"scale": 1.6}))
	p = add("explosion (t=0.17s)", 10, func() -> void: VFX.spawn("explosion", slots[3]["pos"] + Vector3(0, 0.5, 0)),
		{"cam": Vector3(0, 3, 10), "look": Vector3(0, 1.5, 0)})
	p = add("explosion (t=0.9s)", 54, func() -> void: VFX.spawn("explosion", slots[4]["pos"] + Vector3(0, 0.5, 0)),
		{"cam": Vector3(0, 3, 10), "look": Vector3(0, 1.8, 0)})
	p = add("fire (loop)", 80, func() -> void: ctx["fire"] = VFX.spawn("fire", slots[5]["pos"] + Vector3(0, 0.15, 0)),
		{"after": func() -> void: VFX.stop(ctx["fire"])})
	for k in 3:
		var lg := _prim(CylinderMesh.new(), p + Vector3(0, 0.1, 0), Color(0.3, 0.2, 0.12))
		(lg.mesh as CylinderMesh).top_radius = 0.08
		(lg.mesh as CylinderMesh).bottom_radius = 0.08
		(lg.mesh as CylinderMesh).height = 1.0
		lg.rotation = Vector3(PI / 2, k * PI / 3, 0)
	p = add("torch (loop)", 80, func() -> void: ctx["torch"] = VFX.spawn("torch", slots[6]["pos"] + Vector3(0, 1.6, 0)),
		{"after": func() -> void: VFX.stop(ctx["torch"])})
	var stick := _prim(CylinderMesh.new(), p + Vector3(0, 0.75, 0), Color(0.35, 0.25, 0.15))
	(stick.mesh as CylinderMesh).top_radius = 0.05
	(stick.mesh as CylinderMesh).bottom_radius = 0.04
	(stick.mesh as CylinderMesh).height = 1.5
	p = add("smoke_column (loop)", 50, func() -> void: ctx["smoke"] = VFX.spawn("smoke_column", slots[7]["pos"]),
		{"cam": Vector3(0, 3, 11), "look": Vector3(0, 3, 0), "after": func() -> void: VFX.stop(ctx["smoke"])})
	p = add("magic_charge (loop)", 40, func() -> void: ctx["charge"] = VFX.spawn("magic_charge", slots[8]["pos"] + Vector3(0, 1.2, 0)),
		{"after": func() -> void: VFX.stop(ctx["charge"])})
	p = add("magic_trail + trail(projectile)", 50, func() -> void:
		var q: Vector3 = slots[9]["pos"]
		var orb := _prim(SphereMesh.new(), q + Vector3(-4, 1.2, 0), Color(1, 1, 1))
		(orb.mesh as SphereMesh).radius = 0.1
		(orb.mesh as SphereMesh).height = 0.2
		((orb.mesh as SphereMesh).material as StandardMaterial3D).emission_enabled = true
		((orb.mesh as SphereMesh).material as StandardMaterial3D).emission = Color(0.8, 0.6, 1.0)
		((orb.mesh as SphereMesh).material as StandardMaterial3D).emission_energy_multiplier = 4.0
		ctx["orb_fx"] = VFX.spawn("magic_trail", Vector3.ZERO, {"parent": orb})
		ctx["orb_trail"] = VFX.trail(orb, null, {"width": 0.18, "color_start": Color(0.9, 0.8, 1.0, 0.9), "color_end": Color(0.5, 0.2, 1.0, 0.0)})
		var tw := create_tween()
		tw.tween_property(orb, "position", q + Vector3(4, 1.2, 0), 1.6).set_trans(Tween.TRANS_SINE)
		tw.tween_callback(func() -> void:
			VFX.spawn("magic_impact", orb.position)
			VFX.stop(ctx["orb_fx"])
			(ctx["orb_trail"] as Node).set("emitting", false)
			orb.visible = false))
	p = add("magic_impact", 6, func() -> void: VFX.spawn("magic_impact", slots[10]["pos"] + Vector3(0, 1.2, 0)))
	p = add("heal_aura (loop, parent=char)", 60, func() -> void:
		ctx["heal"] = VFX.spawn("heal_aura", Vector3(0, -0.85, 0), {"parent": ctx["heal_c"]}),
		{"after": func() -> void: VFX.stop(ctx["heal"])})
	ctx["heal_c"] = _capsule(p, Color(0.4, 0.6, 0.9))
	p = add("buff_aura (loop)", 60, func() -> void: ctx["buff"] = VFX.spawn("buff_aura", slots[12]["pos"]),
		{"after": func() -> void: VFX.stop(ctx["buff"])})
	_capsule(p, Color(0.8, 0.3, 0.3))
	p = add("pickup_sparkle (loop)", 60, func() -> void: ctx["spark"] = VFX.spawn("pickup_sparkle", slots[13]["pos"] + Vector3(0, 0.8, 0)),
		{"after": func() -> void: VFX.stop(ctx["spark"])})
	ctx["coin"] = _coin(p + Vector3(0, 0.8, 0))
	p = add("collect_burst", 6, func() -> void: VFX.spawn("collect_burst", slots[14]["pos"] + Vector3(0, 0.8, 0)))
	p = add("level_up", 30, func() -> void: VFX.spawn("level_up", slots[15]["pos"]), {"cam": Vector3(0, 2.5, 8), "look": Vector3(0, 1.5, 0)})
	_capsule(p, Color(0.5, 0.7, 0.4))
	p = add("muzzle_flash", 2, func() -> void:
		VFX.spawn("muzzle_flash", slots[16]["pos"] + Vector3(0.55, 1.2, 0), {"basis": Basis(Vector3.UP, -PI / 2)}),
		{"cam": Vector3(0, 1.8, 4), "look": Vector3(0, 1.2, 0)})
	_box(p + Vector3(0, 1.2, 0), Vector3(1.0, 0.12, 0.12), Color(0.2, 0.2, 0.22))
	p = add("rain (camera-local loop)", 30, func() -> void: ctx["rain"] = VFX.spawn("rain", Vector3.ZERO),
		{"after": func() -> void: VFX.stop(ctx["rain"])})
	_capsule(p)
	p = add("snow (camera-local loop)", 30, func() -> void: ctx["snow"] = VFX.spawn("snow", Vector3.ZERO),
		{"after": func() -> void: VFX.stop(ctx["snow"])})
	_capsule(p)
	p = add("fireflies (ambient loop)", 30, func() -> void: ctx["ff"] = VFX.spawn("fireflies", slots[19]["pos"]),
		{"after": func() -> void: VFX.stop(ctx["ff"])})
	for k in 5:
		_prim(SphereMesh.new(), p + Vector3(-2.5 + k * 1.2, 0.3, -1.5 + (k % 2)), Color(0.2, 0.35, 0.2))
	p = add("waterfall_splash (loop)", 40, func() -> void: ctx["wf"] = VFX.spawn("waterfall_splash", slots[20]["pos"] + Vector3(0, 0.3, 0)),
		{"after": func() -> void: VFX.stop(ctx["wf"])})
	_box(p + Vector3(0, 2.0, -0.9), Vector3(3, 4, 1), Color(0.35, 0.33, 0.3))
	var w := VFX.make_water(Vector2(6, 4))
	w.position = p + Vector3(0, 0.25, 1.2)
	add_child(w)
	p = add("trail (weapon swing, mid-swing)", 16, func() -> void:
		var piv: Node3D = ctx["sword_pivot"]
		ctx["swing"] = VFX.trail(piv.get_node("Tip"), piv.get_node("Base"), {"length": 10, "color_start": Color(0.85, 0.95, 1.0, 0.85), "color_end": Color(0.3, 0.6, 1.0, 0.0), "energy": 1.6})
		var tw := create_tween()
		tw.tween_property(piv, "rotation:y", piv.rotation.y - 4.2, 0.45).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT),
		{"cam": Vector3(0, 3.0, 4.5), "look": Vector3(0, 1.0, 0)})
	var pivot := Node3D.new()
	pivot.position = p + Vector3(0, 1.1, 0)
	pivot.rotation.y = 1.8
	add_child(pivot)
	var blade := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(1.1, 0.04, 0.1)
	blade.mesh = bm
	blade.position = Vector3(0.75, 0, 0)
	pivot.add_child(blade)
	var tip := Node3D.new(); tip.name = "Tip"; tip.position = Vector3(1.3, 0, 0); pivot.add_child(tip)
	var base := Node3D.new(); base.name = "Base"; base.position = Vector3(0.3, 0, 0); pivot.add_child(base)
	ctx["sword_pivot"] = pivot
	_capsule(p)
	p = add("decals (scorch + footprints)", 3, func() -> void:
		var q: Vector3 = slots[22]["pos"]
		VFX.decal("scorch", q + Vector3(-0.8, 0, 0), Vector3.UP, 2.2, 8.0)
		for k in 5:
			VFX.decal("footprint", q + Vector3(0.9 + (k % 2) * 0.35, 0, 1.6 - k * 0.7), Vector3.UP, 0.45, 8.0, PI)
		VFX.decal("scorch", q + Vector3(0, 1.0, -0.88), Vector3.BACK, 0.8, 8.0),
		{"cam": Vector3(0, 4.0, 4.5), "look": Vector3(0, 0.3, 0)})
	_box(p + Vector3(0, 1.0, -1.0), Vector3(3, 2, 0.2), Color(0.6, 0.6, 0.62))


func _coin(at: Vector3) -> MeshInstance3D:
	var c := CylinderMesh.new()
	c.top_radius = 0.25
	c.bottom_radius = 0.25
	c.height = 0.06
	var mi := _prim(c, at, Color(1.0, 0.8, 0.2))
	(c.material as StandardMaterial3D).metallic = 0.8
	(c.material as StandardMaterial3D).roughness = 0.3
	mi.rotation = Vector3(PI / 2, 0.4, 0)
	return mi


# ------------------------------------------------------------------ mesh shaders section

func _meshes() -> void:
	var p: Vector3
	p = add("hit_flash: skinned fox + static box", 2, func() -> void:
		VFX.hit_flash(ctx["f_flash"])
		VFX.hit_flash(ctx["b_flash"]), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_flash"] = _fox(p + Vector3(-0.7, 0, 0))
	ctx["b_flash"] = _box(p + Vector3(0.9, 0.5, 0), Vector3(0.8, 0.8, 0.8), Color(0.6, 0.4, 0.25))
	p = add("hit_flash red (color param)", 2, func() -> void:
		VFX.hit_flash(ctx["f_red"], Color(1, 0.1, 0.1), 0.2)
		VFX.hit_flash(ctx["b_red"], Color(1, 0.1, 0.1), 0.2), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_red"] = _fox(p + Vector3(-0.7, 0, 0))
	ctx["b_red"] = _box(p + Vector3(0.9, 0.5, 0), Vector3(0.8, 0.8, 0.8), Color(0.6, 0.4, 0.25))
	p = add("dissolve (death, t=0.5)", 30, func() -> void:
		VFX.dissolve(ctx["f_dis"], 1.0)
		VFX.dissolve(ctx["s_dis"], 1.0, {"edge_color": Color(0.3, 0.8, 1.0)}), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_dis"] = _fox(p + Vector3(-0.7, 0, 0))
	var sph := SphereMesh.new()
	sph.radius = 0.5
	sph.height = 1.0
	ctx["s_dis"] = _prim(sph, p + Vector3(0.9, 0.6, 0), Color(0.7, 0.7, 0.75))
	p = add("dissolve reverse (spawn, t=0.6)", 36, func() -> void:
		VFX.dissolve(ctx["f_sp"], 1.0, {"reverse": true, "edge_color": Color(0.4, 1.0, 0.6)}), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_sp"] = _fox(p)
	p = add("outline (selected/interactable)", 5, func() -> void:
		VFX.outline(ctx["f_out"], Color(1.0, 0.8, 0.2), 0.025)
		VFX.outline(ctx["c_out"], Color(0.3, 0.9, 1.0), 0.04), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_out"] = _fox(p + Vector3(-0.7, 0, 0))
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.35
	cyl.bottom_radius = 0.4
	cyl.height = 0.9
	ctx["c_out"] = _prim(cyl, p + Vector3(0.9, 0.45, 0), Color(0.45, 0.3, 0.18))
	p = add("rim / fresnel glow", 5, func() -> void:
		VFX.rim(ctx["f_rim"], Color(0.3, 0.8, 1.0), 2.0)
		VFX.rim(ctx["s_rim"], Color(1.0, 0.5, 0.2), 2.0), {"cam": Vector3(0, 1.6, 4.2), "look": Vector3(0, 0.8, 0)})
	ctx["f_rim"] = _fox(p + Vector3(-0.7, 0, 0))
	var sph2 := SphereMesh.new()
	sph2.radius = 0.5
	sph2.height = 1.0
	ctx["s_rim"] = _prim(sph2, p + Vector3(0.9, 0.6, 0), Color(0.3, 0.3, 0.35))
	p = add("toon (right) vs standard (left)", 5, func() -> void:
		VFX.toon(ctx["f_toon"], 3)
		VFX.toon(ctx["s_toon"], 3)
		VFX.toon(ctx["t_toon"], 2), {"cam": Vector3(0, 1.7, 5.0), "look": Vector3(0, 0.7, 0)})
	_fox(p + Vector3(-1.7, 0, 0))
	ctx["f_toon"] = _fox(p + Vector3(-0.5, 0, 0))
	var sph3 := SphereMesh.new()
	sph3.radius = 0.45
	sph3.height = 0.9
	ctx["s_toon"] = _prim(sph3, p + Vector3(0.7, 0.5, 0), Color(0.9, 0.4, 0.3))
	var tor := TorusMesh.new()
	tor.inner_radius = 0.2
	tor.outer_radius = 0.42
	ctx["t_toon"] = _prim(tor, p + Vector3(1.7, 0.5, 0), Color(0.3, 0.6, 0.9))
	(ctx["t_toon"] as Node3D).rotation = Vector3(1.0, 0, 0.3)
	p = add("water (depth tint + foam)", 5, func() -> void: pass, {"cam": Vector3(0, 3.2, 5.0), "look": Vector3(0, 0, 0)})
	_water_scene(p)
	p = add("wind sway foliage (t)", 5, func() -> void: pass, {"cam": Vector3(0, 1.4, 3.5), "look": Vector3(0, 0.5, 0)})
	_grass(p)
	slots[slots.size() - 1]["pos"] = p
	var p2 := add("wind sway foliage (t+0.4s)", 5, func() -> void: pass, {"cam": Vector3(0, 1.4, 3.5), "look": Vector3(0, 0.5, 0)})
	slots[slots.size() - 1]["pos"] = p
	p2 = p2  # same station, 0.4 s later -> blade tops moved
	p = add("shield bubble + hit ripple", 8, func() -> void:
		VFX.shield_hit(ctx["shield"], (ctx["shield"] as Node3D).global_position + Vector3(0.6, 0.4, 0.9)), {"cam": Vector3(0, 1.8, 4.5), "look": Vector3(0, 0.8, 0)})
	_capsule(p)
	var sh := VFX.make_shield(1.2)
	sh.position = p + Vector3(0, 0.6, 0)
	add_child(sh)
	ctx["shield"] = sh


func _water_scene(p: Vector3) -> void:
	# a sloped shore + rocks so the depth tint / foam has something to show
	var ramp := _box(p + Vector3(0, -0.3, -1.6), Vector3(8, 0.4, 4), Color(0.55, 0.5, 0.4))
	ramp.rotation.x = 0.22
	for k in 4:
		var r := SphereMesh.new()
		r.radius = 0.35 + 0.1 * k
		r.height = r.radius * 2.0
		_prim(r, p + Vector3(-2.2 + k * 1.5, 0.05, 0.4 - (k % 2) * 0.8), Color(0.4, 0.38, 0.36))
	var w := VFX.make_water(Vector2(8, 6))
	w.position = p + Vector3(0, 0.2, 0)
	add_child(w)
	# dig the ground: water needs something below it; the gallery ground is at y=0 so depth = 0.2 m except over the pit
	var pit := _box(p + Vector3(0, -0.01, 1.2), Vector3(8, 0.02, 2.5), Color(0.13, 0.15, 0.2))
	pit.visible = false


func _grass(p: Vector3) -> void:
	var tex: Texture2D = load("res://vfx/textures/grass.png")
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var holder := Node3D.new()
	holder.position = p
	add_child(holder)
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	for k in 60:
		var q := QuadMesh.new()
		q.size = Vector2(0.8, 0.8)
		q.center_offset = Vector3(0, 0.4, 0)
		q.material = mat
		var mi := MeshInstance3D.new()
		mi.mesh = q
		mi.position = Vector3(rng.randf_range(-2.0, 2.0), 0, rng.randf_range(-1.5, 0.8))
		mi.rotation.y = rng.randf() * PI
		holder.add_child(mi)
	VFX.apply_wind(holder, 0.18, 0.8, 2.2)


# ------------------------------------------------------------------ screen section

func _screen() -> void:
	var p := Vector3.ZERO
	# one shared station; every slot uses the same position
	_screen_set(p)
	var grades := ["none", "glow", "warm", "cold", "noir", "vibrant", "dusk"]
	for g in grades:
		add("grade: setup_environment(\"%s\")" % g, 3, func() -> void: VFX.setup_environment(g, ctx["env"]))
	add("shake(0.8) (offset vs crosshair)", 8, func() -> void:
		VFX.setup_environment("glow", ctx["env"])
		VFX.shake(0.8))
	add("hitstop(500ms) during explosion", 20, func() -> void:
		VFX.spawn("explosion", Vector3(2.2, 0.5, -1.5), {"shake": false})
		get_tree().create_timer(0.08).timeout.connect(func() -> void: VFX.hitstop(500)))
	add("damage_flash (red vignette)", 3, func() -> void: VFX.damage_flash(0.9, 0.5))
	add("chromatic_pulse", 3, func() -> void: VFX.chromatic_pulse(2.0, 0.4))
	add("fade(0.6) to black", 40, func() -> void: VFX.fade(0.6, 0.5), {"after": func() -> void: VFX.fade_in(0.2), "after_delay": 2})
	for s in slots:
		s["pos"] = p
		s["cam"] = Vector3(0, 2.2, 6.0)
		s["look"] = Vector3(0, 1.0, 0)


func _screen_set(p: Vector3) -> void:
	var we := get_children().filter(func(n: Node) -> bool: return n is WorldEnvironment)
	ctx["env"] = (we[0] as WorldEnvironment).environment
	_fox(p + Vector3(-1.2, 0, 0))
	_box(p + Vector3(1.4, 0.5, -0.5), Vector3(1, 1, 1), Color(0.3, 0.5, 0.8))
	_box(p + Vector3(-2.6, 0.75, -1.5), Vector3(1, 1.5, 1), Color(0.8, 0.3, 0.3))
	var pole := _box(p + Vector3(0, 1.0, -1.0), Vector3(0.06, 2.0, 0.06), Color(1, 1, 1))
	pole.name = "Pole"
	VFX.spawn("fire", p + Vector3(0.2, 0.1, 0.8), {"scale": 0.7})
	var layer := CanvasLayer.new()
	add_child(layer)
	var cross := ColorRect.new()
	cross.color = Color(0, 1, 0, 0.8)
	cross.size = Vector2(2, 30)
	cross.position = Vector2(get_viewport().get_visible_rect().size.x / 2 - 1, get_viewport().get_visible_rect().size.y / 2 - 15)
	layer.add_child(cross)


# ------------------------------------------------------------------ tune: solo presets listed in res://tune.txt
func _tune() -> void:
	var jf := FileAccess.open("res://tune_presets.json", FileAccess.READ)
	if jf != null:
		var extra: Dictionary = JSON.parse_string(jf.get_as_text())
		for k in extra:
			VFX.register_preset(k, extra[k])
	var f := FileAccess.open("res://tune.txt", FileAccess.READ)
	var lines := f.get_as_text().split("\n", false) if f != null else PackedStringArray(["explosion"])
	for line in lines:
		var parts := line.strip_edges().split(" ")
		var n := parts[0]
		if n == "grade":
			ctx["tune_grade"] = parts[1]
			continue
		var lead := int(parts[1]) if parts.size() > 1 else 20
		var idx := slots.size()
		add("%s (lead %d)" % [n, lead], lead, func() -> void:
			var q: Vector3 = slots[idx]["pos"]
			var y := 0.0 if n in ["dust_puff", "smoke_column", "fire", "level_up", "heal_aura", "buff_aura", "waterfall_splash", "fireflies"] else 1.0
			ctx[n + str(idx)] = VFX.spawn(n, q + Vector3(0, y, 0)),
			{"after": func() -> void: VFX.stop(ctx.get(n + str(idx)))})
