// A zombie's hair cards: MakeHuman's hair (CC0) on the zombie bodies' heads,
// alpha-tested, in one small material every zombie shares
// (rust/game/src/character/palette.rs: `zombie_hair_material`). The body stays
// opaque; only these few hundred cards pay for the test, and only on the near
// mesh (`Body`; `BodyFar` has no hair).
//
// tools/build_character_assets.py packs every hair's texture into one atlas:
// strand detail in red (centred on 0.5) and coverage in alpha. Per zombie
// (`variant`), the hair is tinted its own colour (`hair_colour`, as the
// body's painted crop is) and lost in patches: matted clumps and bare scalp
// where it has fallen or been torn out, so no two heads of the same body
// match.
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D hair_texture : hint_default_transparent, filter_linear_mipmap_anisotropic;
// The share of the hair a zombie keeps, at least and at most.
uniform float keep_min = 0.35;
uniform float keep_max = 0.75;

// The same per-character values the body's material reads, declared in the
// same order (shaders/character.gdshader), so both materials of one body
// share them.
instance uniform float variant = 0.0;
instance uniform float eye_glow = 1.0;
instance uniform int hidden_parts = 0;
instance uniform vec3 skin_tone = vec3(1.0);
instance uniform vec3 hair_colour = vec3(0.0137, 0.0077, 0.0042);

float hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	vec4 t = texture(hair_texture, UV);
	// Mipmaps average coverage down, so alpha-tested cards thin out and
	// vanish with distance: lift the coverage as the texture minifies.
	vec2 texels = UV * vec2(textureSize(hair_texture, 0));
	float lod = max(0.0, 0.5 * log2(max(dot(dFdx(texels), dFdx(texels)), dot(dFdy(texels), dFdy(texels)))));
	float coverage = t.a * (1.0 + 0.3 * lod);
	// Patches lost: low-frequency noise over the hair's own layout, a
	// different cut per zombie, with ragged edges.
	float patches = noise(UV * 14.0 + variant * 7.13) * 0.75 + noise(UV * 55.0 + variant * 3.1) * 0.25;
	float keep = mix(keep_min, keep_max, fract(variant * 0.917));
	float lost = smoothstep(keep - 0.06, keep + 0.06, patches);
	// Matted into stringy clumps: the coverage broken along the strands.
	float strings = noise(UV * vec2(90.0, 420.0) + variant * 5.7);
	ALPHA = coverage * (1.0 - lost) * (0.55 + 0.9 * strings);
	ALPHA_SCISSOR_THRESHOLD = 0.5;

	// Matted: strands clumped dark with grime and dried blood, a greasy
	// sheen where it is still wet.
	float strand = clamp(t.r * 2.0, 0.25, 1.8);
	float grime = noise(UV * 9.0 + variant * 1.7);
	vec3 base = hair_colour * strand;
	base = mix(base, vec3(0.03, 0.012, 0.008), smoothstep(0.55, 0.8, grime) * 0.6);
	base *= 0.75 + 0.25 * noise(UV * 120.0);
	ALBEDO = base;
	ROUGHNESS = mix(0.62, 0.45, smoothstep(0.5, 0.85, grime));
	SPECULAR = 0.3;
	// Cards seen from behind are the underside of the hair: darker.
	if (!FRONT_FACING) {
		ALBEDO *= 0.6;
	}
	BACKLIGHT = vec3(0.04);
}
