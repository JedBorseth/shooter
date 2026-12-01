// One material for a whole character kit (soldier, first-person arms, or
// zombies), so every character of a team draws in one call per mesh.
//
// tools/build_character_assets.py bakes each kit into one texture atlas:
// albedo, a tangent-space normal map, and ORM (occlusion, roughness,
// metallic). Each vertex also carries its palette role and its part group
// (UV2 = (role + 0.5) / 16, (group + 0.5) / 16).
//
// - Tinted roles (cloth, gear, gloves, boots) store only shading detail in the
//   albedo, centred on 0.5; the team's palette colour gives the hue and value.
//   Other roles (skin, eyes, lenses, hardware) use the albedo as it is.
// - Roles in `hidden_roles` and part groups in the per-character `hidden_parts`
//   collapse to a point, shadows included: a zombie's lost helmet, or the
//   heads and kit a soldier is not wearing.
// - Per character (`variant`): skin tone, wear, and for zombies how filthy
//   their clothes are (zombie clothes are darkened and dirtied, mud up the
//   legs, and their skin drained to a lifted, sallow pallor).
// - Zombies draw with a two-sided copy compiled with TWO_SIDED
//   (rust/game/src/character/palette.rs: `zombie_shader`): their torn,
//   open necklines and hems show the garment's dark inside instead of a hole.
// - The first-person arms draw with a copy compiled with VIEWMODEL_KEY
//   (rust/game/src/viewmodel.rs: `first_person_shader`), which adds the
//   first-person key light the weapon gets; every other character compiles
//   without it and pays nothing.
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/viewmodel_projection.gdshaderinc"
#ifdef VIEWMODEL_KEY
#include "res://shaders/viewmodel_key.gdshaderinc"
#endif

const int ROLE_COUNT = 16;
const int SKIN = 0;
const int UNIFORM = 1;
const int PANTS = 3;
const int VISOR = 7;
const int VEST = 8;
const int EYES = 11;
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);
// Ground-in dirt on zombies' clothes (linear albedo).
const vec3 DIRT = vec3(0.13, 0.105, 0.075);

uniform vec4 palette[16] : source_color;
// Bit i set: role i is coloured by the palette (its albedo is detail only).
uniform int tinted_roles = 0;
// Bit i set: role i is not drawn.
uniform int hidden_roles = 0;
// Bit i set: role i glows a little in its own colour (team accents).
uniform int emissive_roles = 0;
uniform float emission_energy = 0.35;
// Bit i set: role i is bare skin (tone varies per character).
uniform int skin_roles = 1;
uniform bool viewmodel = false;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_texture : hint_default_white, filter_linear_mipmap_anisotropic;
uniform float normal_strength = 1.0;
// How much each character's skin tone wanders from the texture's.
uniform float skin_variation = 0.18;
// A faint rim in the team colour so silhouettes hold in the dark.
uniform vec3 rim_colour : source_color = vec3(0.0);
uniform float rim_energy = 0.0;
// How much grazing-light sheen tinted cloth and gear get (Godot's RIM).
uniform float cloth_sheen = 0.0;
// Skin micro-detail (tools/build_skin_detail.py): a tiling map of pores and
// fine creases (normal X and Y in red and green, cavity in blue) laid over
// bare skin, so close up a face breaks its highlight instead of reading as
// wax. `skin_detail_scale` is tiles per atlas unit: the soldier atlas packs
// skin at about 3 m per unit, so 30 tiles lay each 5 cm tile over 10 cm of
// skin: pores and creases twice life size, coarse enough to break the
// highlight at a metre, where life-size pores are below a pixel and mip
// away. 0 turns it off. Mipmaps fade it out with distance.
uniform sampler2D skin_detail : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float skin_detail_scale = 0.0;
uniform float skin_detail_strength = 1.2;
// 1 for zombies: sickly skin, grime, and blood.
uniform float zombie = 0.0;
// A zombie's eyeballs burn this colour (the glow cards on them carry the
// bloom; rust/game/src/character/rig.rs add_zombie_eyes).
uniform vec3 zombie_eye_glow : source_color = vec3(1.0, 0.62, 0.15);
uniform float zombie_eye_energy = 3.0;
// Zombies' night fill: the sky light the map's light probes give a moving
// body too little of. Under the Warehouse's roof the probes lit a zombie
// six to nine times darker than the baked floor it stood on (the same
// albedo), so in shade it drew as a black cut-out. This adds the missing
// skylight in the moon's colour, strongest on surfaces facing up, kept out
// of creases by the baked occlusion. Unlit, so it costs a few instructions
// on zombie pixels only; 0 (soldiers) skips it.
uniform vec3 night_fill : source_color = vec3(0.0);
uniform float night_fill_energy = 0.0;

