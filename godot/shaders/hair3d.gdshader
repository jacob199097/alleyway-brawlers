shader_type spatial;
render_mode cull_disabled, alpha_to_coverage;
// Hair, beards and brows of the people in the cutscenes (scripts/ui/stage_3d.gd). Each lock is a curved ribbon; its
// hairs are drawn here one by one, so they stay sharp however close the camera comes. UV2 (tools/blender/make_cast.py):
// across the lock, 0 to 1, plus a whole number that says which lock it is; and along it, from the root.

uniform sampler2D color_map : source_color, filter_linear_mipmap;

varying vec3 way;      // which way the hairs run

float hash(float n) {
	return fract(sin(n * 127.1) * 43758.5453);
}

// How much hair covers a point: n hairs side by side, each its own length. y: which of them it is.
vec2 hairs(float u, float t, float n, float id) {
	float x = u * n + 0.5 * sin(t * 5.0 + id * 2.7) + 0.35 * sin(t * 13.0 + id * 5.1 + u * 4.0);
	float k = floor(x) + id * 53.0;
	float side = abs(u - 0.5) * 2.0;
	float len = mix(0.62, 1.05, hash(k)) * (1.0 - 0.42 * side * side);
	float wide = 0.62 * (1.0 - smoothstep(len * 0.45, len, t)) * (1.0 - 0.35 * side);
	wide *= smoothstep(-0.02, 0.05, t - 0.16 * hash(k + 3.0) - 0.14 * side * side);      // (each starts at its own place, thin)
	float d = abs(fract(x) - 0.5) + (hash(k + 7.0) - 0.5) * 0.16;
	float aa = clamp(fwidth(u) * n, 0.02, 1.0);
	return vec2(smoothstep(wide + aa * 0.6, wide - aa * 0.6, d) * mix(1.0, wide * 1.6, smoothstep(0.22, 0.55, aa)), k);
}

void fragment() {
	float id = floor(UV2.x);
	float u = clamp((UV2.x - id - 0.02) / 0.96, 0.0, 1.0);
	float t = 1.0 - UV2.y;
	vec2 a = hairs(u, t, 15.0, id);
	vec2 b = hairs(u, t, 27.0, id + 11.0);
	float under = smoothstep(0.10, 0.16, t) * (1.0 - smoothstep(0.24, 0.5, t * 0.8 + abs(u - 0.5) * 0.9));      // (little shows through near the root)
	float cover = max(max(a.x, b.x), under);
	vec3 c = textureLod(color_map, UV, 2.0).rgb;
	float tone = mix(hash(b.y), hash(a.y), a.x);
	c *= mix(0.62, 1.42, tone) * mix(0.45, 1.0, smoothstep(0.0, 0.4, t));
	ALBEDO = c * (0.75 + 0.25 * a.x);
	ALPHA = cover;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = vec2(u * 27.0, t * 6.0);
	ROUGHNESS = 0.5;
	SPECULAR = 0.3;
	// (along the hairs, from how the place on the lock changes over the screen)
	vec2 g = vec2(dFdx(t), dFdy(t));
	vec3 px = dFdx(VERTEX);
	vec3 py = dFdy(VERTEX);
	vec3 q = px * g.x * dot(py, py) + py * g.y * dot(px, px);
	way = normalize(q + vec3(1e-7, -1e-6, 0.0));
	NORMAL = normalize(NORMAL * (FRONT_FACING ? 1.0 : -1.0) + (cross(way, NORMAL)) * (tone - 0.5) * 0.7);
}

void light() {
	float wrap = clamp((dot(NORMAL, LIGHT) + 0.35) / 1.35, 0.0, 1.0);
	vec3 h = normalize(LIGHT + VIEW);
	float s1 = dot(normalize(way + NORMAL * 0.12), h);
	float s2 = dot(normalize(way - NORMAL * 0.18), h);
	float shine = pow(sqrt(max(0.0, 1.0 - s1 * s1)), 90.0) * 0.12;
	float tint = pow(sqrt(max(0.0, 1.0 - s2 * s2)), 28.0);
	DIFFUSE_LIGHT += wrap * ATTENUATION * LIGHT_COLOR / PI * 1.0;
	SPECULAR_LIGHT += (shine + ALBEDO * tint * 0.9) * wrap * ATTENUATION * LIGHT_COLOR / PI;
}
