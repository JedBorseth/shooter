// A smoke grenade's cloud: how much smoke lies between the camera and
// whatever is behind it, worked out per pixel from the scene's depth, and how
// the smoke in front looks.
//
// What it hides (`ALPHA`) comes from a plain sum. The amount of smoke along a
// line is the same from either end, so two players see each other through a
// cloud equally well, or not at all, with one of them inside it or both outside
// (`smoke_depth.gdshaderinc`). Where the simulation says it blocks sight, the
// pixel is wholly smoke (and `smoke_wall.gdshader`, drawn first, keeps what is
// behind out of every other pass too). Nothing below that line may change it,
// and no colour may depend on what stands in the smoke or behind it.
//
// How it looks comes from a cloud simulated in Blender
// (`tools/build_smoke_volume.py`): a few steps into its density find how far
// this pixel sees into the billows, and a second volume holds how much light
// reaches that point through the smoke round it, from every side. The light
// the cloud hangs in is a third, tiny volume, worked out once when it pops
// (`rust/game/src/smoke_light.rs`): the sun, where a roof or a wall does not
// shade it, and the map's baked light. Lit by the engine, pixel by pixel, a
// cloud round the camera cost 2 ms more.
//
// Drawn on the back of a sphere without a depth test, so it covers the same
// pixels from inside the cloud as from outside.
shader_type spatial;
render_mode unshaded, blend_mix, cull_front, depth_draw_never, depth_test_disabled;

#include "res://shaders/smoke_depth.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
/// How thick the simulated smoke is, and the light that reaches it: A from
/// every side on average, RGB the way it leans.
uniform sampler3D thickness : filter_linear_mipmap, repeat_disable;
uniform sampler3D light_in : filter_linear, repeat_disable;
uniform vec3 tint : source_color = vec3(0.82, 0.84, 0.86);
/// Steps into the smoke, and how far they go (a share of the radius).
uniform int steps = 6;
uniform float look_in = 0.5;
/// How much light a radius of the thickest smoke stops, for the look alone.
uniform float body = 10.0;
/// How much of the sun's light comes back off the thickest smoke, and how
/// much more with the sun behind it.
uniform float sun_gain = 1.3;
uniform float ahead_gain = 0.4;
/// Light scattered on inside the smoke, which reaches where none gets directly.
uniform float scattered = 0.35;
/// The light the cloud hangs in: RGB from all round, A how much of the sun.
/// It spans `lit_radius` (metres) each way from the middle.
uniform sampler3D lit : filter_linear, repeat_disable;
uniform float lit_radius = 5.0;
uniform vec3 sun_colour = vec3(2.0);
uniform vec3 toward_sun = vec3(0.0, 1.0, 0.0);
/// How much of the cloud the sun reaches, and how much of that light the smoke
/// hands on to every other part. It keeps a cloud half in a roof's shade pale
/// there too.
uniform float sunlit = 1.0;
uniform float handed_on = 0.4;
/// The cloud's middle (world), its radius (metres), and how much light a
/// metre of its thickest smoke stops (optical depth), now.
instance uniform vec3 centre = vec3(0.0, -1000.0, 0.0);
instance uniform float radius = 5.0;
instance uniform float density = 4.0;
instance uniform float age = 0.0;
/// The ground's height from the middle, and whether it is level enough round
/// the cloud for a skirt along it (0 or 1).
uniform float foot = -1.6;
uniform float skirt = 1.0;

varying vec3 world_at;

// The noise's grid, turned so no wall or horizon lines up with it.
const mat3 TILTED = mat3(vec3(0.36, 0.48, -0.8), vec3(-0.8, 0.6, 0.0), vec3(0.48, 0.64, 0.6));

void vertex() {
	// Room for the skirt along the ground.
	if (VERTEX.y < 0.0) {
		VERTEX.xz *= 1.25;
	}
	world_at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec4 near = vec4(hash(i), hash(i + vec3(1.0, 0.0, 0.0)), hash(i + vec3(0.0, 1.0, 0.0)), hash(i + vec3(1.0, 1.0, 0.0)));
	vec4 far = vec4(hash(i + vec3(0.0, 0.0, 1.0)), hash(i + vec3(1.0, 0.0, 1.0)), hash(i + vec3(0.0, 1.0, 1.0)), hash(i + vec3(1.0)));
	vec4 z = mix(near, far, f.z);
	vec2 y = mix(z.xy, z.zw, f.y);
	return mix(y.x, y.y, f.x);
}

// Round lobes with sharp creases between them, 0 (lobe) to 1 (crease).
float creases(vec3 p) {
	float big = 1.0 - abs(noise(p) * 2.0 - 1.0);
	float small = 1.0 - abs(noise(p * 2.7 + 7.0) * 2.0 - 1.0);
	return big * big * 0.65 + small * small * 0.35;
}

