// Rings on standing water: one read of a looping flipbook
// (tools/build_rain_textures.py).
global uniform sampler2DArray rain_ripples : filter_linear_mipmap, repeat_enable;
const float RIPPLE_TILE = 1.1;

// The water's slope (x, z) and how freshly it was struck, at a world (x, z).
// `level` is the mip to read: a caller inside a branch has no gradients.
vec3 ripples_at(vec2 at, float level) {
	float frame = mod(floor(TIME * 30.0), 64.0);
	vec3 r = textureLod(rain_ripples, vec3(at / RIPPLE_TILE, frame), level).rgb;
	return vec3(r.rg * 2.0 - 1.0, r.b);
}
