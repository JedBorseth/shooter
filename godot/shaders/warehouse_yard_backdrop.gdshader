// Outside the yard clip. One inexpensive surface keeps the visible ground
// connected to the distant horizon on every preset, including bake-only Low.
// Darkened to scorched night earth with a faint warm ember rim toward the
// distant firelit horizon so the exterior reads genuinely dark at night.
shader_type spatial;
render_mode unshaded, cull_disabled;

uniform sampler2D dry_grass : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D gravel : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D asphalt : source_color, filter_linear_mipmap, repeat_enable;
varying vec2 ground;

void vertex() {
	ground = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

void fragment() {
	vec3 dry = texture(dry_grass, ground / 3.3).rgb * vec3(0.45, 0.38, 0.30);
	vec3 stone = texture(gravel, ground / 4.5).rgb * vec3(0.42, 0.37, 0.32);
	vec3 yard = texture(asphalt, ground / 5.2).rgb * vec3(0.44, 0.40, 0.36);
	float drift = 0.5 + 0.26 * sin(ground.x * 0.24 + ground.y * 0.08)
		+ 0.20 * sin(ground.y * 0.29 - ground.x * 0.12);
	float freight = smoothstep(12.0, 42.0, ground.y + (drift - 0.5) * 22.0);
	vec3 tone = mix(mix(dry, stone, drift * 0.69), yard, freight * 0.87);
	// Night exposure attenuation: dark charred ground catching a hint of red sky glow.
	vec3 night_ground = tone * vec3(0.065, 0.052, 0.048);
	float distance_to_yard = length(max(vec2(0.0), abs(ground - vec2(4.0, 2.0)) - vec2(41.0, 40.0)));
	vec3 far_ash = mix(vec3(0.016, 0.011, 0.010), vec3(0.026, 0.014, 0.010), freight);
	ALBEDO = mix(night_ground, far_ash, smoothstep(18.0, 82.0, distance_to_yard) * 0.78);
}
