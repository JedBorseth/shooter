// What a boot or a bullet does to standing water (`Rain.splash`): a ring that
// spreads over the surface, and a crown thrown up from it. Two quads for each
// of the pool's slots; a slot that has finished collapses to nothing.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_schlick_ggx;

#include "res://shaders/rain.gdshaderinc"

const int SLOTS = 16;
// Where each splash is (x, y, z) and when it began, on `clock`.
uniform vec4 events[SLOTS];
// How big each is: 1 a rifle round or a running step.
uniform float sizes[SLOTS];
uniform float clock = 0.0;
const float RING_LIFE = 1.1;
const float CROWN_LIFE = 0.42;

varying float age;
varying float shown;
varying float seed_;
varying vec3 place_;
varying flat int part;

void vertex() {
	int slot = VERTEX_ID / 12;
	part = (VERTEX_ID / 6) % 2;
	int corner = VERTEX_ID % 6;
	vec4 event = events[slot];
	float size = sizes[slot];
	float t = clock - event.w;
	float along = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	seed_ = fract(event.w * 7.31) * 60.0;
	vec3 place;
	if (part == 0) {
		age = t / RING_LIFE;
		float radius = (0.55 + 0.35 * size);
		vec2 across = vec2(edge, along * 2.0 - 1.0);
		place = event.xyz + vec3(across.x * radius, 0.012, across.y * radius);
		UV = across;
	} else {
		age = t / (CROWN_LIFE * (0.7 + 0.3 * size));
		vec3 to_eye = CAMERA_POSITION_WORLD - event.xyz;
		vec3 side = normalize(vec3(to_eye.z, 0.0, -to_eye.x));
		place = event.xyz + side * edge * 0.3 * size + vec3(0.0, along * 0.62 * size, 0.0);
		UV = vec2(edge, along);
	}
	shown = (t >= 0.0 && age < 1.0) ? 1.0 : 0.0;
	place_ = place;
	NORMAL = vec3(0.0, 1.0, 0.0);
	POSITION = shown > 0.0
			? PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0))
			: vec4(2.0, 2.0, -1.0, 1.0);
}

void fragment() {
	if (part == 0) {
		float r = length(UV);
		float front = 0.08 + 0.92 * sqrt(age);
		float behind = (r - front) / (0.1 + 0.12 * age);
		// Broken along its length: no real ring is even all the way round.
		float ragged = 0.65 + 0.35 * sin(atan(UV.y, UV.x) * 3.0 + seed_);
		float wave = cos((r - front) * 30.0) * exp(-behind * behind) * (1.0 - age) * ragged;
		vec2 out_ = UV / max(r, 0.001);
		vec3 level = normalize(vec3(out_.x * wave * 0.8, 1.0, out_.y * wave * 0.8));
		NORMAL = normalize((VIEW_MATRIX * vec4(level, 0.0)).xyz);
		ALBEDO = vec3(0.05);
		ROUGHNESS = 0.04;
		vec3 bounce = reflect(normalize(place_ - CAMERA_POSITION_WORLD), level);
		SPECULAR = 0.5 * sky_mirrored(place_, bounce, 0.1);
		ALPHA = clamp(abs(wave), 0.0, 0.6) * step(r, 1.0);
	} else {
		// Droplets thrown up in a fan over a ragged sheet of water.
		float light = 0.0;
		for (int i = 0; i < 14; i++) {
			vec2 h = fract(sin(vec2(float(i) * 12.9 + seed_, float(i) * 78.2 + seed_)) * 43758.5453);
			float out_ = (h.x * 2.0 - 1.0) * (0.25 + 0.7 * age);
			float high = (0.45 + 0.55 * h.y) * 3.8 * age * (1.0 - age);
			vec2 off = (UV - vec2(out_, high)) * vec2(1.0, 0.8);
			light = max(light, 1.0 - smoothstep(0.015 + 0.025 * h.y, 0.075, length(off)));
		}
		float sheet = exp(-UV.x * UV.x * 7.0) * smoothstep(2.6 * age * (1.0 - age) + 0.12, 0.0, UV.y) * (1.0 - age);
		ALBEDO = vec3(0.0);
		ROUGHNESS = 1.0;
		SPECULAR = 0.0;
		EMISSION = rain_light.rgb * 0.75;
		ALPHA = clamp(light * 0.8 + sheet * 0.5, 0.0, 0.85) * (1.0 - age * age);
	}
}
