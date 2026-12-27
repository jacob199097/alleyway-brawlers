// Somebody in an arena, filmed where they are and cut out (scripts/duel/arena_folk.gd): their frame of the sheet, lit by what lights the place.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
#include "res://shaders/caught.gdshaderinc"
uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D faces : filter_linear, repeat_disable;     // the same sheet, half as big: which way every bit of them faces, across and up
uniform bool faced = false;
uniform vec4 burst[8];          // film3d.gdshader's: a blow, a lamp: where, how bright
uniform vec3 burst_col[8];
uniform float flare = 0.0;
varying flat vec4 cell;
varying vec3 now;
varying flat mat3 stands;       // across, up, and to us

void vertex() {
	stands = mat3(normalize(MODEL_MATRIX[0].xyz), normalize(MODEL_MATRIX[1].xyz), normalize(MODEL_MATRIX[2].xyz));
	cell = INSTANCE_CUSTOM;
	now = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec4 c = texture(sheet, cell.xy + UV * cell.zw);
	vec3 lit = c.rgb * (1.0 + 0.25 * flare), n = vec3(0.0);
	for (int i = 0; i < 8; i++) {
		if (burst[i].w > 0.001) {
			vec3 d = burst[i].xyz - now;
			float k = 1.0 / (1.0 + dot(d, d) * 0.9);
			if (faced) {
				if (n == vec3(0.0)) {
					vec2 f = textureLod(faces, cell.xy + UV * cell.zw, 0.0).rg * 2.0 - 1.0;
					n = stands * normalize(vec3(f, sqrt(max(0.04, 1.0 - dot(f, f)))));
				}
				k = caught(d + vec3(0.0, 0.5, 0.0), n, stands[2], 0.12, 0.9) * 1.15;
			}
			lit += (c.rgb * 2.2 + 0.02) * burst_col[i] * burst[i].w * k;
		}
	}
	ALBEDO = lit;
	ALPHA = c.a;
}
