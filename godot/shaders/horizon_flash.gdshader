// Distant horizon explosion flash & fireball plume (visual only, additive).
// Rendered far beyond the fence so distant battles/fires flash on the skyline
// without redrawing the sky cubemap every frame.
shader_type spatial;
// No scene fog: on an added card it would add the fog's colour over the whole
// quad, a lit rectangle on the skyline while the flash plays.
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform sampler2D fireball_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float intensity = 0.0;
uniform float progress = 0.0;
uniform vec3 flash_color : source_color = vec3(1.0, 0.42, 0.12);
// How much of it the haze lets through (the fog used to dim it as much).
uniform float through_haze = 0.3;

void vertex() {
	vec3 centre = MODEL_MATRIX[3].xyz;
	vec3 to_camera = CAMERA_POSITION_WORLD - centre;
	to_camera.y = 0.0;
	vec3 forward = length(to_camera) > 0.001 ? normalize(to_camera) : vec3(0.0, 0.0, 1.0);
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), forward));
	float width = length(MODEL_MATRIX[0].xyz);
	float height = length(MODEL_MATRIX[1].xyz);
	vec3 world = centre + right * VERTEX.x * width + vec3(0.0, 1.0, 0.0) * (VERTEX.y + 0.5) * height;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(world, 1.0);
}

void fragment() {
	// Radial atmospheric horizon glow + rising fireball flipbook cell.
	vec2 d = (UV - vec2(0.5, 0.78)) * vec2(1.4, 1.9);
	float halo = exp(-dot(d, d) * 3.2) * (1.0 - smoothstep(0.85, 1.0, UV.y));
	// Sample an early-to-mid frame of the 8x8 fireball flipbook.
	float frame = clamp(floor(progress * 18.0), 0.0, 17.0);
	vec2 cell = vec2(mod(frame, 8.0), floor(frame / 8.0));
	vec2 fuv = (clamp(UV * vec2(1.5, 1.35) - vec2(0.25, 0.25), 0.0, 1.0) + cell) / 8.0;
	vec4 fb = texture(fireball_tex, fuv);
	float plume = fb.a * smoothstep(0.0, 0.15, 1.0 - UV.y) * (1.0 - smoothstep(0.75, 1.0, 1.0 - UV.y));
	vec3 col = flash_color * halo * 1.4 + mix(flash_color, vec3(1.0, 0.85, 0.45), fb.r) * plume * 2.2;
	ALBEDO = col * intensity * through_haze;
}
