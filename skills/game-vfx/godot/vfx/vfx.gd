extends Node
## game-vfx autoload. Register in project.godot:   [autoload]  VFX="*res://vfx/vfx.gd"
## (scripts/add_vfx.py does it). Do NOT add `class_name VFX` (it would clash with the autoload name).
##
##   var h := VFX.spawn("explosion", global_position)          # pooled one-shot, recycles itself
##   var fire := VFX.spawn("fire", pos)  ...  VFX.stop(fire)     # looping presets run until stopped
##   VFX.spawn("heal_aura", Vector3.ZERO, {"parent": player})   # follows a node (position is local)
##   VFX.spawn("hit_spark", p, {"scale": 2.0, "color": Color.CYAN, "dir": normal})
##   VFX.hit_flash(enemy); VFX.dissolve(enemy, 1.2); VFX.outline(chest, Color.GOLD); VFX.rim(player, Color.CYAN)
##   VFX.shake(0.5); VFX.hitstop(80); VFX.damage_flash(); await VFX.fade_out(0.5); VFX.setup_environment("glow")
## Preset names are shared with the three.js version (presets.json in the game-vfx skill).

const Presets := preload("vfx_presets.gd")
const Trail := preload("vfx_trail.gd")

## Use CPUParticles3D instead of GPUParticles3D (set before the first spawn). Also read from the project setting
## "vfx/use_cpu_particles". GPU particles work in all 3 renderers in 4.7; CPU is for very old GPUs / huge counts of tiny emitters.
var use_cpu_particles := false
## Camera shake: max offset in meters at trauma 1 and how fast trauma decays per second.
var shake_max_offset := 0.35
var shake_decay := 1.6
## Enable Environment glow on the Compatibility renderer too (off by default: it washes out dark colours there).
var compat_glow := false
## Seconds of extra life before a finished one-shot is recycled.
var recycle_margin := 0.1

var presets: Dictionary = {}
var base_dir := ""

var _free: Dictionary = {}        # pool key -> Array of idle Node3D instances
var _active: Array = []           # Array of Dictionary entries (see spawn)
var _mat_cache: Dictionary = {}
var _tex_cache: Dictionary = {}
var _shader_cache: Dictionary = {}
var _built := 0
var _time := 0.0
var _trauma := 0.0
var _shake_t := 0.0
var _shake_cam: Camera3D = null
var _shake_base := Vector2.ZERO
var _hitstop_left := 0.0
var _hitstop_prev := 1.0
var _canvas: CanvasLayer
var _vignette: ColorRect
var _chroma: ColorRect
var _fade: ColorRect
var _vig := 0.0
var _vig_decay := 2.5
var _chroma_amt := 0.0
var _chroma_decay := 3.0
var _decals: Array = []
var _rdt := 1.0 / 60.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	base_dir = (get_script() as Script).resource_path.get_base_dir()
	presets = (Presets.DATA as Dictionary).duplicate(true)
	presets.erase("_doc")
	use_cpu_particles = bool(ProjectSettings.get_setting("vfx/use_cpu_particles", use_cpu_particles))
	_build_screen()


# ======================================================================= particles: public API

## Spawn a preset at `at` (global position, or local to opts.parent). Returns the instance (a Node3D) or null.
## opts: scale (float, sizes/speeds/radii), color (Color tint, multiplies the ramp), dir (Vector3: effect's +Y points
## along it, e.g. a surface normal), basis (Basis), parent (Node3D to follow), shake (bool, default true),
## light (bool, default true).
func spawn(preset_name: String, at := Vector3.ZERO, opts: Dictionary = {}) -> Node3D:
	if not presets.has(preset_name):
		push_error("VFX.spawn: unknown preset '%s'. Known: %s" % [preset_name, ", ".join(names())])
		return null
	var p: Dictionary = presets[preset_name]
	var s := float(opts.get("scale", 1.0))
	var tint: Color = opts.get("color", Color.WHITE)
	var key := "%s|%.3f|%s" % [preset_name, s, tint.to_html()]
	var inst: Node3D = null
	var pool: Array = _free.get(key, [])
	while inst == null and not pool.is_empty():
		var c: Variant = pool.pop_back()
		if is_instance_valid(c):
			inst = c
	if inst == null:
		inst = _build(preset_name, p, s, tint)
	var parent: Node = opts.get("parent", null)
	if parent != null and is_instance_valid(parent):
		inst.reparent(parent, false)
		inst.position = at
	else:
		if inst.get_parent() != self:
			inst.reparent(self, false)
		inst.position = at
	if opts.has("basis"):
		inst.basis = opts["basis"]
	elif opts.has("dir"):
		inst.basis = _basis_up(opts["dir"])
	else:
		inst.basis = Basis.IDENTITY
	if bool(p.get("follow_camera", false)):
		var fcam := get_viewport().get_camera_3d()
		if fcam != null:
			inst.global_position = fcam.global_position   # before restart(), so preprocess fills around the camera
	inst.visible = true
	var loop := bool(p.get("loop", false))
	var entry := {
		"node": inst, "key": key, "name": preset_name, "t0": _time, "loop": loop, "stopping": false,
		"end": INF if loop else _time + _duration(p) + recycle_margin,
		"pending": [], "follow": bool(p.get("follow_camera", false)), "light_t0": _time,
	}
	for l in inst.get_children():
		if l.has_meta("vfx_delay"):
			var d := float(l.get_meta("vfx_delay"))
			if d <= 0.0:
				_start_layer(l)
			else:
				(entry["pending"] as Array).append([_time + d, l])
	var light: OmniLight3D = inst.get_node_or_null("Light")
	if light != null:
		light.visible = bool(opts.get("light", true))
		light.light_energy = float(light.get_meta("vfx_energy"))
	_active.append(entry)
	if p.has("shake") and bool(opts.get("shake", true)):
		shake(float(p["shake"]) * minf(s, 1.5))
	return inst


