// game-vfx: toon / cel shading with N light bands + optional rim. VFX.toon() swaps it in (copies albedo).
// Works with every light type and shadows (light() runs per light).
shader_type spatial;

uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap;
uniform bool use_vertex_color = false;
uniform int steps : hint_range(1, 8) = 3;
uniform float shadow_floor : hint_range(0.0, 1.0) = 0.2;   // darkest band (0 = black shadows)
uniform vec4 rim_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float rim_amount : hint_range(0.0, 1.0) = 0.2;
uniform float rim_threshold = 0.72;

void fragment() {
	vec4 c = texture(albedo_tex, UV) * albedo;
	if (use_vertex_color) { c *= COLOR; }
	ALBEDO = c.rgb;
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	EMISSION = rim_color.rgb * c.rgb * rim_amount * smoothstep(rim_threshold, rim_threshold + 0.02, f);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
	float s = float(steps);
	float band = clamp(ceil(ndl * s) / s, 0.0, 1.0);
	band = mix(shadow_floor, 1.0, band);
	DIFFUSE_LIGHT += band * LIGHT_COLOR / PI;
}
