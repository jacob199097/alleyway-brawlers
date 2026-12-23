// The night over a set: the city's glow along the bottom of it, clouds drifting through the glow, a moon behind them.
shader_type sky;
uniform vec3 tint = vec3(0.1, 0.06, 0.2);        // the glow
uniform vec3 haze = vec3(0.1, 0.1, 0.15);        // where the ground's mist meets it
uniform float stars = 0.6;
uniform float clouds = 0.6;
uniform vec4 moon = vec4(0.45, 0.42, -0.8, 1.0); // which way, and how bright
float h2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float h3(vec3 p) { return fract(sin(dot(p, vec3(12.99, 78.23, 37.72))) * 43758.55); }
float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return lump(p) * 0.5 + lump(p * 2.03 + 5.1) * 0.25 + lump(p * 4.1 - 2.7) * 0.14 + lump(p * 8.3 + 1.9) * 0.08; }
void sky() {
	vec3 d = normalize(EYEDIR);
	float up = max(d.y, 0.0);
	vec3 c = mix(tint * 0.55, tint * 0.10 + vec3(0.002, 0.003, 0.008), smoothstep(0.0, 0.65, up));
	c += tint * 1.5 * exp(-up * 6.5);
	c = mix(c, haze, exp(-up * 22.0) * 0.6);
	vec3 md = normalize(moon.xyz);
	float m = dot(d, md);
	// Stars: small and round, whichever lens looks at them
	vec3 q = d * 90.0;
	vec3 id = floor(q);
	vec3 o = fract(q) - 0.5 - (vec3(h3(id), h3(id + 1.7), h3(id + 4.1)) - 0.5) * 0.6;
	float s = step(0.985, h3(id + 9.0)) * smoothstep(0.075, 0.0, length(o)) * smoothstep(0.04, 0.35, up);
	c += vec3(0.85, 0.9, 1.0) * s * stars * (0.5 + 0.9 * h3(id + 2.0)) * (0.7 + 0.3 * sin(TIME * 2.0 + h3(id) * 40.0));
	vec2 p = d.xz / (up + 0.16);
	float n = fbm(p * 0.75 + vec2(TIME * 0.006, 0.0));
	float n2 = fbm(p * 0.75 + md.xz * 0.12 + vec2(TIME * 0.006, 0.0));
	float cover = smoothstep(0.60 - 0.34 * clouds, 0.80 - 0.18 * clouds, n) * smoothstep(0.0, 0.10, d.y);
	vec3 disc = vec3(0.0);
	if (moon.w > 0.0) {
		vec3 rx = normalize(cross(md, vec3(0.0, 1.0, 0.0)));
		vec2 f = vec2(dot(d, rx), dot(d, cross(rx, md))) / 0.045;
		float r = length(f);
		float seas = 0.72 + 0.35 * smoothstep(0.35, 0.6, fbm(f * 1.5 + 11.0));
		disc = vec3(1.0, 0.96, 0.86) * smoothstep(1.0, 0.94, r) * seas * step(0.0, m) * moon.w;
		c += vec3(0.55, 0.62, 0.8) * (pow(max(m, 0.0), 260.0) * 0.35 + pow(max(m, 0.0), 24.0) * 0.07) * moon.w;
	}
	// (lit from the city below and the moon behind, darker in their middles)
	vec3 lit = tint * (0.9 + 1.4 * exp(-up * 3.0)) * (0.55 + 1.1 * clamp(n - n2 + 0.35, 0.0, 1.0)) + vec3(0.32, 0.36, 0.5) * pow(max(m, 0.0), 10.0) * 0.45 * moon.w;
	c = mix(c + disc, lit * mix(1.0, 0.55, smoothstep(0.55, 0.85, n)), cover * 0.88);
	COLOR = d.y < 0.0 ? mix(c, haze * 0.6, smoothstep(0.0, -0.1, d.y)) : c;
}