## Stop a looping effect: emitters stop, live particles finish, then it returns to the pool.
## Also works on one-shots (cuts emission). Safe to call twice or with null.
func stop(handle: Node3D) -> void:
	if handle == null or not is_instance_valid(handle):
		return
	for e in _active:
		if is_instance_valid(e["node"]) and e["node"] == handle and not e["stopping"]:
			e["stopping"] = true
			var longest := 0.0
			for l in handle.get_children():
				if l.has_meta("vfx_delay"):
					l.set("emitting", false)
					longest = maxf(longest, float(l.get("lifetime")))
			e["pending"] = []
			e["end"] = minf(e["end"], _time + longest + recycle_margin)
			e["light_t0"] = _time
			return


## Stop everything and return all instances to the pool now (scene change, level restart).
func clear() -> void:
	for i in range(_active.size() - 1, -1, -1):
		_recycle(_active[i])
	_active.clear()


## Add or replace a preset at runtime (same format as presets.json).
func register_preset(preset_name: String, data: Dictionary) -> void:
	presets[preset_name] = data
	for k in _free.keys():
		if String(k).begins_with(preset_name + "|"):
			for n in _free[k]:
				if is_instance_valid(n):
					n.queue_free()
			_free.erase(k)


func names() -> Array:
	var a := presets.keys()
	a.sort()
	return a


## Pool statistics: active effects, idle pooled instances, instances ever built, live decals.
func stats() -> Dictionary:
	var pooled := 0
	for k in _free:
		pooled += (_free[k] as Array).size()
	var by_name := {}
	for e in _active:
		by_name[e["name"]] = int(by_name.get(e["name"], 0)) + 1
	return {"active": _active.size(), "pooled": pooled, "built": _built, "decals": _decals.size(),
		"trauma": snappedf(_trauma, 0.001), "time_scale": Engine.time_scale, "by_name": by_name}


func active_count() -> int:
	return _active.size()


## Build `count` instances of each preset up front (avoids the first-spawn hitch of shader compilation).
func prewarm(preset_names: Array = [], count := 1) -> void:
	var list: Array = preset_names if not preset_names.is_empty() else names()
	for n in list:
		var key := "%s|%.3f|%s" % [n, 1.0, Color.WHITE.to_html()]
		for i in count:
			var inst := _build(n, presets[n], 1.0, Color.WHITE)
			inst.visible = false
			if not _free.has(key):
				_free[key] = []
			(_free[key] as Array).append(inst)


# ======================================================================= trails / decals

## Ribbon trail between two sockets (weapon swing): VFX.trail(blade_tip, blade_base).
## One socket + opts.width = projectile trail. Returns the VFXTrail node (child of VFX, top_level). Set .emitting = false
## to let it shrink away; .queue_free() to remove. opts: length (samples), color_start, color_end, energy, width, blend ("add"|"mix").
func trail(socket_a: Node3D, socket_b: Node3D = null, opts: Dictionary = {}) -> Node3D:
	var t: Node3D = Trail.new()
	t.set("socket_a", socket_a)
	t.set("socket_b", socket_b)
	for k in opts:
		t.set(k, opts[k])
	add_child(t)
	return t


## Projected decal (scorch / footprint / any texture path). Forward+ and Mobile only: the Compatibility renderer
## (web export) does not draw Decal nodes. Pooled ring of `max_decals`; fades out over the last second of `life`.
var max_decals := 48
func decal(kind := "scorch", at := Vector3.ZERO, normal := Vector3.UP, size := 1.5, life := 12.0, yaw := NAN) -> Decal:
	var d: Decal
	if _decals.size() >= max_decals:
		var oldest: Dictionary = _decals.pop_front()
		d = oldest["node"]
	else:
		d = Decal.new()
		add_child(d)
	var path := kind if kind.contains("/") else "%s/textures/%s.png" % [base_dir, kind]
	d.texture_albedo = _tex(path)
	d.size = Vector3(size, 0.6, size)
	d.upper_fade = 0.2
	d.lower_fade = 0.2
	d.cull_mask = 1
	d.modulate = Color(1, 1, 1, 1)
	var b := _basis_up(normal)
	var y := randf() * TAU if is_nan(yaw) else yaw
	d.global_transform = Transform3D(b * Basis(Vector3.UP, y), at)
	d.visible = true
	_decals.append({"node": d, "end": _time + life})
	return d


# ======================================================================= mesh effects (shaders)

