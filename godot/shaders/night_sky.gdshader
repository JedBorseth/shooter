shader_type sky;
// Warehouse's apocalyptic fire night sky for Zombies: a dark smoke-choked sky
// lit from below by an uneven orange-red glow from distant fires along the
// horizon, ragged backlit ash cloud banks, sparse stars peeking through breaks
// in the smoke, a hazy dim moon, and the burning town on the horizon strip.
// Static (no TIME): avoids redrawing the sky radiance cubemap every frame.

uniform vec3 zenith : source_color = vec3(0.003, 0.003, 0.007);
uniform vec3 upper : source_color = vec3(0.015, 0.011, 0.017);
uniform vec3 glow : source_color = vec3(0.32, 0.068, 0.014);
uniform vec3 hot_glow : source_color = vec3(0.55, 0.14, 0.025);
uniform vec3 ground : source_color = vec3(0.005, 0.003, 0.003);
uniform float glow_height = 0.17;
uniform float stars = 0.35;
uniform float moon_radius = 0.022;
uniform float moon_energy = 2.6;
// How far up the dome the fires light the smoke deck's underside, and how
// strongly.
uniform float deck_reach = 0.45;
uniform float deck_glow = 0.35;
// The moon's wide halo in the smoke.
uniform float moon_veil = 0.012;
// Smoke columns round the horizon.
const int COLUMNS = 9;

uniform sampler2D horizon : source_color, filter_linear_mipmap, hint_default_transparent;
uniform float strip_min = -0.0610865;
uniform float strip_span = 0.3436117;
uniform float sky_turn = 0.0;
// The strip's own light (tools/horizon_burning_town.py renders the town lit
// by its fires and a veiled moon), scaled to the sky's exposure.
uniform float land_light = 0.025;
// The fires' emission on its own (warehouse_horizon_glow.png, the brightest
// at 1), added at glow_energy so the flames bloom. No flicker: TIME here
// would redraw the radiance cubemap every frame.
uniform sampler2D horizon_glow : source_color, filter_linear_mipmap, hint_default_black;
uniform float glow_energy = 0.0;
// How thick the smoke drifting across the town is.
uniform float strip_smoke = 0.55;

