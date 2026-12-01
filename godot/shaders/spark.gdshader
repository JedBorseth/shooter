// A spark from a bullet impact: a thin glowing streak along the particle's
// velocity (the particle's Y axis, with align_y), turned to face the camera.
// HDR bright, so the glow pass blooms it. Close to the camera a spark is
// held to at most `max_view` radians long and `max_width` wide on screen, and
// fades out nearer than `near_fade` metres, as Call of Duty's do: one flying
// past the lens reads as a quick fleck, never a thick orange bar across the
// view.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 color : source_color = vec4(1.0, 0.75, 0.4, 1.0);
uniform float energy = 4.0;
uniform float max_view = 0.14;
uniform float max_width = 0.01;
uniform vec2 near_fade = vec2(0.1, 0.35);

varying float near;

void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	float len = max(length(axis), 0.0001);
	axis /= len;
	vec3 centre = MODEL_MATRIX[3].xyz;
	float dist = distance(CAMERA_POSITION_WORLD, centre);
	near = smoothstep(near_fade.x, near_fade.y, dist);
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - centre);
	vec3 side = cross(axis, to_camera);
	side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	float width = length(MODEL_MATRIX[0].xyz);
	// The quad's size is in VERTEX; the node's scale only multiplies it. Held
	// to `max_view` and `max_width` of the view at this distance.
	float along = clamp(VERTEX.y * len, -0.5 * max_view * dist, 0.5 * max_view * dist);
	float across = clamp(VERTEX.x * width, -0.5 * max_width * dist, 0.5 * max_width * dist);
	vec3 world = centre + axis * along + side * across;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(world, 1.0));
}

void fragment() {
	float across = 1.0 - abs(UV.x * 2.0 - 1.0);
	float along = 1.0 - UV.y;
	ALBEDO = color.rgb * energy * across * (0.4 + 0.6 * along) * COLOR.a * near;
}