## White (or `color`) flash over every mesh under `node` for `duration` s. Skinned or static, materials untouched.
func hit_flash(node: Node, color := Color.WHITE, duration := 0.12) -> void:
	var m := ShaderMaterial.new()
	m.shader = _shader("hit_flash")
	m.set_shader_parameter("flash_color", color)
	m.set_shader_parameter("amount", 1.0)
	_set_overlay(node, "flash", m)
	var tw := create_tween()
	tw.tween_method(func(v: float) -> void: m.set_shader_parameter("amount", v), 1.0, 0.0, duration).set_delay(duration * 0.35)
	tw.tween_callback(func() -> void:
		if is_instance_valid(node) and node.has_meta("vfx_overlay_flash") and node.get_meta("vfx_overlay_flash") == m:
			_set_overlay(node, "flash", null))


## Outline every mesh under `node` (inverted hull). width in meters. VFX.outline(node, Color(), 0) or clear_outline() removes.
func outline(node: Node, color := Color(1.0, 0.8, 0.2), width := 0.03) -> void:
	if width <= 0.0:
		_set_overlay(node, "outline", null)
		return
	var m := ShaderMaterial.new()
	m.shader = _shader("outline")
	m.set_shader_parameter("outline_color", color)
	m.set_shader_parameter("width", width)
	m.render_priority = -1
	_set_overlay(node, "outline", m)


func clear_outline(node: Node) -> void:
	_set_overlay(node, "outline", null)


## Additive fresnel rim on every mesh under `node`. pulse_speed > 0 makes it breathe. clear_rim() removes.
func rim(node: Node, color := Color(0.3, 0.8, 1.0), strength := 1.5, power := 2.5, pulse_speed := 0.0) -> void:
	var m := ShaderMaterial.new()
	m.shader = _shader("rim")
	m.set_shader_parameter("rim_color", color)
	m.set_shader_parameter("strength", strength)
	m.set_shader_parameter("power", power)
	m.set_shader_parameter("pulse_speed", pulse_speed)
	_set_overlay(node, "rim", m)


func clear_rim(node: Node) -> void:
	_set_overlay(node, "rim", null)


## Dissolve every mesh under `node` over `duration` s (noise + glowing edge). Returns a Signal (await it).
## opts: edge_color (Color), edge_width (float), reverse (bool: materialise instead = spawn-in), free (bool: queue_free
## the node at the end), hide (bool, default true when not reverse). Original materials are restored when reversing.
func dissolve(node: Node, duration := 1.0, opts: Dictionary = {}) -> Signal:
	var reverse := bool(opts.get("reverse", false))
	var mats: Array = []
	for mi in _meshes(node):
		for si in mi.get_surface_override_material_count():
			var orig: Material = mi.get_active_material(si)
			if not mi.has_meta("vfx_orig_%d" % si):
				mi.set_meta("vfx_orig_%d" % si, mi.get_surface_override_material(si))
			var m := ShaderMaterial.new()
			m.shader = _shader("dissolve")
			_copy_albedo(orig, m)
			m.set_shader_parameter("noise_tex", _tex(base_dir + "/textures/noise.png"))
			m.set_shader_parameter("edge_color", opts.get("edge_color", Color(1.0, 0.45, 0.1)))
			m.set_shader_parameter("edge_width", float(opts.get("edge_width", 0.08)))
			m.set_shader_parameter("progress", 1.0 if reverse else 0.0)
			mi.set_surface_override_material(si, m)
			mats.append(m)
	if node is Node3D:
		(node as Node3D).visible = true
	var tw := create_tween()
	tw.tween_method(func(v: float) -> void:
		for m in mats:
			(m as ShaderMaterial).set_shader_parameter("progress", v), 1.0 if reverse else 0.0, 0.0 if reverse else 1.0, duration)
	tw.tween_callback(func() -> void:
		if not is_instance_valid(node):
			return
		if reverse:
			_restore_materials(node)
		elif bool(opts.get("free", false)):
			node.queue_free()
		elif bool(opts.get("hide", true)) and node is Node3D:
			(node as Node3D).visible = false
			_restore_materials(node))
	return tw.finished


## Cel / toon shading with `steps` light bands on every mesh under `node` (albedo copied). restore_materials() undoes.
func toon(node: Node, steps := 3, shadow_floor := 0.25, rim_amount := 0.2) -> void:
	for mi in _meshes(node):
		for si in mi.get_surface_override_material_count():
			var orig: Material = mi.get_active_material(si)
			if not mi.has_meta("vfx_orig_%d" % si):
				mi.set_meta("vfx_orig_%d" % si, mi.get_surface_override_material(si))
			var m := ShaderMaterial.new()
			m.shader = _shader("toon")
			_copy_albedo(orig, m)
			m.set_shader_parameter("steps", steps)
			m.set_shader_parameter("shadow_floor", shadow_floor)
			m.set_shader_parameter("rim_amount", rim_amount)
			mi.set_surface_override_material(si, m)


## Wind sway on foliage meshes under `node` (albedo texture copied, alpha scissor). height = object-space height of full sway.
func apply_wind(node: Node, strength := 0.12, height := 1.0, speed := 1.8) -> void:
	for mi in _meshes(node):
		for si in mi.get_surface_override_material_count():
			var orig: Material = mi.get_active_material(si)
			if not mi.has_meta("vfx_orig_%d" % si):
				mi.set_meta("vfx_orig_%d" % si, mi.get_surface_override_material(si))
			var m := ShaderMaterial.new()
			m.shader = _shader("foliage_wind")
			_copy_albedo(orig, m)
			m.set_shader_parameter("strength", strength)
			m.set_shader_parameter("height", height)
			m.set_shader_parameter("speed", speed)
			mi.set_surface_override_material(si, m)


