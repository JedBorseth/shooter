// Raindrops on the lens that bend the picture behind them: it reads the
// screen (scripts/lens_drops.gd; Medium and High).
shader_type canvas_item;
render_mode unshaded, blend_mix;

#define DROPS_REFRACT
#include "res://shaders/lens_drops.gdshaderinc"
