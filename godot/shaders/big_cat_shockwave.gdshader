// Expanding ground-hugging shockwave ring for The Big Cat's yowl.
// Additive, unshaded, no depth read so Low and Medium pay zero extra frame passes.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 color : source_color = vec4(0.45, 0.85, 1.0, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.0;
uniform float energy = 2.6;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	// Ring radius grows from inner core to edge over `progress`.
	float ring_r = mix(0.12, 0.96, progress);
	float width = mix(0.14, 0.08, progress);
	float angle = atan(p.y, p.x);
	// Subtle organic ripple along the rim so it reads as an acoustic wave, not a stencil.
	float ripple = 1.0 + 0.04 * sin(angle * 9.0 + progress * 12.0)
			+ 0.025 * cos(angle * 17.0 - progress * 8.0);
	float d = abs(r * ripple - ring_r);
	float band = 1.0 - smoothstep(0.0, width, d);
	// Sharp bright leading edge, softer inner wake.
	float lead = 1.0 - smoothstep(0.0, width * 0.35, d);
	float fade = (1.0 - progress) * (1.0 - progress * 0.5);
	float clip = 1.0 - smoothstep(0.95, 1.0, r);
	float intensity = (band * 0.55 + lead * 0.85) * fade * clip;
	ALBEDO = color.rgb * energy * intensity;
	ALPHA = clamp(intensity, 0.0, 1.0);
}
