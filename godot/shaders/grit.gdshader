// Grit a bullet knocks out of a surface: a fleck drawn as a short streak
// along its flight (the particle's Y axis, with align_y), turned to face the
// camera, so a burst of them reads as fast debris, not dots. In the colour of
// the surface's chips (the particle's colour, darker than its dust), lit by
// the scene per vertex with its normal tipped toward the sky, like the puffs.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, vertex_lighting, skip_vertex_transform;

void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	float scale = max(length(axis), 0.0001);
	axis /= scale;
	vec3 centre = MODEL_MATRIX[3].xyz;
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - centre);
	vec3 side = cross(axis, to_camera);
	side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	float width = length(MODEL_MATRIX[0].xyz);
	vec3 world = centre + axis * VERTEX.y * scale + side * VERTEX.x * width;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	NORMAL = normalize(mat3(VIEW_MATRIX) * normalize(mix(to_camera, vec3(0.0, 1.0, 0.0), 0.6)));
}

void fragment() {
	float across = 1.0 - abs(UV.x * 2.0 - 1.0);
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = COLOR.a * smoothstep(0.0, 0.5, across);
}
