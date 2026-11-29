shader_type sky;
// Warehouse's night for Zombies: a deep blue sky that lifts to a sodium glow
// low on the horizon (the town beyond the fences), a field of small stars,
// the moon's disc where the map's moonlight comes from, and the day's
// horizon strip (tools/build_horizon.py --warehouse) as a dark silhouette
// against the glow. Procedural: no textures but the strip.

uniform vec3 zenith : source_color = vec3(0.004, 0.007, 0.018);
uniform vec3 upper : source_color = vec3(0.012, 0.02, 0.045);
uniform vec3 glow : source_color = vec3(0.1, 0.065, 0.045);
uniform vec3 ground : source_color = vec3(0.006, 0.006, 0.008);
uniform float glow_height = 0.12;
uniform float stars = 0.9;
uniform float moon_radius = 0.022;
uniform float moon_energy = 6.0;

uniform sampler2D horizon : source_color, filter_linear_mipmap, hint_default_transparent;
uniform float strip_min = -0.0610865;
uniform float strip_span = 0.3436117;
uniform float sky_turn = 0.0;
// The silhouette's lit fraction: the land is barely seen against the glow.
uniform float land_light = 0.05;

float hash(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float up = dir.y;
	vec3 col = mix(upper, zenith, smoothstep(0.1, 0.9, up));
	col = mix(col, glow, exp(-max(up, 0.0) / glow_height) * step(-0.02, up));
	col = mix(col, ground, smoothstep(0.0, -0.08, up));
	if (!AT_CUBEMAP_PASS && up > 0.05) {
		// Stars: one cell in many holds one, twinkling a little.
		vec3 cell = floor(dir * 260.0);
		float h = hash(cell);
		if (h > 0.9965) {
			vec3 centre = (cell + 0.5) / 260.0;
			float d = length(dir - normalize(centre)) * 260.0;
			float twinkle = 0.75 + 0.25 * sin(TIME * (1.5 + h * 4.0) + h * 40.0);
			col += vec3(0.8, 0.85, 1.0) * stars * smoothstep(0.6, 0.0, d) * twinkle * smoothstep(0.05, 0.3, up) * (h - 0.9965) * 300.0;
		}
	}
	if (LIGHT0_ENABLED) {
		float c = dot(dir, LIGHT0_DIRECTION);
		float disc = smoothstep(cos(moon_radius * 1.15), cos(moon_radius), c);
		float halo = pow(max(c, 0.0), 300.0) * 0.06 + pow(max(c, 0.0), 30.0) * 0.012;
		col += LIGHT0_COLOR * moon_energy * disc + LIGHT0_COLOR * halo;
	}
	float el = asin(clamp(up, -1.0, 1.0));
	float v = (el - strip_min) / strip_span;
	if (v < 0.99 && v > 0.0 && !AT_CUBEMAP_PASS) {
		float az = atan(dir.x, dir.z) + sky_turn;
		vec2 uv = vec2(fract(0.5 - az / TAU), 1.0 - max(v, 0.012));
		vec4 land = texture(horizon, uv);
		col = mix(col, land.rgb * land_light, land.a);
	}
	COLOR = col;
}