void fragment() {
	vec3 eye = CAMERA_POSITION_WORLD;
	vec3 ray = normalize(world_at - eye);
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, textureLod(depth_tex, SCREEN_UV, 0.0).r, 1.0);
	float reach = behind.w <= 1e-6 ? 1e6 : length(behind.xyz / behind.w);
	float mid = dot(centre - eye, ray);
	vec3 off = eye + ray * mid - centre;
	float miss = length(off);
	float smoke = smoke_along(off, mid, reach, radius, density);
	// Nothing of the cloud, its wisps, or its skirt before what is behind it.
	float widest = radius * SMOKE_WIDEST;
	if (miss >= widest || (smoke <= 0.0 && reach < mid - sqrt(widest * widest - miss * miss))) {
		discard;
	}
	// Round lobes eaten into the soft rim, by where the line passes the
	// middle, which is the same place whichever end it is looked along from.
	float lobes = 0.0;
	float wisps = 0.0;
	float folds = 0.0;
	if (miss > radius * 0.6 && miss < radius + SMOKE_FRINGE) {
		float crease = creases(TILTED * vec3(off.x, off.y - age * 0.12, off.z) * 0.9 + age * 0.03);
		lobes = smoothstep(0.6, 0.85, miss / radius) * crease;
		folds = smoothstep(0.6, 0.9, miss / radius) * smoothstep(0.15, 0.95, crease);
		// Further out at the top, which billows most.
		if (miss > radius * 0.8) {
			float swell = smoothstep(0.25, 0.7, noise(TILTED * vec3(off.x, off.y - age * 0.12, off.z) * 0.55 + 3.0));
			float lobe = clamp(swell * 1.5 - crease, 0.0, 1.0) * (0.75 + 0.25 * clamp(off.y / radius, 0.0, 1.0));
			wisps = smoke_fringe(miss, mid, reach, radius, lobe) * density / 4.0;
		}
	}
	float cover = smoke_cover(smoke, lobes);
	if (cover < SMOKE_WISPS && skirt > 0.0) {
		float low = smoke_skirt_end(-1.0, miss, off.y, ray.y, radius, foot);
		float high = smoke_skirt_end(1.0, miss, off.y, ray.y, radius, foot);
		vec3 on_ground = off + ray * (low + high) * 0.5;
		float away = length(on_ground.xz);
		if (away < widest) {
			float lobe = 0.25 + 0.75 * noise(TILTED * vec3(on_ground.x, age * 0.15, on_ground.z) * 1.3);
			wisps = max(wisps, smoke_skirt(low, high, away, mid, reach, radius, foot, lobe) * density / 4.0);
		}
	}
	ALPHA = max(cover, wisps);
	if (ALPHA <= 0.0) {
		discard;
	}

	// The look. The simulated cloud fills the ball, and turns slowly, its top
	// ahead of its foot; clouds in different places start turned differently.
	// The wisps take their colour from the smoke they come off, just inside.
	vec3 shown = off * min(1.0, 0.95 * radius / max(miss, 0.001));
	float half_chord = sqrt(radius * radius - dot(shown, shown));
	float from = clamp(0.0, mid - half_chord, mid + half_chord);
	// Never cut short at what stands in the smoke: a colour that changed there
	// would draw its outline.
	float far = min(mid + half_chord - from, radius * look_in);
	float turn = dot(centre.xz, vec2(1.7, 2.3)) + age * 0.035 + (off.y / radius) * age * 0.02;
	vec2 cs = vec2(cos(turn), sin(turn));
	mat3 spin = mat3(vec3(cs.x, 0.0, cs.y), vec3(0.0, 1.0, 0.0), vec3(-cs.y, 0.0, cs.x));
	vec3 start = spin * (shown + ray * (from - mid)) / radius * 0.5 + 0.5;
	float stride = far / float(steps);
	vec3 step_uvw = spin * ray * stride / radius * 0.5;
	float lod = max(log2(length(step_uvw) * float(textureSize(thickness, 0).x)) - 0.5, 0.0);
	float left = 1.0;
	float seen = 0.0;
	float depth_sum = 0.0;
	for (int i = 0; i < steps; i++) {
		float at = float(i) + 0.5;
		float stops = 1.0 - exp(-textureLod(thickness, start + step_uvw * at, lod).r * body * stride / radius);
		depth_sum += left * stops * at;
		seen += left * stops;
		left *= 1.0 - stops;
	}
	// What the steps saw through is as deep as they went.
	depth_sum += left * float(steps);
	seen += left;
	float into = depth_sum / seen;
	vec4 light = textureLod(light_in, start + step_uvw * into, 0.0);
	vec3 side = (light.rgb * 2.0 - 1.0) * spin;

	// 1 on an open lobe facing the sun; the creases between lobes, and
	// everything deeper in, get less.
	float through = max(light.a + dot(side, toward_sun), 0.0) * 0.8;
	through *= sqrt(through);
	// The rim's lobes shade each other: the smoke has to fill the ball it
	// hides, and evenly lit its edge read as a shell.
	float shaded = 1.0 - 0.45 * folds;
	through *= shaded;
	// Smoke throws most light on ahead: brighter with the sun behind it.
	float ahead = max(dot(ray, toward_sun), 0.0);
	ahead *= ahead;
	float sun = sun_gain * (through * (1.0 + ahead_gain * ahead * ahead) + 0.06);
	// A shadow's edge across the smoke bends round its billows.
	vec3 at = shown + ray * (from - mid + into * stride) + side * radius * 0.12;
	vec4 here = textureLod(lit, at / lit_radius * 0.5 + 0.5, 0.0);
	float open = mix(scattered, 1.0, smoothstep(0.0, 0.5, light.a)) * (1.0 + 0.6 * side.y) * mix(1.0, shaded, 0.6);
	vec3 around = here.rgb + sun_colour * (sunlit * handed_on);
	ALBEDO = tint * (around * open + sun_colour * (here.a * sun));
}
