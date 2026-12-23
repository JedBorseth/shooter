// A bullet impact's dust puff (or a hit's blood mist): a camera-facing
// particle playing a puff rendered in Blender
// (`assets/textures/effects/impact_puff_{a,b}.png`, `tools/build_flipbooks.py`:
// 256-pixel cells, three variants of 16 frames, two atlas rows each: fine
// dust off concrete, plaster and wood, a clumpier dirt burst, and a blood
// mist; `variant` picks one per impact), once over the particle's life,
// stretched along its flight so it bursts out of the surface, in
// the colour of the surface that was hit (the particle's colour). The
// flipbook is a six-way lightmap (`sixway.gdshaderinc`): the puff takes the
// sun on the side it shines from (`sun_direction`, set by `impact.gd`) and
// shades itself on the other. Lit by the scene per vertex, with normals
// tipped from the camera toward the sky: a flat billboard's normal faces the
// camera, so a puff seen from below or against the light went charcoal,
// where real dust scatters the sky and sun and stays pale.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform, diffuse_lambert_wrap;

#include "res://shaders/sixway.gdshaderinc"

// 1 fades the quad out over its last `soft_depth` metres in front of
// whatever is behind it, so a puff that drifts into a wall or the floor shows
// no hard line where it cuts in. It reads the depth buffer for every pixel,
// so only High uses it, from a copy of this shader with the line rewritten
// (`scripts/billows.gd`, from `impact.gd`); keep the line's form.
#define SOFT_EDGE 0
#if SOFT_EDGE
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform float soft_depth = 0.2;
#endif

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
/// How far the normals tip from the camera toward the sky (0 to 1).
uniform float sky_normal = 0.7;
/// The direction toward the sun (world).
uniform vec3 sun_direction = vec3(0.35, 0.8, 0.45);
/// How much of the puff's shading follows the sun (the rest is the sky).
uniform float sun_share = 0.6;
/// The flipbook's light scaled to the surface colour's brightness.
uniform float light_gain = 2.2;
/// How much longer than wide a puff seen side-on is drawn, along its flight.
uniform float stretch_along = 1.6;
/// Metres the puff is drawn toward the camera from where it is: a blood
/// mist bursts at a body's skin, and drawn there the body hides half of it.
uniform float pull = 0.0;
/// The least angle (radians) the puff spans on screen: far off it is drawn
/// bigger, so a hit's blood mist still reads at 30 m. 0: true size.
uniform float min_view = 0.0;
/// The quad mesh's width (metres), for `min_view`.
uniform float quad_size = 0.7;
/// How see-through a puff drawn bigger by `min_view` may get (dust thins
/// so it reads as a puff over the target; a blood mist keeps its body, so
/// it reads as red at 30 m instead of a grey smudge).
uniform float thin_floor = 0.55;
/// The share of the colour that shows unlit: a blood mist keeps its red in
/// shade and against a blue sky instead of going purple-grey.
uniform float self_lit = 0.0;
/// How far the puff is eaten away, thin parts first, by the end of its life
/// (0 to 1), and how ragged its outline is from the start: dust tears into
/// wisps as it thins, where a puff that only faded kept a round, clean edge
/// and read as a ball of cotton. A blood mist keeps the flipbook's shape.
uniform float erode = 0.0;
/// Where the round struck (world), set by `impact.gd`: a puff drawn bigger
/// by `min_view` is drawn round the hit (see `vertex`).
instance uniform vec3 anchor = vec3(0.0);
/// Which puff: 0 dust, 1 dirt, 2 blood mist.
instance uniform float variant = 0.0;

