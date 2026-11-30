// Warehouse's carton and sheet stacks, and their pallets, worn per stack.
//
// The photo pass's ~90 stacks shared one clean kraft texture and one label,
// so every stack in the racks looked freshly delivered and identical. This
// keeps each material's own texture and wears it per stack, from a hash of
// the stack's position (NODE_POSITION_WORLD), so no two read alike, at the
// cost of one noise fetch and a little arithmetic:
//
// - its own shade and age: a little lighter or darker, some sun-bleached
//   toward grey;
// - dust and ash settled on every upward face, mottled;
// - soot from the fires, heavier the higher it stood (the smoke banked
//   under the roof);
// - on some stacks, water drawn up from the floor: a darker, damp band at
//   the foot with a brown tide line at its top, on the sides only;
// - grime blotches.
//
// Labels (warehouse_carton_label.gdshader) pick one of the four labels in label_atlas_albedo.png
// (tools/warehouse_carton_labels.py), yellow with age, and on some stacks
// the label is gone.
shader_type spatial;
// Two-sided like the photo pass's own materials: some of the stacks' faces
// are wound inward.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

#include "res://shaders/warehouse_carton.gdshaderinc"
