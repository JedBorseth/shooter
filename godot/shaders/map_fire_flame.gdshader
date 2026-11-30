// Map fire flames: upright billboarded tongues from Warehouse's oil-fire flipbook,
// glowing in HDR so the fire cores bloom. Unlike combat fire_flame.gdshader,
// this avoids reading hint_depth_texture so always-on map fires never trigger a
// full-screen depth copy on Low/Medium; base and top softness come from UV fade
// evaluated in fragment().
// The scene's fog is off: on an added card the renderer adds the fog's colour
// across the whole quad (a glowing rectangle round every flame in Warehouse's
// smoke ceiling), so the flames fade with distance here instead.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

uniform sampler2D flipbook : source_color, filter_linear, repeat_disable;
uniform int frames_across = 8;
uniform int frames_down = 4;
uniform float speed = 22.0;
uniform float energy = 3.6;
uniform vec3 hot_tint : source_color = vec3(1.0, 0.78, 0.38);
// How fast the flames fade into the haze with distance (per metre), matching
// the map's depth fog (materials/warehouse/warehouse_environment.tres).
uniform float haze = 0.02;

varying float v_height;
varying float v_across;

void vertex() {
	vec3 centre = MODEL_MATRIX[3].xyz;
	vec3 to_camera = CAMERA_POSITION_WORLD - centre;
	vec3 flat_dir = vec3(to_camera.x, 0.0, to_camera.z);
	vec3 forward = length(flat_dir) > 0.001 ? normalize(flat_dir) : vec3(0.0, 0.0, 1.0);
	// Seen from well below (the roof's fires from the floor), an upright card
	// foreshortens into a short, wide slab: lean it back toward the camera.
	vec3 view_dir = normalize(to_camera);
	float below = smoothstep(0.3, 0.85, -view_dir.y) * 0.75;
	forward = normalize(mix(forward, view_dir, below));
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), forward));
	vec3 up = cross(forward, right);
	float width = length(MODEL_MATRIX[0].xyz);
	float height = length(MODEL_MATRIX[1].xyz);
	vec3 world = centre + right * VERTEX.x * width + up * (VERTEX.y + 0.5) * height;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	// Pass normalized vertical height (0 at foot, 1 at tip) to fragment().
	v_height = 1.0 - UV.y;
	v_across = UV.x;
	float total = float(frames_across * frames_down);
	float frame = mod(floor(TIME * speed + float(INSTANCE_ID) * 7.0), total);
	UV = (UV + vec2(mod(frame, float(frames_across)), floor(frame / float(frames_across))))
		/ vec2(float(frames_across), float(frames_down));
}

void fragment() {
	vec4 tex = texture(flipbook, UV);
	// Faded at the sides too: a flipbook frame that fills its card's width
	// would cut off in hard vertical edges, a lit rectangle round the flame.
	float edge = smoothstep(0.0, 0.14, v_height) * (1.0 - smoothstep(0.88, 1.0, v_height))
		* smoothstep(0.0, 0.18, v_across) * (1.0 - smoothstep(0.82, 1.0, v_across));
	float mask = tex.a * edge * COLOR.a;
	float seen = exp(-haze * length(VERTEX));
	ALBEDO = tex.rgb * hot_tint * COLOR.rgb * energy * mask * seen;
}
