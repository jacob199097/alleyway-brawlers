shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never, blend_add;
// The turf map's police helicopter (scripts/ui/turf_life.gd): the light it looks for trouble with, a cone from it to the ground (`turning` off: UV.y 0 at the
// lamp, 1 on the ground), and its rotor going round (`turning` on: a flat square).
uniform bool turning = false;
uniform vec3 tint : source_color = vec3(0.72, 0.84, 1.0);
uniform float strong = 1.0;
varying vec3 out_;
varying vec3 here;

void vertex() {
	out_ = mat3(MODEL_MATRIX) * NORMAL;
	here = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (turning) {
		vec2 p = UV * 2.0 - 1.0;
		float r = length(p), a = atan(p.y, p.x) / 6.2832;
		float blade = fract(a * 2.0 + TIME * 3.7);
		float disc_ = step(r, 0.98) * smoothstep(0.06, 0.12, r);
		ALBEDO = vec3(0.16, 0.17, 0.24) * disc_ * (0.35 + 1.7 * pow(blade, 5.0) + 0.9 * smoothstep(0.90, 0.955, r));
	} else {
		vec3 n = normalize(out_), to = normalize(CAMERA_POSITION_WORLD - here);
		float round_ = pow(abs(dot(n, to)), 1.6);              // (thin at its edges)
		ALBEDO = tint * tint * round_ * strong * mix(0.62, 0.10, pow(UV.y, 0.7)) * smoothstep(1.0, 0.86, UV.y);
	}
}
