# Godot VFX autoload API (res://vfx/vfx.gd)

Every public function with its doc comment, extracted from vfx.gd (the source is the reference; read it for details).

```gdscript
## game-vfx autoload. Register in project.godot:   [autoload]  VFX="*res://vfx/vfx.gd"
## (scripts/add_vfx.py does it). Do NOT add `class_name VFX` (it would clash with the autoload name).
##   var h := VFX.spawn("explosion", global_position)          # pooled one-shot, recycles itself
##   var fire := VFX.spawn("fire", pos)  ...  VFX.stop(fire)     # looping presets run until stopped
##   VFX.spawn("heal_aura", Vector3.ZERO, {"parent": player})   # follows a node (position is local)
##   VFX.spawn("hit_spark", p, {"scale": 2.0, "color": Color.CYAN, "dir": normal})
##   VFX.hit_flash(enemy); VFX.dissolve(enemy, 1.2); VFX.outline(chest, Color.GOLD); VFX.rim(player, Color.CYAN)
##   VFX.shake(0.5); VFX.hitstop(80); VFX.damage_flash(); await VFX.fade_out(0.5); VFX.setup_environment("glow")
## Preset names are shared with the three.js version (presets.json in the game-vfx skill).
## Use CPUParticles3D instead of GPUParticles3D (set before the first spawn). Also read from the project setting
## "vfx/use_cpu_particles". GPU particles work in all 3 renderers in 4.7; CPU is for very old GPUs / huge counts of tiny emitters.
## Camera shake: max offset in meters at trauma 1 and how fast trauma decays per second.
## Enable Environment glow on the Compatibility renderer too (off by default: it washes out dark colours there).
## Seconds of extra life before a finished one-shot is recycled.
## Spawn a preset at `at` (global position, or local to opts.parent). Returns the instance (a Node3D) or null.
## opts: scale (float, sizes/speeds/radii), color (Color tint, multiplies the ramp), dir (Vector3: effect's +Y points
## along it, e.g. a surface normal), basis (Basis), parent (Node3D to follow), shake (bool, default true),
## light (bool, default true).
func spawn(preset_name: String, at := Vector3.ZERO, opts: Dictionary = {}) -> Node3D:
## Stop a looping effect: emitters stop, live particles finish, then it returns to the pool.
## Also works on one-shots (cuts emission). Safe to call twice or with null.
func stop(handle: Node3D) -> void:
## Stop everything and return all instances to the pool now (scene change, level restart).
func clear() -> void:
## Add or replace a preset at runtime (same format as presets.json).
func register_preset(preset_name: String, data: Dictionary) -> void:
func names() -> Array:
## Pool statistics: active effects, idle pooled instances, instances ever built, live decals.
func stats() -> Dictionary:
func active_count() -> int:
## Build `count` instances of each preset up front (avoids the first-spawn hitch of shader compilation).
func prewarm(preset_names: Array = [], count := 1) -> void:
## Ribbon trail between two sockets (weapon swing): VFX.trail(blade_tip, blade_base).
## One socket + opts.width = projectile trail. Returns the VFXTrail node (child of VFX, top_level). Set .emitting = false
## to let it shrink away; .queue_free() to remove. opts: length (samples), color_start, color_end, energy, width, blend ("add"|"mix").
func trail(socket_a: Node3D, socket_b: Node3D = null, opts: Dictionary = {}) -> Node3D:
## Projected decal (scorch / footprint / any texture path). Forward+ and Mobile only: the Compatibility renderer
## (web export) does not draw Decal nodes. Pooled ring of `max_decals`; fades out over the last second of `life`.
func decal(kind := "scorch", at := Vector3.ZERO, normal := Vector3.UP, size := 1.5, life := 12.0, yaw := NAN) -> Decal:
## White (or `color`) flash over every mesh under `node` for `duration` s. Skinned or static, materials untouched.
func hit_flash(node: Node, color := Color.WHITE, duration := 0.12) -> void:
## Outline every mesh under `node` (inverted hull). width in meters. VFX.outline(node, Color(), 0) or clear_outline() removes.
func outline(node: Node, color := Color(1.0, 0.8, 0.2), width := 0.03) -> void:
func clear_outline(node: Node) -> void:
## Additive fresnel rim on every mesh under `node`. pulse_speed > 0 makes it breathe. clear_rim() removes.
func rim(node: Node, color := Color(0.3, 0.8, 1.0), strength := 1.5, power := 2.5, pulse_speed := 0.0) -> void:
func clear_rim(node: Node) -> void:
## Dissolve every mesh under `node` over `duration` s (noise + glowing edge). Returns a Signal (await it).
## opts: edge_color (Color), edge_width (float), reverse (bool: materialise instead = spawn-in), free (bool: queue_free
## the node at the end), hide (bool, default true when not reverse). Original materials are restored when reversing.
func dissolve(node: Node, duration := 1.0, opts: Dictionary = {}) -> Signal:
## Cel / toon shading with `steps` light bands on every mesh under `node` (albedo copied). restore_materials() undoes.
func toon(node: Node, steps := 3, shadow_floor := 0.25, rim_amount := 0.2) -> void:
## Wind sway on foliage meshes under `node` (albedo texture copied, alpha scissor). height = object-space height of full sway.
func apply_wind(node: Node, strength := 0.12, height := 1.0, speed := 1.8) -> void:
## Put back the materials replaced by dissolve/toon/apply_wind.
func restore_materials(node: Node) -> void:
## A water plane (MeshInstance3D + PlaneMesh + water shader). Add it to your scene: add_child(VFX.make_water(Vector2(20, 20))).
func make_water(size := Vector2(10, 10), subdivisions := 32) -> MeshInstance3D:
## A shield / force-field bubble (sphere). VFX.shield_hit(shield, world_point) plays a ripple.
func make_shield(radius := 1.2, color := Color(0.3, 0.7, 1.0)) -> MeshInstance3D:
func shield_hit(shield: MeshInstance3D, world_point: Vector3, duration := 0.6) -> void:
## Add camera shake trauma (0..1; 0.15 light hit, 0.4 heavy hit, 0.7 explosion). Shakes the active Camera3D through
## h_offset/v_offset, so it never fights a follow-camera script that sets position/rotation.
func shake(amount := 0.3) -> void:
## Freeze the game for `ms` milliseconds (Engine.time_scale = `scale`). Repeated calls extend, never stack.
func hitstop(ms := 70.0, scale := 0.02) -> void:
## Red (or `color`) screen-edge flash that fades out in `duration` s. Call with amount 0.3-1.0.
func damage_flash(amount := 0.7, duration := 0.45, color := Color(0.85, 0.0, 0.0)) -> void:
## Hold a vignette at a fixed level (low-health warning). 0 turns it off.
func set_vignette(amount: float, color := Color(0.85, 0.0, 0.0)) -> void:
## Chromatic aberration pulse (needs a screen-texture read, so it is only enabled while visible).
func chromatic_pulse(amount := 1.0, duration := 0.35) -> void:
## Fade the screen to `alpha` (1 = fully covered) in `duration` s. Returns a Signal: `await VFX.fade(1.0, 0.5)`.
func fade(alpha := 1.0, duration := 0.5, color := Color.BLACK) -> Signal:
func fade_out(duration := 0.5, color := Color.BLACK) -> Signal:
func fade_in(duration := 0.5) -> Signal:
## Glow (bloom) + tonemapping + colour grading on the scene's WorldEnvironment (created if missing).
## presets: "glow" (neutral + bloom), "warm", "cold", "noir", "vibrant", "dusk", "none" (glow off, linear grading).
## Particles with energy > 1 are what blooms. Returns the Environment so you can tweak it.
func setup_environment(preset := "glow", env: Environment = null) -> Environment:
## True when running on the Compatibility renderer (OpenGL / web export).
func is_compatibility() -> bool:
## Overlay stack per node: flash, outline, rim can be active together (chained through next_pass).
```

Properties: use_cpu_particles, compat_glow, shake_max_offset (0.35 m), shake_decay (1.6/s), max_decals (48), recycle_margin.
Trail node (vfx_trail.gd): socket_a, socket_b, length, subdivide, width, color_start, color_end, energy, blend, emitting, sample_count(), clear().
