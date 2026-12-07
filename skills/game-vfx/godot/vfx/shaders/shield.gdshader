// game-vfx: force field / shield bubble. Additive fresnel + scrolling bands + glowing intersection with the
// ground (depth texture) + an expanding ripple at hit_pos (VFX.shield_hit() animates hit_age 0 -> 1).
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 color : source_color = vec4(0.3, 0.7, 1.0, 1.0);
uniform float energy = 1.6;
uniform float fresnel_power = 2.5;
uniform float base_alpha = 0.06;
uniform sampler2D noise_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform bool use_depth = true;
uniform float intersect_width = 0.25;
uniform vec3 hit_pos = vec3(0.0, -1000.0, 0.0);
uniform float hit_age = 1.0;      // 0 = just hit, 1 = faded
uniform float hit_radius = 2.0;

varying vec3 wpos;
varying vec3 lpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	lpos = normalize(VERTEX);
}

void fragment() {
	float f = pow(1.0 - abs(dot(NORMAL, VIEW)), fresnel_power);
	vec2 suv = vec2(atan(lpos.z, lpos.x) / 6.28318 * 4.0, lpos.y * 2.0 - TIME * 0.12);
	float n = texture(noise_tex, suv).r;
	float bands = smoothstep(0.55, 0.7, n) * 0.5;
	float inter = 0.0;
	if (use_depth) {
		float d = texture(depth_tex, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		vec3 ndc = vec3(SCREEN_UV, d) * 2.0 - 1.0;
#else
		vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, d);
#endif
		vec4 v = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
		v.xyz /= v.w;
		inter = 1.0 - smoothstep(0.0, intersect_width, abs(VERTEX.z - v.z));
	}
	float dist = distance(wpos, hit_pos);
	float ring = (1.0 - smoothstep(0.0, 0.3, abs(dist - hit_age * hit_radius))) * (1.0 - hit_age);
	float a = base_alpha + f + bands * (0.3 + f) + inter + ring * 1.5;
	ALBEDO = color.rgb * energy;
	ALPHA = clamp(a, 0.0, 1.0);
}
