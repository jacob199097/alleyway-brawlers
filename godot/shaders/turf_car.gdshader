shader_type spatial;
render_mode unshaded, cull_disabled;
// The turf map's traffic (scripts/ui/turf_3d.gd), painted like the city it drives through. A car's colour is its instance's; UV says what
// each side of it is: x how light it is, y paint (0), glass (1), ink (2), a head lamp (3) or a tail lamp (4).
varying vec3 paint;

void vertex() {
	paint = pow(COLOR.rgb, vec3(2.2));
}

void fragment() {
	vec3 night = vec3(0.86, 0.80, 1.0);
	vec3 c = paint * night * UV.x * 1.3;
	if (UV.y > 3.5) {
		c = vec3(1.0, 0.07, 0.04);
	} else if (UV.y > 2.5) {
		c = vec3(1.0, 0.90, 0.68);
	} else if (UV.y > 1.5) {
		c = vec3(0.004, 0.003, 0.008);
	} else if (UV.y > 0.5) {
		c = vec3(0.022, 0.030, 0.058) * UV.x;
	}
	ALBEDO = c;
}
