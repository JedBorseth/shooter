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
const float DETAIL_METAL = 1.0;
const float DETAIL_DIELECTRIC = 0.5;
// How much of the detail's roughness offset applies: the studio highlights
// (viewmodel_key.gdshaderinc) turn a full offset into sparkle.
const float DETAIL_ROUGH = 0.5;
// How much the roughness detail lightens or darkens the colour.
const float DETAIL_TONE = 0.8;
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
// How much of the weapon's own lights (the key and the studio specular,
// viewmodel_key.gdshaderinc) the surface takes. The first-person view's fired
// cases take none (`casing_mesh` in rust/game/src/viewmodel.rs).
uniform float own_lights : hint_range(0.0, 1.0) = 1.0;
uniform vec4 emission : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_energy = 1.0;
// Models coloured by their vertices (Blender gear, such as the charge).
uniform bool use_vertex_color = false;
uniform bool vertex_color_srgb = false;

// The front sight folded down under an optic (`WeaponView.front_sight`): what
// lies ahead of x stands no higher than y.
uniform vec2 front_sight = vec2(-1000.0, 1000.0);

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
		METALLIC *= viewmodel_studio.a;
		n = viewmodel_key_normal(NORMAL_MAP, 1.0, NORMAL, TANGENT, BINORMAL);
	} else {
		ROUGHNESS = roughness;
		METALLIC = metallic;
		metal = metallic;
	}
	SPECULAR = 0.5 * sky_share * mix(VIEWMODEL_ROOF_SPECULAR, 1.0, viewmodel_studio.a) * mix(0.1, 1.0, open_face);
	EMISSION = glow;
	if (viewmodel_key.w > 0.0 && own_lights > 0.0) {
		EMISSION += own_lights * viewmodel_key_light(n, VIEW, VIEW_MATRIX, ALBEDO, ROUGHNESS, metal, occlusion);
	}
	// The studio lights read the normal map at 60 %: its grain and the
	// micro-detail would break their highlights into sparkle.
	vec3 studio_n = normalize(mix(NORMAL, n, 0.6));
	EMISSION += own_lights * studio_share
			* viewmodel_studio_light(studio_n, VIEW, VIEW_MATRIX, ALBEDO, ROUGHNESS, metal, occlusion);
}