float hash(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float hash2(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float vnoise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash2(i);
	float b = hash2(i + vec2(1.0, 0.0));
	float c = hash2(i + vec2(0.0, 1.0));
	float d = hash2(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float up = dir.y;
	float az = atan(dir.x, dir.z);

	// Base smoky night gradient.
	vec3 col = mix(upper, zenith, smoothstep(0.08, 0.85, up));

	// Uneven distant fire sectors around the horizon so burning districts pulse hotter.
	float sector = 0.55
		+ 0.35 * sin(az * 2.0 + 0.9)
		+ 0.25 * cos(az * 3.0 - 1.4)
		+ 0.20 * sin(az * 5.0 + 2.3);
	sector = clamp(sector, 0.25, 1.25);

	float h_band = exp(-max(up, 0.0) / (glow_height * (0.75 + 0.35 * sector))) * step(-0.04, up);
	vec3 fire_horizon = mix(glow, hot_glow, smoothstep(0.65, 1.2, sector));
	col += fire_horizon * h_band * (0.7 + 0.5 * sector);

	// Ragged smoke and ash cloud deck backlit by the distant fires (cheap 2D dome projection).
	float smoke = 0.0;
	if (up > -0.02) {
		vec2 dome = dir.xz / (max(up, 0.04) + 0.35) * 2.2;
		float n1 = vnoise2(dome);
		float n2 = vnoise2(dome * 2.15 + vec2(3.7, 5.1));
		float n3 = vnoise2(dome * 4.7 + vec2(1.3, 8.2));
		smoke = smoothstep(0.30, 0.78, n1 * 0.6 + n2 * 0.28 + n3 * 0.12);
		// The deck's underside catches the burning districts' light far up
		// the dome (a smoke ceiling lit from below), its thick parts lit
		// most; thin breaks between them stay dark.
		float deck_light = exp(-max(up, 0.0) / deck_reach) * (0.45 + 0.55 * sector);
		vec3 cloud_col = mix(vec3(0.008, 0.007, 0.009), fire_horizon * 0.65,
			clamp(h_band * 0.85 + deck_light * deck_glow * (0.5 + 0.5 * n2), 0.0, 1.0));
		col = mix(col, cloud_col, smoke * smoothstep(-0.02, 0.14, up) * 0.8);
	}

	// Smoke columns climbing from the burning districts into the deck: dark
	// against the glow, lit orange at their feet by the fires under them,
	// leaning downwind and spreading as they rise, so the sky has layers
	// (glow, columns, deck) instead of one gradient.
	float column = 0.0;
	if (up > -0.02 && up < 0.7) {
		float rough = vnoise2(vec2(az * 14.0, up * 9.0)) - 0.5;
		for (int i = 0; i < COLUMNS; i++) {
			float fi = float(i);
			float base_az = fi * (TAU / float(COLUMNS)) + 0.37 * sin(fi * 2.3);
			// Lean east with height (the plume's wind), wider as it rises.
			float centre = base_az + up * (0.55 + 0.25 * sin(fi * 1.7));
			float width = 0.022 + up * (0.16 + 0.05 * cos(fi * 3.1));
			float d = abs(mod(az - centre + PI, TAU) - PI) / width + rough * 1.4;
			float strength = 0.55 + 0.45 * sin(fi * 4.1 + 1.0);
			column = max(column, exp(-d * d) * strength
				* smoothstep(-0.01, 0.03, up) * (1.0 - smoothstep(0.3, 0.62, up)));
		}
		vec3 column_col = mix(vec3(0.006, 0.005, 0.006), fire_horizon * 0.9,
			exp(-max(up, 0.0) / 0.05) * 0.8);
		col = mix(col, column_col, column * 0.85);
	}

	col = mix(col, ground, smoothstep(0.0, -0.08, up));

	if (!AT_CUBEMAP_PASS && up > 0.08) {
		// Sparse stars peeking through thinner breaks in the smoke.
		vec3 cell = floor(dir * 260.0);
		float h = hash(cell);
		if (h > 0.9968) {
			vec3 centre = (cell + 0.5) / 260.0;
			float d = length(dir - normalize(centre)) * 260.0;
			float clear_sky = (1.0 - smoke * 0.82) * (1.0 - column);
			col += vec3(0.85, 0.82, 0.88) * stars * clear_sky
				* smoothstep(0.6, 0.0, d) * smoothstep(0.08, 0.35, up) * (h - 0.9968) * 280.0;
		}
	}

	if (LIGHT0_ENABLED) {
		float c = dot(dir, LIGHT0_DIRECTION);
		float disc = smoothstep(cos(moon_radius * 1.2), cos(moon_radius), c);
		// A tight glow round the disc and a wide one where the smoke
		// scatters it: through smoke the moon is a bright patch of sky.
		float halo = pow(max(c, 0.0), 180.0) * 0.08 + pow(max(c, 0.0), 22.0) * 0.022
			+ pow(max(c, 0.0), 5.0) * moon_veil;
		// Smoke veils the moon into a pale eerie ember-grey glow.
		vec3 moon_col = mix(LIGHT0_COLOR, vec3(0.95, 0.72, 0.52), 0.35);
		float veil = 1.0 - smoke * 0.55;
		col += moon_col * moon_energy * disc * veil + moon_col * halo * (0.6 + 0.4 * smoke);
	}

	float el = asin(clamp(up, -1.0, 1.0));
	float v = (el - strip_min) / strip_span;
	if (v < 0.99 && v > 0.0 && !AT_CUBEMAP_PASS) {
		float az_s = az + sky_turn;
		vec2 uv = vec2(fract(0.5 - az_s / TAU), 1.0 - max(v, 0.012));
		vec4 land = texture(horizon, uv);
		// The lit town (premultiplied by its coverage) over the sky, with a
		// faint warm underglow from the fires behind it.
		// Its flames are in that render too, as hard bright shapes: they are
		// rolled off here and come back soft from the glow strip below.
		vec3 lit_town = land.rgb * land_light;
		lit_town = lit_town / (1.0 + max(max(lit_town.r, lit_town.g), lit_town.b) * 6.0);
		// Where the glow strip has a flame, the town render's own copy of it
		// (its hard outline) is dropped: only the broken-up glow draws fire.
		lit_town *= 1.0 - smoothstep(0.03, 0.25, dot(textureLod(horizon_glow, uv, 0.0).rgb, vec3(0.333)));
		vec3 sil = lit_town + fire_horizon * 0.035 * land.a * smoothstep(0.0, 0.3, 1.0 - v);
		col = col * (1.0 - land.a) + sil;
		// The fires: a little of their sharp shapes, most of it as a soft
		// glow (a blurrier mip), and their light thrown up into the smoke
		// over them (a blurred sample from below), so they burn in smoky air
		// instead of reading as flat cut-outs.
		// The render's flames are smooth low-poly blobs, and even softened
		// they read as hard orange cut-outs. Break each into tongues: look
		// the glow up shifted by streaky noise, upward more at its top, and
		// let the tongues flare and gutter across it. Fixed noise, not TIME:
		// time in a sky shader redraws its radiance every frame.
		float tongues = vnoise2(vec2(uv.x * 900.0, uv.y * 20.0)) * 0.6
			+ vnoise2(vec2(uv.x * 1700.0, uv.y * 42.0)) * 0.4;
		float sway = vnoise2(vec2(uv.x * 420.0, uv.y * 4.0)) - 0.5;
		vec2 fuv = uv + vec2(sway * 0.0022, (tongues - 0.45) * 0.1);
		// The body from blurrier mips, so no outline survives; the tongues
		// carry the detail.
		vec3 flames = textureLod(horizon_glow, fuv, 1.0).rgb * 0.08
			+ textureLod(horizon_glow, fuv, 3.0).rgb * 0.55
			+ textureLod(horizon_glow, uv + vec2(0.0, 0.06), 4.0).rgb * 0.35;
		flames *= 0.25 + 1.35 * smoothstep(0.15, 0.9, tongues);
		// Soft-clipped, so the near estate's big fires (whole sheds alight,
		// large on screen) glow orange instead of saturating to white slabs.
		vec3 fire_light = flames * glow_energy;
		col += fire_light / (1.0 + max(max(fire_light.r, fire_light.g), fire_light.b) * 0.6);
		// Smoke drifting across the town in front of the fires: depth between
		// the near estate and the far city, and the glow showing through.
		float band = smoothstep(0.04, 0.22, v) * (1.0 - smoothstep(0.35, 0.75, v));
		float drift = vnoise2(vec2(az * 22.0, v * 5.0)) * 0.65 + vnoise2(vec2(az * 61.0, v * 13.0)) * 0.35;
		float across = band * smoothstep(0.38, 0.78, drift) * strip_smoke;
		vec3 drift_col = mix(vec3(0.012, 0.01, 0.01), fire_horizon * 0.45, 0.35 + 0.4 * (1.0 - v));
		col = mix(col, drift_col, across);
	}
	COLOR = col;
}
