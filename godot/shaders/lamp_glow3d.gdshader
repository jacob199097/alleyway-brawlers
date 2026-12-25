// A lamp's glow in an arena (scripts/duel/arena_folk.gd): a soft light round it, facing us, over whatever's there.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;

void vertex() {
	vec3 mid = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec4 at = VIEW_MATRIX * vec4(mid, 1.0);
	at.xyz += vec3(VERTEX.xy * length(MODEL_MATRIX[0].xyz) * 2.0, 0.0);
	at.xyz *= 1.0 - 0.22 / max(1.0, length(at.xyz));        // (a little nearer than the lamp itself)
	POSITION = PROJECTION_MATRIX * at;
}

void fragment() {
	float d = length(UV - 0.5) * 2.0;
	float halo = pow(max(0.0, 1.0 - d), 2.6) * 0.55;
	float core = smoothstep(0.20, 0.05, d);
	ALBEDO = pow(COLOR.rgb, vec3(1.6)) * halo + (COLOR.rgb + 0.35 * max(COLOR.r, max(COLOR.g, COLOR.b))) * core * 0.9;
}
