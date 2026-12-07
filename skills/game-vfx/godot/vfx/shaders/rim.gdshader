// game-vfx: rim / fresnel glow, additive overlay pass (VFX.rim()). Selected / powered-up / interactable.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, shadows_disabled;

uniform vec4 rim_color : source_color = vec4(0.3, 0.8, 1.0, 1.0);
uniform float power = 2.5;
uniform float strength = 1.5;
uniform float pulse_speed = 0.0;   // > 0 makes it breathe

void fragment() {
	float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), power);
	float p = pulse_speed > 0.0 ? 0.65 + 0.35 * sin(TIME * pulse_speed) : 1.0;
	ALBEDO = rim_color.rgb * strength * p;
	ALPHA = f * rim_color.a;
}
