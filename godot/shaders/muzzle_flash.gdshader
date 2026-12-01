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
// Aimed down iron sights the rear sight sits between the eye and the
// muzzle and hid most of the flash. The flash tests depth itself (against
// the depth buffer) instead of letting the hardware do it, so where the
// sight covers it a share still shows: brightest along the sight's edges,
// as the flash's light wraps round them, fainter over the metal (the eye's
// glare round a bright light just behind the sight), the way Call of Duty's
// aimed flashes burn round the irons. Anything else in front of a flash
// (a wall in front of another player's) hides it completely.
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
/// aimed frames are small and tight, and the rear sight hides the middle of
/// the flash, so drawn at their own size they showed only as a faint glow
/// in the aperture. Bigger, their prongs reach out past the sights, as Call
/// of Duty's aimed flashes do round the front post.
uniform float aimed_size = 2.2;
/// Aimed, a soft glow under the flash (its peak; it falls off well inside
/// the quad): it lights the aperture and the air round the front sight
/// without the wide halo that blew the hip flash into a round blob.
uniform float aimed_glow = 0.14;
/// Aimed, the share of the flash that shows over the sight in front of it
/// (`glare`), and along its edges (`edge`), within `edge_pixels` of them.
uniform float bleed_glare = 0.07;
uniform float bleed_edge = 0.6;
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
		shown = bleed_glare + bleed_edge * open / 6.0;
	}
	vec3 tint = mix(color.rgb, core_color.rgb, smoothstep(0.45, 0.95, heat));
	ALBEDO = tint * energy * heat * 3.2 * shown;
}
