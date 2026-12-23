// Rain farther off: tall cards of many fine streaks each, wrapped round the
// eye as the near drops are (rain_fall.gdshader). Each streak checks its own
// cover, so a card that hangs across a roof's edge stops at it.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

#include "res://shaders/rain.gdshaderinc"

uniform vec3 box = vec3(48.0, 18.0, 48.0);
uniform float fall_speed = 8.5;
uniform vec2 card = vec2(1.5, 3.4);
uniform float strength = 0.34;
// Where the cards take over from the near drops, in metres.
uniform vec2 near_fade = vec2(5.0, 9.0);

varying float shown;
varying vec3 place;
varying flat float seed_;

void vertex() {
	uint id = uint(VERTEX_ID) / 6u;
	int corner = VERTEX_ID % 6;
	vec3 seed = hash3(id + 40000u);
	vec3 eye = CAMERA_POSITION_WORLD;
	float speed = fall_speed * (0.9 + 0.2 * seed.z);
	float down = seed.y - TIME * speed / box.y - eye.y / box.y;
	vec3 again = hash3(id * 31u + 9u + uint(int(floor(down)) + 1000000));
	vec2 across = again.xz + (world_wind.zw - eye.xz) / box.xz;
	vec3 at = eye + (vec3(fract(across.x), fract(down), fract(across.y)) - 0.5) * box;
	vec3 fall = normalize(vec3(world_wind.x, -speed, world_wind.y));
	vec3 to_eye = eye - at;
	float away = length(to_eye.xz);
	vec3 side = normalize(cross(fall, to_eye));
	float along = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	place = at - fall * card.y * along + side * edge * card.x * 0.5;
	seed_ = seed.x * 91.0;
	shown = strength * smoothstep(near_fade.x, near_fade.y, away)
			* (1.0 - smoothstep(box.x * 0.36, box.x * 0.5, away));
	UV = vec2(edge * 0.5 + 0.5, along);
	POSITION = shown > 0.004
			? PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0))
			: vec4(2.0, 2.0, -1.0, 1.0);
}

void fragment() {
	const float COLUMNS = 22.0;
	float column = UV.x * COLUMNS;
	float cell = floor(column);
	vec2 h = fract(sin(vec2(cell + seed_, cell * 1.7 + seed_ + 3.1)) * vec2(43758.5453, 22578.1459));
	float across = abs(fract(column) - 0.3 - 0.4 * h.x);
	// Each streak a few pixels at most, fading as it drops under one.
	float pixel = fwidth(column);
	float line = 1.0 - smoothstep(0.0, max(0.09, pixel), across);
	line *= min(0.09 / max(pixel, 1e-4), 1.0) * 0.75 + 0.25;
	float start = h.y * 0.72;
	float run = (UV.y - start) / 0.28;
	line *= step(0.0, run) * step(run, 1.0) * run * (1.0 - run) * 4.0;
	if (place.y < cover_at(place.xz)) {
		line = 0.0;
	}
	ALBEDO = rain_light.rgb;
	ALPHA = shown * line;
}
