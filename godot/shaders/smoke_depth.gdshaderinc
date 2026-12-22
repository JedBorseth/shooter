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
