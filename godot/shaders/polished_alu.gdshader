shader_type spatial;
// Polished aluminium: Breakwater's road tanker barrels (tools/breakwater_tanker.py
// `tank_alu`). A mirror finish reads by what it reflects. The map has no
// reflection probes on Medium, so this reflects a panorama baked from the map
// itself (tools/breakwater_reflection.py): the truck yard for barrels in the
// open, the loading rack's canopy for those in its bays. Red's half of the
// map is Blue's turned half round, so the reflected direction turns with it.
// The renderer's own sky reflection is kept faint (the albedo is dark), so
// the sun still glints; the baked surroundings come in as emission through
// Fresnel's rise, blurred by roughness (the texture's mips). Polishing
// streaks run along the barrel and road film dulls its lower third. Three
// texture reads on the barrel's pixels only.
render_mode cull_back, specular_schlick_ggx;

uniform vec3 metal_color : source_color = vec3(0.91, 0.92, 0.93);
// Yard view in the top half, the canopy bay in the bottom half.
uniform sampler2D reflection : source_color, filter_linear_mipmap, repeat_disable;
uniform float reflection_energy = 1.0;
// How much of the renderer's own (sky) reflection is kept: the sun's glint.
uniform float sky_share = 0.14;
// The road film near the bottom: its colour and the band it covers (metres
// above the ground the barrel stands on, measured from the bottom up).
uniform vec3 film_color : source_color = vec3(0.36, 0.33, 0.29);
uniform float film_top = 2.0;
uniform float film_bottom = 1.35;
global uniform sampler2D world_noise : filter_linear_mipmap, repeat_enable;

// The rack's axis (tools/breakwater_layout.py RACK_YAW = 0.62) and the
// canopy's half-extent along and across it.
const float RACK_C = 0.81388;
const float RACK_S = 0.58104;
const vec2 CANOPY = vec2(13.0, 7.2);

varying vec3 world_pos;
varying vec3 world_norm;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_norm = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 n = normalize(world_norm);
	// The barrel lies level, so its axis is square to the normal and to up.
	vec3 axis = cross(n, vec3(0.0, 1.0, 0.0));
	float axis_len = length(axis);
	axis = axis_len > 0.08 ? axis / axis_len : vec3(1.0, 0.0, 0.0);
	vec3 across = cross(vec3(0.0, 1.0, 0.0), axis);
	float along = dot(world_pos, axis);
	float round_ = world_pos.y + dot(world_pos, across);
	// Streaks: noise stretched along the axis, fine across it.
	float streak = texture(world_noise, vec2(along * 0.02, round_ * 0.9)).r;
	float smudge = texture(world_noise, world_pos.xz * 0.37 + world_pos.y * 0.21).r;
	float film = (1.0 - smoothstep(film_bottom, film_top, world_pos.y)) * (0.55 + 0.45 * smudge);
	float rough = 0.16 + 0.1 * streak + 0.05 * smudge + 0.3 * film;

	vec3 view_w = normalize(CAMERA_POSITION_WORLD - world_pos);
	vec3 r = reflect(-view_w, n);
	// Red's half (x > 0) is Blue's turned half round: look the same views up
	// turned with it.
	float twin = world_pos.x > 0.0 ? -1.0 : 1.0;
	vec2 p = world_pos.xz * twin;
	r.xz *= twin;
	vec2 rack = vec2(p.x * RACK_C - p.y * RACK_S, p.x * RACK_S + p.y * RACK_C);
	float canopy = (abs(rack.x) < CANOPY.x && abs(rack.y) < CANOPY.y) ? 0.5 : 0.0;
	float u = fract(atan(r.x, -r.z) / TAU + 1.0);
	float v = clamp(acos(clamp(r.y, -1.0, 1.0)) / PI, 0.004, 0.996) * 0.5 + canopy;
	// Near straight up or down the panorama's columns converge to a point:
	// blur there so the pole shows no seam or pinch.
	float pole = smoothstep(0.9, 0.995, abs(r.y));
	vec3 seen = textureLod(reflection, vec2(u, v), max(rough * 7.0, pole * 7.0)).rgb;

	vec3 metal = metal_color * (0.92 + 0.08 * streak);
	metal = mix(metal, film_color, film * 0.6);
	ALBEDO = metal * sky_share;
	METALLIC = 1.0;
	ROUGHNESS = rough;
	float fresnel = 0.78 + 0.22 * pow(1.0 - clamp(dot(n, view_w), 0.0, 1.0), 4.0);
	EMISSION = seen * metal * fresnel * reflection_energy * (1.0 - film * 0.55);
}
