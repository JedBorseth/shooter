// Saffron's streets: tarmac or flagstones with the desert blown over them. The
// base set and the sand are both projected from above; UV.y (written per vertex by
// tools/saffron_masonry.py) says how much sand lies there, and the base texture's
// own relief decides where it settles first: joints and cracks fill, high stones
// stay bare, so a drift has no edge you can trace.
//
// It costs three texture reads more than shaders/world.gdshader (sand colour
// and normal, and a second noise), on the ground only.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_lambert, specular_schlick_ggx;

global uniform sampler2D world_noise : filter_linear_mipmap, repeat_enable;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float tile_size = 4.0;
uniform float sand_size = 3.0;
// Lifts a dark base: old tarmac under this sun is grey, not black.
uniform float base_gain = 1.0;
uniform vec3 sand_tint : source_color = vec3(0.96, 0.93, 0.88);
uniform float specular : hint_range(0.0, 1.0) = 0.16;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = world_position.xz / tile_size;
	vec2 suv = world_position.xz / sand_size;
	vec2 macro = texture(world_noise, world_position.xz * 0.11 / 16.0).rg;
	float fine = texture(world_noise, world_position.xz * 1.35 / 16.0).r;

	vec3 base = texture(albedo_tex, uv).rgb;
	// A second, shifted read breaks the tiling (see world.gdshaderinc).
	base = mix(base, texture(albedo_tex, uv + 0.5).rgb, 0.85 * smoothstep(0.35, 0.65, macro.g));
	vec3 orm = texture(orm_tex, uv).rgb;
	float light = dot(base, vec3(0.3, 0.6, 0.1));

	float drift = UV.y;
	// How high the sand stands against how high the base does here.
	float level = drift * 1.35 + (macro.r - 0.5) * 0.35 + (fine - 0.5) * 0.45;
	float relief = clamp(0.25 + orm.r * 0.25 + light * 0.5, 0.0, 1.0);
	float sand = smoothstep(relief - 0.12, relief + 0.3, level);
	// Even swept ground keeps a film of dust.
	float film = clamp(drift * 0.55 + 0.1, 0.0, 0.5) * (0.6 + 0.8 * fine);
	sand = max(sand, film * 0.55);

	vec3 grain = texture(sand_albedo, suv).rgb * sand_tint;
	ALBEDO = mix(base * COLOR.rgb * base_gain, grain, sand) * (1.0 + (macro.r - 0.5) * 0.22);
	ROUGHNESS = clamp(mix(orm.g * COLOR.a * 2.0, 0.95, sand), 0.04, 1.0);
	METALLIC = 0.0;
	SPECULAR = specular;
	AO = mix(orm.r, 1.0, sand);
	AO_LIGHT_AFFECT = 0.1;

	vec2 nb = texture(normal_tex, uv).rg * 2.0 - 1.0;
	vec2 ns = texture(sand_normal, suv).rg * 2.0 - 1.0;
	vec2 nxy = mix(nb, ns, smoothstep(0.1, 0.9, sand));
	// OpenGL normal maps put +green toward -v, which is -z on the ground.
	vec3 n = normalize(vec3(nxy.x, sqrt(max(1.0 - dot(nxy, nxy), 0.04)), -nxy.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
}
