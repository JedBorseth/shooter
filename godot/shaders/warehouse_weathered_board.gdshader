// Board left out in the burning night (the carton stacks standing outdoors on
// Warehouse's substation pad and dock apron, scripts/warehouse_apocalypse.gd):
// the clean cap board of tools' stack_single soaked by the fire hoses into
// tide-lined stains, smudged with soot, and dusted with fallen ash where it
// faces the sky. Seen from above at a few metres it was a plain tan slab.
// All of it from world position, so the stacks side by side differ.
shader_type spatial;
render_mode cull_disabled;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
// Soaked board is darker than the dry texture (scripts/prop_variation.gd's
// per-stack tint is replaced by this material).
uniform vec3 tint : source_color = vec3(0.6, 0.53, 0.45);
uniform float base_roughness = 0.88;
// Fallen ash (linear albedo) and how much of an upward face it covers.
uniform vec3 ash_colour : source_color = vec3(0.11, 0.105, 0.1);
uniform float ash_cover = 0.3;

varying vec3 world_pos;
varying vec3 world_normal;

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

float fbm(vec2 p) {
	return noise(p) * 0.55 + noise(p * 2.13 + 5.2) * 0.3 + noise(p * 4.7 + 1.7) * 0.15;
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 albedo = texture(albedo_tex, UV).rgb * tint;
	// Along the face: the top lies in xz, the sides stand in xy or zy.
	vec2 p = abs(world_normal.y) > 0.5 ? world_pos.xz : vec2(world_pos.x + world_pos.z, world_pos.y);
	// Water stains: soaked, darker board, its edge a soft brown tide mark
	// broken by a finer noise. A thin hard line along one fbm level drew
	// swirling contour lines across the whole cap, like a map.
	float wet = fbm(p * 0.9);
	float stain = smoothstep(0.5, 0.62, wet);
	float tide = (1.0 - smoothstep(0.0, 0.035, abs(wet - 0.5))) * smoothstep(0.45, 0.7, noise(p * 9.0 + 2.3));
	albedo *= mix(1.0, 0.7, stain);
	albedo *= 1.0 - 0.14 * tide;
	// Soot blown on in smudges.
	float soot = smoothstep(0.58, 0.78, fbm(p * 0.8 + 3.1));
	albedo = mix(albedo, vec3(0.025, 0.022, 0.02), soot * 0.75);
	// Ash on the faces open to the sky: drifts and loose flecks.
	float up = smoothstep(0.55, 0.95, world_normal.y);
	float drift = smoothstep(0.58, 0.88, fbm(p * 4.3 + 11.0));
	float fleck = smoothstep(0.8, 0.95, noise(p * 140.0)) * smoothstep(0.3, 0.6, fbm(p * 1.7 + 4.0));
	float ash = up * clamp(drift * ash_cover + fleck * 0.25, 0.0, 1.0);
	albedo = mix(albedo, ash_colour * (0.8 + 0.4 * noise(p * 37.0)), ash);
	ALBEDO = albedo;
	ROUGHNESS = mix(base_roughness * mix(1.0, 0.82, stain), 0.97, ash);
}
