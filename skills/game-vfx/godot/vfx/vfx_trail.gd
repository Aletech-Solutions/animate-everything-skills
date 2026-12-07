extends MeshInstance3D
## game-vfx ribbon trail (weapon swing / projectile). Create with VFX.trail(tip, base) or add this script to a
## MeshInstance3D yourself. Samples the sockets every frame, keeps `length` samples, smooths them with Catmull-Rom
## (`subdivide` points per segment) and draws a fading triangle strip (one draw call, ImmediateMesh).
##   two sockets  -> ribbon between them (sword: blade tip + blade base, both children of the hand bone / weapon)
##   one socket   -> camera-facing ribbon of `width` behind it (projectile, dash)
## emitting = false -> the ribbon shrinks away; then it can be freed or re-enabled.

@export var socket_a: Node3D
@export var socket_b: Node3D
@export var length := 16
@export var subdivide := 3
@export var width := 0.25
@export var color_start := Color(1.0, 1.0, 1.0, 0.9)
@export var color_end := Color(0.45, 0.75, 1.0, 0.0)
@export var energy := 2.0
@export var blend := "add"
@export var emitting := true
@export var min_step := 0.004   ## don't add a sample when the sockets moved less than this (m)

var _a := PackedVector3Array()
var _b := PackedVector3Array()
var _im := ImmediateMesh.new()
var _mat := StandardMaterial3D.new()


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	mesh = _im
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	extra_cull_margin = 16.0
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if blend == "add" else BaseMaterial3D.BLEND_MODE_MIX
	_mat.vertex_color_use_as_albedo = true
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var e := energy if blend == "add" else 1.0
	_mat.albedo_color = Color(e, e, e, 1.0)
	material_override = _mat


func clear() -> void:
	_a.clear()
	_b.clear()
	_im.clear_surfaces()


func sample_count() -> int:
	return _a.size()


func _process(_delta: float) -> void:
	var ok := socket_a != null and is_instance_valid(socket_a) and socket_a.is_inside_tree()
	if emitting and ok:
		var pa := socket_a.global_position
		var pb: Vector3
		if socket_b != null and is_instance_valid(socket_b):
			pb = socket_b.global_position
		else:
			var cam := get_viewport().get_camera_3d()
			var prev := _a[0] if _a.size() > 0 else pa - Vector3(0, 0, 0.01)
			var mid := (_a[0] + _b[0]) * 0.5 if _a.size() > 0 else prev
			var vel := pa - mid
			var to_cam := (cam.global_position - pa) if cam != null else Vector3.BACK
			var side := vel.cross(to_cam).normalized() * width * 0.5
			if side.length() < 1e-5:
				side = Vector3(width * 0.5, 0, 0)
			pb = pa - side
			pa = pa + side
		if _a.is_empty() or pa.distance_to(_a[0]) > min_step or pb.distance_to(_b[0]) > min_step:
			_a.insert(0, pa)
			_b.insert(0, pb)
		while _a.size() > length:
			_a.remove_at(_a.size() - 1)
			_b.remove_at(_b.size() - 1)
	elif _a.size() > 0:
		_a.remove_at(_a.size() - 1)
		_b.remove_at(_b.size() - 1)
	_rebuild()


func _cr(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, t: float) -> Vector3:
	var t2 := t * t
	var t3 := t2 * t
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)


func _rebuild() -> void:
	_im.clear_surfaces()
	var n := _a.size()
	if n < 2:
		return
	var pa := PackedVector3Array()
	var pb := PackedVector3Array()
	var sub := maxi(1, subdivide)
	for i in n - 1:
		var i0 := maxi(i - 1, 0)
		var i3 := mini(i + 2, n - 1)
		for k in sub:
			var t := float(k) / sub
			pa.append(_cr(_a[i0], _a[i], _a[i + 1], _a[i3], t))
			pb.append(_cr(_b[i0], _b[i], _b[i + 1], _b[i3], t))
	pa.append(_a[n - 1])
	pb.append(_b[n - 1])
	var m := pa.size()
	var inner := 0.35 if socket_b != null else 1.0
	_im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i in m:
		var t := float(i) / float(m - 1)
		var c := color_start.lerp(color_end, t)
		_im.surface_set_color(c)
		_im.surface_set_uv(Vector2(t, 0.0))
		_im.surface_add_vertex(pa[i])
		_im.surface_set_color(Color(c.r, c.g, c.b, c.a * inner))
		_im.surface_set_uv(Vector2(t, 1.0))
		_im.surface_add_vertex(pb[i])
	_im.surface_end()
