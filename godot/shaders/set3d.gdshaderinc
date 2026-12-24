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

// A match's ground: the arena's painting laid on it, as it's seen from the table's own camera, round the board
// (scripts/duel/arena_3d.gd _paint). x, y: where in the painting; z: how much of it is used here
uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float painted = 0.0;
uniform mat4 seen;                           // the world -> that camera's picture
uniform vec2 paint_far = vec2(0.40, 0.40);   // how far from its middle it's used (its edges are things that stand there)
vec3 on_paint(vec3 where) {
	vec4 p = seen * vec4(where, 1.0);
	vec2 q = vec2(p.x, -p.y) / p.w * 0.5;                 // the middle of the picture is 0
	vec2 away = abs(q - vec2(0.045, -0.03)) / paint_far;
	float edge = pow(pow(away.x, 4.0) + pow(away.y, 4.0), 0.25) + (lump(where.xz * 1.6) + lump(where.xz * 5.0) * 0.4 - 0.7) * 0.18;
	return vec3(q * vec2(1.0, 0.84375) + 0.5, painted * (1.0 - smoothstep(0.86, 1.06, edge)) * step(0.0, p.w));   // (the painting's 3:2, cut to 16:9)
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

// What's painted on the floor where the cards lie (a match's arena: the middle's kept clear for them)
uniform float clear = 0.0;       // how high above the floor still counts, 0 leaves it
bool cleared(vec3 p) { return clear > 0.0 && p.y > 0.004 && p.y < clear && length((p.xz - vec2(0.0, -1.2)) * vec2(1.0, 1.05)) < 4.7; }
