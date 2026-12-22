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

// The wisps outside the ball, which break up its round outline. They hide no
// one: at the most they cover SMOKE_WISPS, and they never add to the smoke in
// the ball (the core draws the greater of the two). Like the smoke they are the
// same from either end of a line: worked out for the whole line, and then
// shared out by how much of it lies between the two points.
const float SMOKE_WISPS = 0.35;
// How far they reach past the ball (metres round a full cloud).
const float SMOKE_FRINGE = 0.6;
// The skirt along the ground: how high it stands (metres).
const float SMOKE_SKIRT = 0.45;
// How far it spreads from the foot of a full cloud (metres).
const float SMOKE_SPREAD = 1.5;

// The share of a line's stretch `from` to `to` that lies between the camera
// and `reach` (all measured from the line's point nearest the middle).
float smoke_share(float from, float to, float mid, float reach) {
	return clamp((min(to, reach - mid) - max(from, -mid)) / max(to - from, 0.001), 0.0, 1.0);
}

// How much the lobes round the ball cover, 0 to SMOKE_WISPS, on a line that
// passes the middle at `miss`; `lobe` (0 to 1) is how far out they come there.
float smoke_fringe(float miss, float mid, float reach, float radius, float lobe) {
	float wide = SMOKE_FRINGE * radius / 5.0;
	float out_to = radius + wide * lobe;
	if (miss >= out_to || miss < radius * 0.8) {
		return 0.0;
	}
	float outer = radius + wide;
	float half_chord = sqrt(outer * outer - miss * miss);
	float cover = (1.0 - smoothstep(mix(radius * 0.96, out_to, 0.35), out_to, miss)) * smoothstep(radius * 0.8, radius * 0.9, miss);
	return SMOKE_WISPS * cover * smoke_share(-half_chord, half_chord, mid, reach);
}

// Nothing of the cloud reaches further from its middle than this many radii.
const float SMOKE_WIDEST = 1.3;

// The stretch of a line within the skirt's height, `side` -1 for where it
// starts and 1 for where it ends, measured from the line's point nearest the
// cloud's middle (`miss` from it, less than SMOKE_WIDEST radii); `foot` is the
// ground's height from the middle.
float smoke_skirt_end(float side, float miss, float off_y, float ray_y, float radius, float foot) {
	float widest = radius * SMOKE_WIDEST;
	float half_chord = sqrt(widest * widest - miss * miss);
	float slope = max(abs(ray_y), 0.001);
	float at = (foot + SMOKE_SKIRT * 0.5 - off_y) / slope;
	if (ray_y < 0.0) {
		at = -at;
	}
	return clamp(at + side * SMOKE_SKIRT * 0.5 / slope, -half_chord, half_chord);
}

// How much the skirt covers, 0 to SMOKE_WISPS, on a line in it `from` to `to`
// that is `away` metres across the ground from the cloud's middle halfway.
float smoke_skirt(float from, float to, float away, float mid, float reach, float radius, float foot, float lobe) {
	float r2 = radius * radius - foot * foot;
	if (r2 <= 0.0 || to - from < 0.01) {
		return 0.0;
	}
	float ring = sqrt(r2);
	float cover = 1.0 - smoothstep(ring, ring + SMOKE_SPREAD * radius / 5.0 * lobe + 0.01, away);
	return SMOKE_WISPS * cover * min(2.0 * smoke_share(from, to, mid, reach), 1.0);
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
