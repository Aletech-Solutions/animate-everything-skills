// game-vfx: inverted-hull outline. Used as an overlay pass (VFX.outline()): the mesh is drawn again,
// pushed out along its normals with front faces culled, so only a rim around the silhouette shows.
// `width` is in METERS (divided by the node scale, so scaled GLBs get the same width).
// Hard-edged meshes (voxels, cubes) have split normals: the hull opens at the corners. Use smooth normals there.
shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled;

uniform vec4 outline_color : source_color = vec4(1.0, 0.8, 0.2, 1.0);
uniform float width = 0.03;

void vertex() {
	float s = length(MODEL_MATRIX[0].xyz);
	VERTEX += NORMAL * width / max(s, 1e-4);
}

void fragment() {
	ALBEDO = outline_color.rgb;
}