varying vec3 sun_cell;
varying float thin;
varying float gone;
varying vec2 grain_uv;
varying vec2 corner_uv;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.547);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, p - i);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
		mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	// The particle's Y follows its flight (align_y): the puff is stretched
	// along that flight as it shows on screen, its foot at the particle, so
	// it bursts out of the surface instead of sitting on it as a disc. Seen
	// along its flight (toward or away from the camera) it turns back into a
	// round puff.
	float size = length(MODEL_MATRIX[0].xyz);
	vec3 origin = MODEL_MATRIX[3].xyz;
	float grown = max(min_view * distance(CAMERA_POSITION_WORLD, origin) / quad_size / max(size, 1e-4), 1.0);
	size *= grown;
	// Drawn bigger, it is thinner, so far off it reads as a puff over the
	// target rather than a tint across it.
	thin = clamp(inversesqrt(grown), thin_floor, 1.0);
	// Magnified, a puff is centred on its particle and the particle drawn
	// nearer the hit, so far off the mist sits on the body, not beside it
	// (as in `impact_jet.gdshader`).
	float centred = clamp((grown - 1.0) * 0.5, 0.0, 1.0);
	origin = mix(origin, anchor, centred * (1.0 - 1.0 / grown));
	// It thins over the second half of its life, so it bursts on the body
	// and is gone instead of hanging over it as a red tint.
	thin *= 1.0 - centred * 0.6 * smoothstep(0.3, 0.85, INSTANCE_CUSTOM.y);
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - origin);
	vec3 axis = MODEL_MATRIX[1].xyz / max(length(MODEL_MATRIX[1].xyz), 1e-4);
	vec3 along = axis - to_camera * dot(axis, to_camera);
	float side_on = smoothstep(0.15, 0.6, length(along));
	vec3 up = normalize(mix(INV_VIEW_MATRIX[1].xyz, along / max(length(along), 1e-4), side_on));
	vec3 right = normalize(cross(up, to_camera));
	// Every other puff mirrored, so a burst of them does not repeat.
	float mirror = INSTANCE_CUSTOM.x > 0.0 ? 1.0 : -1.0;
	float stretch = mix(1.0, stretch_along, side_on);
	float foot = mix(0.0, 0.42, side_on) * (1.0 - centred);
	vec3 world = origin + right * VERTEX.x * size * mirror + up * (VERTEX.y + foot) * size * stretch
		+ to_camera * pull;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	vec3 facing = normalize(INV_VIEW_MATRIX[2].xyz);
	NORMAL = normalize(mat3(VIEW_MATRIX) * normalize(mix(facing, vec3(0.0, 1.0, 0.0), sky_normal)));
	vec3 sun = normalize(sun_direction);
	sun_cell = vec3(dot(sun, right * mirror), dot(sun, up), dot(sun, to_camera));
	// The particle's life picks the frame, played once.
	float frame = clamp(floor(INSTANCE_CUSTOM.z * 16.0), 0.0, 15.0);
	float row = floor(variant + 0.5) * 2.0 + floor(frame / 8.0);
	gone = clamp(INSTANCE_CUSTOM.y, 0.0, 1.0);
	corner_uv = UV * 2.0 - 1.0;
	// Each puff tears along its own pattern, which streams outward as it goes.
	grain_uv = corner_uv * (2.6 - gone) + vec2(INSTANCE_CUSTOM.x * 7.3, float(INSTANCE_ID) * 3.7);
	UV = (UV + vec2(mod(frame, 8.0), row)) / vec2(8.0, 6.0);
}

void fragment() {
	vec4 a = texture(flipbook, UV);
	vec4 b = texture(flipbook_b, UV);
	float lit = mix(sixway_ambient(a, b), sixway_light(a, b, normalize(sun_cell)), sun_share);
	ALBEDO = COLOR.rgb * lit * light_gain;
	EMISSION = COLOR.rgb * lit * self_lit;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	float dense = a.a;
	if (erode > 0.0) {
		float torn = noise(grain_uv) * 0.65 + noise(grain_uv * 2.7 + 5.0) * 0.35;
		// Thin toward its rim, by an uneven amount on each side.
		dense *= 1.0 - smoothstep(0.15, 1.0, length(corner_uv) + (torn - 0.5) * 1.1);
		float cut = erode * (0.12 + 0.75 * gone) * torn;
		dense = clamp((dense - cut) / (1.0 - cut), 0.0, 1.0);
	}
	ALPHA = COLOR.a * dense * thin;
#if SOFT_EDGE
	float raw = texture(depth_tex, SCREEN_UV).r;
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw, 1.0);
	ALPHA *= clamp((VERTEX.z - behind.z / behind.w) / soft_depth, 0.0, 1.0);
#endif
}
