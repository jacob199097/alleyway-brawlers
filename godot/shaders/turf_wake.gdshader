shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
// What a boat leaves on the turf map's river (scripts/ui/turf_life.gd): the bow's two waves opening out behind it and the churned water between, drawn
// like the rest of the comic. A flat square lying on the water: UV.y 0 at the bow, 1 at the far end. The foam stays where it is on the water as the boat goes.
uniform float strong = 1.0;
varying vec2 where;

float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	where = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

void fragment() {
	float x = abs(UV.x - 0.5) * 2.0, y = UV.y;
	float n = lump(where * 4.6 + vec2(TIME * 0.12, 0.0)) * 0.6 + lump(where * 10.5 - vec2(0.0, TIME * 0.2)) * 0.4;
	float far = 1.0 - y;
	// the two waves, thinner and more broken as they go
	float arm = 0.13 + 0.80 * pow(y, 0.85);
	float wide = 0.035 + 0.055 * y;
	float a = (1.0 - smoothstep(0.0, wide, abs(x - arm + (n - 0.5) * 0.10))) * smoothstep(0.0, 0.05, y) * pow(far, 0.8);
	float line_ = smoothstep(0.30, 0.42, a + (n - 0.5) * 0.7);
	// a second pair inside them
	float b = (1.0 - smoothstep(0.0, wide * 0.8, abs(x - arm * 0.62 + (n - 0.5) * 0.12))) * smoothstep(0.30, 0.42, y) * pow(far, 1.2);
	line_ = max(line_, smoothstep(0.32, 0.44, b + (n - 0.5) * 0.7) * 0.7);
	// the water it has churned up
	float mid = (1.0 - smoothstep(0.05, 0.17 + 0.10 * y, x)) * smoothstep(0.34, 0.44, y) * pow(far, 0.75);
	line_ = max(line_, smoothstep(0.42, 0.56, mid * 0.75 + (n - 0.42) * 0.9) * step(0.02, mid));
	ALBEDO = mix(vec3(0.20, 0.27, 0.62), vec3(0.62, 0.72, 1.0), smoothstep(0.45, 0.7, n));
	ALPHA = clamp(line_, 0.0, 1.0) * 0.85 * strong;
}
