shader_type spatial;
render_mode unshaded, cull_disabled;
// The turf map's people (scripts/ui/turf_3d.gd), a few dots high, painted like the city they walk through. A coat's colour is its instance's; UV says
// what each side is: x how light it is, y coat (0), skin (1), ink (2), trousers (3) or hair (4); UV2: which way a limb swings, and how high it hangs from.
varying vec3 paint;
varying flat float who;

void vertex() {
	who = fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453);
	paint = pow(COLOR.rgb, vec3(2.2));
	float step_ = TIME * (10.5 + 2.0 * who) + who * 40.0;
	if (UV2.x != 0.0) {
		float a = 0.55 * sin(step_) * UV2.x;
		vec2 p = vec2(VERTEX.y - UV2.y, VERTEX.z);
		VERTEX.y = UV2.y + p.x * cos(a) - p.y * sin(a);
		VERTEX.z = p.x * sin(a) + p.y * cos(a);
	}
	if (UV.y < 1.5 || UV.y > 2.5) {
		VERTEX.y += 0.010 * abs(cos(step_));
	}
}

void fragment() {
	vec3 night = vec3(0.86, 0.80, 1.0);
	vec3 c = paint;
	if (UV.y > 3.5) {
		c = mix(vec3(0.012, 0.009, 0.010), vec3(0.16, 0.08, 0.035), step(0.72, fract(who * 7.0)));
	} else if (UV.y > 2.5) {
		c = mix(vec3(0.020, 0.022, 0.040), vec3(0.075, 0.065, 0.060), fract(who * 3.0));
	} else if (UV.y > 1.5) {
		c = vec3(0.004, 0.003, 0.008);
	} else if (UV.y > 0.5) {
		c = mix(vec3(0.12, 0.055, 0.032), vec3(0.62, 0.36, 0.24), fract(who * 5.0));
	}
	ALBEDO = UV.y > 1.5 && UV.y < 2.5 ? c : c * night * UV.x * 1.25;
}
