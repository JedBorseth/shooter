// Falling rain near the eye: one mesh of quads, every drop placed in the
// vertex shader. A drop belongs to the world, not the camera: its place wraps
// round a box that follows the eye, so walking through the rain passes drops
// by. It falls with the wind (rain.gdshaderinc), leans the way it moves
// against the player (`eye_velocity`, so a sprint drives it into the face),
// and is not drawn below what covers it, so none falls indoors.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

#include "res://shaders/rain.gdshaderinc"

// The box the drops wrap in (it must divide 48, world_wind's wrap).
uniform vec3 box = vec3(16.0, 12.0, 16.0);
uniform vec3 eye_velocity = vec3(0.0);
// Metres a second, and how long the eye holds a drop, in seconds.
uniform float fall_speed = 8.5;
uniform float exposure = 0.03;
uniform float drop_width = 0.0019;
uniform float strength = 0.42;

varying float shown;

void vertex() {
	uint id = uint(VERTEX_ID) / 6u;
	int corner = VERTEX_ID % 6;
	vec3 seed = hash3(id);
	vec3 more = hash3(id + 77777u);
	float speed = fall_speed * (0.85 + 0.3 * more.x);
	vec3 eye = CAMERA_POSITION_WORLD;
	// Down the box, and a new column each time round.
	float down = seed.y - TIME * speed / box.y - eye.y / box.y;
	vec3 again = hash3(id * 31u + uint(int(floor(down)) + 1000000));
	vec2 across = again.xz + (world_wind.zw - eye.xz) / box.xz;
	vec3 at = eye + (vec3(fract(across.x), fract(down), fract(across.y)) - 0.5) * box;

	vec3 velocity = vec3(world_wind.x, -speed, world_wind.y) - eye_velocity;
	vec3 streak = velocity * exposure * (0.7 + 0.6 * more.y);
	vec3 to_eye = eye - at;
	float away = length(to_eye);
	vec3 side = normalize(cross(streak, to_eye));
	// Never thinner than a pixel, but fainter for it.
	float pixel = away / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y * 0.5);
	float width = max(drop_width * (0.7 + 0.6 * more.z), pixel * 1.15);
	float along = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	vec3 place = at - streak * along + side * edge * width;

	vec3 reach = abs(at - eye) / (box * 0.5);
	shown = strength * min(drop_width * 1.6 / width, 1.0)
			* smoothstep(0.35, 1.3, away)
			* (1.0 - smoothstep(0.7, 1.0, max(reach.x, reach.z)));
	if (at.y < cover_at(at.xz)) {
		shown = 0.0;
	}
	UV = vec2(edge, along);
	POSITION = shown > 0.004
			? PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0))
			: vec4(2.0, 2.0, -1.0, 1.0);
}

void fragment() {
	ALBEDO = rain_light.rgb;
	ALPHA = shown * (1.0 - UV.x * UV.x) * smoothstep(0.0, 0.25, UV.y) * smoothstep(1.0, 0.6, UV.y);
}
