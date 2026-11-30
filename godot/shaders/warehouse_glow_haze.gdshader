// Firelight in smoky air: a soft camera-facing glow round each of Warehouse's
// fires, as the haze around a real fire catches its light. One MultiMesh
// draws them all (scripts/warehouse_atmosphere.gd): each instance's colour is
// its tint and strength, its custom data (x) its flicker phase and (y) the
// height of the ground under the fire. Added light, no depth write, and no
// depth read (reading the depth texture makes the renderer copy the depth
// buffer every frame): the glow fades out toward the ground, where the floor
// would cut the card, and close to the camera.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

// Metres over the ground across which the glow fades in.
uniform float ground_fade = 1.2;
// Distances from the camera over which it fades in.
uniform float near_fade_start = 0.6;
uniform float near_fade_end = 2.5;
uniform float energy = 1.0;

varying float v_phase;
varying float v_height;
varying float v_flicker;

void vertex() {
	// Face the camera, keep the instance's scale.
	float sx = length(MODEL_MATRIX[0].xyz);
	float sy = length(MODEL_MATRIX[1].xyz);
	vec3 centre = MODEL_MATRIX[3].xyz;
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	vec3 world = centre + right * VERTEX.x * sx + up * VERTEX.y * sy;
	// Pull the card toward the camera by half its size so it is not clipped
	// by the floor or the fire's own wreck.
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - centre);
	world += to_cam * min(sx, sy) * 0.35;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(world, 1.0);
	v_phase = INSTANCE_CUSTOM.x;
	v_height = world.y - INSTANCE_CUSTOM.y;
	v_flicker = INSTANCE_CUSTOM.z;
}

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	// Taller than wide: the glow hangs a little above the flames.
	float r2 = dot(p, p);
	// A gaussian that is all but gone at the card's edge, so no rim shows.
	float glow = exp(-r2 * 4.5) * (1.0 - smoothstep(0.6, 1.0, sqrt(r2)));
	// Slow flicker, the fire's light breathing.
	float t = TIME + v_phase;
	float flicker = mix(1.0, 0.82 + 0.1 * sin(t * 7.1) + 0.08 * sin(t * 12.7 + 1.3), v_flicker);
	float soft = smoothstep(0.15, ground_fade, v_height);
	float near = smoothstep(near_fade_start, near_fade_end, -VERTEX.z);
	ALBEDO = COLOR.rgb * COLOR.a * glow * flicker * soft * near * energy;
}
