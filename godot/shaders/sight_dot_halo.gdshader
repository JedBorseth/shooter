// A red dot's bloom (rust/game/src/sights.rs `reflex`): a soft glow round the
// dot, brightest at its core and fading to nothing at the disc's rim, added
// over the scene. Drawn with the viewmodel projection, like the rest of the
// sight.
shader_type spatial;
render_mode blend_add, cull_disabled, depth_draw_never, unshaded, shadows_disabled, fog_disabled;

#include "res://shaders/viewmodel_projection.gdshaderinc"

uniform vec4 glow : source_color = vec4(1.0, 0.1, 0.05, 1.0);
// The disc's radius in the mesh's units; it is centred on its local origin.
uniform float radius = 0.0026;
// How bright the halo is next to the dot, and how fast it falls off (a
// Gaussian: higher is tighter).
uniform float strength = 0.55;
uniform float falloff = 9.0;

varying vec2 halo;

void vertex() {
	halo = VERTEX.xy / radius;
	POSITION = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, VERTEX);
}

void fragment() {
	float r = length(halo);
	// A tight bloom round the core, then a faint wide skirt.
	float core = exp(-r * r * falloff);
	float skirt = exp(-r * r * 2.5) * 0.18;
	float fade = 1.0 - smoothstep(0.75, 1.0, r);
	ALBEDO = glow.rgb * (core + skirt) * fade * strength;
}
