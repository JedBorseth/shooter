// The Testing Area's cast slabs (map_testing_area's `range_slab` look, built by
// tools/build_models.py). After Warehouse's slab (warehouse_floor.gdshader):
// world-space XZ mapping, saw-cut joints drawn every 4 m, and every slab its
// own pour, with its own tone, roughness, and patch of the detail and mask
// textures (shifted and turned a quarter turn at a time, the seams hidden in
// the joints), so the range never shows a repeat. A few slabs are newer patch
// pours ringed in dark sealant.
//
// Over that sit the range's painted masks (tools/range_floor_masks.py, read in
// world space over `layout_rect`): wind-blown sand drifted against the walls,
// cover and kit; dark grime packed into the corners where things meet the
// slab; the vehicle route's tyre tracks; spalled and broken slab (shaded and
// tilted pits, purely visual, so the collision stays flat); oil; damp round
// the drains and culvert. The vertex colour carries each slab's authored
// shade (tools/map_dressing.py ta_floor_shade) and roughness.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D detail_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D layout_a : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform sampler2D layout_b : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform sampler2D damage : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(0.47, 0.45, 0.42);
uniform float detail_size = 4.0;
uniform float mask_size = 16.0;
uniform vec2 joint_spacing = vec2(4.0, 4.0);
uniform vec2 joint_offset = vec2(0.0, 0.0);
uniform float joint_width = 0.012;
uniform float crack_strength = 0.45;
uniform float stain_strength = 0.5;
uniform float rough_min = 0.62;
uniform float rough_max = 0.92;
uniform float normal_strength = 0.6;
// How much of the detail texture's own colour (its stains) shows through.
uniform float detail_colour = 0.85;
uniform float slab_variation = 0.32;
uniform float patch_fraction = 0.16;
// The painted masks' world rectangle (x0, z0, width, depth).
uniform vec4 layout_rect = vec4(-32.0, -32.0, 64.0, 64.0);
// Wind-blown sand: its colour, and how thick it lies where the mask is full.
uniform vec3 sand_color : source_color = vec3(0.5, 0.44, 0.35);
uniform float sand_strength = 0.85;
uniform float grime_strength = 0.8;
uniform float damage_size = 2.5;
uniform float damage_depth = 0.04;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float joint_line(vec2 p, vec2 spacing, float width) {
	vec2 cell = (p - joint_offset) / spacing;
	vec2 d = abs(fract(cell + 0.5) - 0.5) * spacing;
	// At least a pixel and a half wide, fading with distance, so a far joint
	// is a soft line rather than a crawling one-pixel stair.
	vec2 fw = fwidth(p);
	vec2 half_w = max(vec2(width * 0.5), fw * 0.75);
	vec2 l = (1.0 - smoothstep(half_w, half_w + fw * 0.75 + 1e-4, d)) * min(vec2(1.0), width / (2.0 * half_w + 1e-5) + 0.25);
	return max(l.x, l.y);
}

// How deep the slab is broken at p (0 intact, 1 the spall's floor).
float broken(vec2 p, float mask) {
	float h = texture(damage, p / damage_size).r;
	return clamp((1.0 - h) * 2.2 - (1.0 - mask) * 1.7, 0.0, 1.0);
}

vec2 slab_turn(vec2 v, float turn) {
	return turn < 0.25 ? v : turn < 0.5 ? vec2(-v.y, v.x) : turn < 0.75 ? -v : vec2(v.y, -v.x);
}

vec2 slab_unturn(vec2 v, float turn) {
	return turn < 0.25 ? v : turn < 0.5 ? vec2(v.y, -v.x) : turn < 0.75 ? -v : vec2(-v.y, v.x);
}

