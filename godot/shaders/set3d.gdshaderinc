// What the surfaces of Story Mode's sets share (tools/blender/make_sets.py). The lamps' light on a set was worked out in
// Blender and is on its corners (COLOR: the square root of an eighth of the light; alpha: the shade in its nooks); in the
// game its lamps only add their shine to it, and the one key light, whose shadows the people throw, falls on it as usual.
uniform float lamps = 1.0;      // how bright the baked light is (a blackout)
varying vec3 at;
varying vec3 out_way;

float hash3(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	out_way = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

vec3 baked(vec4 c) { return c.rgb * c.rgb * 8.0 * lamps; }

void light() {
	float nl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	if (LIGHT_IS_DIRECTIONAL) {
		DIFFUSE_LIGHT += nl * ATTENUATION * LIGHT_COLOR / PI;
	}
	vec3 h = normalize(VIEW + LIGHT);
	float nh = clamp(dot(NORMAL, h), 0.0, 1.0);
	float nv = max(dot(NORMAL, VIEW), 0.02);
	float a = max(ROUGHNESS * ROUGHNESS, 0.004);
	float d = nh * nh * (a * a - 1.0) + 1.0;
	float ggx = a * a / (PI * d * d);
	float vis = 0.25 / mix(nl * nv + 0.02, 1.0, a);
	float f = pow(1.0 - clamp(dot(VIEW, h), 0.0, 1.0), 5.0);
	vec3 f0 = mix(vec3(0.04), ALBEDO, METALLIC);
	SPECULAR_LIGHT += min(ggx * vis, 40.0) * nl * mix(f0, vec3(1.0), f) * ATTENUATION * LIGHT_COLOR / PI;
}
