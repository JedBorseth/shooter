// Grit a bullet knocks out of a surface: a fleck drawn as a short streak
// along its flight (the particle's Y axis, with align_y), turned to face the
// camera, so a burst of them reads as fast debris, not dots: solid at its
// head, tapering and fading behind it like a motion smear. In the colour of
// the surface's chips (the particle's colour, darker than its dust), lit by
// the scene per vertex with its normal tipped toward the sky, like the puffs.
// Close to the camera a fleck is held to at most `max_view` radians long and
// `max_width` wide on screen and fades out nearer than `near_fade` metres, so
// one flying past the lens never shows as a big flat bar.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform;

uniform float max_view = 0.1;
uniform float max_width = 0.01;
uniform vec2 near_fade = vec2(0.1, 0.35);

varying float near;

void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	float scale = max(length(axis), 0.0001);
	axis /= scale;
	vec3 centre = MODEL_MATRIX[3].xyz;
	float dist = distance(CAMERA_POSITION_WORLD, centre);
	near = smoothstep(near_fade.x, near_fade.y, dist);
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - centre);
	vec3 side = cross(axis, to_camera);
	side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	float width = length(MODEL_MATRIX[0].xyz);
	// The quad's size is in VERTEX; the node's scale only multiplies it. Held
	// to `max_view` and `max_width` of the view at this distance.
	float along = clamp(VERTEX.y * scale, -0.5 * max_view * dist, 0.5 * max_view * dist);
	float across = clamp(VERTEX.x * width, -0.5 * max_width * dist, 0.5 * max_width * dist);
	vec3 world = centre + axis * along + side * across;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	NORMAL = normalize(mat3(VIEW_MATRIX) * normalize(mix(to_camera, vec3(0.0, 1.0, 0.0), 0.6)));
}

void fragment() {
	// UV.y is 0 at the leading end (+Y, the way it flies) and 1 at the
	// trailing one: the fleck is solid at its head and smears out behind,
	// tapering and thinning, so a burst reads as motion-blurred grit rather
	// than a spill of flat matchsticks.
	float t = UV.y;
	float across = 1.0 - abs(UV.x * 2.0 - 1.0) / mix(1.0, 0.35, t);
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = COLOR.a * smoothstep(0.0, 0.5, across) * mix(1.0, 0.15, t) * near;
}
