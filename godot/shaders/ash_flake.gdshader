// Drifting ash flakes and occasional faintly glowing cinders in the air.
// Unshaded, no depth read, cheap alpha-blended billboards.
shader_type spatial;
render_mode blend_mix, unshaded, cull_disabled, depth_draw_never, shadows_disabled;

varying float v_seed;

void vertex() {
	mat4 billboard = mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	float scale = length(MODEL_MATRIX[0].xyz);
	// Slight tumble wobble per flake.
	float id = float(INSTANCE_ID);
	v_seed = fract(id * 0.6180339);
	float ang = TIME * (0.9 + v_seed * 1.6) + id;
	float ca = cos(ang);
	float sa = sin(ang);
	mat4 rot = mat4(
		vec4(ca * scale, sa * scale, 0.0, 0.0),
		vec4(-sa * scale * 0.65, ca * scale * 0.65, 0.0, 0.0),
		vec4(0.0, 0.0, scale, 0.0),
		vec4(0.0, 0.0, 0.0, 1.0)
	);
	MODELVIEW_MATRIX = VIEW_MATRIX * billboard * rot;
}

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	// Irregular flake silhouette.
	float r = length(p * vec2(1.0, 1.35)) + 0.22 * sin(atan(p.y, p.x) * 3.0 + v_seed * 6.28);
	float mask = 1.0 - smoothstep(0.55, 0.95, r);
	// Roughly one in nine flakes is a dim glowing ember cinder.
	float cinder = step(0.89, v_seed);
	vec3 ash_col = mix(vec3(0.18, 0.17, 0.16), vec3(0.42, 0.39, 0.36), fract(v_seed * 7.3));
	vec3 ember_col = vec3(2.1, 0.65, 0.14);
	ALBEDO = mix(ash_col, ember_col, cinder) * COLOR.rgb;
	ALPHA = mask * COLOR.a;
}
