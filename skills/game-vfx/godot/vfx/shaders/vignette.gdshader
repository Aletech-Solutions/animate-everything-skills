// game-vfx: screen-edge vignette (damage red flash, low-health pulse). Canvas shader on a full-screen ColorRect.
shader_type canvas_item;

uniform vec4 tint : source_color = vec4(0.85, 0.0, 0.0, 1.0);
uniform float amount : hint_range(0.0, 1.0) = 0.0;
uniform float softness = 0.5;

void fragment() {
	vec2 uv = (UV - 0.5) * vec2(1.0, 0.75) * 2.0;
	float d = length(uv);
	float v = smoothstep(1.0 - softness, 1.35, d);
	COLOR = vec4(tint.rgb, tint.a * amount * clamp(v + amount * 0.12, 0.0, 1.0));
}
