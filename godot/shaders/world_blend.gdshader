// World surfaces of two layers (WORLD_BLEND in world.gdshaderinc): a second
// texture set shows through the first in ragged patches, so long walls and
// yards never read as one repeated texture. It costs three more texture reads
// than world.gdshader (four on High), which every single-layer surface keeps using. The
// harbour looks with a `b` layer use it (tools/harbour_looks.py).
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_lambert, specular_schlick_ggx;

#define WORLD_BLEND
// The graphics preset rewrites these lines (GraphicsQuality); keep their form.
#define WORLD_DETAIL 0
#define WORLD_WET 0
#include "res://shaders/world.gdshaderinc"
