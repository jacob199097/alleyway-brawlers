// A flame in an arena: Blender's fire (assets/live/fx.webp, 48 frames, the first three rows of its eighteen), in bands
// with an ink edge, standing up and facing us.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
uniform sampler2D sheet : filter_linear_mipmap;
uniform vec3 tint : source_color = vec3(1.0, 0.6, 0.2);
uniform float start = 0.0;
uniform float rate = 20.0;

void vertex() {
	vec3 to = CAMERA_POSITION_WORLD - (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to));
	vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), normalize(cross(to, side)), 0.45));
	float k = length(MODEL_MATRIX[1].xyz);
	vec3 at = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz + (side * VERTEX.x + up * VERTEX.y * k);
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(at, 1.0));
}

float cell(float f, vec2 q) {
	return textureLod(sheet, (vec2(mod(f, 16.0), floor(f / 16.0)) + clamp(q, vec2(0.02), vec2(0.98))) / vec2(16.0, 18.0), 0.0).r;
}

void fragment() {
	float f = mod(TIME * rate + start * 11.0, 48.0);
	float h = mix(cell(floor(f), UV), cell(mod(floor(f) + 1.0, 48.0), UV), fract(f));
	float aa = clamp(fwidth(h), 0.01, 0.15);
	vec3 deep = tint * tint * vec3(0.75, 0.5, 0.6);
	vec3 c = mix(vec3(0.03, 0.01, 0.01), deep, smoothstep(0.10 - aa, 0.10 + aa, h));
	c = mix(c, tint, smoothstep(0.24 - aa, 0.24 + aa, h));
	c = mix(c, mix(tint, vec3(1.0, 0.95, 0.7), 0.55), smoothstep(0.46 - aa, 0.46 + aa, h));
	c = mix(c, vec3(1.0, 0.98, 0.88), smoothstep(0.72 - aa, 0.72 + aa, h));
	ALBEDO = c;
	ALPHA = smoothstep(0.045 - aa * 0.5, 0.045 + aa, h);
}
