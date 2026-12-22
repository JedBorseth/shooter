// Where a smoke grenade's cloud blocks sight, for every pass that is not the
// picture: the first of two passes on the cloud's sphere, before
// `smoke_core.gdshader`, which draws the smoke itself.
//
// It writes depth where the smoke gathered from the camera reaches the depth
// that hides a player (`SMOKE_OPAQUE`), so whatever lies further is not drawn
// at all. Painted over by opaque smoke alone, a player still left their depth
// and motion behind, and temporal antialiasing, FSR 2 and motion blur read
// those: on High a player walking behind the smoke shifted it by up to 3 of
// 255 in their own shape, enough for a monitor's contrast to bring out.
//
// What is in front of that point is drawn as ever, and the core puts the
// smoke before it over it.
shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, shadows_disabled;

#include "res://shaders/smoke_depth.gdshaderinc"

uniform vec3 tint : source_color = vec3(0.82, 0.84, 0.86);
/// As in `smoke_core.gdshader`: one instance draws both.
instance uniform vec3 centre = vec3(0.0, -1000.0, 0.0);
instance uniform float radius = 5.0;
instance uniform float density = 4.0;
instance uniform float age = 0.0;

varying vec3 world_at;

void vertex() {
	world_at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 eye = CAMERA_POSITION_WORLD;
	vec3 ray = normalize(world_at - eye);
	float mid = dot(centre - eye, ray);
	vec3 off = eye + ray * mid - centre;
	float reach = smoke_reach(off, mid, radius, density);
	if (reach < 0.0) {
		discard;
	}
	vec4 at = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(eye + ray * reach, 1.0));
	DEPTH = at.z / at.w;
	ALBEDO = tint;
}
