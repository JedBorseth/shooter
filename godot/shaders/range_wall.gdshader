// The Testing Area's perimeter wall panels (map_testing_area's `range_panel`
// look), after Warehouse's tilt-up panels (warehouse_tiltup.gdshader) without
// their damage pass. World-space mapping along whichever horizontal axis the
// wall runs. Every 4 m panel between the cast posts is its own casting: its
// own tone and patch of the concrete scan and of the stain mask, so no two
// neighbours match. On it: a grid of lifting-insert pockets, some weeping
// rust; rain streaks running down from the coping, thick on some panels and
// absent on others; grime splashed up the foot, a damp band with a pale salt
// line above it, and sand banked against it where the floor's masks drift it
// (tools/range_floor_masks.py). On the impact wall behind the targets (the
// east wall's inner face, `impact_rect`), the face is pocked by rounds that
// missed, densest round the target and steel heights, each strike a dark
// pit in a pale ring of fresh fracture, under a grey haze of lead and dust.
// The vertex colour carries each panel's authored shade and roughness
// (tools/map_dressing.py).
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D detail_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D layout_a : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform sampler2D layout_b : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(0.8, 0.79, 0.75);
uniform float detail_size = 4.6;
// How much of the scan's own colour (its form stains) shows through.
uniform float detail_colour = 0.8;
uniform float mask_size = 7.0;
uniform float panel_width = 4.0;
uniform float panel_offset = -32.0;
uniform float panel_variation = 0.08;
// Lifting inserts: columns as fractions of the panel, first row and spacing.
uniform vec3 insert_columns = vec3(0.2, 0.5, 0.8);
uniform float insert_row0 = 1.25;
uniform float insert_row_step = 1.5;
uniform vec2 insert_size = vec2(0.045, 0.045);
// The panels' top, under the coping; rain streaks run down from it.
uniform float top_line = 5.85;
uniform float grime_height = 0.6;
uniform float rough = 0.86;
uniform float normal_strength = 0.6;
uniform vec4 layout_rect = vec4(-32.0, -32.0, 64.0, 64.0);
// The impact wall: x along it from, x to, y from, y to; and which face (the
// wall's inner face's normal along x).
uniform vec4 impact_rect = vec4(2.5, 27.5, 0.15, 3.0);
uniform float impact_face_x = 31.9;
// Where the targets stand along it (z), and the height rounds centre on.
uniform vec4 impact_aims_a = vec4(4.6, 8.0, 15.0, 17.6);
uniform vec4 impact_aims_b = vec4(20.2, 22.8, 25.4, 6.4);
uniform float impact_height = 1.4;

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float box_mask(vec2 d, vec2 half_size, vec2 aa) {
	vec2 m = 1.0 - smoothstep(half_size, half_size + aa, abs(d));
	return m.x * m.y;
}

// How thick the strikes lie at a spot on the impact wall (0..1).
float strike_density(float z, float y) {
	float d = 0.0;
	for (int i = 0; i < 4; i++) {
		d = max(d, exp(-pow((z - impact_aims_a[i]) / 0.9, 2.0)));
		d = max(d, exp(-pow((z - impact_aims_b[i]) / 0.9, 2.0)));
	}
	d *= exp(-pow((y - impact_height) / 0.75, 2.0));
	// A scatter of misses everywhere on the wall.
	return clamp(d + 0.12, 0.0, 1.0);
}

