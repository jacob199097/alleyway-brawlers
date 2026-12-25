shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The turf map's boats and its helicopter (scripts/ui/turf_life.gd, tools/blender/make_turf_life.py), under the filmed city's moon. COLOR: the paint, its
// nooks darker; UV, in quarters: x what it is (0 painted, 1 its ink outline, 2 and 3 lamps that flash in turn), y how it glows; UV2.x its own lamps' light on it.
uniform float bob = 0.0;        // how much the water moves it
uniform float own = 0.0;        // its own number: none of them bob together
uniform float still = 0.0;      // 1: its lamps don't flash (photosensitive)
varying vec3 face;

void vertex() {
	float t = TIME * 1.15 + own;
	float roll = (0.045 * sin(t) + 0.02 * sin(t * 2.3)) * bob, pitch = 0.022 * sin(t * 0.8 + 1.0) * bob;
	VERTEX = vec3(VERTEX.x * cos(roll) - VERTEX.y * sin(roll), VERTEX.x * sin(roll) + VERTEX.y * cos(roll) + VERTEX.z * pitch + 0.018 * bob * sin(t * 1.4), VERTEX.z);
	face = mat3(MODEL_MATRIX) * NORMAL;
}

void fragment() {
	float kind = floor(UV.x * 4.0 + 0.5), glow = UV.y * 4.0;
	if (kind == 1.0 && FRONT_FACING) {
		discard;
	}
	vec3 n = normalize(face) * (FRONT_FACING ? 1.0 : -1.0);
	float moon = max(dot(n, normalize(vec3(-0.6, 1.0, 0.45))), 0.0);
	vec3 light = vec3(0.34, 0.29, 0.50) * (0.75 + 0.35 * n.y) + vec3(0.80, 0.80, 1.05) * (0.55 * moon + 0.45 * smoothstep(0.50, 0.62, moon));
	vec3 c = COLOR.rgb * (light * 1.15 + vec3(1.9, 1.10, 0.52) * UV2.x * 2.0);
	if (kind > 1.5) {
		float on = mix(step(0.5, fract(TIME * 1.7 + (kind - 2.0) * 0.5)), 0.5, still);
		c = COLOR.rgb * (0.25 + 2.6 * on) + 0.35 * on;
	} else if (glow > 0.01) {
		c = COLOR.rgb * (0.55 + 0.55 * glow);
	}
	ALBEDO = kind == 1.0 ? COLOR.rgb : c;
}
