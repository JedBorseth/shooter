// The first-person key light (scripts/viewmodel_light.gd), shared by the
// first-person weapon (viewmodel.gdshader) and the first-person arms (a copy
// of character.gdshader compiled with VIEWMODEL_KEY, made in
// rust/game/src/viewmodel.rs: `first_person_shader`). It is added as emission
// on the first-person pixels only, rather than as a light node, which would
// cost every lit pixel of the world.

// The direction toward the key in world space and its strength, and its
// colour. The colour's alpha is how much of the key is the sky rather than
// the sun (0 to 1): a sky lights from a whole dome, so it wraps round the
// weapon further than the sun does.
global uniform vec4 viewmodel_key;
global uniform vec4 viewmodel_key_color;
// The studio specular's colour times its strength (viewmodel_light.gd), and
// in alpha how open the sky overhead is (0 under a roof).
global uniform vec4 viewmodel_studio;
// The renderer reflects the sky on every surface, indoors too (the maps have
// no reflection probes), so under a roof varnished wood and paint on the
// weapon mirror a bright sky they cannot see and wash out. Indoors their
// reflectance (SPECULAR, 0.5 is 4 %) falls to this share.
const float VIEWMODEL_ROOF_SPECULAR = 0.35;

// How far the sky's light wraps past the weapon's side faces (0 is plain
// Lambert), and how much of the baked occlusion the key takes: the ORM's
// occlusion is a 30 mm bake that blackens every crevice, which suits a
// point light but not a sky.
const float VIEWMODEL_SKY_WRAP = 0.6;
const float VIEWMODEL_KEY_OCCLUSION = 0.6;
// The sky's reflection along the weapon's top faces and edges, as a share of
// the key: a black rifle in shade reads by the sheen of the sky on it, as a
// Call of Duty viewmodel does, not by its diffuse colour.
const float VIEWMODEL_SHEEN = 0.7;
// How much of the sky's hue its reflections on the weapon keep. In full, an
// open blue sky turned every black finish into blue plastic; a Call of Duty
// rifle stays black or warm grey under any sky.
const float VIEWMODEL_SKY_HUE = 0.25;

vec3 viewmodel_neutral(vec3 light) {
	return mix(vec3(dot(light, vec3(0.2126, 0.7152, 0.0722))), light, VIEWMODEL_SKY_HUE);
}

