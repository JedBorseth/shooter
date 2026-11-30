// The freight labels on Warehouse's carton stacks: one of the four labels in
// label_atlas_albedo.png per stack, or none (see warehouse_carton.gdshader).
shader_type spatial;
// Two-sided like the photo pass's own materials: some of the stacks' faces
// are wound inward.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

#define LABEL
#include "res://shaders/warehouse_carton.gdshaderinc"
