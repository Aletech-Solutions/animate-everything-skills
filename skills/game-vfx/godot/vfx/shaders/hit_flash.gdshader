// game-vfx: hit flash. Used as GeometryInstance3D.material_overlay (drawn on top of the mesh's own
// material, so it works on skinned and static meshes without touching their materials). VFX.hit_flash() animates `amount`.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled;

uniform vec4 flash_color : source_color = vec4(1.0);
uniform float amount : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	ALBEDO = flash_color.rgb;
	ALPHA = amount * flash_color.a;
}
