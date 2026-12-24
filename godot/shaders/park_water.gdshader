// Playland's lake and flume: two sheets of ripples drifting across each other,
// calmer with distance, over water that is deep green looking down and the
// vertex colour's blue at a glance.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D waves : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 deep : source_color = vec3(0.02, 0.17, 0.19);
uniform float ripple : hint_range(0.0, 1.0) = 0.3;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 at = world_position.xz;
	vec2 a = texture(waves, at / 7.3 + vec2(0.011, 0.007) * TIME).rg * 2.0 - 1.0;
	vec2 b = texture(waves, vec2(at.y, -at.x) / 2.9 + vec2(-0.017, 0.021) * TIME).rg * 2.0 - 1.0;
	vec2 c = texture(waves, at / 41.0 - vec2(0.002, 0.003) * TIME).rg * 2.0 - 1.0;
	float far = clamp(length(VERTEX) / 140.0, 0.0, 1.0);
	vec2 tilt = (a + b * 0.8) * ripple * mix(1.0, 0.3, far) + c * ripple * 0.6;
	vec3 up = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 n = normalize(up + vec3(tilt.x, 0.0, tilt.y) * step(0.5, up.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	float glance = 1.0 - clamp(dot(normalize(NORMAL), VIEW), 0.0, 1.0);
	ALBEDO = mix(deep, COLOR.rgb, smoothstep(0.3, 1.0, glance) * 0.55);
	ROUGHNESS = mix(0.06, 0.2, far);
	SPECULAR = 0.65;
}
