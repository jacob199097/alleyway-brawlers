// Steam off a drain or a pan in an arena (scripts/duel/arena_folk.gd): rising, thinning, drawn in soft bands like the rest of it.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
uniform vec3 tint : source_color = vec3(0.85, 0.86, 0.9);
uniform float start = 0.0;
uniform float still = 0.0;

float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	vec3 mid = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 to = CAMERA_POSITION_WORLD - mid;
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to));
	vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), normalize(cross(to, side)), 0.5));
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(mid + side * VERTEX.x + up * VERTEX.y, 1.0));
}

void fragment() {
	float t = TIME * mix(0.55, 0.18, still) + start;
	float y = 1.0 - UV.y;
	float x = (UV.x - 0.5) * 2.0;
	x += (lump(vec2(y * 2.2 - t * 1.1, start)) - 0.5) * 0.9 * y;                  // (it wanders as it goes up)
	float wide = mix(0.24, 0.86, pow(y, 0.7));
	float body = smoothstep(1.0, 0.15, abs(x) / wide) * smoothstep(0.0, 0.10, y) * pow(1.0 - y, 0.8);
	float n = lump(vec2(x * 2.4, y * 3.2 - t * 1.7)) * 0.6 + lump(vec2(x * 5.0 + 3.0, y * 6.4 - t * 2.6)) * 0.4;
	float h = body * (0.35 + 1.1 * n);
	float a = smoothstep(0.16, 0.30, h) * 0.16 + smoothstep(0.34, 0.48, h) * 0.14 + smoothstep(0.55, 0.72, h) * 0.12;
	ALBEDO = mix(tint * tint, tint, smoothstep(0.3, 0.6, h));
	ALPHA = a;
}
