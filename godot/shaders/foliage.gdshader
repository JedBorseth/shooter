// Leaves, grass, moss and seaweed: alpha cut-out cards from a shared atlas
// (tools/plant_atlas.py), lit softly from both sides.
//
// The atlas's alpha is a distance to the leaf's edge, 0.5 on the edge. Mipmaps
// average it, which thins narrow leaves out until far grass breaks into dots,
// so the cut-off falls with the mipmap level by UV2.y, measured for each tile
// so that it covers as much at every level.
//
// Normals are bent outward from the plant's body and are not flipped on a
// card's back: turned cards would otherwise flicker between light and dark.
// Vertices: COLOR is a tint, UV2.x how far the wind moves them in metres.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float roughness_value : hint_range(0.0, 1.0) = 0.68;
uniform float specular_value : hint_range(0.0, 1.0) = 0.28;
uniform float normal_depth : hint_range(0.0, 2.0) = 0.8;
// Sun coming through the leaf, yellower than what it reflects.
uniform vec3 through : source_color = vec3(0.4, 0.42, 0.25);

void vertex() {
	if (UV2.x > 0.0) {
		vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
		float gust = 0.6 + 0.4 * sin(TIME * 0.43 + at.x * 0.21 + at.z * 0.17);
		vec2 push = vec2(
			sin(TIME * 1.7 + at.x * 1.3 + at.z * 0.7) + 0.35 * sin(TIME * 4.1 + at.x * 3.1 + at.y * 2.0),
			0.7 * sin(TIME * 1.3 + at.z * 1.1 + 1.7)
		);
		VERTEX += vec3(push.x, 0.0, push.y) * (gust * UV2.x);
	}
}

void fragment() {
	vec4 leaf = texture(albedo_map, UV);
	float level = textureQueryLod(albedo_map, UV).x;
	ALPHA = leaf.a;
	ALPHA_SCISSOR_THRESHOLD = max(0.5 - UV2.y * level, 0.12);
	ALBEDO = leaf.rgb * COLOR.rgb;
	vec3 bent = FRONT_FACING ? NORMAL : -NORMAL;
	vec2 detail = (texture(normal_map, UV).xy * 2.0 - 1.0) * normal_depth;
	NORMAL = normalize(bent + TANGENT * detail.x + BINORMAL * detail.y);
	ROUGHNESS = roughness_value;
	SPECULAR = specular_value;
	BACKLIGHT = through;
}
