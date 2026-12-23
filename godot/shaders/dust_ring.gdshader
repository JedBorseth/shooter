// A frag's ground ring of dust: one quad standing on the ground at the blast,
// turned about the vertical to face the camera, that plays the ring rendered
// side-on in Blender (`assets/textures/effects/dust_ring_{a,b}.png`,
// `tools/build_flipbooks.py` `dust_ring`: 16 cells of 512 x 192 px). A ring
// seen from the side looks the same from every bearing, so one band stands
// in for the whole ring from where players see it: at or near the ground.
// The ring rushes out and slows (the flipbook's progress is the life raised
// to `ease`), frames blended. Six-way lit (`sixway.gdshaderinc`): it takes
// the sun on the side it shines from (`sun_direction`, set by
// `explosion.gd`) and is lit by the scene per vertex, in the soil's colour
// (`tint`). It fades in over its lowest `ground_fade` metres and out over the
// last fifth of its life.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform, diffuse_lambert_wrap;

#include "res://shaders/sixway.gdshaderinc"

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 tint : source_color = vec4(0.5, 0.45, 0.38, 1.0);
/// The direction toward the sun (world).
uniform vec3 sun_direction = vec3(0.35, 0.8, 0.45);
/// How much of the ring's shading follows the sun (the rest is the sky).
uniform float sun_share = 0.55;
/// The flipbook's light scaled to the scene's.
uniform float light_gain = 2.3;
uniform float opacity = 1.0;
/// The flipbook's progress is the life gone raised to this.
uniform float ease = 0.5;
uniform float ground_fade = 0.15;
/// Half the quad mesh's width (metres), and how far its middle is bowed
/// toward the camera, as a share of the ring's radius.
uniform float half_width = 4.0;
uniform float bow_share = 0.45;
/// How much of the band's length its ends thin out over.
uniform float end_fade = 0.16;
/// The ground the blast went off on (world height), per explosion.
instance uniform float ground_y = -1000.0;
/// How much of the sun reaches the blast (0 to 1; `billows.gd` `sunlit`):
/// the dust takes no shadows, so in shade it is dimmed to SHADE_SHARE.
instance uniform float sun_lit = 1.0;
const float SHADE_SHARE = 0.55;

varying float world_y;
varying float fade;
varying vec3 sun_cell;
varying vec4 cells;
varying float blend;
varying float along;

void vertex() {
	float width = length(MODEL_MATRIX[0].xyz);
	vec3 base = MODEL_MATRIX[3].xyz;
	// Its foot on the ground, wherever on the blast the emitter sits.
	if (ground_y > -999.0) {
		base.y = ground_y - 0.05;
	}
	vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 to_camera = CAMERA_POSITION_WORLD - base;
	to_camera.y = 0.0;
	to_camera = length(to_camera) > 1e-3 ? normalize(to_camera) : vec3(0.0, 0.0, 1.0);
	vec3 side = cross(up, to_camera);
	float life = clamp(INSTANCE_CUSTOM.y, 0.0, 1.0);
	float frame = pow(life, ease) * 15.0;
	float first = floor(frame);
	float next = min(first + 1.0, 15.0);
	blend = frame - first;
	// Early frames fill only the middle of their cell: narrow the quad to
	// the ring's reach (the rendered ring spans 0.25 + 0.8 g of the cell's
	// width, g = 1 - (1 - frame / 15)^2.5), so the empty rest costs no fill.
	float grown = 1.0 - pow(1.0 - next / 15.0, 2.5);
	float wide = min(0.3 + 0.8 * grown, 1.0);
	// The quad mesh is 8:3 (the cell's shape), its foot at local y = 0.
	vec2 local = vec2(VERTEX.x * wide, VERTEX.y);
	vec2 uv = vec2(0.5 + (UV.x - 0.5) * wide, UV.y);
	// Bowed toward the camera like the ring's near half (the quad mesh is
	// subdivided across), so seen from above its middle sits lower on
	// screen than its ends, as a ring on the ground does; never brought
	// more than a third of the way to the eye. The bow starts gently at each
	// end: a half circle there comes at the camera so steeply that its near
	// part covers the ring's own end, which then ends in a straight cut.
	float across = clamp(VERTEX.x / half_width, -1.0, 1.0);
	float distance_to_eye = length((CAMERA_POSITION_WORLD - base).xz);
	float round_off = 1.0 - across * across;
	float bow = round_off * round_off * min(half_width * wide * width * bow_share,
		max(distance_to_eye * 0.35 - 0.5, 0.0));
	vec3 world = base + side * local.x * width + up * local.y * width + to_camera * bow;
	world_y = world.y;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(to_camera, up, 0.5), 0.0)).xyz);
	cells.xy = vec2(mod(first, 4.0), floor(first / 4.0)) * 0.25;
	cells.zw = vec2(mod(next, 4.0), floor(next / 4.0)) * 0.25;
	UV = uv * 0.25;
	along = uv.x;
	vec3 sun = normalize(sun_direction);
	sun_cell = normalize(vec3(dot(sun, side), dot(sun, up), dot(sun, to_camera)));
	fade = clamp((1.0 - life) / 0.2, 0.0, 1.0);
}

void fragment() {
	vec4 a = mix(texture(flipbook, cells.xy + UV), texture(flipbook, cells.zw + UV), blend);
	vec4 b = mix(texture(flipbook_b, cells.xy + UV), texture(flipbook_b, cells.zw + UV), blend);
	float lit = mix(sixway_ambient(a, b), sixway_light(a, b, sun_cell), sun_share);
	ALBEDO = tint.rgb * lit * light_gain * mix(SHADE_SHARE, 1.0, sun_lit);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	float ground = clamp((world_y - ground_y) / ground_fade, 0.0, 1.0);
	// The ends thin out raggedly, the thick lobes last: the late frames reach
	// the sides of their cells.
	float end = (0.5 - abs(along - 0.5)) / end_fade;
	float ends = smoothstep(0.0, 1.0, end + (a.a - 0.6) * 0.8);
	ALPHA = a.a * opacity * COLOR.a * fade * ground * clamp(ends * min(end * 4.0, 1.0), 0.0, 1.0);
}
