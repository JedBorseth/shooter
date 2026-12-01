// A spark from a bullet impact: a burning fleck of metal smeared into a
// streak by its own speed, as Call of Duty's metal hits throw them (Modern
// Warfare's and Black Ops 3's: short, needle-thin, a white-hot head and a
// tail that tapers to a point and cools to orange-red). The quad is turned
// to face the camera along the particle's velocity (its Y axis, with
// align_y); the head sits at the particle and the tail trails behind it.
// Fast and long when thrown, the streak shortens as the spark slows and
// cools, each spark its own length. HDR bright, so the glow pass blooms the
// head. Close to the camera a spark is held to at most `max_view` radians
// long and `max_width` wide on screen, and fades out nearer than
// `near_fade` metres: one flying past the lens reads as a quick fleck,
// never a thick orange bar across the view.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;

/// The tail's colour (per surface, set by `impact.gd`) and the head's.
uniform vec4 color : source_color = vec4(1.0, 0.75, 0.4, 1.0);
uniform vec4 head_color : source_color = vec4(1.0, 0.93, 0.72, 1.0);
uniform float energy = 4.0;
/// How much brighter than the tail the head burns (impacts: hot enough
/// that the tone mapper takes it to white, as Modern Warfare's heads read).
uniform float head_gain = 1.6;
uniform float max_view = 0.14;
uniform float max_width = 0.01;
uniform vec2 near_fade = vec2(0.1, 0.35);
/// The streak's length at the start and the end of its life, as a share of
/// the quad's (bullet sparks: long while fast, short once slowed), and how
/// much one spark's length differs from the next (0: all alike).
uniform vec2 stretch = vec2(1.0, 1.0);
uniform float vary = 0.0;

varying float near;
varying float heat;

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
	// The particle's life (0 to 1), and a fixed random share per spark.
	float life = clamp(INSTANCE_CUSTOM.y, 0.0, 1.0);
	float pick = fract(sin(float(INSTANCE_ID) * 12.9898 + 4.1) * 43758.547);
	heat = 1.0 - life;
	// The quad's size is in VERTEX; the node's scale only multiplies it. The
	// head (UV.y 0) sits at the particle, the tail behind it. Held to
	// `max_view` and `max_width` of the view at this distance.
	float full = 2.0 * abs(VERTEX.y) * len * mix(stretch.y, stretch.x, heat) * mix(1.0 - vary, 1.0 + vary * 0.5, pick);
	float along = -UV.y * min(full, max_view * dist);
	float across = clamp(VERTEX.x * width, -0.5 * max_width * dist, 0.5 * max_width * dist);
	vec3 world = centre + axis * along + side * across;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(world, 1.0));
}

void fragment() {
	// UV.y: 0 at the head, 1 at the tail's tip. The streak tapers from the
	// head's full width to a point.
	float t = UV.y;
	float half_width = mix(1.0, 0.08, t);
	float x = abs(UV.x * 2.0 - 1.0) / half_width;
	float body = 1.0 - smoothstep(0.25, 1.0, x);
	// A hot round head, the tail dimming toward its tip.
	float head = exp(-t * t * 90.0);
	float tail = pow(1.0 - t, 1.2);
	// The head burns white-yellow, the tail cools to the surface's colour
	// and, late in the spark's life, toward red.
	vec3 cool = mix(color.rgb * vec3(1.0, 0.55, 0.4), color.rgb, heat);
	vec3 rgb = mix(head_color.rgb, cool, smoothstep(0.0, 0.35, t));
	float glow = body * (head * head_gain + tail * 1.0) * mix(0.55, 1.0, heat);
	ALBEDO = rgb * energy * glow * COLOR.a * near;
}