// The key's light on a surface: a shadowless Lambert diffuse (wrapped for the
// sky), a normalised Blinn-Phong lobe, and a Fresnel sheen of the sky over
// faces that reflect it, in the renderer's units (a light of energy E lights
// white paper facing it to E). `normal` and `view` are in view space.
vec3 viewmodel_key_light(
		vec3 normal, vec3 view, mat4 view_matrix, vec3 albedo, float roughness,
		float metallic, float occlusion) {
	vec3 l = normalize((view_matrix * vec4(viewmodel_key.xyz, 0.0)).xyz);
	float wrap = VIEWMODEL_SKY_WRAP * viewmodel_key_color.a;
	float ndl = clamp((dot(normal, l) + wrap) / (1.0 + wrap), 0.0, 1.0);
	float shine = exp2(11.0 * (1.0 - roughness) + 1.0);
	float lobe = pow(max(dot(normal, normalize(l + view)), 0.0), shine) * (shine + 8.0) / 25.13;
	vec3 f0 = mix(vec3(0.04), albedo, metallic);
	float occ = mix(1.0, occlusion, VIEWMODEL_KEY_OCCLUSION);
	vec3 lit = (albedo * (1.0 - metallic) + f0 * lobe * 0.25) * ndl;
	// The sheen: Schlick's Fresnel toward the sky's colour, on faces whose
	// reflection looks up into the sky. Rough faces blur it and dim its edge.
	vec3 up = normalize((view_matrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	vec3 r = reflect(-view, normal);
	float skyward = smoothstep(-0.25, 0.75, dot(r, up));
	float nv = clamp(dot(normal, view), 0.0, 1.0);
	float gloss = 1.0 - roughness;
	vec3 edge = max(vec3(gloss), f0);
	vec3 fresnel = f0 + (edge - f0) * pow(1.0 - nv, 5.0);
	vec3 sheen = fresnel * skyward * (0.3 + 0.7 * gloss * gloss) * VIEWMODEL_SHEEN;
	vec3 light = lit * viewmodel_key_color.rgb + sheen * viewmodel_neutral(viewmodel_key_color.rgb);
	return light * occ * viewmodel_key.w;
}

// The tangent-space normal map's normal in view space, as the renderer builds
// it from NORMAL_MAP, for the key.
vec3 viewmodel_key_normal(vec3 normal_map, float depth, vec3 normal, vec3 tangent, vec3 binormal) {
	vec3 nm;
	nm.xy = (normal_map.xy * 2.0 - 1.0) * depth;
	nm.z = sqrt(max(1.0 - dot(nm.xy, nm.xy), 0.0));
	return normalize(tangent * nm.x + binormal * nm.y + normal * nm.z);
}

// ---- Studio specular (weapon only; viewmodel.gdshader) -------------------
// A first-person weapon in a shipped shooter reads by its specular: a broad
// highlight of the sky along the top of the receiver and rail, and a hard
// kicker catching the bevels and the worn edges. The map's own sky reflection
// on a black, fairly rough finish is a dim 4 % smear, so the weapon adds two
// lights of its own, as spherical Gaussians reflected through a split-sum
// approximation of the GGX lobe (so roughness widens and dims them, and
// energy is conserved): a softbox from the key's direction, and a kicker
// from ahead of the player, low and to the left, which only grazing faces
// (edges, bevels, the far side of round parts) reflect toward the eye. Both
// follow the light the player stands in (`viewmodel_studio`), so they dim
// under a roof.
const vec3 VIEWMODEL_KICKER = vec3(-0.55, 0.35, -0.76);
// A broad strip to the player's right and a little behind, which the
// receiver's flat sides (facing the eye) reflect as a soft gradient.
const vec3 VIEWMODEL_STRIP = vec3(0.8, 0.25, 0.55);
const float VIEWMODEL_STRIP_POWER = 0.6;
const float VIEWMODEL_STRIP_SHARP = 8.0;
const float VIEWMODEL_SOFTBOX_POWER = 0.9;
const float VIEWMODEL_KICKER_POWER = 0.45;
// The lights' sharpness as spherical Gaussians (a softbox ~25 degrees across,
// the kicker ~9, so only edges and bevels catch it, not a whole flat).
const float VIEWMODEL_SOFTBOX_SHARP = 30.0;
const float VIEWMODEL_KICKER_SHARP = 150.0;

// Studio specular luminance past which it rolls off, and how far over the
// knee it can reach (an asymptote at KNEE + ROLL).
const float VIEWMODEL_STUDIO_KNEE = 0.3;
const float VIEWMODEL_STUDIO_ROLL = 0.25;

// Karis's analytic fit of the split-sum environment BRDF.
vec3 viewmodel_env_brdf(vec3 f0, float roughness, float nv) {
	const vec4 c0 = vec4(-1.0, -0.0275, -0.572, 0.022);
	const vec4 c1 = vec4(1.0, 0.0425, 1.04, -0.04);
	vec4 r = roughness * c0 + c1;
	float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
	vec2 ab = vec2(-1.04, 1.04) * a004 + r.zw;
	return f0 * ab.x + ab.y;
}

// A spherical-Gaussian light of power `power` and sharpness `sharp` toward
// `l`, seen in the mirror direction `r` through a lobe of `roughness`.
float viewmodel_sg_light(vec3 r, vec3 l, float sharp, float roughness, float power) {
	float a = max(roughness * roughness, 0.002);
	float lobe = 2.0 / (a * a);
	float s = sharp * lobe / (sharp + lobe);
	return power * s / 6.2832 * exp(s * (dot(r, l) - 1.0));
}

vec3 viewmodel_studio_light(
		vec3 normal, vec3 view, mat4 view_matrix, vec3 albedo, float roughness,
		float metallic, float occlusion) {
	vec3 r = reflect(-view, normal);
	vec3 key = normalize((view_matrix * vec4(viewmodel_key.xyz, 0.0)).xyz);
	float nv = clamp(dot(normal, view), 0.0, 1.0);
	vec3 f0 = mix(vec3(0.04), albedo, metallic);
	float lights = viewmodel_sg_light(r, key, VIEWMODEL_SOFTBOX_SHARP, roughness, VIEWMODEL_SOFTBOX_POWER)
			+ viewmodel_sg_light(r, normalize(VIEWMODEL_KICKER), VIEWMODEL_KICKER_SHARP, roughness, VIEWMODEL_KICKER_POWER)
			+ viewmodel_sg_light(r, normalize(VIEWMODEL_STRIP), VIEWMODEL_STRIP_SHARP, roughness, VIEWMODEL_STRIP_POWER);
	// Crevices (the occlusion map) hide the lights more than they hide the
	// sky's diffuse light: holes and slots stay dark inside.
	float hidden = occlusion * occlusion * occlusion;
	vec3 e = viewmodel_env_brdf(f0, roughness, nv) * lights * hidden * viewmodel_neutral(viewmodel_studio.rgb);
	// A soft shoulder over VIEWMODEL_STUDIO_KNEE: a long, smooth worn edge
	// (the M4 receiver's top chamfer) mirrors the kicker along its whole
	// length at two to three times white, a blown streak down the gun under
	// a bright ceiling. Edges still glint; they stop clipping.
	float l = dot(e, vec3(0.2126, 0.7152, 0.0722));
	float over = max(l - VIEWMODEL_STUDIO_KNEE, 0.0);
	float shoulder = VIEWMODEL_STUDIO_KNEE + over / (1.0 + over / VIEWMODEL_STUDIO_ROLL);
	return e * (l > VIEWMODEL_STUDIO_KNEE ? shoulder / l : 1.0);
}
