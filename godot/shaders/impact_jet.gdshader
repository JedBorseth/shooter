// A bullet impact's burst: a cone of dust and grit shot straight out of the
// surface, played once from a flipbook rendered in Blender
// (`assets/textures/effects/impact_jet_{a,b}.png`, `tools/build_flipbooks.py`
// `impact_jet`: 256-pixel cells, five variants of 16 frames, two atlas rows
// each: concrete, wood, dirt, metal, blood; `variant` picks one per hit). The
// quad stands on its foot at the hit and leans along the surface's normal
// (the particle's Y, with align_y) as that shows on screen, foreshortened as
// the normal turns toward the camera; seen end-on it fades out and the
// round puff (`impact_dust.gdshader`) carries the hit. Frames are blended,
// so 16 of them play smoothly over the burst. Six-way lit like the puffs
// (`sixway.gdshaderinc`), in the colour of the surface that was hit (the
// particle's colour).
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
uniform float soft_depth = 0.1;
#endif

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
/// How far the normals tip from the camera toward the sky (0 to 1).
uniform float sky_normal = 0.7;
/// The direction toward the sun (world).
uniform vec3 sun_direction = vec3(0.35, 0.8, 0.45);
/// How much of the burst's shading follows the sun (the rest is the sky).
uniform float sun_share = 0.6;
/// The flipbook's light scaled to the surface colour's brightness.
uniform float light_gain = 2.2;
/// Metres the burst is drawn toward the camera, so its foot is not cut by
/// the surface it leaves (a blood spray: by the body it leaves).
instance uniform float pull = 0.04;
/// The least angle (radians) the burst spans on screen: far off it is drawn
/// bigger, so a hit at 30 m still reads (a blood spray: Call of Duty draws
/// hit puffs larger with range). 0: true size.
instance uniform float min_view = 0.0;
/// How see-through a burst drawn bigger by `min_view` may get, and the
/// share of its colour that shows unlit (a blood spray: kept dense and red
/// at range and in shade; dust bursts: 0.55 and 0).
instance uniform float thin_floor = 0.55;
instance uniform float self_lit = 0.0;
/// The quad mesh's width (metres), for `min_view`.
uniform float quad_size = 0.9;
/// How early the burst is spent: its flipbook runs at the life gone raised
/// to this, so below 1 it leaps out in the first frames and hangs at the end.
uniform float ease = 0.55;
/// Where the round struck (world), set by `impact.gd`: a burst drawn bigger
/// by `min_view` is drawn round the hit (see `vertex`).
instance uniform vec3 anchor = vec3(0.0);
/// Which burst: 0 concrete, 1 wood, 2 dirt, 3 metal, 4 blood.
instance uniform float variant = 0.0;

varying vec3 sun_cell;
varying float thin;
varying float side_on;
varying vec4 cells;
varying float blend;
varying vec2 cell_uv;

void vertex() {
	float size = length(MODEL_MATRIX[0].xyz);
	vec3 origin = MODEL_MATRIX[3].xyz;
	float grown = max(min_view * distance(CAMERA_POSITION_WORLD, origin) / quad_size / max(size, 1e-4), 1.0);
	size *= grown;
	// Drawn bigger, it is thinner, so far off it reads as a puff over the
	// target rather than a tint across it.
	thin = clamp(inversesqrt(grown), thin_floor, 1.0);
	// Drawn bigger, a burst still standing on its foot, at a particle that
	// has flown its true distance, sat a body's width off to the side of a
	// hit at 30 m: magnified, it is centred on its particle instead, and the
	// particle is drawn nearer the hit, so the spray sits on the body.
	float centred = clamp((grown - 1.0) * 0.5, 0.0, 1.0);
	origin = mix(origin, anchor, centred * (1.0 - 1.0 / grown));
	// Drawn round the hit, a magnified spray thins over the second half of
	// its life, so it bursts on the body and is gone instead of hanging over
	// it as a red tint.
	thin *= 1.0 - centred * 0.6 * smoothstep(0.3, 0.85, INSTANCE_CUSTOM.y);
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - origin);
	vec3 axis = MODEL_MATRIX[1].xyz / max(length(MODEL_MATRIX[1].xyz), 1e-4);
	// The normal as it shows on screen: shorter as it turns toward the eye.
	vec3 along = axis - to_camera * dot(axis, to_camera);
	float shown = length(along);
	side_on = smoothstep(0.2, 0.55, shown);
	vec3 up = shown > 1e-3 ? along / shown : INV_VIEW_MATRIX[1].xyz;
	vec3 right = normalize(cross(up, to_camera));
	float mirror = INSTANCE_CUSTOM.x > 0.0 ? 1.0 : -1.0;
	vec3 world = origin + right * VERTEX.x * size * mirror
		+ up * (VERTEX.y + 0.5 * (1.0 - centred)) * size * max(shown, 0.3) + to_camera * pull;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	vec3 facing = normalize(INV_VIEW_MATRIX[2].xyz);
	NORMAL = normalize(mat3(VIEW_MATRIX) * normalize(mix(facing, vec3(0.0, 1.0, 0.0), sky_normal)));
	vec3 sun = normalize(sun_direction);
	sun_cell = vec3(dot(sun, right * mirror), dot(sun, up), dot(sun, to_camera));
	// The particle's life (its phase) picks the frame, played once, blended.
	float frame = pow(clamp(INSTANCE_CUSTOM.y, 0.0, 1.0), ease) * 15.0;
	float first = floor(frame);
	float next = min(first + 1.0, 15.0);
	blend = frame - first;
	float base = floor(variant + 0.5) * 2.0;
	vec2 cell_size = vec2(1.0 / 8.0, 1.0 / 10.0);
	cells.xy = vec2(mod(first, 8.0), base + floor(first / 8.0)) * cell_size;
	cells.zw = vec2(mod(next, 8.0), base + floor(next / 8.0)) * cell_size;
	cell_uv = UV;
	UV = UV * cell_size;
}

void fragment() {
	vec4 a = mix(texture(flipbook, cells.xy + UV), texture(flipbook, cells.zw + UV), blend);
	vec4 b = mix(texture(flipbook_b, cells.xy + UV), texture(flipbook_b, cells.zw + UV), blend);
	float lit = mix(sixway_ambient(a, b), sixway_light(a, b, normalize(sun_cell)), sun_share);
	ALBEDO = COLOR.rgb * lit * light_gain;
	EMISSION = COLOR.rgb * lit * self_lit;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	// Faded toward the cell's sides and top, so a burst that reaches them
	// never shows the cell's straight edge.
	float rim = (1.0 - smoothstep(0.4, 0.5, abs(cell_uv.x - 0.5))) * smoothstep(0.0, 0.08, cell_uv.y);
	ALPHA = COLOR.a * a.a * side_on * rim * thin;
#if SOFT_EDGE
	float raw = texture(depth_tex, SCREEN_UV).r;
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw, 1.0);
	ALPHA *= clamp((VERTEX.z - behind.z / behind.w) / soft_depth, 0.0, 1.0);
#endif
}
