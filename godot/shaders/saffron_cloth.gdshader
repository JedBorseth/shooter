// Thin cloth in the sun (Saffron's canvas spans, awnings, washing, rugs' backs):
// one sheet lit from both sides, with the light that comes through it glowing on
// the shaded side, and a slow stir in the wind. One material for every colour:
// the dye, dirt and fading ride in the vertex colour, and its alpha is how far
// the vertex may sway (0 where the cloth is tied). UVs are in metres.
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
// Weave repeats per metre.
uniform float weave = 2.5;
// How much sunlight comes through the cloth, against what lands on it.
uniform float translucency : hint_range(0.0, 1.0) = 0.62;
// The wind: how far the loosest cloth moves, in metres.
uniform float sway = 0.09;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float t = TIME * 1.1 + world.x * 0.55 + world.z * 0.43;
	float gust = 0.6 + 0.4 * sin(TIME * 0.31 + world.x * 0.07);
	float push = (sin(t) * 0.7 + sin(t * 2.3 + world.y * 1.7) * 0.3) * gust * sway * COLOR.a;
	VERTEX += NORMAL * push;
}

void fragment() {
	vec3 weave_col = texture(albedo_tex, UV * weave).rgb;
	ALBEDO = COLOR.rgb * weave_col * 1.2;
	ROUGHNESS = 0.92;
	SPECULAR = 0.2;
	vec2 n = texture(normal_tex, UV * weave).rg;
	NORMAL_MAP = vec3(n, 1.0);
	NORMAL_MAP_DEPTH = 0.6;
	BACKLIGHT = vec3(translucency);
}
