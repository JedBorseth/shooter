// Saffron's plastered walls (WORLD_PLASTER in world.gdshaderinc): limewash
// over render over mud brick, each coming away where tools/saffron_masonry.py
// says the wall fails (its corners, its foot, under its sills), with rain
// streaks below. Its own variant, so no other surface pays for the bricks.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_lambert, specular_schlick_ggx;

#define WORLD_PLASTER
// The graphics preset rewrites these lines (GraphicsQuality); keep their form.
#define WORLD_DETAIL 0
#define WORLD_WET 0
#include "res://shaders/world.gdshaderinc"
