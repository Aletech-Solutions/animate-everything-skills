// game-vfx: chromatic aberration pulse (radial RGB split). Canvas shader reading the screen texture.
// Only make the rect visible while amount > 0: reading the screen texture costs a full-screen copy.
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear;
uniform float amount = 0.0;   // 1.0 = ~1.5 % of the screen at the edges

void fragment() {
	vec2 dir = (SCREEN_UV - 0.5) * amount * 0.03;
	float r = texture(screen_tex, SCREEN_UV + dir).r;
	float g = texture(screen_tex, SCREEN_UV).g;
	float b = texture(screen_tex, SCREEN_UV - dir).b;
	COLOR = vec4(r, g, b, 1.0);
}
