// How much smoke a smoke grenade's cloud holds along a line of sight, as
// optical depth (`exp(-depth)` of the light gets through): the integral of
// `density * (1 - (r / radius)^4)` from the camera to `reach` metres along
// `ray`. The rule is `shooter_sim::equipment::smoke_depth`; keep the two the
// same.
//
// `off` and `mid` describe the line itself: its point nearest the cloud's
// middle (about the middle), and how far along it that is. They are the same
// line's from either end, so nothing worked out from `off` can favour one side.

float smoke_gathered(float t, float b2, float r4) {
	float t2 = t * t;
	return t - t * (b2 * b2 + t2 * (b2 * 2.0 / 3.0 + t2 * 0.2)) / r4;
}

float smoke_along(vec3 off, float mid, float reach, float radius, float density) {
	float b2 = dot(off, off);
	float r2 = radius * radius;
	if (b2 >= r2) {
		return 0.0;
	}
	float half_chord = sqrt(r2 - b2);
	float from = max(-half_chord, -mid);
	float to = min(half_chord, reach - mid);
	if (to <= from) {
		return 0.0;
	}
	float r4 = r2 * r2;
	return density * (smoke_gathered(to, b2, r4) - smoke_gathered(from, b2, r4));
}

// The depth that hides a player: `equipment::SMOKE_OPAQUE`.
const float SMOKE_OPAQUE = 2.3;
// The share of that depth from which the last of the light goes.
const float SMOKE_CLOSING = 0.85;

// How much of what is behind `smoke` (a depth) the cloud covers, 0 to 1. Where
// the simulation says it blocks sight, all of it: exactly 1, so nothing is
// left there for a monitor's contrast to bring out. Below that, the light that
// gets through (`exp(-smoke)`), let down to nothing over the last of the way.
// `lobes` (0 to 1) thins the smoke, only where it does not block sight.
float smoke_cover(float smoke, float lobes) {
	if (smoke >= SMOKE_OPAQUE) {
		return 1.0;
	}
	float share = pow(max(smoke, 0.0) / SMOKE_OPAQUE, 1.0 + 5.0 * lobes);
	return 1.0 - exp(-SMOKE_OPAQUE * share) * (1.0 - smoothstep(SMOKE_CLOSING, 1.0, share));
}

// How far from the camera the smoke blocks sight, or up to 4 mm past it; below
// 0 where it never does. Newton's steps down the sum, from the middle of the
// line, or from as near as the thickest smoke could do it if that is further.
float smoke_reach(vec3 off, float mid, float radius, float density) {
	float b2 = dot(off, off);
	float r2 = radius * radius;
	if (b2 >= r2 || density <= 0.0) {
		return -1.0;
	}
	float half_chord = sqrt(r2 - b2);
	float from = max(-half_chord, -mid);
	float r4 = r2 * r2;
	float need = smoke_gathered(min(from, half_chord), b2, r4) + SMOKE_OPAQUE / density;
	if (smoke_gathered(half_chord, b2, r4) < need) {
		return -1.0;
	}
	float t = max(0.0, from + SMOKE_OPAQUE / density);
	for (int i = 0; i < 4; i++) {
		float inside = (b2 + t * t) / r2;
		t = clamp(t - (smoke_gathered(t, b2, r4) - need) / max(1.0 - inside * inside, 0.02), from, half_chord);
	}
	return mid + min(t + 0.002, half_chord);
}
