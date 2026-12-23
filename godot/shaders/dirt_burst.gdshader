// A jet of dirt and dust an explosion throws up out of the ground: a quad
// standing on its foot (the particle's origin) along the particle's Y axis
// (its flight, with align_y), turned about that axis to face the camera, that
// plays the Blender-rendered jet (`assets/textures/effects/dirt_jet_{a,b}.png`,
// `tools/build_flipbooks.py`: 16 cells of 256 x 512 px). The frames go from a
// dense, dark column of soil fanning out in plumes, through plumes tearing
// into clods and streaks, to thin pale dust; the flipbook runs fast at first
// and slows, as the dirt does. The flipbook is a six-way lightmap
// (`sixway.gdshaderinc`): the jet takes the sun on the side it shines from
// (`sun_direction`, set by `explosion.gd`) and shades itself on the far
// side. The scene lights it per vertex, so it is brown in the sun, dark in
// shade, and never glows at night. It fades in over its lowest `ground_fade`
// metres, so its foot has no hard line on the ground.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform, diffuse_lambert_wrap;

#include "res://shaders/sixway.gdshaderinc"

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 tint : source_color = vec4(0.36, 0.31, 0.26, 1.0);
/// The direction toward the sun (world).
uniform vec3 sun_direction = vec3(0.35, 0.8, 0.45);
/// How much of the jet's shading follows the sun (the rest is the even
/// light of the sky).
uniform float sun_share = 0.6;
/// The flipbook's light scaled to the scene's.
uniform float light_gain = 2.4;
uniform float opacity = 1.0;
/// The flipbook's progress is the life gone raised to this (under 1 runs
/// fast at first, then slows).
uniform float ease = 0.6;
uniform float ground_fade = 0.5;
/// The quad mesh's lowest local height (its `center_offset.y` less half its
/// height): the jet's foot.
uniform float foot = -0.05;
/// The ground the blast went off on (world height), per explosion.
instance uniform float ground_y = -1000.0;
/// How much of the sun reaches the blast (0 to 1; `billows.gd` `sunlit`):
/// the dust takes no shadows, so in shade it is dimmed to SHADE_SHARE.
instance uniform float sun_lit = 1.0;
const float SHADE_SHARE = 0.55;
/// How far out (0 the middle, 1 the quad's side) the plume starts to thin.
const float SIDE_FADE = 0.55;

varying float world_y;
varying float fade;
varying float across;
varying vec3 sun_cell;

void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	float height = max(length(axis), 0.0001);
	axis /= height;
	float width = length(MODEL_MATRIX[0].xyz);
	vec3 base = MODEL_MATRIX[3].xyz;
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - base);
	vec3 side = cross(axis, to_camera);
	side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	// Mirror every other jet, so the fan does not repeat one shape.
	float flip = mod(float(INSTANCE_ID), 2.0) < 0.5 ? 1.0 : -1.0;
	float life = clamp(INSTANCE_CUSTOM.y, 0.0, 1.0);
	float frame = min(floor(pow(life, ease) * 16.0), 15.0);
	// Early frames fill only the foot of their cell: shrink the quad to the
	// part of the frame the jet reaches (measured from the atlas; the frames
	// grow as 1 - (1 - frame / 15)^2.4), so the empty rest costs no fill.
	float grown = 1.0 - pow(1.0 - frame / 15.0, 2.4);
	float tall = min(0.36 + 0.62 * grown, 1.0);
	float wide = min(0.6 + 0.6 * grown, 1.0);
	across = UV.x * 2.0 - 1.0;
	vec2 local = vec2(VERTEX.x * wide, foot + (VERTEX.y - foot) * tall);
	vec2 uv = vec2(0.5 + (UV.x - 0.5) * wide, 1.0 - (1.0 - UV.y) * tall);
	vec3 world = base + axis * local.y * height + side * local.x * width * flip;
	world_y = world.y;
	// Built in view space here, so the scene's light reaches the quad as it
	// stands, facing the camera.
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	NORMAL = normalize((VIEW_MATRIX * vec4(cross(side, axis), 0.0)).xyz);
	UV = (uv + vec2(mod(frame, 4.0), floor(frame / 4.0))) * 0.25;
	// The sun in the cell's own frame: x along the (mirrored) side, y up the
	// jet, z out of the quad toward the camera.
	vec3 sun = normalize(sun_direction);
	vec3 facing = normalize(cross(side, axis));
	sun_cell = normalize(vec3(dot(sun, side * flip), dot(sun, axis), dot(sun, facing)));
	// Fade the last fifth of the life away.
	fade = clamp((1.0 - life) / 0.2, 0.0, 1.0);
}

void fragment() {
	vec4 tex = texture(flipbook, UV);
	vec4 tex_b = texture(flipbook_b, UV);
	float lit = mix(sixway_ambient(tex, tex_b), sixway_light(tex, tex_b, sun_cell), sun_share);
	ALBEDO = tint.rgb * lit * light_gain * mix(SHADE_SHARE, 1.0, sun_lit);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	float ground = clamp((world_y - ground_y) / ground_fade, 0.0, 1.0);
	// The rendered plume runs out past the sides of its frames: thinned
	// toward them, thick dust last, or it ends in a straight, upright cut.
	float side = 1.0 - smoothstep(SIDE_FADE, 1.0, abs(across) + 0.12 * (1.0 - tex.a));
	ALPHA = tex.a * opacity * COLOR.a * fade * ground * side;
}