void fragment() {
	vec3 n = abs(world_normal);
	bool along_z = n.x > n.z;
	float u = along_z ? world_pos.z : world_pos.x;
	float face = (along_z ? 1.0 : 0.0) * 2.0 + (dot(world_normal, vec3(1.0, 0.0, 1.0)) > 0.0 ? 1.0 : 0.0);
	vec2 p = vec2(u, world_pos.y);

	float pu = (u - panel_offset) / panel_width;
	float panel = floor(pu);
	float in_panel = fract(pu);
	float h1 = hash12(vec2(panel, face * 7.0 + 1.0));
	float h2 = hash12(vec2(panel * 1.3 + 5.0, face));
	float h3 = hash12(vec2(panel * 2.1, face * 3.0 + 11.0));
	vec2 shift = vec2(h1, h2) * 23.0;

	vec2 g = p / detail_size;
	vec3 det = textureGrad(detail_albedo, g + shift, dFdx(g), dFdy(g)).rgb;
	vec3 nmap = textureGrad(detail_normal, g + shift, dFdx(g), dFdy(g)).xyz;
	float lum = dot(det, vec3(0.299, 0.587, 0.114));
	vec2 mg = p / mask_size;
	vec4 m = textureGrad(masks, mg + shift * 0.41, dFdx(mg), dFdy(mg));

	vec3 col = tint * mix(0.84, 1.14, clamp(lum * 2.2, 0.0, 1.0));
	col = mix(col, det * tint * 2.1, detail_colour);
	col *= COLOR.rgb;
	col *= 1.0 + (h1 - 0.5) * 2.0 * panel_variation;
	col *= mix(vec3(1.0), vec3(1.02, 1.0, 0.96), h2);
	col *= mix(0.88, 1.08, m.g);
	col *= 1.0 - 0.2 * m.b;
	// Broad weathering: blotches of grime that thicken toward the foot.
	float blotch = smoothstep(0.35, 0.85, texture(masks, p / 19.0 + shift * 0.13).b);
	col *= 1.0 - 0.22 * blotch * (1.0 - smoothstep(0.5, 4.5, world_pos.y) * 0.6);
	float wall_rough = rough * COLOR.a + (h3 - 0.5) * 0.08;

	// Lifting inserts: the nearest column and row; some weep rust below.
	vec2 aa = vec2(fwidth(u), fwidth(world_pos.y)) + 1e-4;
	float row = round((world_pos.y - insert_row0) / insert_row_step);
	float ry = world_pos.y - (insert_row0 + clamp(row, 0.0, 2.0) * insert_row_step);
	float row_above = clamp(ceil((world_pos.y - insert_row0) / insert_row_step), 0.0, 2.0);
	float below = insert_row0 + row_above * insert_row_step - world_pos.y;
	float inserts = 0.0;
	float rust = 0.0;
	for (int i = 0; i < 3; i++) {
		float cx = (in_panel - insert_columns[i]) * panel_width;
		inserts = max(inserts, box_mask(vec2(cx, ry), insert_size * 0.5, aa));
		float hr = hash12(vec2(panel * 3.0 + float(i), row_above + face * 13.0));
		float run = mix(0.35, 1.3, fract(hr * 7.3));
		float width = 0.012 + 0.018 * below / run;
		float streak = (1.0 - smoothstep(width * 0.4, width, abs(cx + 0.008 * sin(world_pos.y * 9.0 + hr * 6.0))))
			* (1.0 - smoothstep(0.0, run, below)) * step(0.0, below) * step(0.6, hr);
		rust = max(rust, streak);
	}
	col = mix(col, col * vec3(0.93, 0.62, 0.4), rust * 0.7);

	// Rain streaks down from the coping: narrow vertical runs.
	vec2 sg = vec2(u * 2.3, world_pos.y * 0.07);
	float streaks = texture(masks, sg + vec2(h1 * 5.0, 0.0)).g;
	float leak = smoothstep(0.5, 0.82, streaks) * smoothstep(top_line - 4.2 - h2 * 1.5, top_line - 0.15, world_pos.y)
		* smoothstep(0.15, 0.55, h3);
	col *= 1.0 - 0.5 * leak;
	wall_rough = mix(wall_rough, 0.62, leak);
	// The coping's drip line: a darker band just under it.
	col *= 1.0 - 0.18 * smoothstep(top_line - 0.35, top_line - 0.02, world_pos.y);

	// Grime splashed up the foot.
	col *= mix(0.66, 1.0, smoothstep(0.0, grime_height * 1.6, world_pos.y));
	// What lies at the wall's foot, a little out from its face.
	vec2 foot = world_pos.xz + world_normal.xz * 0.35;
	vec2 luv = (foot - layout_rect.xy) / layout_rect.zw;
	vec4 la = texture(layout_a, luv);
	vec4 lb = texture(layout_b, luv);
	float wobble = texture(masks, vec2(u * 0.11, 0.37)).b;
	float damp_h = 0.16 + 0.4 * wobble * h2 + 0.9 * lb.b;
	float damp = 1.0 - smoothstep(damp_h - 0.1, damp_h, world_pos.y);
	float salt = smoothstep(damp_h - 0.08, damp_h, world_pos.y) * (1.0 - smoothstep(damp_h, damp_h + 0.06, world_pos.y));
	col *= 1.0 - 0.22 * damp;
	wall_rough = mix(wall_rough, 0.6, damp);
	col = mix(col, col * 1.25 + vec3(0.03), salt * 0.35 * smoothstep(0.4, 0.8, m.r));
	// Sand banked against the foot.
	float sand = la.r * (1.0 - smoothstep(0.0, 0.12 + 0.25 * m.b, world_pos.y));
	col = mix(col, col * vec3(1.05, 0.98, 0.86), sand * 0.6);

	// The impact wall: rounds that missed.
	if (world_normal.x < -0.8 && world_pos.x > impact_face_x && world_pos.z > impact_rect.x
			&& world_pos.z < impact_rect.y && world_pos.y > impact_rect.z && world_pos.y < impact_rect.w) {
		float dens = strike_density(world_pos.z, world_pos.y);
		float edge = smoothstep(impact_rect.x, impact_rect.x + 0.8, world_pos.z)
			* (1.0 - smoothstep(impact_rect.y - 0.8, impact_rect.y, world_pos.z))
			* (1.0 - smoothstep(impact_rect.w - 0.5, impact_rect.w, world_pos.y));
		dens *= edge;
		// A haze of lead and dust where the strikes are thickest.
		col *= 1.0 - 0.38 * dens * (0.6 + 0.4 * m.b);
		col = mix(col, col * vec3(0.86, 0.88, 0.92), dens * 0.5);
		// The strikes: one at most per 11 cm cell, a dark pit in a pale ring.
		float cell = 0.11;
		// The four cells nearest the fragment.
		vec2 base = floor(p / cell - 0.5);
		float pocks = 0.0;
		float rings = 0.0;
		for (int j = 0; j < 4; j++) {
			vec2 cc = base + vec2(float(j & 1), float(j >> 1));
			float hp = hash12(cc + 41.0);
			if (hp < dens * 0.6) {
				vec2 centre = (cc + vec2(hash12(cc + 7.0), hash12(cc + 13.0))) * cell;
				float r = mix(0.012, 0.034, hash12(cc + 29.0));
				float d = length((p - centre) * vec2(1.0, 1.0 + 0.4 * hash12(cc + 3.0)));
				float px = fwidth(d) + 1e-4;
				pocks = max(pocks, 1.0 - smoothstep(r * 0.5, r * 0.5 + px, d));
				rings = max(rings, (1.0 - smoothstep(r, r + px * 1.5, d)) * smoothstep(r * 0.4, r * 0.6, d));
			}
		}
		// Far off, where a strike is under a pixel, keep only their average.
		float far = smoothstep(0.008, 0.02, fwidth(p.x));
		rings *= 1.0 - far;
		pocks *= 1.0 - far;
		col = mix(col, col * 1.45 + vec3(0.04), rings * 0.8);
		col = mix(col, col * 0.18, pocks);
		col *= 1.0 - 0.1 * dens * far;
		wall_rough = mix(wall_rough, 0.95, max(pocks, rings));
	}

	col = mix(col, vec3(0.05, 0.05, 0.05), inserts * 0.85);
	ALBEDO = col;
	ROUGHNESS = clamp(wall_rough - inserts * 0.3, 0.05, 1.0);
	// The scan's normal map in world space: the quads carry no UVs, so their
	// mesh tangents are meaningless. Texture right runs along the wall, and
	// up in the image is down the wall (the mapping's v rises with height).
	// Normal maps are stored two-channel: rebuild z from x and y.
	vec3 nt = vec3(nmap.xy * 2.0 - 1.0, 0.0);
	nt.z = sqrt(max(1.0 - dot(nt.xy, nt.xy), 0.0));
	nt.xy *= normal_strength;
	vec3 t_axis = along_z ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
	vec3 nw = normalize(t_axis * nt.x - vec3(0.0, 1.0, 0.0) * nt.y + world_normal * nt.z);
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
}
