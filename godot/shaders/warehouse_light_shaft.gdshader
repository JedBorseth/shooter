// Moonlight falling through the smoke in Warehouse's roof breach
// (scripts/warehouse_atmosphere.gd builds the beams), added as light. Each
// beam is one sheet that turns about its own axis to face the camera, so a
// single layer reads as a shaft of light from any side: VERTEX is a point on
// the beam's axis (its top at the roof, its foot on the floor), UV.x says
// which edge, UV2.x is the beam's width. UV.y runs from the roof (0) to the
// floor (1). Dust and smoke drift through it from one noise texture; it fades
// to nothing at the floor and near the camera. No depth read: reading the
// depth texture makes the renderer copy the depth buffer every frame.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.5, 0.6, 0.84);
uniform vec3 axis = vec3(0.68, -0.62, -0.39);
uniform float energy = 0.05;
uniform float near_fade_start = 0.8;
uniform float near_fade_end = 4.0;

varying float v_seed;

void vertex() {
	vec3 to_camera = CAMERA_POSITION_WORLD - (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 side = normalize(cross(normalize(axis), to_camera));
	VERTEX += (inverse(mat3(MODEL_MATRIX)) * side) * (UV.x - 0.5) * UV2.x;
	v_seed = UV2.y;
}

void fragment() {
	// Soft across the beam, brightest under the roof, gone at the floor.
	float across = 1.0 - abs(UV.x * 2.0 - 1.0);
	across = across * across * (3.0 - 2.0 * across);
	float along = smoothstep(0.0, 0.08, UV.y) * (1.0 - UV.y) * (1.0 - UV.y);
	// Streaks along the beam (the breach's ragged edge) with smoke drifting
	// down through them: one fetch, stretched along the beam.
	float n = texture(noise, vec2(UV.x * 0.9 + v_seed, UV.y * 0.25 - TIME * 0.03)).r;
	float dust = 0.35 + 0.9 * n;
	float near = smoothstep(near_fade_start, near_fade_end, -VERTEX.z);
	ALBEDO = tint * energy * across * along * dust * near;
}
