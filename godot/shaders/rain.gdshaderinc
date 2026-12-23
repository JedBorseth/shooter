// What the rain's shaders share: the map seen from above, the wind, and the
// ripples drops leave (scripts/rain.gd sets the globals; docs/art-direction.md
// "Rain").

// R: the height of what keeps the rain off the ground there. G: how much water
// lies there (tools/bake_rain_cover.py).
global uniform sampler2D rain_cover : filter_linear, repeat_disable;
// The corner of the baked ground (x, z) and one over its size.
global uniform vec4 rain_bounds;
// The wind over the map (scripts/rain.gd): its push now in metres a second
// (x, z), and how far it has carried the air so far (x, z), which wraps every
// 48 m. Anything that moves in the wind should follow it.
global uniform vec4 world_wind;
// The light a drop catches from the sky: the map's own, by its look.
global uniform vec4 rain_light : source_color;

// The height of the cover over (x, z), as a world height.
float cover_at(vec2 at) {
	return textureLod(rain_cover, (at - rain_bounds.xy) * rain_bounds.zw, 0.0).r;
}

// How much of the sky a wet surface at `at` mirrors along `bounce`, the
// reflected ray: the ray is followed over the cover map, and where it meets a
// wall or a hull the bright sky gives way to a dark shape. `blur` softens the
// shape with distance, in metres a metre: small for still water, large for a
// merely wet street.
float sky_mirrored(vec3 at, vec3 bounce, float blur) {
	float run = max(length(bounce.xz), 0.05);
	vec2 stride = bounce.xz / run * rain_bounds.zw;
	float climb = max(bounce.y, 0.0) / run;
	vec2 from = (at.xz - rain_bounds.xy) * rain_bounds.zw;
	float hidden = 0.0;
	float reach = 0.45;
	for (int i = 0; i < 6; i++) {
		float top = textureLod(rain_cover, from + stride * reach, 0.0).r;
		float soft = 0.1 + reach * blur;
		hidden = max(hidden, smoothstep(-soft, soft, top - at.y - climb * reach));
		reach *= 1.8;
	}
	return 1.0 - 0.62 * hidden;
}

vec3 hash3(uint n) {
	// PCG: three independent values from 0 to 1.
	uvec3 v = uvec3(n, n * 1664525u + 1013904223u, n * 22695477u + 1u);
	v = v * 1664525u + 1013904223u;
	v.x += v.y * v.z;
	v.y += v.z * v.x;
	v.z += v.x * v.y;
	v ^= v >> 16u;
	v.x += v.y * v.z;
	v.y += v.z * v.x;
	v.z += v.x * v.y;
	return vec3(v >> 8u) / 16777215.0;
}