## Put back the materials replaced by dissolve/toon/apply_wind.
func restore_materials(node: Node) -> void:
	_restore_materials(node)


## A water plane (MeshInstance3D + PlaneMesh + water shader). Add it to your scene: add_child(VFX.make_water(Vector2(20, 20))).
func make_water(size := Vector2(10, 10), subdivisions := 32) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = "Water"
	var pm := PlaneMesh.new()
	pm.size = size
	pm.subdivide_width = subdivisions
	pm.subdivide_depth = subdivisions
	mi.mesh = pm
	var m := ShaderMaterial.new()
	m.shader = _shader("water")
	m.set_shader_parameter("noise_tex", _tex(base_dir + "/textures/noise.png"))
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


## A shield / force-field bubble (sphere). VFX.shield_hit(shield, world_point) plays a ripple.
func make_shield(radius := 1.2, color := Color(0.3, 0.7, 1.0)) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = "Shield"
	var sm := SphereMesh.new()
	sm.radius = radius
	sm.height = radius * 2.0
	sm.radial_segments = 48
	sm.rings = 24
	mi.mesh = sm
	var m := ShaderMaterial.new()
	m.shader = _shader("shield")
	m.set_shader_parameter("noise_tex", _tex(base_dir + "/textures/noise.png"))
	m.set_shader_parameter("color", color)
	m.set_shader_parameter("hit_radius", radius * 1.6)
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


func shield_hit(shield: MeshInstance3D, world_point: Vector3, duration := 0.6) -> void:
	var m := shield.material_override as ShaderMaterial
	if m == null:
		return
	m.set_shader_parameter("hit_pos", world_point)
	var tw := create_tween()
	tw.tween_method(func(v: float) -> void: m.set_shader_parameter("hit_age", v), 0.0, 1.0, duration)


# ======================================================================= screen effects

## Add camera shake trauma (0..1; 0.15 light hit, 0.4 heavy hit, 0.7 explosion). Shakes the active Camera3D through
## h_offset/v_offset, so it never fights a follow-camera script that sets position/rotation.
func shake(amount := 0.3) -> void:
	_trauma = clampf(_trauma + amount, 0.0, 1.0)


## Freeze the game for `ms` milliseconds (Engine.time_scale = `scale`). Repeated calls extend, never stack.
func hitstop(ms := 70.0, scale := 0.02) -> void:
	if _hitstop_left <= 0.0:
		_hitstop_prev = Engine.time_scale
	Engine.time_scale = scale
	_hitstop_left = maxf(_hitstop_left, ms / 1000.0)


## Red (or `color`) screen-edge flash that fades out in `duration` s. Call with amount 0.3-1.0.
func damage_flash(amount := 0.7, duration := 0.45, color := Color(0.85, 0.0, 0.0)) -> void:
	_vignette.material.set("shader_parameter/tint", color)
	_vig = clampf(maxf(_vig, amount), 0.0, 1.0)
	_vig_decay = _vig / maxf(duration, 0.01)


## Hold a vignette at a fixed level (low-health warning). 0 turns it off.
func set_vignette(amount: float, color := Color(0.85, 0.0, 0.0)) -> void:
	_vignette.material.set("shader_parameter/tint", color)
	_vig = amount
	_vig_decay = 0.0


## Chromatic aberration pulse (needs a screen-texture read, so it is only enabled while visible).
func chromatic_pulse(amount := 1.0, duration := 0.35) -> void:
	_chroma_amt = maxf(_chroma_amt, amount)
	_chroma_decay = _chroma_amt / maxf(duration, 0.01)


## Fade the screen to `alpha` (1 = fully covered) in `duration` s. Returns a Signal: `await VFX.fade(1.0, 0.5)`.
func fade(alpha := 1.0, duration := 0.5, color := Color.BLACK) -> Signal:
	_fade.color = Color(color.r, color.g, color.b, _fade.color.a)
	_fade.visible = true
	var tw := create_tween().set_ignore_time_scale(true)
	tw.tween_property(_fade, "color:a", alpha, duration)
	tw.tween_callback(func() -> void: _fade.visible = _fade.color.a > 0.001)
	return tw.finished


func fade_out(duration := 0.5, color := Color.BLACK) -> Signal:
	return fade(1.0, duration, color)


func fade_in(duration := 0.5) -> Signal:
	return fade(0.0, duration, _fade.color)