// Per character, so a crowd does not look cloned.
instance uniform float variant = 0.0;
// A zombie's burning eyes (0 once it is dead: rust/game/src/zombie.rs).
instance uniform float eye_glow = 1.0;
// Bit g set: part group g is not drawn (heads, masks, and kit variants).
instance uniform int hidden_parts = 0;
// The skin tone that goes with this soldier's head shape (palette.rs
// HEAD_TONES), multiplied into the atlas's light skin.
instance uniform vec3 skin_tone = vec3(1.0);
// This soldier's hair and stubble colour (linear; palette.rs HAIR_COLOURS).
// The atlas's ORM blue channel holds how much of a skin texel is hair.
instance uniform vec3 hair_colour = vec3(0.0137, 0.0077, 0.0042);
// Wound marks (rust/game/src/character/wounds.rs): where this character was
// hit lately, in the mesh's space, and how strong the mark is now (w).
instance uniform vec4 wound_0 = vec4(0.0);
instance uniform vec4 wound_1 = vec4(0.0);
instance uniform vec4 wound_2 = vec4(0.0);
instance uniform vec4 wound_3 = vec4(0.0);
// How far a mark spreads round a hit (m).
const float WOUND_RADIUS = 0.08;

varying flat int role;
varying float wounded;
// Height above the feet in the mesh's space (zombies' mud).
varying float height;

float wound_at(vec3 p, vec4 w) {
	return w.w * (1.0 - smoothstep(WOUND_RADIUS * 0.3, WOUND_RADIUS, distance(p, w.xyz)));
}

void vertex() {
	role = clamp(int(UV2.x * 16.0), 0, ROLE_COUNT - 1);
	int group = clamp(int(UV2.y * 16.0), 0, 15);
	if (((hidden_roles >> role) & 1) != 0 || ((hidden_parts >> group) & 1) != 0) {
		VERTEX = vec3(0.0);
	}
	height = VERTEX.y;
	wounded = max(max(wound_at(VERTEX, wound_0), wound_at(VERTEX, wound_1)),
		max(wound_at(VERTEX, wound_2), wound_at(VERTEX, wound_3)));
	// Writing POSITION anywhere makes Godot use it everywhere, so both branches set it.
	if (viewmodel) {
		POSITION = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, VERTEX);
	} else {
		POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	}
}

