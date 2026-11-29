// Warehouse's breach plume (scripts/warehouse_fx.gd, kind "plume"): the smoke
// of the burning stockpile pouring out of the roof's breach at night. A copy
// of the smoke grenade's billow (`smoke_screen.gdshader`: Blender-rendered
// six-way smoke loops, `assets/textures/effects/smoke_cloud_{a,b}.png`, lit
// per vertex) with the fires' glow added: each billow's underside glows
// with the firelight from below, strongest just over the breach and fading
// as the smoke climbs (`fire_base_y`, `fire_falloff`), so the plume reads
// against the night sky as smoke lit by what burns under it.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform, diffuse_lambert_wrap;

#include "res://shaders/sixway.gdshaderinc"

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 tint : source_color = vec4(0.3, 0.27, 0.25, 1.0);
/// The direction toward the light that shapes the billows (the fire below).
uniform vec3 sun_direction = vec3(0.0, -1.0, 0.0);
uniform float sun_share = 0.55;
uniform float light_gain = 2.9;
uniform float opacity = 1.1;
uniform float frame_rate = 2.0;
uniform float size_scale = 1.0;
uniform float soften = 0.0;
uniform float variation = 0.35;
uniform float ragged = 0.0;
uniform float cloud_radius = 5.0;
/// The firelight on the smoke: its colour, strength, the height it starts
/// at (world), and how fast it fades above that (metres).
uniform vec3 fire_color : source_color = vec3(1.0, 0.42, 0.12);
uniform float fire_glow = 1.6;
uniform float fire_base_y = 9.0;
uniform float fire_falloff = 6.0;
const float flatten = 0.0;
const float rounding = 0.0;
const vec3 centre = vec3(0.0, -1000.0, 0.0);

varying float blend;
varying vec2 next_uv;
varying float world_y;
varying float shade;
varying float thick;
varying float cut;
varying vec2 corner_uv;
varying vec2 cell_x;
varying vec3 sun_cell;

void vertex() {
	float size = length(MODEL_MATRIX[0].xyz) * size_scale;
	float a = INSTANCE_CUSTOM.x;
	float seed = fract(a * 0.1591549 + 0.5);
	mat4 world = mat4(
		normalize(INV_VIEW_MATRIX[0]) * size,
		normalize(INV_VIEW_MATRIX[1]) * size,
		normalize(INV_VIEW_MATRIX[2]) * size,
		MODEL_MATRIX[3]
	);
	world = world * mat4(
		vec4(cos(a), -sin(a), 0.0, 0.0),
		vec4(sin(a), cos(a), 0.0, 0.0),
		vec4(0.0, 0.0, 1.0, 0.0),
		vec4(0.0, 0.0, 0.0, 1.0)
	);
	vec3 at = (world * vec4(VERTEX, 1.0)).xyz;
	world_y = at.y;
	vec3 facing = normalize(INV_VIEW_MATRIX[2].xyz);
	vec3 normal = facing;
	if (rounding > 0.0) {
		vec3 out_dir = at - centre;
		normal = normalize(mix(facing, normalize(out_dir + facing * 0.001), rounding));
	}
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz;
	NORMAL = normalize(mat3(VIEW_MATRIX) * normal);
	// The quad's X runs along (cos a, -sin a) on screen, its Y along
	// (sin a, cos a).
	cell_x = vec2(cos(a), -sin(a));
	vec3 sun_view = normalize(mat3(VIEW_MATRIX) * normalize(sun_direction));
	sun_cell = vec3(dot(sun_view.xy, cell_x), dot(sun_view.xy, vec2(-cell_x.y, cell_x.x)), sun_view.z);
	// Each billow's own brightness and thickness, and how much the rim eats
	// it: none in the middle of the cloud, most at and past its radius.
	float s1 = fract(seed * 13.17);
	float s2 = fract(seed * 29.71);
	shade = 1.0 - variation * 0.35 * s1;
	thick = 1.0 - variation * 0.25 * s2;
	float out_of = length(MODEL_MATRIX[3].xyz - centre) / max(cloud_radius, 0.01);
	cut = ragged * smoothstep(0.6, 1.15, out_of) * (0.6 + 0.4 * s2);
	// Which loop, where in it to start, and how far it has churned
	// (INSTANCE_CUSTOM.y is the fraction of its life gone, .w its lifetime).
	float loop = step(0.5, fract(seed * 7.31));
	float time = seed * 16.0 + INSTANCE_CUSTOM.y * INSTANCE_CUSTOM.w * frame_rate;
	float frame = mod(floor(time), 16.0);
	float after = mod(frame + 1.0, 16.0);
	// Hold each frame, then cross-fade to the next over the last 30% of its
	// time: most billows fetch one frame (the branch is the same across a
	// whole quad, so it costs nothing to take).
	blend = smoothstep(0.7, 1.0, fract(time));
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 4.0);
	vec2 base = UV;
	corner_uv = base;
	UV = (base + vec2(mod(frame, 8.0), loop * 2.0 + floor(frame / 8.0))) * cell;
	next_uv = (base + vec2(mod(after, 8.0), loop * 2.0 + floor(after / 8.0))) * cell;
}

void fragment() {
	vec4 tex = texture(flipbook, UV, soften);
	vec4 tex_b = texture(flipbook_b, UV, soften);
	if (blend > 0.0) {
		tex = mix(tex, texture(flipbook, next_uv, soften), blend);
		tex_b = mix(tex_b, texture(flipbook_b, next_uv, soften), blend);
	}
	float mean = sixway_ambient(tex, tex_b);
	float below = sixway_light(tex, tex_b, normalize(sun_cell));
	ALBEDO = tint.rgb * mix(mean, below, sun_share) * light_gain * shade;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	float lit = exp(-max(world_y - fire_base_y, 0.0) / fire_falloff);
	EMISSION = fire_color * fire_glow * lit * below * shade;
	float density = clamp((tex.a - cut) / max(1.0 - cut, 0.05), 0.0, 1.0);
	float rim = 1.0 - smoothstep(0.72, 1.0, length(corner_uv * 2.0 - 1.0));
	ALPHA = min(density * opacity * thick, 1.0) * COLOR.a * rim;
}
