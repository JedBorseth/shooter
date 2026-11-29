// Subtle heat shimmer above large fires (High preset only via graphics_high_only;
// High already copies the screen for the lens pass). Warps the screen slightly
// with scrolling upward procedural noise inside a soft oval mask.
shader_type spatial;
render_mode blend_mix, unshaded, cull_disabled, depth_draw_never, shadows_disabled;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D noise_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float strength = 0.0055;
uniform float rise_speed = 0.85;

void vertex() {
	vec3 centre = MODEL_MATRIX[3].xyz;
	vec3 to_camera = CAMERA_POSITION_WORLD - centre;
	to_camera.y = 0.0;
	vec3 forward = length(to_camera) > 0.001 ? normalize(to_camera) : vec3(0.0, 0.0, 1.0);
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), forward));
	float width = length(MODEL_MATRIX[0].xyz);
	float height = length(MODEL_MATRIX[1].xyz);
	vec3 world = centre + right * VERTEX.x * width + vec3(0.0, 1.0, 0.0) * VERTEX.y * height;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(world, 1.0);
}

void fragment() {
	vec2 d = (UV - 0.5) * 2.0;
	float mask = 1.0 - smoothstep(0.25, 1.0, length(d));
	float n1 = texture(noise_tex, vec2(UV.x * 1.4, UV.y * 1.1 + TIME * rise_speed)).r - 0.5;
	float n2 = texture(noise_tex, vec2(UV.x * 2.1 + 0.37, UV.y * 1.8 + TIME * rise_speed * 1.4)).r - 0.5;
	vec2 offset = vec2(n1, n2) * strength * mask;
	ALBEDO = texture(screen_tex, clamp(SCREEN_UV + offset, vec2(0.002), vec2(0.998))).rgb;
	ALPHA = mask * 0.85;
}
