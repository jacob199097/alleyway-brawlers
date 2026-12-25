// Somebody in an arena, filmed where they are and cut out (scripts/duel/arena_folk.gd): their frame of the sheet, lit by what lights the place.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 burst[8];          // film3d.gdshader's: a blow, a lamp: where, how bright
uniform vec3 burst_col[8];
uniform float flare = 0.0;
varying flat vec4 cell;
varying vec3 now;

void vertex() {
	cell = INSTANCE_CUSTOM;
	now = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec4 c = texture(sheet, cell.xy + UV * cell.zw);
	vec3 lit = c.rgb * (1.0 + 0.25 * flare);
	for (int i = 0; i < 8; i++) {
		if (burst[i].w > 0.001) {
			vec3 d = now - burst[i].xyz;
			lit += (c.rgb * 2.2 + 0.02) * burst_col[i] * burst[i].w / (1.0 + dot(d, d) * 0.9);
		}
	}
	ALBEDO = lit;
	ALPHA = c.a;
}
