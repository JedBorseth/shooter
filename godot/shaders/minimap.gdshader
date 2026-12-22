shader_type canvas_item;
// The HUD minimap's plan (scripts/net/minimap.gd): a window onto the map's
// top-down image (tools/build_minimaps.gd), centred on the player and turned
// so they face up, and recoloured dark: the ground a shade lighter than the
// blocks standing on it, with a thin light edge between, so the marks over it
// are the brightest things on the minimap.

uniform sampler2D plan : source_color, filter_linear, repeat_disable;
// The player's place on the image, in UV.
uniform vec2 centre = vec2(0.5);
// How much of the image's width the window's width spans.
uniform float span = 0.5;
// The window's height over its width.
uniform float aspect = 1.0;
// Turns the image under the window, in radians.
uniform float turn = 0.0;
uniform float opacity = 1.0;
uniform vec3 floor_colour : source_color = vec3(0.33, 0.365, 0.405);
uniform vec3 room_colour : source_color = vec3(0.255, 0.285, 0.32);
// The plate under the plan, and how much of it is left outside the map, where
// there is nothing to read and the world shows through.
uniform vec3 ground_colour : source_color = vec3(0.03, 0.037, 0.047);
uniform float ground = 0.86;
uniform float outside = 0.24;
uniform vec3 block_colour : source_color = vec3(0.085, 0.1, 0.12);

void fragment() {
	vec2 p = vec2(UV.x - 0.5, (UV.y - 0.5) * aspect);
	float c = cos(turn);
	float s = sin(turn);
	vec2 uv = centre + vec2(c * p.x - s * p.y, s * p.x + c * p.y) * span;
	vec4 source = texture(plan, uv);
	// Open ground, rooms a shade darker, and solid blocks (walls, roofs, tanks)
	// darkest, with a thin light edge where they meet.
	float l = dot(source.rgb, vec3(0.3, 0.59, 0.11));
	vec3 tone = floor_colour;
	tone = mix(tone, room_colour, 1.0 - smoothstep(0.12, 0.15, l));
	float block = smoothstep(0.24, 0.42, l);
	tone = mix(tone, block_colour, block);
	float edge = smoothstep(0.04, 0.14, fwidth(l)) * 0.4;
	tone = mix(tone, vec3(0.72, 0.76, 0.8), edge);
	vec4 plan_colour = vec4(tone, source.a * mix(0.9, 0.95, max(block, edge)));
	// Quieten the plan towards the window's edge.
	float rim = max(abs(UV.x - 0.5), abs(UV.y - 0.5)) * 2.0;
	plan_colour.a *= opacity * mix(1.0, 0.7, smoothstep(0.75, 1.0, rim));
	float under = mix(outside, ground, source.a) * opacity;
	float alpha = plan_colour.a + under * (1.0 - plan_colour.a);
	COLOR = vec4(mix(ground_colour, plan_colour.rgb, plan_colour.a / alpha), alpha);
}
