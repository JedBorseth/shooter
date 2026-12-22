// The body of a smoke grenade's cloud: how much smoke lies between the camera
// and whatever is behind it, worked out per pixel from the scene's depth. It
// is what blocks sight; the billows (`smoke_screen.gdshader`) are drawn over
// it for the look, and only where it already hides what is behind.
//
// The amount of smoke along a line is the same from either end, so two
// players see each other through a cloud equally well, or not at all, with one
// of them inside it or both outside (`smoke_depth.gdshaderinc`).
//
// Drawn on the back of a sphere without a depth test, so it covers the same
// pixels from inside the cloud as from outside.
shader_type spatial;
render_mode blend_mix, cull_front, depth_draw_never, depth_test_disabled, shadows_disabled, vertex_lighting, diffuse_lambert_wrap;

#include "res://shaders/smoke_depth.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec3 tint : source_color = vec3(0.82, 0.84, 0.86);
/// Matches the billows' middle grey (`flatten`, `light_gain`).
uniform float light_gain = 0.43;
/// How far the rim is eaten into lobes, as a share of the radius.
uniform float ragged = 0.2;
/// The cloud's middle (world), its radius (metres), and how much light a
/// metre of its thickest smoke stops (optical depth), now.
instance uniform vec3 centre = vec3(0.0, -1000.0, 0.0);
instance uniform float radius = 5.0;
instance uniform float density = 4.0;
instance uniform float age = 0.0;

varying vec3 world_at;

void vertex() {
	world_at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	// Lit as the near side of the ball; from inside, by which way out is, held
	// toward straight up so the light does not swing about its middle.
	vec3 eye = CAMERA_POSITION_WORLD;
	vec3 ray = normalize(world_at - eye);
	float mid = dot(centre - eye, ray);
	vec3 off = eye + ray * mid - centre;
	float half_chord = sqrt(max(radius * radius - dot(off, off), 0.0));
	vec3 near = eye + ray * max(mid - half_chord, 0.0);
	vec3 out_dir = (near - centre) / max(radius, 0.01);
	NORMAL = normalize(mat3(VIEW_MATRIX) * (out_dir + vec3(0.0, 0.35, 0.0)));
}

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec4 near = vec4(hash(i), hash(i + vec3(1.0, 0.0, 0.0)), hash(i + vec3(0.0, 1.0, 0.0)), hash(i + vec3(1.0, 1.0, 0.0)));
	vec4 far = vec4(hash(i + vec3(0.0, 0.0, 1.0)), hash(i + vec3(1.0, 0.0, 1.0)), hash(i + vec3(0.0, 1.0, 1.0)), hash(i + vec3(1.0)));
	vec4 z = mix(near, far, f.z);
	vec2 y = mix(z.xy, z.zw, f.y);
	return mix(y.x, y.y, f.x);
}

// Round lobes with sharp creases between them, 0 (lobe) to 1 (crease).
float creases(vec3 p) {
	float big = 1.0 - abs(noise(p) * 2.0 - 1.0);
	float small = 1.0 - abs(noise(p * 2.7 + 7.0) * 2.0 - 1.0);
	return big * big * 0.65 + small * small * 0.35;
}

void fragment() {
	vec3 eye = CAMERA_POSITION_WORLD;
	vec3 ray = normalize(world_at - eye);
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, textureLod(depth_tex, SCREEN_UV, 0.0).r, 1.0);
	float reach = behind.w <= 1e-6 ? 1e6 : length(behind.xyz / behind.w);
	float mid = dot(centre - eye, ray);
	vec3 off = eye + ray * mid - centre;
	float miss = length(off);
	// Round lobes eaten into the rim, by where the line passes the middle,
	// which is the same place whichever end it is looked along from. The
	// billows cover the rest.
	float rim = radius;
	float lobes = 0.0;
	if (miss > radius * 0.6) {
		lobes = smoothstep(0.6, 0.85, miss / radius)
				* creases(vec3(off.x, off.y - age * 0.12, off.z) * 0.8 + age * 0.03);
		rim *= 1.0 - ragged * lobes;
	}
	float smoke = smoke_along(off, mid, reach, rim, density);
	if (smoke <= 0.0) {
		discard;
	}
	// Creases are darker, and so is the inside, where less of the sky reaches.
	float entry = max(mid - sqrt(max(radius * radius - miss * miss, 0.0)), 0.0);
	float deep = 1.0 - clamp(length(eye + ray * entry - centre) / radius, 0.0, 1.0);
	ALBEDO = tint * light_gain * (1.0 - 0.3 * lobes) * (1.0 - 0.25 * deep);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = 1.0 - exp(-smoke);
}
