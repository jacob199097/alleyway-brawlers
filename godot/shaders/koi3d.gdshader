// A koi in the 3D pond (scripts/duel/arena_3d.gd _koi): its picture (assets/icons/koi.png, tools/blender/render_koi.py) on a strip lying under the
// water, bent along its back as it swims, the water's own colour and the light on it over it, its shadow on the bottom.
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
uniform sampler2D koi : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D pic : source_color, filter_linear, repeat_disable;      // the arena's film, and how the world lies in it
uniform mat4 seen;
uniform vec2 which = vec2(0.0);    // the cell of its picture
uniform float phase = 0.0;
uniform float pace = 5.0;
varying vec3 at;
varying flat vec2 fall;            // which way its shadow lies, in its own picture

void vertex() {
	float s = 0.5 - VERTEX.z;                                              // (0 at its nose, which is to +z, 1 at its tail)
	VERTEX.x += sin(TIME * pace + phase - s * 3.4) * s * max(s, 0.0) * 0.115;
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 d = transpose(mat3(MODEL_MATRIX)) * vec3(0.10, 0.0, 0.13);
	d /= max(dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz), 0.0001);
	fall = vec2(d.z, d.x * 2.0);
}

vec4 fish(vec2 uv, float lod) {
	vec2 q = clamp(uv, vec2(0.004), vec2(0.996));
	vec4 c = textureLod(koi, (which + q) / vec2(2.0, 3.0), lod);
	return c * step(abs(uv.x - 0.5), 0.5) * step(abs(uv.y - 0.5), 0.5);
}

void fragment() {
	vec2 uv = (vec2(1.0 - UV.y, UV.x) - 0.5) * vec2(1.3, 1.5) + 0.5;                                      // (its head is to the right in its picture)
	vec2 dx = dFdx(uv) * vec2(512.0, 256.0), dy = dFdy(uv) * vec2(512.0, 256.0);
	float lod = max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy))) - 0.3);
	vec4 c = fish(uv, lod);
	float shade = fish(uv - fall, lod + 2.0).a * 0.42;
	vec4 q = seen * vec4(at, 1.0);
	vec3 water = textureLod(pic, clamp(vec2(q.x, -q.y) / q.w * 0.5 + 0.5, vec2(0.01), vec2(0.99)), 0.0).rgb;
	float bright = max(water.r, max(water.g, water.b));
	vec3 lit = c.rgb * mix(vec3(0.62, 0.78, 0.76), vec3(1.0), 0.25) * (0.80 + 1.6 * bright) + water * 0.35;      // (the ripples' light runs over it)
	float a = c.a * 0.93;
	ALBEDO = mix(vec3(0.0, 0.012, 0.016), lit, a / max(a + shade * (1.0 - a), 0.001));
	ALPHA = a + shade * (1.0 - a);
}
