// A zombie's eye glow (rust/game/src/character/rig.rs: add_zombie_eyes): a
// small camera-facing card on each eye, a hot core in a soft halo, added
// over the scene, as Black Ops' zombies' eyes burn in the dark.
//
// - The card is pulled a few centimetres toward the camera, so the lids and
//   brow do not swallow it, and it is depth tested, so a head turned away or
//   a wall hides it.
// - Past a few metres it keeps a minimum size on screen (`min_pixels`), so a
//   zombie's eyes still read as two points of light at 15-30 m, where the eye
//   itself is under a pixel.
// - Far off, the two cards are held at least `min_gap` pixels apart (each
//   pushed out along the line between the eyes, `side`), and the halo
//   tightens as the card grows, so at 15 m the pair still reads as two
//   points instead of merging into one bar.
// - Unshaded, additive, no depth write, no shadow: one cheap draw per eye.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform vec3 colour : source_color = vec3(1.0, 0.62, 0.15);
uniform float energy = 6.0;
// Half-size of the card at close range (m).
uniform float radius = 0.015;
// Smallest radius on screen, in pixels.
uniform float min_pixels = 2.8;
// How far the card is pulled toward the camera (m).
uniform float pull = 0.035;
// Least distance on screen (pixels) between the two eyes' centres.
uniform float min_gap = 5.0;
// This eye's offset from the point between the eyes, in the card's parent
// space (set per card by rig.rs; zero leaves the card where it is).
instance uniform vec3 side = vec3(0.0);

varying vec2 offset;
varying float dim;
varying float tight;

void vertex() {
	offset = VERTEX.xy * 2.0;
	vec4 centre = MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0);
	// One pixel's width in metres here: a metre across the view, projected
	// (as `tracer_head.gdshader` does; 2 * depth / (P[1][1] * height) came
	// out 10 to 40 times too small in Godot 4.7, so the floor never held).
	vec4 c0 = PROJECTION_MATRIX * centre;
	vec4 c1 = PROJECTION_MATRIX * (centre + vec4(1.0, 0.0, 0.0, 0.0));
	vec2 span = (c1.xy / max(c1.w, 1e-4) - c0.xy / max(c0.w, 1e-4)) * 0.5 * VIEWPORT_SIZE;
	float pixel = 1.0 / max(length(span), 1e-3);
	float r = max(radius, min_pixels * pixel);
	// Grown past its true size it dims a little, so a far eye is a steady
	// point of light rather than a bigger, brighter blob.
	dim = mix(1.0, radius / r, 0.35);
	// Grown, the halo is drawn tighter, so two grown cards side by side
	// keep a dark gap between them.
	tight = clamp((r / radius - 1.0) * 0.5, 0.0, 1.0);
	// Held apart: the eye's offset from the middle as it shows on screen;
	// when it is shorter than half the gap, the card moves out along it.
	vec3 apart = mat3(MODELVIEW_MATRIX) * side;
	vec2 shown = apart.xy;
	float half_gap = length(shown) / pixel;
	vec2 out_dir = half_gap > 1e-3 ? shown / length(shown) : vec2(0.0);
	float push = max(0.5 * min_gap - half_gap, 0.0) * pixel;
	vec3 toward = -normalize(centre.xyz);
	vec3 view = centre.xyz + toward * pull + vec3(out_dir * push, 0.0) + vec3(offset * r, 0.0);
	POSITION = PROJECTION_MATRIX * vec4(view, 1.0);
}

void fragment() {
	float d = length(offset);
	float core = 1.0 - smoothstep(0.0, 0.35, d);
	float halo = pow(max(1.0 - d, 0.0), mix(3.0, 6.0, tight)) * 0.35;
	float a = core + halo;
	if (a <= 0.001) {
		discard;
	}
	ALBEDO = (colour * halo + mix(colour, vec3(1.0, 0.95, 0.8), core * 0.6) * core) * energy * dim;
}
