// A flashbang's burst: a camera-facing quad that plays the Blender-rendered
// flipbook (`assets/textures/effects/flash_burst_{a,b}.png`,
// `tools/build_flipbooks.py`: 16 cells of 256 px over its first third of a
// second) once: a white-hot core that flares and dies, a spray of thin
// bright rays, and a ball of grey smoke bursting out round them. The core's
// and the rays' light is the b atlas's alpha (stored premultiplied), added
// over what is behind at an HDR brightness for the bloom; the smoke is a
// six-way lightmap (`sixway.gdshaderinc`) lit by the scene per vertex and
// shaped by the sun's direction (`sun_direction`), so it is grey in the sun
// and dark in shade. `progress` (0 to 1, per flash) picks the frame; the
// flash's script drives it and hands the smoke on to its lingering puff.
shader_type spatial;
render_mode blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform, diffuse_lambert_wrap;

#include "res://shaders/sixway.gdshaderinc"

uniform sampler2D flipbook : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D flipbook_b : source_color, filter_linear_mipmap, repeat_disable;
/// The core's and the rays' colour and HDR brightness.
uniform vec3 glow_color : source_color = vec3(1.0, 0.98, 0.95);
uniform float glow_energy = 14.0;
uniform vec3 smoke_tint : source_color = vec3(0.78, 0.78, 0.77);
uniform vec3 sun_direction = vec3(0.35, 0.8, 0.45);
uniform float sun_share = 0.55;
uniform float light_gain = 2.4;
/// How much of the smoke shows (it hands over to the puff's billows).
uniform float smoke_opacity = 1.0;
/// Where the flash is in its burst (0 to 1).
instance uniform float progress = 0.0;
/// Fades the whole burst out (1 shows it).
instance uniform float shown = 1.0;

varying float blend;
varying vec2 next_uv;
varying vec3 sun_cell;

void vertex() {
	float size = length(MODEL_MATRIX[0].xyz);
	vec3 at = MODEL_MATRIX[3].xyz
		+ (normalize(INV_VIEW_MATRIX[0].xyz) * VERTEX.x + normalize(INV_VIEW_MATRIX[1].xyz) * VERTEX.y) * size;
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
	float time = clamp(progress, 0.0, 1.0) * 15.0;
	float frame = min(floor(time), 15.0);
	float after = min(frame + 1.0, 15.0);
	blend = fract(time);
	vec2 base = UV;
	UV = (base + vec2(mod(frame, 4.0), floor(frame / 4.0))) * 0.25;
	next_uv = (base + vec2(mod(after, 4.0), floor(after / 4.0))) * 0.25;
	sun_cell = normalize(mat3(VIEW_MATRIX) * normalize(sun_direction));
}

void fragment() {
	vec4 a = mix(texture(flipbook, UV), texture(flipbook, next_uv), blend);
	vec4 b = mix(texture(flipbook_b, UV), texture(flipbook_b, next_uv), blend);
	float lit = mix(sixway_ambient(a, b), sixway_light(a, b, sun_cell), sun_share);
	ALBEDO = smoke_tint * lit * light_gain;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	// Light (not multiplied by the coverage: it adds over what is behind).
	EMISSION = glow_color * sixway_glow(b) * glow_energy * shown;
	ALPHA = a.a * smoke_opacity * shown;
	// The smoke's light is scaled by its coverage (premultiplied); the glow
	// above is not.
	PREMUL_ALPHA_FACTOR = ALPHA;
}
