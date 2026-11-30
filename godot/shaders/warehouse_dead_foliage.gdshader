// Warehouse Zombies' dead Field foliage (scripts/warehouse_apocalypse.gd):
// the fire-dried leaf and grass cards (tools/warehouse_dead_foliage.py) or,
// where there is no dried photo (the pine saplings), the living one drained
// and tinted brown.
//
// Each leaf is a flat card. Lit by its own normal, every card took one tone
// from the moon and the cards around it others, so a clump read as a pile of
// grey facets. Here both faces of a card share a normal bent most of the way
// to the sky (as foliage shaders do), and the dried leaf's crinkle normal map
// breaks the light up across it instead. No backlight: dry dead leaves pass
// little light, and on the Field's dense clumps it cost frame time.
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform bool use_normal_map = false;
uniform float normal_depth = 1.0;
// 0 keeps the photo's colour (the dried photos); 1 drains it to grey first.
uniform float drain = 0.0;
uniform vec3 tint : source_color = vec3(1.0);
uniform float roughness = 0.92;
uniform float alpha_scissor = 0.38;
// How far the card's normal bends toward the sky.
uniform float bend = 0.7;

varying vec3 bent;

void vertex() {
	vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
	// The card's upper face, whichever way it was modelled.
	n = n.y < 0.0 ? -n : n;
	bent = (VIEW_MATRIX * vec4(normalize(mix(n, vec3(0.0, 1.0, 0.0), bend)), 0.0)).xyz;
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	vec3 col = tex.rgb;
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(col, vec3(lum), drain) * tint;
	ALBEDO = col;
	ALPHA = tex.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor;
	ROUGHNESS = roughness;
	// The same bent normal on both faces (the renderer flips NORMAL on back faces).
	NORMAL = normalize(bent);
	if (use_normal_map) {
		NORMAL_MAP = texture(normal_tex, UV).xyz;
		NORMAL_MAP_DEPTH = normal_depth;
	}
}
