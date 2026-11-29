// The sniper scope's lens catching light (scripts/scope_overlay.gd), added
// over the picture after `scope.gdshader` darkens it: a faint cool crescent
// of reflected sky along the upper rim of the glass, and a softer warm one
// low on the opposite side, the way a coated objective throws back the light
// behind the shooter in Black Ops 3's and Modern Warfare's scope overlays.
// Both slide against the eye's offset, as a reflection in the glass would.
shader_type canvas_item;
render_mode unshaded, blend_add;

uniform float radius = 0.46;
uniform vec2 eye = vec2(0.0);
uniform float open : hint_range(0.0, 1.0) = 1.0;
// How bright the crescents are at their middle.
uniform float strength = 0.07;
uniform float viewmodel_span = 1.041134;
global uniform vec4 viewmodel_scope_lens;

void fragment() {
	vec2 size = 1.0 / SCREEN_PIXEL_SIZE;
	vec2 centre = size * 0.5;
	float lens_radius = radius;
	if (viewmodel_scope_lens.w > 0.0) {
		centre += vec2(viewmodel_scope_lens.x, -viewmodel_scope_lens.y) / viewmodel_span * size.y;
		lens_radius = viewmodel_scope_lens.w / viewmodel_span;
	}
	vec2 p = (FRAGCOORD.xy - centre) / (size.y * lens_radius);
	float d = length(p);
	float inside = 1.0 - smoothstep(0.95, 0.99, d);
	// Screen y grows down: the upper rim is p.y < 0.
	vec2 q = p + eye * 0.25;
	float upper = smoothstep(0.62, 0.9, length(q)) * smoothstep(0.1, -0.75, q.y + q.x * 0.35);
	float lower = smoothstep(0.7, 0.93, length(q)) * smoothstep(0.35, 0.95, q.y - q.x * 0.3) * 0.5;
	vec3 colour = vec3(0.55, 0.7, 0.85) * upper + vec3(0.85, 0.7, 0.5) * lower;
	COLOR = vec4(colour * strength * inside * open, 1.0);
}
