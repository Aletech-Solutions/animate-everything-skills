// game-vfx: stylised water surface. Put on a PlaneMesh (VFX.make_water()). Scrolling noise normals,
// small vertex waves, depth tint (shallow -> deep) and foam where it touches geometry (depth texture).
// Forward+ / Mobile: full. Compatibility (web): depth texture works but costs a copy; set use_depth = false to skip.
shader_type spatial;
render_mode cull_disabled, depth_draw_always, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.25, 0.75, 0.78, 0.55);
uniform vec4 deep_color : source_color = vec4(0.03, 0.18, 0.35, 0.92);
uniform vec4 foam_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float depth_distance = 2.0;
uniform float foam_distance = 0.35;
uniform bool use_depth = true;
uniform float wave_height = 0.05;
uniform float normal_strength = 3.0;
uniform float uv_scale = 0.18;
uniform vec2 scroll = vec2(0.035, 0.02);
uniform sampler2D noise_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += (sin(wpos.x * 1.3 + TIME * 1.5) + cos(wpos.z * 1.1 + TIME * 1.2)) * wave_height;
}

float h(vec2 p) {
	return texture(noise_tex, p * uv_scale + TIME * scroll).r
	     + texture(noise_tex, p * uv_scale * 1.7 - TIME * scroll * 1.3).r;
}

void fragment() {
	float e = 0.08;
	float h0 = h(wpos.xz);
	float hx = h(wpos.xz + vec2(e, 0.0)) - h0;
	float hz = h(wpos.xz + vec2(0.0, e)) - h0;
	vec3 nw = normalize(vec3(-hx * normal_strength, 1.0, -hz * normal_strength));
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);

	float water_depth = 100.0;
	if (use_depth) {
		float d = texture(depth_tex, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		vec3 ndc = vec3(SCREEN_UV, d) * 2.0 - 1.0;
#else
		vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, d);
#endif
		vec4 v = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
		v.xyz /= v.w;
		water_depth = max(VERTEX.z - v.z, 0.0);
	}
	float t = clamp(water_depth / depth_distance, 0.0, 1.0);
	vec4 col = mix(shallow_color, deep_color, t);
	float foam = 1.0 - smoothstep(0.0, foam_distance, water_depth);
	foam *= smoothstep(0.35, 0.6, h0 * 0.5 + foam * 0.5);
	ALBEDO = mix(col.rgb, foam_color.rgb, foam);
	ALPHA = mix(col.a, foam_color.a, foam);
	ROUGHNESS = mix(0.06, 0.8, foam);
	SPECULAR = 0.6;
}
