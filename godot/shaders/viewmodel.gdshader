// First-person weapon surface. Draws the weapon with its own field of view and
// squeezes its depth just in front of the near plane, so it keeps the same
// on-screen size when the world camera zooms (ADS, sprint FOV) and never clips
// into walls. Technique adapted from the community viewmodel shaders, rewritten
// for Godot 4.3+ reverse-Z depth.
shader_type spatial;
render_mode cull_back, depth_draw_opaque;

#include "res://shaders/viewmodel_projection.gdshaderinc"
#include "res://shaders/viewmodel_key.gdshaderinc"

uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform float roughness : hint_range(0.0, 1.0) = 0.6;
uniform float metallic : hint_range(0.0, 1.0) = 0.0;
// PBR maps from tools/build_weapons.py: a tangent-space normal map and an ORM
// map (R occlusion, G roughness, B metallic). Without them the flat values apply.
uniform bool use_maps = false;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_texture : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
// Tiling micro-detail for close-up surfaces (tools/weapon_detail.py): R and G
// a stipple normal, B a roughness offset, all centred on 0.5. `detail_repeat`
// is how many tiles span the material's UV square (its `detail_repeat`
// metadata, so the tile is 5 cm on every weapon); 0 leaves it off.
global uniform sampler2D viewmodel_detail : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float detail_repeat = 0.0;
// Rain on the weapon, on a wet map (`world_wetness`, scripts/looks.gd): the
// finish turns glossier, and beads of water (tools/build_rain_textures.py)
// stand on it at the detail's scale.
global uniform float world_wetness;
global uniform sampler2D rain_beads : filter_linear_mipmap_anisotropic, repeat_enable;
// How strongly the detail shows on bare or coated metal, and on wood and
// polymer (by the ORM map's metallic).
const float DETAIL_METAL = 0.8;
const float DETAIL_DIELECTRIC = 0.3;
// How much of the detail's roughness offset applies: the studio highlights
// (viewmodel_key.gdshaderinc) turn a full offset into sparkle.
const float DETAIL_ROUGH = 0.5;
// How much the roughness detail lightens or darkens the colour.
const float DETAIL_TONE = 0.4;
// The painted maps' black finishes sit far under any real one (the M4's
// median is a linear 0.012; hard anodising, phosphate and black polymer
// measure 0.03 to 0.06), so light only ever showed on them as a highlight and
// the gun read as one black slab. Dark finishes are drawn this many times
// lighter, easing back to the maps' own tone by FINISH_LIFT_END, so each
// keeps its place against the others: polymer under anodising under bare
// steel.
const float FINISH_LIFT = 2.6;
const float FINISH_LIFT_END = 0.14;
// The painted phosphate leans green, which only shows once it is lifted (and
// the maps' cool shade pushes it further): dark finishes keep this share of
// their own tint and take a trace of the warm grey real gun black has.
const float FINISH_TINT = 0.3;
const vec3 FINISH_WARMTH = vec3(1.06, 0.99, 0.96);
// How far the maps' roughness bends toward its square on dark finishes
// (0 leaves it).
const float GLOSS_REMAP = 0.5;
// How much of the studio specular light finishes take (wood, coloured paint,
// bare steel): they read by their colour, and a sky sheen on them reads as
// varnished plastic or stainless.
const float STUDIO_LIGHT_FINISH = 0.3;
// How much of the renderer's own sky reflection a dark finish keeps. That
// reflection has the sky's full blue, which on a near-black receiver outweighs
// its colour and read as blue plastic; the weapon's own near-neutral lights
// (viewmodel_key.gdshaderinc) draw its sheen instead.
const float DARK_SKY_REFLECTION = 0.45;
// How metallic a dark finish is drawn to the scene's own lights and sky.
const float COAT_METAL = 0.4;
// How much of the weapon's own lights (the key and the studio specular,
// viewmodel_key.gdshaderinc) the surface takes. The first-person view's fired
// cases take none (`casing_mesh` in rust/game/src/viewmodel.rs).
uniform float own_lights : hint_range(0.0, 1.0) = 1.0;
// Where those lights together begin to roll off, and how far past it they
// can reach.
const float OWN_KNEE = 0.12;
const float OWN_ROLL = 0.16;
uniform vec4 emission : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_energy = 1.0;
// Models coloured by their vertices (Blender gear, such as the charge).
uniform bool use_vertex_color = false;
uniform bool vertex_color_srgb = false;

// The front sight folded down under an optic (`WeaponView.front_sight`): what
// lies ahead of x stands no higher than y.
uniform vec2 front_sight = vec2(-1000.0, 1000.0);

// The finish's own reflectance head-on, for light(): SPECULAR_AMOUNT there is
// the light's strength, not the surface's.
varying float base_reflectance;

