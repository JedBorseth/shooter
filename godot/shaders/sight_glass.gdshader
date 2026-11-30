// Reflex sight lens: coated glass that tints what is behind it a little, more
// toward the rim. Multiplied over the scene, so it only ever darkens and never
// washes out. Drawn with the viewmodel projection in first person, so it lines
// up with the rest of the weapon.
shader_type spatial;
render_mode blend_mul, cull_back, depth_draw_never, unshaded, shadows_disabled;

#include "res://shaders/viewmodel_projection.gdshaderinc"

uniform bool viewmodel = true;
// Transmission at the centre and at the rim of the lens.
// A reflex sight's glass is close to clear in the middle (its coating
// reflects the dot's red, so it passes a faint blue-green) and darkens only
// near the hood's rim.
uniform vec3 tint : source_color = vec3(0.945, 0.975, 1.0);
uniform vec3 coating : source_color = vec3(0.72, 0.82, 0.87);
// Lens radius in the mesh's units; the lens is centred on its local origin in XY.
uniform float radius = 0.0118;
// Seen off its axis (from the hip, on inspect) coated glass passes less and
// casts its coating's colour: without it the window read as an empty ring
// from the hip. None head on, so the aimed picture keeps its clear centre.
uniform vec3 oblique_tint : source_color = vec3(0.74, 0.83, 0.9);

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
	float rim = smoothstep(0.72, 1.0, length(lens));
	float off_axis = smoothstep(0.97, 0.75, clamp(dot(NORMAL, VIEW), 0.0, 1.0));
	ALBEDO = mix(tint, coating, rim) * mix(vec3(1.0), oblique_tint, off_axis);
}
