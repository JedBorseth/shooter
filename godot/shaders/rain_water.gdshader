// Water standing in the shell craters: a level sheet at each crater's water
// line, brown with silt where it is deep and clear at the rim, ringed by the
// rain and mirroring the sky and whatever stands round it. Its depth is the
// cover map's own height of the crater under it, so it follows any crater.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx, shadows_disabled;

#include "res://shaders/rain.gdshaderinc"
#include "res://shaders/rain_ripples.gdshaderinc"

uniform vec3 silt : source_color = vec3(0.15, 0.135, 0.11);

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float depth = world_position.y - cover_at(world_position.xz);
	vec3 to_point = world_position - CAMERA_POSITION_WORLD;
	float away = length(to_point);
	float near = 1.0 - smoothstep(10.0, 26.0, away);
	vec3 rings = ripples_at(world_position.xz, max(log2(away * 0.55), 0.0));
	vec3 level = normalize(vec3(rings.x * 0.55 * near, 1.0, rings.y * 0.55 * near));
	ALBEDO = silt + rings.z * near * 0.3;
	ROUGHNESS = 0.04 + 0.06 * (1.0 - near);
	SPECULAR = 0.5 * sky_mirrored(world_position, reflect(to_point / away, level), 0.1);
	NORMAL = normalize((VIEW_MATRIX * vec4(level, 0.0)).xyz);
	// A film at the rim, opaque a hand's breadth down.
	ALPHA = smoothstep(0.0, 0.02, depth) * mix(0.45, 0.93, smoothstep(0.0, 0.14, depth));
}
