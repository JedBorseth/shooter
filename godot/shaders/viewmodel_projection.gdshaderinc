// Shared by every material drawn on the first-person weapon, so the weapon,
// its muzzle flash, and anything attached to it line up exactly.

// Vertical FOV the weapon is drawn with, independent of the world camera:
// 55 degrees, narrower aimed on some iron sights (set by ViewmodelRig).
global uniform float viewmodel_fov;
// Fraction of the depth range the weapon is squeezed into, next to the near plane.
uniform float viewmodel_depth_scale : hint_range(0.001, 1.0) = 0.02;
// The weapon's own near plane (m), set by the viewmodel rig (ViewmodelRig):
// the camera's (3 cm) normally, a few millimetres aimed on iron sights, where
// the eye sits right over the receiver (Call of Duty's viewmodel near plane).
global uniform float viewmodel_near;

vec4 viewmodel_position(mat4 projection_matrix, mat4 modelview_matrix, vec3 vertex) {
	// Rescale the focal terms, keeping their signs: the rendering backend may flip Y.
	float focal = 1.0 / tan(radians(viewmodel_fov) * 0.5);
	float scale = focal / abs(projection_matrix[1][1]);
	mat4 projection = projection_matrix;
	projection[0][0] *= scale;
	projection[1][1] *= scale;
	vec4 position = projection * (modelview_matrix * vec4(vertex, 1.0));
	// Reverse-Z (Godot 4.3+): clip depth equal to w is the near plane. The
	// weapon's depth runs from 1 at its own near plane down toward
	// 1 - viewmodel_depth_scale far away, in front of the world; affine in
	// view depth, so it interpolates exactly across a triangle.
	position.z = position.w * (1.0 - viewmodel_depth_scale)
			+ viewmodel_depth_scale * viewmodel_near;
	return position;
}

// A magnified optic's lens while the player is fully aimed through it, set by
// the viewmodel rig (ViewmodelRig): its centre as a direction from the eye
// (x and y per unit of depth), the depth past which the weapon is cut away
// inside it (just past the reticle), and its radius per unit of depth. All 0
// when not aimed through one. Inside the lens the eye sees only the zoomed
// world and the reticle, as through a real prism sight.
global uniform vec4 viewmodel_scope_lens;

// Whether a first-person fragment at this view-space position lies behind
// the optic's lens, where it is cut away.
bool viewmodel_behind_lens(vec3 view_position) {
	if (viewmodel_scope_lens.w <= 0.0 || -view_position.z <= viewmodel_scope_lens.z) {
		return false;
	}
	vec2 direction = view_position.xy / -view_position.z;
	return length(direction - viewmodel_scope_lens.xy) < viewmodel_scope_lens.w;
}
