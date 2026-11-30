// The Field's rusted shipping container (props/warehouse_field/
// field_container_rust.gltf), its corrugated paint surface. The glTF tiles
// ambientCG's PaintedMetal006 (green paint with rust islands) five times along
// the box, so the same blotches repeated edge to edge and read as camouflage.
// Here the scan's rust shows only where a container really rusts through: the
// bottom rail and the lower panels (standing water, splash), under the roof
// edge, and round the corner posts, with orange-brown runs streaking down from
// the roof. Elsewhere its paint is a faded, chalky blue, the scan's grain and
// dents kept. Measured in the mesh's own space (x -3..3 long, y 0..2.59 up,
// z -1.22..1.22 across), so every copy of the container rusts the same way.
shader_type spatial;
render_mode cull_disabled;

uniform sampler2D paint_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D paint_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D paint_orm : hint_default_white, filter_linear_mipmap, repeat_enable;
// The faded paint (linear albedo).
uniform vec3 paint_colour : source_color = vec3(0.15, 0.2, 0.24);
// The scan's average paint brightness, to turn its paint into grain about 1.
uniform float paint_luma = 0.34;
// How dark the rust runs are against the paint they stain.
uniform vec3 run_tint = vec3(0.62, 0.42, 0.28);
uniform float normal_depth = 0.42;

varying vec3 obj_pos;
varying vec3 obj_normal;

// A hash without sin(): at world coordinates sin() of large arguments loses
// precision on the GPU and the noise came out in hard-edged blocks.
float hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
		mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

void vertex() {
	obj_pos = VERTEX;
	obj_normal = NORMAL;
}

void fragment() {
	vec4 scan = texture(paint_albedo, UV);
	vec3 orm = texture(paint_orm, UV).rgb;
	// The scan's rust islands: redder than its green paint.
	float scan_rust = smoothstep(0.015, 0.1, scan.r - scan.g);

	// Along the face: the long sides run along x, the ends along z.
	float along = abs(obj_normal.z) > abs(obj_normal.x) ? obj_pos.x : obj_pos.z;
	float half_len = abs(obj_normal.z) > abs(obj_normal.x) ? 3.0 : 1.22;
	float h = obj_pos.y;
	float edge = half_len - abs(along);
	// Where it rusts through, with a ragged edge.
	float ragged = noise(vec2(along * 3.1, h * 2.7)) * 0.5 + noise(vec2(along * 9.0, h * 8.0)) * 0.25;
	float bottom = 1.0 - smoothstep(0.25, 0.95, h + ragged * 0.5);
	float top = smoothstep(2.25, 2.5, h - ragged * 0.25);
	float corner = 1.0 - smoothstep(0.04, 0.2, edge + (ragged - 0.4) * 0.2);
	// One or two larger patches per face, from a slow noise.
	float blotch = smoothstep(0.8, 0.9, noise(vec2(along * 0.55 + 7.0, h * 0.8)) + ragged * 0.15);
	float place = clamp(bottom + top * 0.85 + corner * 0.8 + blotch, 0.0, 1.0);
	float rust = scan_rust * place;
	// Bare rust also eats in from those edges where the scan is paint.
	rust = max(rust, smoothstep(0.55, 0.9, place * (0.55 + ragged)));

	// Runs from the roof edge and the corner castings: thin vertical streaks
	// that fade down the panel.
	float runs = smoothstep(0.55, 0.85, noise(vec2(along * 6.5, h * 0.22 + 3.0)));
	runs *= smoothstep(0.4, 2.3, h) * (0.55 + 0.45 * noise(vec2(along * 1.3, 1.7)));

	// Paint: the scan's grain and dents, in the faded colour, chalkier in
	// slow patches where the sun bleached it.
	float luma = dot(scan.rgb, vec3(0.299, 0.587, 0.114));
	// The scan's islands (and their fringes) leave no ghost in the paint: its
	// grain only where it was paint, and gently.
	float island = smoothstep(-0.04, 0.03, scan.r - scan.g);
	float grain = mix(clamp(luma / paint_luma, 0.85, 1.15), 1.0, island);
	float chalk = noise(vec2(along * 0.8, h * 0.6) + 13.0);
	vec3 paint = paint_colour * grain * (0.85 + 0.35 * chalk);
	paint = mix(paint, vec3(dot(paint, vec3(0.333))), 0.25 * chalk);
	// Rust: the scan's own where it has rust, else a dark rust brown.
	vec3 rust_albedo = mix(vec3(0.16, 0.065, 0.03) * (0.7 + 0.6 * ragged), scan.rgb, scan_rust);

	vec3 albedo = mix(paint, rust_albedo, rust);
	albedo = mix(albedo, albedo * run_tint, runs * (1.0 - rust));
	ALBEDO = albedo;
	ROUGHNESS = mix(clamp(orm.g * 0.9, 0.45, 0.8), 0.9, rust);
	METALLIC = 0.0;
	AO = orm.r;
	// The scan's chipped edges only where its rust shows.
	NORMAL_MAP = texture(paint_normal, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth * mix(0.15, 1.0, max(rust, 1.0 - island));
}
