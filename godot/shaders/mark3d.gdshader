// What's left on a 3D arena's ground by a touch or a blow (scripts/duel/arena_touch.gd): a wave going out, rings on
// water, a crack, a ring of dust. Drawn on a flat square lying there; gone: how far through its life it is.
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, depth_draw_never;
uniform vec3 tint : source_color = vec3(1.0);
uniform int kind = 0;           // 0 a wave of light, 1 water, 2 a crack, 3 dust
uniform float gone = 0.0;
uniform float strong = 1.0;
uniform float seed = 0.0;

float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float n(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p), a = atan(p.y, p.x);
	float out_to = 1.0 - pow(1.0 - gone, 2.4);
	float k = 0.0;
	vec3 c = tint;
	if (kind == 0) {
		float w = 0.05 + 0.10 * gone;
		k = exp(-pow((r - out_to * 0.88) / w, 2.0)) + 0.35 * exp(-pow((r - out_to * 0.55) / w, 2.0)) + 0.25 * smoothstep(out_to, 0.0, r) * (1.0 - gone);
		k *= (1.0 - gone) * smoothstep(1.0, 0.85, r);
		c = mix(tint, vec3(1.0), 0.35 * k);
	} else if (kind == 1) {
		for (int i = 0; i < 3; i++) {
			float t = clamp(gone * 1.35 - float(i) * 0.17, 0.0, 1.0);
			k += (sin((r - t * 0.9) * 46.0) * 0.5 + 0.5) * exp(-pow((r - t * 0.9) / 0.055, 2.0)) * (1.0 - t) * step(0.001, t);
		}
		k *= smoothstep(1.0, 0.8, r);
	} else if (kind == 2) {
		float arm = 9.0, id = floor((a / TAU + 0.5) * arm);
		float bend = (n(vec2(r * 7.0 + id * 9.0, seed)) - 0.5) * 1.1 + (n(vec2(r * 19.0 + id * 5.0, seed + 4.0)) - 0.5) * 0.4;
		float off = abs(fract((a / TAU + 0.5) * arm) - 0.5 + bend * (0.25 + r)) * r * 0.7;
		float reach = (0.45 + 0.5 * h(vec2(id, seed))) * min(1.0, gone * 14.0);
		k = smoothstep(0.016, 0.004, off) * smoothstep(reach, reach - 0.12, r) + 0.45 * smoothstep(0.16, 0.0, r + 0.08 * n(p * 14.0 + seed));
		k = min(k, 1.0) * (1.0 - smoothstep(0.7, 1.0, gone));
		c = tint * 0.06;
	} else {
		float w = 0.13 + 0.12 * gone;
		k = exp(-pow((r - out_to * 0.75) / w, 2.0)) * (0.35 + 0.9 * n(vec2(a * 3.0 + seed, r * 5.0 - gone * 3.0))) * pow(1.0 - gone, 1.4) * 0.8;
	}
	ALBEDO = c;
	ALPHA = clamp(k * strong, 0.0, 1.0);
}