void fragment() {
	vec2 p = world_pos.xz;
	vec2 luv = (p - layout_rect.xy) / layout_rect.zw;
	// r sand, g tyre tracks, b grime, a broken slab.
	vec4 la = texture(layout_a, luv);
	// r oil, b damp (g unused).
	vec4 lb = texture(layout_b, luv);

	// Broken slab: the damage tile's pits, shaded and tilted, without a
	// parallax march (it cost 0.1 ms on Medium for little at eye height).
	vec2 pp = p;
	float spall = la.a > 0.02 ? broken(p, la.a) : 0.0;

	vec2 cell = floor((pp - joint_offset) / joint_spacing);
	float h1 = hash12(cell + 17.0);
	float h2 = hash12(cell * 1.7 + 3.1);
	float h3 = hash12(cell * 2.3 + 9.4);
	vec2 shift = vec2(h1, h2) * 37.0;
	float is_patch = step(1.0 - patch_fraction, h3);
	vec2 suv = slab_turn(pp / detail_size, h2) + shift;
	vec2 gx = slab_turn(dFdx(p / detail_size), h2);
	vec2 gy = slab_turn(dFdy(p / detail_size), h2);
	vec3 det = textureGrad(detail_albedo, suv, gx, gy).rgb;
	vec3 nmap = textureGrad(detail_normal, suv, gx, gy).xyz;
	nmap.xy = slab_unturn(nmap.xy * 2.0 - 1.0, h2) * 0.5 + 0.5;
	float lum = dot(det, vec3(0.299, 0.587, 0.114));
	vec2 muv = slab_turn(pp / mask_size, h1) + shift * 0.37;
	vec2 mgx = slab_turn(dFdx(p / mask_size), h1);
	vec2 mgy = slab_turn(dFdy(p / mask_size), h1);
	vec4 m = textureGrad(masks, muv, mgx, mgy);
	float macro = texture(masks, p / (mask_size * 3.7) + vec2(0.31, 0.17)).b;
	float joint = joint_line(pp, joint_spacing, joint_width * (0.7 + 0.8 * h1));
	vec2 in_cell = abs(fract((pp - joint_offset) / joint_spacing) - 0.5) * joint_spacing;
	float rim = is_patch * (1.0 - smoothstep(0.02, 0.05, joint_spacing.x * 0.5 - max(in_cell.x, in_cell.y)));

	vec3 col = tint * mix(0.82, 1.18, clamp(lum * 2.0, 0.0, 1.0));
	col = mix(col, det * tint * 2.0, detail_colour);
	col *= COLOR.rgb;
	col *= 1.0 + (h1 - 0.5) * 2.0 * slab_variation;
	col *= mix(vec3(1.0), vec3(1.0, 0.985, 0.95), h2);
	// Each pour's cement and aggregate a little apart: some slabs greyer and
	// cooler, some warmer, a few with more of the scan's stains.
	col *= mix(vec3(0.92, 0.96, 1.0), vec3(1.06, 1.0, 0.9), h3);
	col = mix(col, col * vec3(1.08, 1.07, 1.05), is_patch);
	col *= mix(0.84, 1.12, m.b) * mix(0.86, 1.08, macro);
	col *= 1.0 - stain_strength * m.g * (1.0 - is_patch * 0.7);
	col *= 1.0 - crack_strength * m.r * (1.0 - is_patch);
	// Joints: dirt-filled and dark, paler sealant on a few slabs.
	vec3 joint_col = mix(col * 0.32, col * 0.62, step(0.8, h3));
	col = mix(col, joint_col, max(joint, rim));
	float wear = clamp(m.g * 0.9 + (1.0 - macro) * 0.35 + m.r * 0.5, 0.0, 1.0);
	float rough = mix(rough_min, rough_max, wear) + joint * 0.2;
	rough = mix(rough, rough * 0.8 + 0.05, is_patch) + (h3 - 0.5) * 0.1;
	rough *= COLOR.a;

	float edge = clamp(lum * 2.4 - 0.2, 0.0, 1.0);
	// Sand blown in and drifted against walls, cover and kit: pale, matte,
	// thinning into the slab's grain at its edge.
	float sand = smoothstep(0.05, 0.95, la.r * (0.8 + 0.4 * (1.0 - edge)) + (macro - 0.5) * 0.2) * sand_strength;
	vec3 sand_col = sand_color * mix(0.86, 1.08, lum * 1.6);
	col = mix(col, sand_col, sand);
	rough = mix(rough, 0.95, sand);
	nmap = mix(nmap, vec3(0.5, 0.5, 1.0), sand * 0.7);
	// Grime packed where things meet the slab: brown-grey, matte.
	float grime = smoothstep(0.0, 1.0, la.b * (0.6 + 0.8 * edge)) * grime_strength;
	col = mix(col, col * vec3(0.5, 0.47, 0.42), grime);
	rough = mix(rough, 0.9, grime);
	// Tyre tracks: rubber in the lines, the slab worn smoother between. The
	// mask is 12 px a metre; read across its narrow middle, so each track is a
	// hard-edged band about a tyre wide (a wide soft ramp read as a blurred
	// shadow), broken up where the rubber has worn off.
	float tyre = smoothstep(0.5, 0.62, la.g) * mix(0.3, 1.0, m.b);
	col *= 1.0 - 0.12 * tyre;
	// Polished only along the tracks themselves: a smoother band as wide as
	// the mask's soft ramp caught the sun at a low angle as broad dark and
	// pale smears across the slabs (steel_plates).
	rough = mix(rough, rough * 0.85, smoothstep(0.4, 0.62, la.g));
	// Damp round the drains and the culvert: darker and a little smoother.
	col *= 1.0 - 0.3 * lb.b;
	rough = mix(rough, rough * 0.6, lb.b);
	float inside = smoothstep(0.02, 0.15, spall);
	if (inside > 0.0) {
		float aggregate = texture(damage, pp / damage_size).g;
		// Fresh fracture: the aggregate shows, a shade off the weathered face.
		vec3 pit = col * mix(0.86, 1.14, aggregate) * vec3(1.0, 0.97, 0.93);
		pit = mix(pit, sand_col * 0.85, sand * 0.6);
		col = mix(col, pit * (1.0 - 0.18 * spall), inside);
		rough = mix(rough, 0.93, inside);
	}

	// Oil: near black and glossy at its heart, a brown fringe.
	float oil = smoothstep(0.15, 0.5, lb.r + (edge - 0.5) * 0.25);
	col = mix(col, col * vec3(0.34, 0.3, 0.26), smoothstep(0.12, 0.32, lb.r) * 0.3);
	col = mix(col, vec3(0.02, 0.018, 0.015), oil * 0.6);
	rough = mix(rough, 0.32, oil);

	ALBEDO = col;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	SPECULAR = 0.5;

	// The scan's normal map in world space (the slabs carry no UVs, so their
	// mesh tangents are meaningless): image right is +x, image up is -z.
	// Normal maps are stored two-channel: rebuild z from x and y.
	vec3 nt = vec3(nmap.xy * 2.0 - 1.0, 0.0);
	nt.z = sqrt(max(1.0 - dot(nt.xy, nt.xy), 0.0));
	nt.xy *= normal_strength * (1.0 - 0.6 * inside);
	vec3 nw = normalize(vec3(nt.x, nt.z, -nt.y));
	if (inside > 0.0) {
		float e = damage_size / 512.0 * 1.5;
		float dx = broken(pp + vec2(e, 0.0), la.a) - broken(pp - vec2(e, 0.0), la.a);
		float dz = broken(pp + vec2(0.0, e), la.a) - broken(pp - vec2(0.0, e), la.a);
		vec2 slope = vec2(dx, dz) * damage_depth / (2.0 * e);
		nw = normalize(mix(nw, normalize(vec3(slope.x, 1.0, slope.y)), inside));
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
}
