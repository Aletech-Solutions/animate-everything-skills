// game-vfx: wind sway for foliage cards / grass / bushes / tree leaves (vertex shader, alpha-scissor cutout).
// The bottom of the mesh (object-space y = 0) stays pinned, the top sways. MultiMesh-friendly (per-instance phase
// from world position). VFX.apply_wind(node) swaps it in, copying the albedo texture.
shader_type spatial;
render_mode cull_disabled;

uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap;
uniform float alpha_scissor : hint_range(0.0, 1.0) = 0.5;
uniform float strength = 0.12;     // meters of sway at full height
uniform float speed = 1.8;
uniform vec2 wind_dir = vec2(1.0, 0.35);
uniform float height = 1.0;        // object-space height at which the sway is full
uniform bool weight_by_uv = false; // true: use (1 - UV.y) instead of VERTEX.y (cards whose pivot is not at the base)

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float w = weight_by_uv ? 1.0 - UV.y : clamp(VERTEX.y / height, 0.0, 1.0);
	w *= w;
	float s = sin(TIME * speed + wp.x * 0.7 + wp.z * 0.5) + 0.35 * sin(TIME * speed * 2.7 + wp.x * 2.1 + wp.z * 1.3);
	vec3 off = vec3(wind_dir.x, 0.0, wind_dir.y) * s * strength * w;
	VERTEX += inverse(mat3(MODEL_MATRIX)) * off;
}

void fragment() {
	vec4 c = texture(albedo_tex, UV) * albedo;
	ALBEDO = c.rgb;
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor;
}