void vertex() {
	if (VERTEX.z < front_sight.x) {
		VERTEX.y = min(VERTEX.y, front_sight.y);
	}
	POSITION = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, VERTEX);
}

void fragment() {
	ALBEDO = albedo.rgb * texture(albedo_texture, UV).rgb;
	if (use_vertex_color) {
		vec3 c = COLOR.rgb;
		if (vertex_color_srgb) {
			c = mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045)));
		}
		ALBEDO *= c;
	}
	vec3 glow = emission.rgb * emission_energy;
	if (use_vertex_color) {
		glow *= COLOR.rgb;
	}
	vec3 n = NORMAL;
	float occlusion = 1.0;
	float studio_share = 1.0;
	float open_face = 1.0;
	float sky_share = 1.0;
	float metal = metallic;
	if (use_maps) {
		vec3 orm = texture(orm_texture, UV).rgb;
		AO = orm.r;
		// The viewmodel casts no shadows on itself, and the renderer
		// reflects the sky on every face, so the inside of a handguard
		// lit up through its vents as if it stood in the open (silver
		// crescents in the M4's vents). Texels baked as enclosed (no
		// occlusion left: tools/weapon_finish.py `rail_inside`, and a
		// source pack's deepest crevices) take their occlusion on direct
		// light in full and lose most of their reflection.
		open_face = smoothstep(0.02, 0.1, orm.r);
		AO_LIGHT_AFFECT = mix(1.0, 0.3, open_face);
		occlusion = orm.r;
		ROUGHNESS = orm.g;
		METALLIC = orm.b;
		NORMAL_MAP = texture(normal_texture, UV).rgb;
		if (detail_repeat > 0.0) {
			vec3 detail = texture(viewmodel_detail, UV * detail_repeat).rgb - 0.5;
			float amount = mix(DETAIL_DIELECTRIC, DETAIL_METAL, orm.b);
			NORMAL_MAP.xy += detail.xy * amount;
			ROUGHNESS = clamp(ROUGHNESS + detail.z * amount * DETAIL_ROUGH, 0.05, 1.0);
			// Scratched, rougher spots read a touch lighter.
			ALBEDO *= 1.0 + detail.z * amount * DETAIL_TONE;
		}
		if (world_wetness > 0.0) {
			ROUGHNESS *= 1.0 - 0.25 * world_wetness;
			ALBEDO *= 1.0 - 0.1 * world_wetness;
			vec3 bead = texture(rain_beads, UV * max(detail_repeat, 8.0) * 0.8).rgb;
			// Drops striking it in the open: other beads that show for a
			// moment each, somewhere new every time.
			float beat = TIME * 5.0;
			vec2 where = fract(sin(vec2(floor(beat), floor(beat) + 5.3) * 12.9898) * 43758.5453);
			vec3 strike = texture(rain_beads, UV * max(detail_repeat, 8.0) * 0.33 + where).rgb;
			strike.b *= (1.0 - fract(beat)) * viewmodel_studio.a;
			bead = mix(bead, strike, step(bead.b, strike.b));
			float wet = bead.b * world_wetness * open_face;
			NORMAL_MAP.xy = mix(NORMAL_MAP.xy, bead.xy, wet * 0.5);
			ROUGHNESS = mix(ROUGHNESS, 0.16, wet);
		}
		// Dark grey finishes (black paint, bluing, anodising) a touch
		// glossier, so the weapon's highlights tighten where the finish has
		// any sheen; wood and coloured paint keep the maps' roughness.
		// Dark and grey (walnut is as dark as bluing, but brown).
		float top = max(max(ALBEDO.r, ALBEDO.g), max(ALBEDO.b, 1e-4));
		float chroma = (top - min(min(ALBEDO.r, ALBEDO.g), ALBEDO.b)) / top;
		float dark = (1.0 - smoothstep(0.03, 0.09, dot(ALBEDO, vec3(0.2126, 0.7152, 0.0722))))
				* (1.0 - smoothstep(0.35, 0.6, chroma));
		ROUGHNESS = mix(ROUGHNESS, ROUGHNESS * ROUGHNESS * 1.1, GLOSS_REMAP * dark);
		float tone = dot(ALBEDO, vec3(0.2126, 0.7152, 0.0722));
		float lift = mix(FINISH_LIFT, 1.0, smoothstep(0.0, FINISH_LIFT_END, tone));
		ALBEDO = mix(ALBEDO, mix(vec3(tone), ALBEDO, FINISH_TINT) * FINISH_WARMTH, dark) * lift;
		studio_share = mix(STUDIO_LIGHT_FINISH, 1.0, dark);
		sky_share = mix(1.0, DARK_SKY_REFLECTION, dark);
		// Under a roof the renderer still mirrors the open sky (no
		// reflection probes), and SPECULAR (VIEWMODEL_ROOF_SPECULAR) only
		// dims it on paint and wood. A metal's Fresnel takes that sky to
		// white at grazing angles (the renderer's f90 is 1 for any metal
		// above a trace of F0), so the M4's long, worn top chamfer drew a
		// blown streak down the gun in the control room. Indoors the metals
		// reflect the room instead: a metal mirroring evenly lit grey walls
		// reads as its own colour lit by them, which is what a dielectric of
		// that colour draws. The weapon's own key and studio lights keep the
		// true metal (`metal`), so edges still glint with their colour.
		metal = METALLIC;
		// A black finish is a coat over the metal, not a mirror of it: left
		// all metal, its flats seen edge-on took the whole sky.
		METALLIC *= viewmodel_studio.a * mix(1.0, COAT_METAL, dark);
		n = viewmodel_key_normal(NORMAL_MAP, 1.0, NORMAL, TANGENT, BINORMAL);
	} else {
		ROUGHNESS = roughness;
		METALLIC = metallic;
		metal = metallic;
	}
	SPECULAR = 0.5 * sky_share * mix(VIEWMODEL_ROOF_SPECULAR, 1.0, viewmodel_studio.a) * mix(0.1, 1.0, open_face);
	base_reflectance = 0.16 * SPECULAR * SPECULAR;
	vec3 own = vec3(0.0);
	if (viewmodel_key.w > 0.0) {
		own = viewmodel_key_light(n, VIEW, VIEW_MATRIX, ALBEDO, ROUGHNESS, metal, occlusion);
	}
	// The studio lights read the normal map at 45 %: its grain and the
	// micro-detail would break their highlights into sparkle.
	vec3 studio_n = normalize(mix(NORMAL, n, 0.45));
	own += studio_share
			* viewmodel_studio_light(studio_n, VIEW, VIEW_MATRIX, ALBEDO, ROUGHNESS, metal, occlusion);
	// Flats seen edge-on under the open sky (the charging handle and the
	// receiver's rear, right under an aimed eye) add the sheen and the
	// softbox up to a slab as pale as concrete: they roll off as one.
	float bright = dot(own, vec3(0.2126, 0.7152, 0.0722));
	float past = max(bright - OWN_KNEE, 0.0);
	own *= bright > OWN_KNEE ? (OWN_KNEE + past / (1.0 + past / OWN_ROLL)) / bright : 1.0;
	EMISSION = glow + own_lights * own;
}