## Glow (bloom) + tonemapping + colour grading on the scene's WorldEnvironment (created if missing).
## presets: "glow" (neutral + bloom), "warm", "cold", "noir", "vibrant", "dusk", "none" (glow off, linear grading).
## Particles with energy > 1 are what blooms. Returns the Environment so you can tweak it.
const GRADES := {
	"glow": {"glow": 0.8, "tonemap": "agx", "exposure": 1.0, "brightness": 1.0, "contrast": 1.05, "saturation": 1.05},
	"warm": {"glow": 0.8, "tonemap": "agx", "exposure": 1.05, "brightness": 1.0, "contrast": 1.08, "saturation": 1.1, "tint": Color(1.0, 0.92, 0.8)},
	"cold": {"glow": 0.7, "tonemap": "agx", "exposure": 1.0, "brightness": 0.98, "contrast": 1.1, "saturation": 0.85, "tint": Color(0.82, 0.92, 1.0)},
	"noir": {"glow": 0.5, "tonemap": "filmic", "exposure": 1.0, "brightness": 1.0, "contrast": 1.3, "saturation": 0.0},
	"vibrant": {"glow": 1.0, "tonemap": "aces", "exposure": 1.0, "brightness": 1.0, "contrast": 1.12, "saturation": 1.35},
	"dusk": {"glow": 1.0, "tonemap": "agx", "exposure": 0.9, "brightness": 0.95, "contrast": 1.1, "saturation": 1.1, "tint": Color(1.0, 0.8, 0.85)},
	"none": {"glow": 0.0, "tonemap": "linear", "exposure": 1.0, "brightness": 1.0, "contrast": 1.0, "saturation": 1.0},
}

func setup_environment(preset := "glow", env: Environment = null) -> Environment:
	var g: Dictionary = GRADES.get(preset, GRADES["glow"])
	if env == null:
		env = _find_or_make_env()
	env.glow_enabled = float(g["glow"]) > 0.0
	env.glow_intensity = float(g["glow"])
	env.glow_strength = 1.0
	env.glow_bloom = 0.0
	env.glow_hdr_threshold = 1.0
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	if RenderingServer.get_current_rendering_method() == "mobile":
		env.glow_hdr_threshold = 0.9   # Mobile renders HDR only up to 2.0 (engine docs: use 0.9)
	if is_compatibility() and not compat_glow:
		# Measured on Godot 4.7.2: with glow enabled the Compatibility renderer (web export) brightens every dark
		# pixel (background 26 -> 133 / 255) even at glow_intensity 0.0001. So no glow there by default; additive
		# particles still read bright. Set VFX.compat_glow = true to force it.
		env.glow_enabled = false
	var tm := {"linear": Environment.TONE_MAPPER_LINEAR, "filmic": Environment.TONE_MAPPER_FILMIC,
		"aces": Environment.TONE_MAPPER_ACES, "agx": Environment.TONE_MAPPER_AGX}
	env.tonemap_mode = tm.get(g["tonemap"], Environment.TONE_MAPPER_AGX)
	env.tonemap_exposure = float(g["exposure"])
	env.adjustment_enabled = true
	env.adjustment_brightness = float(g["brightness"])
	env.adjustment_contrast = float(g["contrast"])
	env.adjustment_saturation = float(g["saturation"])
	if g.has("tint"):
		var grad := Gradient.new()
		var t: Color = g["tint"]
		grad.offsets = PackedFloat32Array([0.0, 1.0])
		grad.colors = PackedColorArray([Color(0, 0, 0), t])
		var gt := GradientTexture1D.new()
		gt.gradient = grad
		env.adjustment_color_correction = gt
	else:
		env.adjustment_color_correction = null
	return env


## True when running on the Compatibility renderer (OpenGL / web export).
func is_compatibility() -> bool:
	return RenderingServer.get_current_rendering_method() == "gl_compatibility"


# ======================================================================= internals

func _process(delta: float) -> void:
	var ts := Engine.time_scale
	_rdt = delta / ts if ts > 0.0001 else _rdt
	_time += delta
	# hit-stop (real time)
	if _hitstop_left > 0.0:
		_hitstop_left -= _rdt
		if _hitstop_left <= 0.0:
			Engine.time_scale = _hitstop_prev
	_update_shake(_rdt)
	_update_screen(_rdt)
	var cam := get_viewport().get_camera_3d()
	for i in range(_active.size() - 1, -1, -1):
		var e: Dictionary = _active[i]
		if not is_instance_valid(e["node"]):     # freed together with a parent it was attached to
			_active.remove_at(i)
			continue
		var n: Node3D = e["node"]
		var pend: Array = e["pending"]
		for j in range(pend.size() - 1, -1, -1):
			if _time >= float(pend[j][0]):
				_start_layer(pend[j][1])
				pend.remove_at(j)
		if e["follow"] and cam != null and not e["stopping"]:
			n.global_position = cam.global_position
		var light: OmniLight3D = n.get_node_or_null("Light")
		if light != null and light.visible:
			var t := float(light.get_meta("vfx_time"))
			var en := float(light.get_meta("vfx_energy"))
			var age := _time - float(e["light_t0"])
			if e["loop"] and not e["stopping"]:
				var fl := float(light.get_meta("vfx_flicker"))
				light.light_energy = en * (1.0 - fl * 0.5 + fl * 0.5 * sin(_time * 23.0) * sin(_time * 7.3 + 1.0))
			elif e["stopping"] or t > 0.0:
				var dur := t if t > 0.0 else 0.3
				light.light_energy = en * clampf(1.0 - age / dur, 0.0, 1.0)
		if _time >= float(e["end"]):
			_recycle(e)
			_active.remove_at(i)
	for k in range(_decals.size() - 1, -1, -1):
		var d: Dictionary = _decals[k]
		if not is_instance_valid(d["node"]):
			_decals.remove_at(k)
			continue
		var dn: Decal = d["node"]
		var left := float(d["end"]) - _time
		if left <= 0.0:
			dn.queue_free()
			_decals.remove_at(k)
		elif left < 1.0:
			dn.modulate.a = left