// A zombie's clothes in their own colour: the body's garments turned round
// the hue wheel, saturated, and darkened per zombie, so a horde of five bodies
// reads as many people (Black Ops III draws each zombie from swapped heads,
// torsos, and legs in several colourways).
vec3 recolour(vec3 c, float seed) {
	float angle = (fract(seed * 0.377) - 0.5) * 2.6;
	float sat = 0.65 + 0.7 * fract(seed * 0.611);
	float val = 0.7 + 0.45 * fract(seed * 0.239);
	// Rotate in YIQ.
	float y = dot(c, vec3(0.299, 0.587, 0.114));
	float i = dot(c, vec3(0.596, -0.274, -0.322));
	float q = dot(c, vec3(0.211, -0.523, 0.312));
	float ca = cos(angle);
	float sa = sin(angle);
	vec2 iq = vec2(i * ca - q * sa, i * sa + q * ca) * sat;
	vec3 rgb = vec3(
		y + 0.956 * iq.x + 0.621 * iq.y,
		y - 0.272 * iq.x - 0.647 * iq.y,
		y - 1.106 * iq.x + 1.703 * iq.y);
	return max(rgb, vec3(0.0)) * val;
}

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
	vec3 tex = texture(albedo_texture, UV).rgb;
	vec3 orm = texture(orm_texture, UV).rgb;
	vec3 base;
	if (((tinted_roles >> role) & 1) != 0) {
		// Detail centred on 0.5 times the team colour, a little faded or darkened
		// per character so a squad's kit is not uniform.
		float wear = noise(UV * 24.0 + variant * 5.3);
		base = palette[role].rgb * tex * 2.0 * (0.92 + 0.16 * wear);
	} else {
		base = tex;
	}
	float rough = orm.g;
	float metal = orm.b;
	vec3 nm = texture(normal_texture, UV).rgb;
	bool skin = ((skin_roles >> role) & 1) != 0;
	float wet = 0.0;
	if (skin) {
		// Per character: darker or lighter, warmer or cooler.
		float tone = fract(variant * 0.618) * 2.0 - 1.0;
		float warm = fract(variant * 0.377) * 2.0 - 1.0;
		base *= skin_tone * (1.0 + tone * skin_variation);
		base *= vec3(1.0 + warm * 0.04, 1.0, 1.0 - warm * 0.05);
		// Hair and stubble in this soldier's colour, keeping the baked
		// strands' light and dark; a little more or less beard per soldier.
		float hair = clamp(orm.b * (0.8 + 0.4 * fract(variant * 1.731)), 0.0, 1.0);
		float strand = clamp(dot(tex, vec3(0.2126, 0.7152, 0.0722)) / 0.0085, 0.5, 1.6);
		base = mix(base, hair_colour * strand, hair);
		metal = 0.0;
		if (skin_detail_scale > 0.0) {
			vec3 d = texture(skin_detail, UV * skin_detail_scale).rgb;
			vec3 n = nm * 2.0 - 1.0;
			n.xy += (d.rg * 2.0 - 1.0) * skin_detail_strength * (1.0 - hair);
			nm = normalize(n) * 0.5 + 0.5;
			base *= mix(1.0, d.b, 0.3);
			rough = clamp(rough + (1.0 - d.b) * 0.2, 0.0, 1.0);
		}
		if (zombie > 0.0) {
			// The dead skin, veins, livor, and bruising are painted into each
			// zombie body's atlas (add_decay in tools/blender_characters.py);
			// this only tints each zombie a little greener or more purple and
			// blotches it, keeping the painted values (an earlier pallor here
			// pressed every skin value together and flattened the rot).
			float rot = noise(UV * 40.0 + variant * 2.1);
			vec3 sick = mix(vec3(0.9, 1.0, 0.86), vec3(1.0, 0.88, 0.96), fract(variant * 0.813));
			base *= sick * (0.8 + 0.2 * (1.0 - rot));
			// Drained of blood: a third of the way to a grey-green of the
			// same value, so warm firelight does not read as living skin
			// (blood and the mouth keep their red).
			float red = clamp((base.r - max(base.g, base.b)) / max(base.r, 1e-3), 0.0, 1.0);
			float l = dot(base, LUMA);
			base = mix(base, l * vec3(0.86, 1.0, 0.84), 0.35 * (1.0 - smoothstep(0.3, 0.6, red)));
			// Dead skin is dry and dull, not oily: rougher everywhere but
			// where the bake left it wet (blood, the mouth).
			rough = mix(rough, 0.78, smoothstep(0.35, 0.6, rough) * 0.7);
			// Fresh blood and torn flesh are wet: the gore and the bleeding
			// wound cores are baked smooth and red, and here go glossy, so
			// they catch the fires and the moon in a sharp highlight instead
			// of reading as dark paint (dried blood and bone stay dull).
			float bloody = clamp((base.r - max(base.g, base.b)) / max(base.r, 1e-3), 0.0, 1.0);
			wet = smoothstep(0.3, 0.16, rough) * smoothstep(0.25, 0.55, bloody);
			rough = mix(rough, 0.07, wet);
		}
	} else if (zombie > 0.0 && role != EYES) {
		// Each zombie's garments in their own colour (shirt and trousers
		// apart), then filthy: bright fabric is pressed down toward a worn
		// value (a white shirt reads soiled grey, not lit), then dirt is
		// worked in, heaviest as mud up the legs. How filthy varies per
		// zombie.
		// Blood, rot, and scorch keep their colour: only the cloth turns, and
		// a hi-vis vest stays hi-vis.
		if (role == UNIFORM || role == PANTS) {
			float redness = clamp((base.r - max(base.g, base.b)) / max(base.r, 1e-3), 0.0, 1.0);
			base = mix(recolour(base, variant + (role == PANTS ? 3.1 : 0.0)), base, smoothstep(0.35, 0.7, redness));
		}
		float l = max(dot(base, LUMA), 1e-3);
		float filthy = 0.6 + 0.6 * fract(variant * 0.531);
		if (role == VEST) {
			// The vest's grime and scorch are baked; it stays bright enough
			// to read as hi-vis across the room.
			base = mix(base, DIRT * (0.6 + 0.8 * l), 0.15 * filthy * noise(UV * 7.0 + variant * 3.7));
		} else {
			base *= 1.0 / (1.0 + 3.0 * l);
			float dirt = (0.25 + 0.35 * noise(UV * 7.0 + variant * 3.7)) * filthy;
			dirt += (1.0 - smoothstep(0.08, 0.6, height)) * 0.5 * filthy;
			base = mix(base, DIRT * (0.6 + 0.8 * l), clamp(dirt, 0.0, 0.85));
		}
	}
	if (zombie > 0.0) {
		// Wounds, blood, rips, and grime are painted into each zombie body's
		// atlas (add_decay in tools/blender_characters.py); this only makes
		// two zombies in the same body a little more or less filthy.
		base *= 0.9 + 0.1 * noise(UV * 9.0 + variant);
	}
	if (wounded > 0.0) {
		// A wound: dark blood soaked into cloth or welling on skin, ragged at
		// the edge, wet near the middle.
		float edge = noise(UV * 900.0) * 0.5 + noise(UV * 260.0) * 0.5;
		float mark = smoothstep(0.08, 0.4, wounded + (edge - 0.5) * 0.35);
		base = mix(base, vec3(0.07, 0.004, 0.003), mark * 0.95);
		rough = mix(rough, 0.3, smoothstep(0.5, 0.9, wounded) * mark);
	}
	ALBEDO = base;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.6;
	ROUGHNESS = rough;
	METALLIC = metal;
	// Skin reflects about 2.8% head-on (F0 0.028), a little less than 4%.
	// Woven cotton-nylon (the shirt and trousers) reflects less head-on than
	// coated gear and spreads it wider: at 4% and the baked roughness the tan
	// cloth read as satin in the sun.
	bool woven = role == UNIFORM || role == PANTS;
	SPECULAR = role == EYES || role == VISOR ? 0.6 : (skin ? mix(0.35, 0.6, wet) : (woven ? 0.22 : 0.4));
	if (woven) {
		ROUGHNESS = min(rough + 0.06, 1.0);
	}
	if (((tinted_roles >> role) & 1) != 0) {
		// Cloth sheen: woven fibres scatter light at grazing angles, so cloth
		// lit from the side or behind keeps a soft edge instead of going flat
		// (strongest on the dark team, whose form otherwise crushes).
		RIM = cloth_sheen;
		RIM_TINT = 0.6;
	}
	NORMAL_MAP = nm;
	NORMAL_MAP_DEPTH = normal_strength;
	vec3 glow = vec3(0.0);
	if (((emissive_roles >> role) & 1) != 0) {
		glow = palette[role].rgb * emission_energy;
	}
	if (zombie > 0.0 && role == EYES) {
		// Burning eyes: a hot iris in a dark, bloodshot ball.
		float iris = smoothstep(0.25, 0.05, dot(tex, LUMA));
		ALBEDO = base * 0.15;
		glow += zombie_eye_glow * zombie_eye_energy * (0.35 + 0.65 * iris) * eye_glow;
	}
	if (night_fill_energy > 0.0 && role != EYES) {
		float up = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y;
		// Half on skin: the drained skin is pale, and at the cloth's share
		// faces and hands read chalky, as if they glowed.
		float share = skin ? 0.5 : 1.0;
		glow += ALBEDO * night_fill * night_fill_energy * share * (0.55 + 0.45 * clamp(up * 0.5 + 0.5, 0.0, 1.0)) * orm.r;
	}
	if (rim_energy > 0.0) {
		float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 6.0);
		glow += rim_colour * rim * rim_energy;
	}
#ifdef VIEWMODEL_KEY
	vec3 n = viewmodel_key_normal(NORMAL_MAP, normal_strength, NORMAL, TANGENT, BINORMAL);
	glow += viewmodel_key_light(n, VIEW, VIEW_MATRIX, base, rough, metal, orm.r);
#endif
#ifdef TWO_SIDED
	if (!FRONT_FACING) {
		// The inside of a garment, seen through a torn neckline, a cuff, or a
		// hem: a shadowed lining rather than a hole to the far side. Near
		// black (0.12), every rip seen from above (the mezzanine, the
		// catwalk) broke the cloth into confetti: the garment's colour
		// against black holes.
		ALBEDO *= 0.4;
		AO = 0.4;
		ROUGHNESS = 1.0;
		glow = vec3(0.0);
	}
#endif
	EMISSION = glow;
}
