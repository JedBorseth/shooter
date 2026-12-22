// Additive muzzle flash, projected like the weapon it sits on. Third-person
// weapons turn `viewmodel` off: the flash is then drawn in the world and turned
// to face the camera, so it reads from any side.
//
// `shape` 0 is the flash seen down the barrel, `shape` 1 the plume seen from the
// side (along the quad's +X). Each is a frame of the rendered flash atlas in
// `flipbook` (tools/build_muzzle_flash.py: 384-pixel cells, two rows per gun
// class, `flash_class`: 0 rifle, 1 SMG and pistol, 2 shotgun, 3 marksman
// rifle; set by the class's material, materials/muzzle_flash_<class>.tres),
// four variants from the hip and four smaller aimed ones per row, picked per
// shot by `seed` and switched to the aimed ones by `aimed`, both set per
// instance; its heat runs from `color` at the edges to `core_color` in the
// middle.
//
// Aimed, the flash must not hide the target: it is dimmed round the middle of
// the screen (`clear_inner`, `clear_outer`), so it burns round the point of
// aim, not over it. The flash tests depth itself (against the depth buffer)
// instead of letting the hardware do it, so a little of it wraps round the
// edges of a sight in front of it; none shows through the sight's metal.
// Anything else in front of a flash (a wall in front of another player's)
// hides it completely.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, depth_test_disabled, shadows_disabled;

#include "res://shaders/viewmodel_projection.gdshaderinc"

uniform vec4 color : source_color = vec4(1.0, 0.72, 0.38, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.95, 0.85, 1.0);
uniform float energy = 3.0;
uniform bool viewmodel = true;
uniform int shape = 0;
uniform int flash_class = 0;
uniform sampler2D flipbook : hint_default_black, filter_linear, repeat_disable;
/// How much bigger than its quad the first-person flash and plume draw
/// (Call of Duty's first-person flashes are oversized next to the gun; the
/// plume grows from the muzzle, not about its middle).
uniform float viewmodel_size = 1.5;
/// Aimed, the flash seen down the barrel draws this much bigger again: the
/// aimed frames are small and tight, so at their own size they showed only
/// as a dot behind the front sight.
uniform float aimed_size = 2.2;
/// Aimed, a soft glow under the flash (its peak; it falls off well inside
/// the quad).
uniform float aimed_glow = 0.12;
/// Aimed, the share of the first-person flash left on the point of aim, and
/// the distances from it (in screen heights) where it starts to brighten and
/// is whole again. The inner one covers a soldier's chest from 10 m.
uniform float clear_share = 0.12;
uniform float clear_inner = 0.02;
uniform float clear_outer = 0.1;
/// The share of the flash left inside a magnified optic's lens.
uniform float lens_share = 0.02;
/// Aimed, the share of the flash that shows along the edges of a sight in
/// front of it, within `edge_pixels` of them.
uniform float bleed_edge = 0.4;
uniform float edge_pixels = 9.0;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
instance uniform float seed = 0.0;
instance uniform float aimed = 0.0;

void vertex() {
	if (viewmodel) {
		vec3 v = VERTEX;
		if (shape == 0) {
			v.xy *= viewmodel_size * mix(1.0, aimed_size, step(0.5, aimed));
		} else {
			// The plume quad runs from the muzzle (its -X edge) down the
			// barrel: grow it away from the muzzle.
			float half_length = abs(VERTEX.x);
			v.x = (VERTEX.x + half_length) * viewmodel_size - half_length;
			v.y *= viewmodel_size;
		}
		POSITION = viewmodel_position(PROJECTION_MATRIX, MODELVIEW_MATRIX, v);
	} else if (shape == 0) {
		float size = length(MODEL_MATRIX[0].xyz);
		vec4 centre = VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0);
		POSITION = PROJECTION_MATRIX * (centre + vec4(VERTEX.xy * size, 0.0, 0.0));
	} else {
		// Writing POSITION anywhere makes Godot use it everywhere.
		POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	}
}

void fragment() {
	// An 8 x 8 atlas: two rows (front, side) per class; columns 0 to 3 from
	// the hip, 4 to 7 aimed.
	float row = float(flash_class * 2 + shape);
	float column = mod(floor(seed), 4.0) + (aimed > 0.5 ? 4.0 : 0.0);
	vec2 cell = clamp(UV, vec2(0.003), vec2(0.997));
	// The atlas holds linear heat; lifted, the thin gas round the core
	// shows as well as the white-hot middle.
	float heat = pow(texture(flipbook, (vec2(column, row) + cell) * 0.125).r, 0.6);
	if (shape == 0) {
		// A small white-hot core under the rendered one, so the middle never
		// drops out between frames. Kept tight: the old wide halo and big
		// round core lifted the whole quad over the bloom threshold, and the
		// petals (Black Ops 3's star of prongs) melted into a round blob.
		float r = length(cell - 0.5) * 2.0;
		heat = max(heat, exp(-r * r * 40.0) * 0.6);
		heat += exp(-r * r * 7.0) * aimed_glow * step(0.5, aimed) * float(viewmodel);
	}
	// Reverse-Z: a larger depth is nearer the eye.
	float front = FRAGCOORD.z + 1e-6;
	float shown = 1.0;
	if (texture(depth_tex, SCREEN_UV).r > front) {
		if (!(viewmodel && shape == 0 && aimed > 0.5)) {
			discard;
		}
		// Behind the sight: how much of a ring round this pixel is open.
		vec2 ring = edge_pixels / VIEWPORT_SIZE;
		float open = 0.0;
		for (int i = 0; i < 6; i++) {
			float a = float(i) * 1.0472;
			open += step(texture(depth_tex, SCREEN_UV + vec2(cos(a), sin(a)) * ring).r, front);
		}
		shown = bleed_edge * open / 6.0;
	}
	if (viewmodel && aimed > 0.5) {
		vec2 off = (SCREEN_UV - 0.5) * vec2(VIEWPORT_SIZE.x / VIEWPORT_SIZE.y, 1.0);
		shown *= mix(clear_share, 1.0, smoothstep(clear_inner, clear_outer, length(off)));
		// Through a magnified optic the eye sees only the zoomed world and the
		// reticle, as the weapon behind the lens is cut away: a hint of light
		// is all that is left of the flash in there.
		if (viewmodel_scope_lens.w > 0.0) {
			vec2 seen = vec2(off.x, -off.y) * 2.0 * tan(radians(viewmodel_fov) * 0.5);
			float edge = length(seen - viewmodel_scope_lens.xy) / viewmodel_scope_lens.w;
			shown *= mix(lens_share, 1.0, smoothstep(0.97, 1.03, edge));
		}
	}
	vec3 tint = mix(color.rgb, core_color.rgb, smoothstep(0.45, 0.95, heat));
	ALBEDO = tint * energy * heat * 3.2 * shown;
}
