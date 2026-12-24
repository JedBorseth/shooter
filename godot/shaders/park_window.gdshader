// A pane on a solid wall of Playland, with a room behind it: the view ray is
// met with a box (rooms.gdshaderinc), so the room moves with parallax for the
// cost of one quad. Rooms follow the world's own grid; the vertex colour tints
// the glass.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/rooms.gdshaderinc"

uniform vec3 room = vec3(4.7, 3.2, 3.6);
uniform float room_light = 0.6;
uniform float lit_rooms = 0.45;

varying vec3 world_position;
varying vec3 world_normal;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec3 right = abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec2 at = vec2(dot(world_position, right), world_position.y) / room.xy;
	vec2 id = floor(at);
	vec3 view = normalize(world_position - CAMERA_POSITION_WORLD);
	float lit;
	vec3 c = room_colour(
			vec3((at - id) * room.xy, 0.0), vec3(dot(view, right), view.y, dot(view, -n)),
			hash(id + round(n.xz * 5.0)) * 97.0, room, room_light, lit_rooms, lit);
	ALBEDO = COLOR.rgb * 0.05;
	ROUGHNESS = 0.05;
	SPECULAR = 0.6;
	EMISSION = c * mix(vec3(1.0), COLOR.rgb, 0.35);
}
