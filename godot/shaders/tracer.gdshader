// Bullet tracer: a ribbon along the round's path, turned to face the camera,
// drawn the way Black Ops 3 and Modern Warfare draw theirs: a white-hot core
// inside a wide orange-red glow, hottest and thickest just behind the head and
// cooling to a thin red tail, hot enough to read against a sunlit sky and to
// bloom. The burning round itself is a separate glow at the head
// (`tracer_head.gdshader`). The mesh is a unit quad: its Y runs from the tail
// (-0.5) to the head (+0.5) and the node's Y axis is scaled to the streak's
// length, its X axis to the core's width. However far away it is, the core
// stays at least `min_pixels` wide, dimmed only a little, so a distant tracer
// reads as a steady line instead of flickering in and out between pixels;
// the glow is drawn `glow_width` times as wide round it.
// Under temporal antialiasing (High, or FSR 2) the floor is wider: TAA keeps
// most of the last frame's sky behind a streak a few pixels wide that jumps
// metres a frame, so a far tracer faded to a broken hair. Within a couple of
// metres of the camera it fades out, so a round passing the lens is a quick
// flick rather than a wide orange bar across the view.
// HDR, so it blooms like a muzzle flash, and premultiplied: the glow also
// covers a little of what is behind it, so against a bright blue sky it
// still reads orange instead of adding up to white. No fog: the scene's
// haze would be added across the whole quad and show as a grey box.
shader_type spatial;
render_mode blend_premul_alpha, unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, fog_disabled;

/// The glow's colour near the head, and toward the tail.
uniform vec4 color : source_color = vec4(1.0, 0.4, 0.08, 1.0);
uniform vec4 tail_color : source_color = vec4(1.0, 0.16, 0.03, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.82, 0.58, 1.0);
/// The core's brightness, and the glow's at its middle.
uniform float energy = 14.0;
uniform float glow_energy = 4.5;
/// The glow's width, in core widths.
uniform float glow_width = 6.0;
uniform float min_pixels = 3.0;
/// The pixel floor under temporal antialiasing.
uniform float min_pixels_temporal = 5.0;
/// Closer to the camera than these (metres), the streak fades out.
uniform vec2 near_fade = vec2(0.4, 2.0);
global uniform float temporal_aa;
/// How much of what is behind the glow and the core it covers.
uniform float glow_cover = 0.8;
uniform float core_cover = 0.9;
/// How much of the streak, from the tail, fades in.
uniform float tail_fade = 0.85;

varying float thin;

void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	float len = max(length(axis), 0.0001);
	axis /= len;
	float width = length(MODEL_MATRIX[0].xyz);
	vec3 point = MODEL_MATRIX[3].xyz + axis * VERTEX.y * len;
	vec3 to_camera = normalize(CAMERA_POSITION_WORLD - point);
	vec3 side = cross(axis, to_camera);
	side = length(side) > 0.001 ? normalize(side) : normalize(cross(axis, vec3(0.0, 1.0, 0.1)));
	// One pixel's width in metres here: a metre across the ribbon, projected
	// (depth / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y) came out an order
	// of magnitude small in Godot 4.7, so the floor never held).
	vec4 c0 = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(point, 1.0));
	vec4 c1 = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(point + side, 1.0));
	vec2 span = (c1.xy / max(c1.w, 1e-4) - c0.xy / max(c0.w, 1e-4)) * 0.5 * VIEWPORT_SIZE;
	float pixel = 1.0 / max(length(span), 1e-3);
	float core = max(width, mix(min_pixels, min_pixels_temporal, temporal_aa) * pixel);
	// Widened past its true width, it dims so it carries the same light.
	thin = width / core;
	VERTEX = (VIEW_MATRIX * vec4(point + side * VERTEX.x * core * glow_width, 1.0)).xyz;
}

void fragment() {
	// Across the ribbon in core half-widths: 0 in the middle, `glow_width`
	// at the edge.
	float across = abs(UV.x * 2.0 - 1.0) * glow_width;
	// UV.y is 0 at the head and 1 at the tail.
	float t = UV.y;
	// The core and glow taper toward the tail: full just behind the head,
	// half as wide at the tail.
	float taper = mix(1.0, 0.5, smoothstep(0.1, 1.0, t));
	float a = across / taper;
	// Widened to a couple of pixels, a soft core would fall between pixel
	// centres: it stays solid out to its edge.
	float core = 1.0 - smoothstep(mix(0.2, 0.6, 1.0 - thin), 1.0, a);
	float glow = exp(-a * a * 0.12) * (1.0 - smoothstep(0.75, 1.0, across / glow_width));
	float along = 1.0 - smoothstep(1.0 - tail_fade, 1.0, t);
	// Brightest just behind the head; the very tip fades in over a few
	// centimetres so the streak does not end in a hard cut.
	// A long, smooth ramp: a short steep one saturated the core into a
	// visible step a quarter of the way back.
	float head = smoothstep(0.0, 0.02, t) * (1.0 + 0.8 * (1.0 - smoothstep(0.0, 0.6, t)));
	// Far away it dims only a little: a tracer at range still reads.
	float light = along * head * mix(1.0, thin, 0.15) * smoothstep(near_fade.x, near_fade.y, length(VERTEX));
	vec3 glow_rgb = mix(color.rgb, tail_color.rgb, smoothstep(0.1, 0.9, t));
	// The core cools from white-hot to orange along the streak.
	vec3 core_rgb = mix(core_color.rgb, color.rgb, smoothstep(0.3, 1.0, t));
	ALBEDO = (core_rgb * core * energy + glow_rgb * glow * glow_energy) * light;
	ALPHA = clamp(max(core * core_cover, glow * glow_cover) * light, 0.0, 1.0);
}
