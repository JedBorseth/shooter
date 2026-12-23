// Splashes where drops land: on whatever they meet first, read from the map
// seen from above (rain_top.png), so on the ground, crates, containers, and
// rails alike. Each is a small upright card that throws a crown of droplets
// for a sixth of a second and then lands somewhere else.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

#include "res://shaders/rain.gdshaderinc"

uniform sampler2D rain_top : filter_nearest, repeat_disable;
// The square round the eye the splashes wrap in (it must divide 48).
uniform float box = 16.0;
uniform float strength = 0.27;
// The heads of the soldiers standing in the rain near the eye (scripts/rain.gd):
// x, y, z, and 1, or 0 for none. The first splashes land on them.
const int BODIES = 8;
const int BODY_SPLASHES = 14;
uniform vec4 bodies[BODIES];
const float PERIOD = 0.42;
const float LIFE = 0.19;

varying float shown;
varying float age;
varying flat float seed_;

void vertex() {
	uint id = uint(VERTEX_ID) / 6u;
	int corner = VERTEX_ID % 6;
	float clock = TIME / PERIOD + hash3(id).x;
	float turn = floor(clock);
	age = (clock - turn) * PERIOD / LIFE;
	vec3 h = hash3(id * 131u + uint(int(turn)));
	vec3 eye = CAMERA_POSITION_WORLD;
	vec2 xz = eye.xz + (fract(h.xy - eye.xz / box) - 0.5) * box;
	float ground = textureLod(rain_top, (xz - rain_bounds.xy) * rain_bounds.zw, 0.0).r;
	vec3 at = vec3(xz.x, ground, xz.y);
	bool on_body = id < uint(BODIES * BODY_SPLASHES);
	if (on_body) {
		// On the helmet, and round the shoulders a hand and a half below it.
		vec4 body = bodies[int(id) / BODY_SPLASHES];
		float round_ = h.x * TAU;
		float out_ = h.y < 0.35 ? h.y * 0.25 : 0.1 + h.y * 0.12;
		at = body.xyz + vec3(cos(round_) * out_, h.y < 0.35 ? 0.13 : -0.17 - out_ * 0.4, sin(round_) * out_);
		age += 9.0 * (1.0 - body.w);
	}
	vec3 to_eye = eye - at;
	float away = length(to_eye);
	vec3 side = normalize(vec3(to_eye.z, 0.0, -to_eye.x));
	float size = (0.028 + 0.03 * h.z) * (on_body ? 0.62 : 1.0);
	size = max(size, away * 0.0024);
	float up = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	// Seen from above, the card leans back toward the eye.
	vec3 rise = normalize(vec3(0.0, 1.0, 0.0) + normalize(to_eye) * -0.5 * clamp(to_eye.y / away, 0.0, 1.0));
	vec3 place = at + side * edge * size + rise * up * size * 1.5;
	seed_ = h.z * 57.0;
	shown = strength * step(age, 1.0) * (1.0 - smoothstep(box * 0.33, box * 0.5, length(to_eye.xz) * (on_body ? 0.3 : 1.0)));
	UV = vec2(edge, up);
	POSITION = shown > 0.004 && at.y > -2.1
			? PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0))
			: vec4(2.0, 2.0, -1.0, 1.0);
}

void fragment() {
	// A crown: five droplets thrown out and up, falling back, over a low
	// spray that dies first.
	float light = 0.0;
	for (int i = 0; i < 5; i++) {
		vec2 h = fract(sin(vec2(float(i) * 12.9 + seed_, float(i) * 78.2 + seed_)) * 43758.5453);
		float out_ = (h.x * 2.0 - 1.0) * age * 0.85;
		float high = (0.5 + 0.5 * h.y) * 3.4 * age * (1.0 - age * 0.9);
		float d = length((UV - vec2(out_, high)) * vec2(1.0, 1.3));
		light = max(light, 1.0 - smoothstep(0.03, 0.15, d));
	}
	float spray = (1.0 - smoothstep(0.1, 0.75, length(vec2(UV.x, UV.y * 1.8)))) * (1.0 - smoothstep(0.1, 0.6, age));
	ALBEDO = rain_light.rgb * 1.15;
	ALPHA = shown * max(light, spray * 0.6) * (1.0 - age * 0.6);
}