func _recycle(e: Dictionary) -> void:
	if not is_instance_valid(e["node"]):
		return
	var n: Node3D = e["node"]
	for l in n.get_children():
		if l.has_meta("vfx_delay"):
			l.set("emitting", false)
	n.visible = false
	if n.get_parent() != self:
		n.reparent(self, false)
	var key: String = e["key"]
	if not _free.has(key):
		_free[key] = []
	(_free[key] as Array).append(n)


func _start_layer(l: Node) -> void:
	if not is_instance_valid(l):
		return
	l.call("restart")
	l.set("emitting", true)


func _duration(p: Dictionary) -> float:
	if p.has("duration"):
		return float(p["duration"])
	var d := 0.0
	for L in p.get("layers", []):
		d = maxf(d, float(L.get("delay", 0.0)) + float(L["lifetime"][1]))
	return d


func _build(preset_name: String, p: Dictionary, s: float, tint: Color) -> Node3D:
	var root := Node3D.new()
	root.name = "%s_%d" % [preset_name, _built]
	_built += 1
	add_child(root)
	var loop := bool(p.get("loop", false))
	var i := 0
	for L in p.get("layers", []):
		var em := _make_emitter(L, s, tint, loop, bool(p.get("follow_camera", false)))
		if loop and p.has("preprocess"):
			em.set("preprocess", float(p["preprocess"]))
		em.name = "Layer%d" % i
		root.add_child(em)
		i += 1
	if p.has("light"):
		var ld: Dictionary = p["light"]
		var light := OmniLight3D.new()
		light.name = "Light"
		light.light_color = Color.html(String(ld.get("color", "#ffffff")))
		light.omni_range = float(ld.get("range", 5.0)) * s
		light.shadow_enabled = false
		light.position = Vector3(0, 0.3 * s, 0)
		light.set_meta("vfx_energy", float(ld.get("energy", 4.0)) * 0.12)
		light.set_meta("vfx_time", float(ld.get("time", 0.3)))
		light.set_meta("vfx_flicker", float(ld.get("flicker", 0.0)))
		light.light_energy = 0.0
		root.add_child(light)
	root.visible = false
	return root


func _arr3(v: Variant, def: Vector3) -> Vector3:
	if v is Array and (v as Array).size() == 3:
		return Vector3(float(v[0]), float(v[1]), float(v[2]))
	return def


