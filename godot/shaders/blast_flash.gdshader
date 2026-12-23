// An explosion's opening flash: for its first tenth of a second a blast is a
// ragged white-hot star, not a round glow, as Modern Warfare's and Black Ops
// 3's frags open. One camera-facing quad, added over the scene: a hot core
// above the bloom threshold and a fan of rays of uneven length and width
// that cool from white to orange toward their tips. `seed` turns and
// reshapes it per blast, `strength` fades it (`explosion.gd`). It fades out
// where it meets the ground or a wall, so it never ends in a cut.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

/// How far the flash fades in front of a surface (metres).
uniform float soft_distance = 0.9;
uniform vec3 core_color : source_color = vec3(1.0, 0.95, 0.86);
uniform vec3 ray_color : source_color = vec3(1.0, 0.5, 0.17);
uniform sampler2D depth_texture : hint_depth_texture, filter_nearest;
instance uniform float strength = 0.0;
instance uniform float seed = 0.0;

float hash(float n) {
	return fract(sin(n * 127.1 + seed * 311.7) * 43758.547);
}

// Smooth noise round the circle, `count` lobes a turn.
float lobes(float turn, float count) {
	float x = turn * count;
	float i = floor(x);
	float f = smoothstep(0.0, 1.0, x - i);
	return mix(hash(mod(i, count) + count), hash(mod(i + 1.0, count) + count), f);
}

void vertex() {
	float size = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		INV_VIEW_MATRIX[0] * size, INV_VIEW_MATRIX[1] * size, INV_VIEW_MATRIX[2] * size, MODEL_MATRIX[3]);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float turn = atan(p.y, p.x) / TAU + 0.5;
	float broad = lobes(turn, 7.0);
	float fine = lobes(turn, 23.0);
	// How far the rays reach on this bearing, as a share of the quad.
	float reach = 0.22 + 0.5 * broad * broad + 0.45 * fine * fine * fine;
	float rays = pow(clamp(1.0 - r / reach, 0.0, 1.0), 1.7);
	float core = exp(-r * r * 60.0);
	float halo = exp(-r * r * 9.0) * clamp(1.0 - r, 0.0, 1.0);
	vec3 light = core_color * core * 7.0
			+ mix(ray_color, core_color, rays * rays) * rays * 3.2
			+ ray_color * halo * 0.55;
	float depth = textureLod(depth_texture, SCREEN_UV, 0.0).r;
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth, 1.0);
	float soft = clamp((VERTEX.z - behind.z / behind.w) / soft_distance, 0.0, 1.0);
	ALBEDO = light * strength * soft;
}
