// Water dripping from roof edges, container edges, and the crane's girders:
// two drops in turn at each point tools/bake_rain_cover.py found, each hanging
// a moment, falling under gravity, and breaking on what is below.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

#include "res://shaders/rain.gdshaderinc"

// One texel per point: x, y, z, and the fall in centimetres plus its seed.
uniform sampler2D points : filter_nearest, repeat_disable;
uniform float strength = 0.7;
uniform float reach = 30.0;
const float SPLASH = 0.16;

varying float shown;
varying float broken;

void vertex() {
	int id = VERTEX_ID / 12;
	int part = (VERTEX_ID / 6) % 2;
	int corner = VERTEX_ID % 6;
	int wide = textureSize(points, 0).x;
	vec4 point = texelFetch(points, ivec2(id % wide, id / wide), 0);
	float seed = fract(point.w);
	float fall = floor(point.w) * 0.01;
	float time_down = sqrt(2.0 * fall / 9.8);
	// Fat drips near the roof's low spots come every half second, others lag.
	float period = max(0.35 + 2.4 * seed * seed, (time_down + SPLASH) * 0.5);
	float clock = TIME / (period * 2.0) + seed * 17.0 + float(part) * 0.5;
	float t = fract(clock) * period * 2.0;
	vec3 eye = CAMERA_POSITION_WORLD;
	float away = distance(eye, point.xyz);
	float along = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	float pixel = away / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y * 0.5);
	vec3 at = point.xyz;
	vec3 to_eye = eye - at;
	vec3 side = normalize(vec3(to_eye.z, 0.0, -to_eye.x));
	broken = step(time_down, t);
	float width;
	float tall;
	if (broken < 0.5) {
		float speed = 9.8 * t;
		at.y -= 0.5 * 9.8 * t * t;
		// The wind leans on a drop more the longer it falls.
		at.xz += world_wind.xy * t * t * 0.12;
		width = max(0.0045, pixel);
		tall = 0.012 + speed * 0.018;
		shown = strength * min(0.0075 / width, 1.0);
	} else {
		float age = (t - time_down) / SPLASH;
		at.y -= fall - 0.01;
		at.xz += world_wind.xy * time_down * time_down * 0.12;
		width = max(0.02 + 0.06 * age, pixel);
		tall = 0.05 * (0.4 + age);
		shown = strength * 0.8 * clamp(1.0 - age, 0.0, 1.0) * step(age, 1.0);
	}
	shown *= 1.0 - smoothstep(reach * 0.7, reach, away);
	vec3 place = at + side * edge * width + vec3(0.0, tall * along, 0.0);
	UV = vec2(edge, along);
	POSITION = shown > 0.004
			? PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0))
			: vec4(2.0, 2.0, -1.0, 1.0);
}

void fragment() {
	float body = (1.0 - UV.x * UV.x) * smoothstep(1.0, 0.3, UV.y);
	// Broken on the ground: a ragged little crown, bright at its rim.
	float crown = smoothstep(0.35, 0.8, abs(UV.x)) * smoothstep(1.0, 0.5, abs(UV.x)) * smoothstep(1.0, 0.0, UV.y);
	ALBEDO = rain_light.rgb * 1.2;
	ALPHA = shown * mix(body, crown + 0.3 * (1.0 - UV.y) * (1.0 - abs(UV.x)), broken);
}
