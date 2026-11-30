// Drifting ash flakes and occasional glowing cinders in the air.
// Alpha-blended billboards, no depth write. The ash is lit, so it shows only
// where a fire or the moon lights it, as real ash does at night; the cinders
// glow on their own. Flakes fade out within a couple of metres of the camera:
// a flake brushing past the lens would fill the frame as a soft grey disc,
// which reads as dirt on the lens rather than ash in the air.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, shadows_disabled, specular_disabled;

// Distances from the camera, in metres, over which a flake fades in.
uniform float near_fade_start = 0.9;
uniform float near_fade_end = 2.4;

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
	// Lit like a thin flake facing the camera.
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	// Irregular flake silhouette.
	float r = length(p * vec2(1.0, 1.35)) + 0.22 * sin(atan(p.y, p.x) * 3.0 + v_seed * 6.28);
	float mask = 1.0 - smoothstep(0.55, 0.95, r);
	// Roughly one in nine flakes is a glowing cinder.
	float cinder = step(0.89, v_seed);
	vec3 ash_col = mix(vec3(0.22, 0.21, 0.2), vec3(0.5, 0.47, 0.44), fract(v_seed * 7.3));
	ALBEDO = ash_col * COLOR.rgb * (1.0 - cinder);
	ROUGHNESS = 1.0;
	BACKLIGHT = vec3(0.35) * (1.0 - cinder);
	EMISSION = vec3(2.1, 0.65, 0.14) * cinder * COLOR.rgb;
	float near = smoothstep(near_fade_start, near_fade_end, -VERTEX.z);
	ALPHA = mask * COLOR.a * near;
}