func _make_emitter(L: Dictionary, s: float, tint: Color, loop: bool, follow: bool) -> Node3D:
	var gp := GPUParticles3D.new()
	var life: Array = L["lifetime"]
	var lmin := float(life[0])
	var lmax := maxf(float(life[1]), 0.01)
	gp.lifetime = lmax
	gp.one_shot = not loop
	gp.explosiveness = 0.0 if loop else 1.0
	gp.amount = maxi(1, int(ceil(float(L.get("rate", 1.0)) * lmax))) if loop else maxi(1, int(L.get("count", 1)))
	gp.emitting = false
	gp.local_coords = bool(L.get("local", false))
	gp.fixed_fps = 60
	gp.position = _arr3(L.get("offset"), Vector3.ZERO) * s
	gp.set_meta("vfx_delay", float(L.get("delay", 0.0)))
	gp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var pm := ParticleProcessMaterial.new()
	pm.lifetime_randomness = clampf(1.0 - lmin / lmax, 0.0, 1.0)
	pm.direction = _arr3(L.get("dir"), Vector3.UP).normalized()
	pm.spread = float(L.get("spread", 0.0))
	pm.flatness = 0.0
	var sp: Array = L.get("speed", [0, 0])
	pm.initial_velocity_min = float(sp[0]) * s
	pm.initial_velocity_max = float(sp[1]) * s
	pm.gravity = _arr3(L.get("gravity"), Vector3.ZERO) * s
	var drag := float(L.get("drag", 0.0)) * s
	pm.damping_min = drag
	pm.damping_max = drag
	if L.has("radial"):
		var r: Array = L["radial"]
		pm.radial_velocity_min = float(r[0]) * s
		pm.radial_velocity_max = float(r[1]) * s
	var shape: Dictionary = L.get("shape", {"type": "point"})
	match String(shape.get("type", "point")):
		"sphere":
			pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE_SURFACE if bool(shape.get("surface", false)) else ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
			pm.emission_sphere_radius = float(shape.get("radius", 0.5)) * s
		"box":
			pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
			pm.emission_box_extents = _arr3(shape.get("size"), Vector3.ONE) * 0.5 * s
		"ring":
			pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
			pm.emission_ring_axis = Vector3.UP
			pm.emission_ring_radius = float(shape.get("radius", 0.5)) * s
			pm.emission_ring_inner_radius = float(shape.get("radius", 0.5)) * 0.85 * s
			pm.emission_ring_height = 0.0
		_:
			pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_POINT
	var sz: Array = L["size"]
	var mx := maxf(maxf(float(sz[0]), float(sz[1])), 0.001)
	var rnd := float(L.get("size_rand", 0.25))
	pm.scale_min = mx * s * (1.0 - rnd * 0.5)
	pm.scale_max = mx * s * (1.0 + rnd * 0.5)
	if not is_equal_approx(float(sz[0]), float(sz[1])):
		var c := Curve.new()
		c.add_point(Vector2(0.0, float(sz[0]) / mx))
		c.add_point(Vector2(1.0, float(sz[1]) / mx))
		var ct := CurveTexture.new()
		ct.curve = c
		pm.scale_curve = ct
	var g := Gradient.new()
	var offs := PackedFloat32Array()
	var cols := PackedColorArray()
	for kv in L["colors"]:
		offs.append(float(kv[0]))
		cols.append(Color.html(String(kv[1])))
	g.offsets = offs
	g.colors = cols
	var gt := GradientTexture1D.new()
	gt.gradient = g
	pm.color_ramp = gt
	var bb := String(L.get("billboard", "camera"))
	if L.has("spin") and bb == "camera":
		var spin: Array = L["spin"]
		pm.angle_min = 0.0
		pm.angle_max = 360.0
		pm.angular_velocity_min = float(spin[0])
		pm.angular_velocity_max = float(spin[1])
	if float(L.get("turbulence", 0.0)) > 0.0:
		var tb := float(L["turbulence"])
		pm.turbulence_enabled = true
		pm.turbulence_noise_strength = 1.0
		pm.turbulence_noise_scale = 3.0
		pm.turbulence_influence_min = 0.04 * tb
		pm.turbulence_influence_max = 0.08 * tb
	gp.process_material = pm

	var mesh: PrimitiveMesh
	if bb == "flat":
		var plane := PlaneMesh.new()
		plane.size = Vector2.ONE
		mesh = plane
	else:
		var q := QuadMesh.new()
		q.size = Vector2(1.0, 1.0 + float(L.get("stretch", 0.0))) if bb == "stretch" else Vector2.ONE
		mesh = q
	mesh.material = _particle_material(String(L["tex"]), String(L.get("blend", "add")), bb,
		float(L.get("energy", 1.0)), tint)
	gp.draw_pass_1 = mesh
	if bb == "stretch":
		gp.transform_align = GPUParticles3D.TRANSFORM_ALIGN_Z_BILLBOARD_Y_TO_VELOCITY
	# culling box big enough for the whole flight
	var reach := float(sp[1]) * s * lmax + 0.5 * pm.gravity.length() * lmax * lmax + mx * s * 2.0
	reach += float(shape.get("radius", 0.0)) * s
	var box := _arr3(shape.get("size"), Vector3.ZERO) * 0.5 * s
	var ext := Vector3(reach, reach, reach) + box + _arr3(L.get("offset"), Vector3.ZERO).abs() * s
	if follow:
		ext += Vector3(4, 4, 4)
	gp.visibility_aabb = AABB(-ext, ext * 2.0)
	if use_cpu_particles:
		var cp := CPUParticles3D.new()
		cp.convert_from_particles(gp)
		cp.position = gp.position
		cp.set_meta("vfx_delay", gp.get_meta("vfx_delay"))
		cp.emitting = false
		cp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if bb == "stretch":
			cp.particle_flag_align_y = true
		gp.free()
		return cp
	return gp


func _particle_material(tex: String, blend: String, bb: String, energy: float, tint: Color) -> StandardMaterial3D:
	var key := "%s|%s|%s|%.2f|%s" % [tex, blend, bb, energy, tint.to_html()]
	if _mat_cache.has(key):
		return _mat_cache[key]
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if blend == "add" else BaseMaterial3D.BLEND_MODE_MIX
	m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true   # ramp colours are sRGB hex codes (same look as three.js)
	m.albedo_texture = _tex("%s/textures/%s.png" % [base_dir, tex])
	var e := energy if blend == "add" else 1.0
	m.albedo_color = Color(tint.r * e, tint.g * e, tint.b * e, tint.a)
	if blend == "add":
		m.render_priority = 1     # additive fire/sparks draw over alpha smoke of the same effect
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_receive_shadows = true
	if bb == "camera":
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.billboard_keep_scale = true
	if blend != "add" or tex == "smoke":
		m.proximity_fade_enabled = true   # soft particles: no hard line where smoke meets the floor
		m.proximity_fade_distance = 0.4
	_mat_cache[key] = m
	return m


func _tex(path: String) -> Texture2D:
	if not _tex_cache.has(path):
		_tex_cache[path] = load(path)
	return _tex_cache[path]


func _shader(shader_name: String) -> Shader:
	if not _shader_cache.has(shader_name):
		_shader_cache[shader_name] = load("%s/shaders/%s.gdshader" % [base_dir, shader_name])
	return _shader_cache[shader_name]


func _basis_up(dir: Vector3) -> Basis:
	var up := dir.normalized()
	if up.length() < 0.5:
		return Basis.IDENTITY
	var ref := Vector3.FORWARD if absf(up.dot(Vector3.UP)) > 0.95 else Vector3.UP
	var x := ref.cross(up).normalized()
	var z := x.cross(up).normalized()
	return Basis(x, up, z)


