// The optic glass's reflection: a second pass over `sight_glass.gdshader`
// that adds a faked sky reflection through the lens coating, weak where the
// eye looks straight through (aimed) and strong at a glancing angle (at the
// hip, on inspect), with a soft streak where a window would catch. No
// reflection probe or screen read: a gradient on the reflected direction.
shader_type spatial;
render_mode blend_add, cull_back, depth_draw_never, unshaded, shadows_disabled;

#include "res://shaders/viewmodel_projection.gdshaderinc"

uniform bool viewmodel = true;
// The coating's reflected colour (anti-reflection coatings throw back a
// cool blue-green) and how much it reflects head on and at grazing.
uniform vec3 coating : source_color = vec3(0.42, 0.62, 0.66);
uniform float head_on = 0.022;
uniform float grazing = 0.34;
// A broad sheen off axis: from the hip or on inspect the lens is seen 30 to
// 60 degrees off its axis, where plain Fresnel adds next to nothing and the
// glass read as an empty hole; a real coated lens there shows a dim tinted
// mirror of the sky. Nothing head on, so the aimed picture stays clear.
uniform float oblique = 0.18;
uniform float radius = 0.0118;

varying vec2 lens;

void vertex() {
	lens = VERTEX.xy / radius;
	if (viewmodel) {
		POSITION = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, VERTEX);
	} else {
		POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	}
}

void fragment() {
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = head_on + (grazing - head_on) * pow(1.0 - facing, 4.0)
			+ oblique * smoothstep(0.97, 0.75, facing);
	vec3 reflected = (INV_VIEW_MATRIX * vec4(reflect(-VIEW, NORMAL), 0.0)).xyz;
	// Bright sky above the horizon, dark ground below.
	float sky = smoothstep(-0.25, 0.35, reflected.y);
	vec3 env = mix(vec3(0.05, 0.05, 0.05), vec3(0.9, 0.95, 1.0), sky);
	// A soft diagonal streak across the glass, as a bright window throws.
	float streak = smoothstep(0.22, 0.0, abs(lens.x * 0.7 + lens.y * 0.7 - 0.25)) * 0.6;
	// Multi-coated glass throws a faint warm-to-cool sheen off its upper
	// rim, where the sky behind the shooter reflects (the amber-violet edge
	// a real reflex lens shows aimed).
	float r = length(lens);
	float sheen = smoothstep(0.45, 0.98, r) * smoothstep(-0.2, 0.8, lens.y) * (1.0 - smoothstep(0.98, 1.0, r));
	vec3 edge = mix(vec3(0.55, 0.32, 0.6), vec3(0.3, 0.6, 0.55), clamp(lens.x * 0.5 + 0.5, 0.0, 1.0));
	ALBEDO = coating * env * fresnel * (1.0 + streak) + edge * sheen * 0.045 * env;
}
