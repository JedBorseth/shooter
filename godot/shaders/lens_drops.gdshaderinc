// Beads of rain on the lens (scripts/lens_drops.gd places them): each a small
// strong lens that shows the scene behind it upside down, darker at its rim,
// with a glint of sky at its foot, and a thinning trail above one that runs.
const int SLOTS = 26;
uniform vec4 beads[SLOTS];
uniform float tails[SLOTS];
// The screen, in pixels.
uniform vec2 screen = vec2(1920.0, 1080.0);
#ifdef DROPS_REFRACT
uniform sampler2D screen_texture : hint_screen_texture, repeat_disable, filter_linear;
#endif

varying flat vec4 bead;
varying flat float tail;
varying flat float seed;
varying vec2 local;

void vertex() {
	int slot = VERTEX_ID / 6;
	int corner = VERTEX_ID % 6;
	bead = beads[slot];
	tail = tails[slot];
	seed = fract(float(slot) * 0.618);
	float down = (corner == 0 || corner == 1 || corner == 3) ? 0.0 : 1.0;
	float edge = (corner == 0 || corner == 2 || corner == 5) ? -1.0 : 1.0;
	float r = bead.z * 1.35;
	local = vec2(edge * r, mix(-r - tail, r, down));
	VERTEX = bead.w > 0.0 ? screen * 0.5 + (bead.xy + local) * screen.y : vec2(-100.0);
}

void fragment() {
	float r = bead.z;
	// Not quite round: heavier at the foot, a little lopsided.
	vec2 p = local / r;
	p.x *= 1.0 + 0.16 * p.y * -1.0 + 0.1 * sin(seed * 40.0 + p.y * 2.0);
	p.y *= 0.92;
	float d = length(p);
	float pixel = 1.2 / (r * screen.y);
	float body = 1.0 - smoothstep(1.0 - pixel * 1.5, 1.0, d);
	// The trail: a thin film broken into smaller beads.
	float above = clamp((-local.y - r * 0.4) / max(tail, 0.001), 0.0, 1.0);
	float width = 0.42 * (1.0 - above) * (0.65 + 0.35 * sin(local.y / r * 3.2 + seed * 30.0));
	float trail = step(0.004, tail) * step(local.y, 0.0) * (1.0 - smoothstep(width * 0.6, width + pixel, abs(p.x)))
			* (1.0 - above) * 0.55;
	vec2 slope = d < 1.0 ? p : vec2(p.x / max(width, 0.05) * 0.5, 0.0);
	float shape = max(body, trail);
#ifdef DROPS_REFRACT
	// A bead throws the scene across itself upside down; the trail only bends it.
	vec2 bend = mix(slope * 0.012, -slope * (0.035 + 1.6 * r) - p * r, body);
	vec3 seen = textureLod(screen_texture, SCREEN_UV + bend * vec2(screen.y / screen.x, 1.0), 0.0).rgb;
	float rim = smoothstep(0.55, 1.0, d) * body;
	seen *= 1.0 - 0.42 * rim * (0.6 - 0.4 * p.y);
	float glint = exp(-dot(p - vec2(-0.3, 0.45), p - vec2(-0.3, 0.45)) * 16.0) * body;
	COLOR = vec4(seen + glint * 0.28, shape * bead.w * 0.94);
#else
	// Without the scene: the dark upper rim and bright foot a bead shows
	// against most of what is behind it.
	float light = smoothstep(-0.9, 0.9, p.y);
	float rim = smoothstep(0.3, 1.0, d);
	COLOR = vec4(mix(vec3(0.12, 0.14, 0.16), vec3(0.8, 0.84, 0.88), light), shape * bead.w * (0.12 + 0.35 * rim));
#endif
}