// The renderer's own light with one change: the sun is a softbox to the
// weapon. A long, smooth, worn edge (the M4 receiver's top chamfer) mirrors a
// point sun along its whole length at many times white, a blown streak down
// the gun; Call of Duty's viewmodels show a bright, soft-ended sheen there.
// So a directional light's lobe is widened as an area light's is (Karis's
// roughness widening, energy kept), and every light's highlight rolls off
// past SPECULAR_KNEE toward SPECULAR_KNEE + SPECULAR_ROLL.
const float SUN_WIDTH = 0.12;
const float SPECULAR_KNEE = 0.2;
const float SPECULAR_ROLL = 0.22;

void light() {
	float nl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	if (nl > 0.0) {
		vec3 h = normalize(VIEW + LIGHT);
		float nv = max(dot(NORMAL, VIEW), 1e-3);
		float nh = clamp(dot(NORMAL, h), 0.0, 1.0);
		float lh = clamp(dot(LIGHT, h), 0.0, 1.0);
		vec3 radiance = LIGHT_COLOR * ATTENUATION / PI;
		DIFFUSE_LIGHT += radiance * nl;
		float a = max(ROUGHNESS * ROUGHNESS, 0.01);
		float wide = LIGHT_IS_DIRECTIONAL ? min(a + SUN_WIDTH, 1.0) : a;
		float a2 = wide * wide;
		float d = nh * nh * (a2 - 1.0) + 1.0;
		// GGX, normalised for the widened lobe, with Hammon's joint visibility.
		float ndf = a2 / (d * d);
		float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 1e-3);
		vec3 f0 = mix(vec3(base_reflectance), ALBEDO, METALLIC);
		vec3 fresnel = f0 + (vec3(clamp(50.0 * f0.g, METALLIC, 1.0)) - f0) * pow(1.0 - lh, 5.0);
		vec3 shine = radiance * nl * ndf * vis * fresnel * SPECULAR_AMOUNT;
		float l = dot(shine, vec3(0.2126, 0.7152, 0.0722));
		float over = max(l - SPECULAR_KNEE, 0.0);
		float rolled = SPECULAR_KNEE + over / (1.0 + over / SPECULAR_ROLL);
		SPECULAR_LIGHT += l > SPECULAR_KNEE ? shine * rolled / l : shine;
	}
}
