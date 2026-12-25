// The shade under an arena's animals (scripts/duel/arena_critters.gd): a soft-edged patch of ink on the ground. INSTANCE_CUSTOM.x: how dark.
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
varying flat float dark;

void vertex() {
	dark = INSTANCE_CUSTOM.x;
}

void fragment() {
	ALBEDO = vec3(0.012, 0.008, 0.022);
	ALPHA = dark * smoothstep(1.0, 0.55, length(UV * 2.0 - 1.0));
}
