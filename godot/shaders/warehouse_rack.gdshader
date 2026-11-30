// Warehouse's orange pallet racks (assets/props/warehouse_photo/pallet_rack_orange.gltf),
// over their baked wear, with every load on every rack different.
//
// tools/warehouse_machines.py bakes the whole rack, its loads included, into
// one atlas, so all twelve rack runs carried the same loads at the same
// heights with the same label in the same place. It also tags each load's
// parts in the vertex colour (COLOR_0): R the part (pallet 0.2, sheet stack
// 0.4, strap 0.5, cap board 0.6, label 0.8; 1 the rack itself), G the load's
// number on its rack, B the vertex's height above the pallet's deck in
// metres. From a hash of the load's number and the rack's position, each
// load here gets:
//
// - its own height: the stack, its cap, straps and label squashed down toward
//   the deck (the stack is a box, so it stays a clean stack of board);
// - its own board: kraft a little lighter or darker, some sheet stacks grey
//   chipboard, a few caps white-lined;
// - white straps on some, black on others;
// - the label yellowed, or gone (torn off, leaving the board);
// - on some, a damp band at the foot of the stack where the water from the
//   fire hoses wicked up, with a tide line;
// - soot heavier the higher the load stands.
//
// Everything but the damp band is decided per vertex (flat varyings), so the
// fragment adds one multiply and a mix over the bake: no textures beyond it.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
// Share of labels gone.
uniform float label_gone = 0.35;
// Shortest stack, as a share of its baked height.
uniform float min_height = 0.45;

// The load's colour over the bake: rgb multiplies it, a mixes toward `paint`.
varying flat vec4 shade;
varying flat vec3 paint;
// x: the damp line's height (0: dry), y: the vertex's height above the deck.
varying vec2 damp;

vec4 hash4(vec3 p) {
	vec4 p4 = fract(vec4(p.xyzx) * vec4(0.1031, 0.1030, 0.0973, 0.1099));
	p4 += dot(p4, p4.wzxy + 33.33);
	return fract((p4.xxyz + p4.yzzw) * p4.zywx);
}

void vertex() {
	float part = COLOR.r;
	float lift = COLOR.b;
	shade = vec4(1.0, 1.0, 1.0, 0.0);
	paint = vec3(0.0);
	damp = vec2(0.0, lift);
	if (part < 0.9) {
		vec4 h = hash4(floor(NODE_POSITION_WORLD * 2.0) * 0.5 + vec3(COLOR.g * 97.0, 0.0, COLOR.g * 31.0));
		if (part > 0.3) {
			// Squash everything above the deck: 1 keeps the baked height.
			float keep = h.x > 0.7 ? 1.0 : mix(min_height, 1.0, h.x);
			VERTEX.y -= lift * (1.0 - keep);
			lift *= keep;
			damp.y = lift;
		}
		float is_sheet = 1.0 - step(0.05, abs(part - 0.4));
		float is_strap = 1.0 - step(0.05, abs(part - 0.5));
		float is_cap = 1.0 - step(0.05, abs(part - 0.6));
		float is_label = 1.0 - step(0.05, abs(part - 0.8));
		if (is_sheet + is_cap > 0.5) {
			// The board: its own shade; grey chipboard on some (kept warm: a
			// neutral grey reads lilac under the moon), a white-lined cap on a few.
			shade.rgb = vec3(mix(0.78, 1.12, h.y));
			shade.rgb = mix(shade.rgb, vec3(0.9, 0.78, 0.64), step(0.82, h.z) * 0.8);
			shade.rgb = mix(shade.rgb, vec3(1.35, 1.22, 1.05), step(0.93, h.z) * is_cap * 0.7);
		}
		if (is_strap > 0.5 && h.w > 0.55) {
			shade = vec4(1.0, 1.0, 1.0, 1.0);
			paint = vec3(0.42, 0.41, 0.38);
		}
		if (is_label > 0.5) {
			if (h.w < label_gone) {
				// Torn off: the board under it.
				shade = vec4(1.0, 1.0, 1.0, 1.0);
				paint = vec3(0.27, 0.19, 0.115) * mix(0.8, 1.15, h.y);
			} else {
				shade.rgb = mix(vec3(1.0), vec3(0.88, 0.78, 0.6), h.z);
			}
		}
		if (is_sheet > 0.5 && h.w > 0.6) {
			damp.x = 0.06 + 0.22 * h.x;
		}
		// Soot heavier the higher the load stands, unevenly.
		float y = (MODEL_MATRIX * vec4(VERTEX, 1.0)).y;
		shade.rgb *= 1.0 - 0.35 * smoothstep(1.0, 4.0, y) * (0.3 + 0.7 * h.z);
	}
}

void fragment() {
	vec3 col = texture(albedo_tex, UV).rgb;
	vec3 orm = texture(orm_tex, UV).rgb;
	float rough = orm.g;
	col = mix(col, paint, shade.a) * shade.rgb;
	if (damp.x > 0.0) {
		// Water wicked up the stack's foot: darker, a tide line at its top.
		float wet = 1.0 - smoothstep(damp.x - 0.015, damp.x, damp.y);
		float tide = 1.0 - smoothstep(0.0, 0.02, abs(damp.y - damp.x));
		col *= 1.0 - 0.3 * wet;
		col = mix(col, col * vec3(0.6, 0.48, 0.34), tide * 0.7);
		rough = mix(rough, 0.7, wet);
	}
	ALBEDO = col;
	AO = orm.r;
	ROUGHNESS = rough;
	METALLIC = orm.b;
	NORMAL_MAP = texture(normal_tex, UV).xyz;
}
