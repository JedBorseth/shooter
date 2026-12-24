// Playland's glass (display cases, shopfronts, booths): see-through, tinted by
// the vertex colour, and clearer head on than at a glance, as glass is. Put
// something behind it; on a solid wall use park_window.gdshader.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;

uniform float clear : hint_range(0.0, 1.0) = 0.22;

void fragment() {
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	ALBEDO = COLOR.rgb * 0.35;
	ROUGHNESS = 0.05;
	SPECULAR = 0.7;
	ALPHA = mix(clear, 0.92, edge);
}