func _meshes(node: Node) -> Array:
	var out: Array = []
	if node is MeshInstance3D:
		out.append(node)
	for c in node.find_children("*", "MeshInstance3D", true, false):
		out.append(c)
	return out


func _copy_albedo(orig: Material, m: ShaderMaterial) -> void:
	if orig is BaseMaterial3D:
		var b := orig as BaseMaterial3D
		m.set_shader_parameter("albedo", b.albedo_color)
		if b.albedo_texture != null:
			m.set_shader_parameter("albedo_tex", b.albedo_texture)
		m.set_shader_parameter("use_vertex_color", b.vertex_color_use_as_albedo)
	elif orig is ShaderMaterial:
		var sm := orig as ShaderMaterial
		for pn in ["albedo", "albedo_color"]:
			var v: Variant = sm.get_shader_parameter(pn)
			if v is Color:
				m.set_shader_parameter("albedo", v)
		for pn in ["albedo_tex", "albedo_texture", "texture_albedo"]:
			var t: Variant = sm.get_shader_parameter(pn)
			if t is Texture2D:
				m.set_shader_parameter("albedo_tex", t)


func _restore_materials(node: Node) -> void:
	for mi in _meshes(node):
		for si in mi.get_surface_override_material_count():
			var k := "vfx_orig_%d" % si
			if mi.has_meta(k):
				mi.set_surface_override_material(si, mi.get_meta(k))
				mi.remove_meta(k)


## Overlay stack per node: flash, outline, rim can be active together (chained through next_pass).
func _set_overlay(node: Node, slot: String, m: Material) -> void:
	if m == null:
		if node.has_meta("vfx_overlay_" + slot):
			node.remove_meta("vfx_overlay_" + slot)
	else:
		node.set_meta("vfx_overlay_" + slot, m)
	var chain: Array = []
	for sname in ["outline", "rim", "flash"]:
		if node.has_meta("vfx_overlay_" + sname):
			chain.append(node.get_meta("vfx_overlay_" + sname))
	for i in chain.size():
		(chain[i] as Material).next_pass = chain[i + 1] if i + 1 < chain.size() else null
	var first: Material = chain[0] if not chain.is_empty() else null
	for mi in _meshes(node):
		(mi as GeometryInstance3D).material_overlay = first


func _update_shake(dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if _shake_cam != null and (cam != _shake_cam or _trauma <= 0.0):
		if is_instance_valid(_shake_cam):
			_shake_cam.h_offset = _shake_base.x
			_shake_cam.v_offset = _shake_base.y
		_shake_cam = null
	if _trauma <= 0.0 or cam == null:
		return
	if _shake_cam == null:
		_shake_cam = cam
		_shake_base = Vector2(cam.h_offset, cam.v_offset)
	_shake_t += dt
	var k := _trauma * _trauma * shake_max_offset
	var t := _shake_t
	cam.h_offset = _shake_base.x + k * (sin(t * 41.0) * 0.6 + sin(t * 23.7 + 1.3) * 0.4)
	cam.v_offset = _shake_base.y + k * (sin(t * 37.3 + 2.1) * 0.6 + sin(t * 19.1 + 0.4) * 0.4)
	_trauma = maxf(0.0, _trauma - shake_decay * dt)


func _build_screen() -> void:
	_canvas = CanvasLayer.new()
	_canvas.name = "VFXScreen"
	_canvas.layer = 120
	add_child(_canvas)
	_chroma = _full_rect("Chromatic", "chromatic")
	_vignette = _full_rect("Vignette", "vignette")
	_fade = ColorRect.new()
	_fade.name = "Fade"
	_fade.color = Color(0, 0, 0, 0)
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.visible = false
	_canvas.add_child(_fade)


func _full_rect(rect_name: String, shader_name: String) -> ColorRect:
	var r := ColorRect.new()
	r.name = rect_name
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = _shader(shader_name)
	r.material = m
	r.visible = false
	_canvas.add_child(r)
	return r


func _update_screen(dt: float) -> void:
	if _vig > 0.0:
		_vignette.visible = true
		_vignette.material.set("shader_parameter/amount", _vig)
		_vig = maxf(0.0, _vig - _vig_decay * dt)
	elif _vignette.visible:
		_vignette.visible = false
	if _chroma_amt > 0.0:
		_chroma.visible = true
		_chroma.material.set("shader_parameter/amount", _chroma_amt)
		_chroma_amt = maxf(0.0, _chroma_amt - _chroma_decay * dt)
	elif _chroma.visible:
		_chroma.visible = false


func _find_or_make_env() -> Environment:
	var scene := get_tree().current_scene
	if scene != null:
		for we in scene.find_children("*", "WorldEnvironment", true, false):
			var w := we as WorldEnvironment
			if w.environment == null:
				w.environment = Environment.new()
			return w.environment
	var cam := get_viewport().get_camera_3d()
	if cam != null and cam.environment != null:
		return cam.environment
	var wenv := WorldEnvironment.new()
	wenv.name = "VFXWorldEnvironment"
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky.sky_material = ProceduralSkyMaterial.new()
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	wenv.environment = env
	if scene != null:
		scene.add_child(wenv)
	else:
		add_child(wenv)
	return env
