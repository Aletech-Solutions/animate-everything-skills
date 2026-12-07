// game-vfx: dissolve (death / spawn) with a glowing edge. VFX.dissolve() swaps it in per surface, copying the
// albedo colour/texture of the original StandardMaterial3D, and animates `progress` 0 -> 1 (or 1 -> 0 to spawn).
// Noise is sampled from the position relative to the node origin in meters, so it needs no UVs and ignores scale.
shader_type spatial;
render_mode cull_back;

uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap;
uniform bool use_vertex_color = false;
uniform float roughness = 0.8;
uniform sampler2D noise_tex : hint_default_white, filter_linear, repeat_enable;
uniform float progress : hint_range(0.0, 1.0) = 0.0;   // 0 = solid, 1 = gone
uniform float edge_width = 0.08;
uniform vec4 edge_color : source_color = vec4(1.0, 0.45, 0.1, 1.0);
uniform float edge_energy = 4.0;
uniform float noise_scale = 0.8;   // noise tiles per meter

varying vec3 rel_pos;

void vertex() {
	rel_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - MODEL_MATRIX[3].xyz;
}

void fragment() {
	vec4 c = texture(albedo_tex, UV) * albedo;
	if (use_vertex_color) { c *= COLOR; }
	float n = 0.5 * (texture(noise_tex, rel_pos.xy * noise_scale).r
	               + texture(noise_tex, rel_pos.zy * noise_scale + vec2(0.37, 0.71)).r);
	n = clamp((n - 0.5) * 1.8 + 0.5, 0.0, 1.0);
	float thr = mix(-edge_width, 1.0 + 1e-3, progress);
	if (n < thr) { discard; }
	float e = (progress > 0.0) ? 1.0 - smoothstep(0.0, edge_width, n - thr) : 0.0;
	ALBEDO = mix(c.rgb, edge_color.rgb, e);
	EMISSION = edge_color.rgb * edge_energy * e;
	ROUGHNESS = roughness;
}
