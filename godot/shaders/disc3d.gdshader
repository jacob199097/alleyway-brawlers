shader_type spatial;
// The matter round a black hole (assets/models/fin_blackhole.glb): bright gas dragged round, faster and hotter toward
// the middle, brighter on the side that comes at you. UV.x runs round it, UV.y outward.
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_mix;

uniform vec3 colour : source_color = vec3(0.3, 0.08, 1.0);
uniform float speed = 1.0;
uniform float halo = 0.0;      // 1: the thin bent light over the top, not the disc

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

// (repeats every wrap cells in x, so there's no seam where the disc closes)
float noise(vec2 p, float wrap) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = mod(i.x, wrap), b = mod(i.x + 1.0, wrap);
	return mix(mix(hash(vec2(a, i.y)), hash(vec2(b, i.y)), f.x), mix(hash(vec2(a, i.y + 1.0)), hash(vec2(b, i.y + 1.0)), f.x), f.y);
}

void fragment() {
	float r = UV.y;
	float turn = fract(UV.x + r * 0.55 - TIME * speed * 0.05);
	float gas = noise(vec2(turn * 6.0, r * 9.0), 6.0) * 0.4 + noise(vec2(turn * 14.0, r * 24.0), 14.0) * 0.35 + noise(vec2(turn * 30.0, r * 60.0), 30.0) * 0.25;
	float rings = 0.82 + 0.18 * sin(r * 46.0 + gas * 5.0);
	float heat = pow(1.0 - r, 1.6);
	float beam = 1.0 + 0.55 * cos((UV.x - 0.05) * 6.28318);
	float a = smoothstep(0.0, 0.05, r) * smoothstep(1.0, 0.45, r) * smoothstep(0.25, 0.72, gas * 0.75 + heat * 0.5) * mix(rings, 1.0, heat);
	vec3 c = mix(colour * 0.9, vec3(1.0, 0.72, 0.95), smoothstep(0.25, 0.85, heat * beam));
	c = mix(c, vec3(1.0, 0.97, 0.92) * 1.3, smoothstep(0.75, 1.3, heat * beam));
	if (halo > 0.5) {
		float up = 0.35 + 0.65 * smoothstep(-0.5, 0.9, sin(UV.x * 6.28318));
		a = exp(-r * 7.5) * up * (0.65 + 0.35 * gas);
		c = mix(colour, vec3(1.0, 0.9, 1.0), exp(-r * 9.0));
	}
	ALBEDO = c * (0.75 + 0.5 * gas) * beam;
	ALPHA = clamp(a, 0.0, 1.0);
}
