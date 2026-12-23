// Saffron's plants: alpha-tested leaf cards from one atlas, lit from both
// sides, stirring in the wind. The vertex colour tints the leaf (dust, sun
// scorch, depth in the crown) and its alpha is how far the vertex sways.
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float cutoff : hint_range(0.0, 1.0) = 0.42;
uniform float translucency : hint_range(0.0, 1.0) = 0.45;
uniform float sway = 0.16;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float t = TIME * 1.35 + world.x * 0.8 + world.z * 0.6;
	vec3 push = vec3(sin(t) * 0.7, sin(t * 1.7 + world.y) * 0.45, cos(t * 0.8) * 0.5);
	push += vec3(sin(t * 4.1 + world.y * 5.0)) * 0.12;
	VERTEX += push * sway * COLOR.a;
}

void fragment() {
	vec4 leaf = texture(albedo_tex, UV);
	ALBEDO = leaf.rgb * COLOR.rgb;
	// Mipmaps average the holes away: keep distant leaves as full as near ones.
	vec2 texel = UV * vec2(textureSize(albedo_tex, 0));
	float lod = max(0.0, 0.5 * log2(max(dot(dFdx(texel), dFdx(texel)), dot(dFdy(texel), dFdy(texel)))));
	ALPHA = leaf.a * (1.0 + lod * 0.22);
	ALPHA_SCISSOR_THRESHOLD = cutoff;
	ROUGHNESS = 0.7;
	SPECULAR = 0.3;
	BACKLIGHT = vec3(translucency) * vec3(0.95, 1.0, 0.6);
}
