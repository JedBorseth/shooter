// A red dot sight's dot (rust/game/src/sights.rs `reflex`): a small, crisp disc
// on the sight line, the same share of the screen's height whatever the zoom,
// the weapon's distance, or the render scale, as Call of Duty draws a reflex
// reticle. It keeps one flat red below the bloom's threshold, edged over one
// pixel, with only a faint tight glow round it so it reads on bright ground.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, unshaded, shadows_disabled, fog_disabled;

#include "res://shaders/viewmodel_projection.gdshaderinc"

uniform vec4 glow : source_color = vec4(1.0, 0.0, 0.0, 1.0);
/// The dot's width as a share of the screen's height: 6 px at 1080p.
uniform float width = 0.0056;
/// How far the glow reaches, in dot widths from the middle, and how strong it
/// is at the dot's edge.
uniform float reach = 1.4;
uniform float strength = 0.16;
/// The disc's radius in the mesh's units; it is centred on its local origin.
uniform float radius = 0.0012;

/// Pixels from the dot's middle, and its radius in pixels.
varying vec2 at;
varying flat float half_dot;

void vertex() {
	vec4 middle = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, vec3(0.0, 0.0, VERTEX.z));
	half_dot = max(width * VIEWPORT_SIZE.y * 0.5, 1.5);
	at = VERTEX.xy / radius * half_dot * 2.0 * reach;
	middle.xy += at / VIEWPORT_SIZE * 2.0 * middle.w;
	POSITION = middle;
}

void fragment() {
	float r = length(at);
	float dot_cover = clamp(half_dot + 0.5 - r, 0.0, 1.0);
	float out_by = clamp((r - half_dot) / (half_dot * (2.0 * reach - 1.0)), 0.0, 1.0);
	ALBEDO = glow.rgb;
	ALPHA = max(dot_cover, strength * (1.0 - out_by) * (1.0 - out_by));
}
