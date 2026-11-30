// Warehouse's carton and sheet stacks, and their pallets, worn per stack.
//
// The photo pass's ~90 stacks shared one clean kraft texture and one label,
// so every stack in the racks looked freshly delivered and identical. This
// keeps each material's own texture and wears it per stack, from a hash of
// the stack's position (NODE_POSITION_WORLD), so no two read alike, at the
// cost of one noise fetch and a little arithmetic:
//
// - its own shade and age: a little lighter or darker, some sun-bleached
//   toward grey;
// - dust and ash settled on every upward face, mottled;
// - soot from the fires, heavier the higher it stood (the smoke banked
//   under the roof);
// - on some stacks, water drawn up from the floor: a darker, damp band at
//   the foot with a brown tide line at its top, on the sides only;
// - grime blotches.
//
// Labels (is_label) pick one of the four labels in label_atlas_albedo.png
// (tools/warehouse_carton_labels.py), yellow with age, and on some stacks
// the label is gone.
shader_type spatial;
// Two-sided like the photo pass's own materials: some of the stacks' faces
// are wound inward.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_normal = false;
uniform float normal_strength = 1.0;
uniform vec3 tint : source_color = vec3(1.0);
uniform float roughness = 0.9;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
// 0 for board and wood; 1 for the freight labels (an atlas of 2 x 2).
uniform bool is_label = false;
// How much of the wear this material takes (pallet wood a little less).
uniform float wear = 1.0;
// Share of stacks with no label left.
uniform float label_gone = 0.18;
// Share of stacks the floor water reached.
uniform float damp_share = 0.45;

varying vec3 world_pos;
varying vec3 world_normal;

float hash(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 node = floor(NODE_POSITION_WORLD * 4.0) / 4.0;
	float h1 = hash(node);
	float h2 = hash(node + vec3(3.1, 7.7, 1.3));
	float h3 = hash(node + vec3(9.2, 1.4, 5.5));
	// One noise fetch serves every term (the texture is grey; the terms
	// read it at different thresholds).
	float n = texture(noise_tex, world_pos.xz * 0.37 + world_pos.y * 0.21 + h1).r;

	vec4 base;
	if (is_label) {
		// Pick a tile; wrap the label's UVs within it with the original
		// derivatives, so the wrap leaves no mip seam.
		float tile = floor(h2 * 4.0);
		vec2 offset = vec2(mod(tile, 2.0), floor(tile / 2.0)) * 0.5;
		base = textureGrad(albedo_tex, fract(UV) * 0.5 + offset, dFdx(UV) * 0.5, dFdy(UV) * 0.5);
		if (h3 < label_gone || base.a < 0.5) {
			discard;
		}
		base.rgb *= mix(vec3(1.0), vec3(0.93, 0.85, 0.68), h1 * 0.8);
	} else {
		base = texture(albedo_tex, UV);
	}
	vec3 col = base.rgb * tint;

	// Its own shade and age.
	// (Bleaching stays a hint: greyed kraft reads pale lilac under the moon.)
	col *= mix(0.74, 0.98, h1);
	float grey = dot(col, vec3(0.3, 0.59, 0.11));
	col = mix(col, vec3(grey), h2 * 0.12 * wear);

	// Grime blotches.
	col *= 1.0 - wear * 0.22 * smoothstep(0.45, 0.8, fract(n * 3.7));

	// Water drawn up from the floor (sides only, on some stacks).
	vec3 wn = FRONT_FACING ? world_normal : -world_normal;
	float side = 1.0 - smoothstep(0.5, 0.8, abs(wn.y));
	if (h3 > 1.0 - damp_share) {
		float line = 0.12 + 0.35 * h1 + 0.07 * (n - 0.5);
		float above = world_pos.y - line;
		float damp = (1.0 - smoothstep(-0.02, 0.0, above)) * side * wear;
		float tide = (1.0 - smoothstep(0.0, 0.025, abs(above))) * side * wear;
		col *= 1.0 - 0.28 * damp;
		col = mix(col, col * vec3(0.62, 0.5, 0.36), tide * 0.8);
	}

	// Soot, heavier higher up (smoke banked under the roof).
	float soot = smoothstep(0.6, 5.0, world_pos.y) * (0.35 + 0.65 * h2) * (0.6 + 0.6 * n) * wear;
	col *= 1.0 - 0.55 * clamp(soot, 0.0, 1.0);

	// Dust and ash on upward faces.
	float up = smoothstep(0.55, 0.9, wn.y);
	// Patchy, so the board shows through; an even grey wash read lilac
	// under the moon.
	float dust = up * smoothstep(0.35, 0.75, n) * (0.15 + 0.25 * h3) * wear;
	col = mix(col, vec3(0.17, 0.15, 0.12), dust);

	ALBEDO = col;
	ROUGHNESS = mix(roughness, 1.0, dust);
	if (use_normal) {
		NORMAL_MAP = texture(normal_tex, UV).xyz;
		NORMAL_MAP_DEPTH = normal_strength;
	}
}
