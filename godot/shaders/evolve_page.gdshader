shader_type canvas_item;
// The comic page behind an evolving Striver (scripts/duel/evolve.gd). While it gathers, a dark page whose inked speed lines
// rush into the card, light leaking out round it; when the new form breaks out, a burst in its clan's two tones, inked and
// dotted like print, round a jagged star (a second, golden one behind it at the top of a four-level line).

uniform vec4 col : source_color = vec4(0.6, 0.35, 1.0, 1.0);
uniform vec2 size = vec2(3120.0, 2280.0);   // the page, in the board's pixels
uniform float gather = 0.0;   // 0..1: how much of the dark page is there
uniform float rush = 0.0;     // how far its lines have run
uniform float light = 0.0;    // 0..1: the light leaking out from behind the card
uniform float burst = 0.0;    // 0..1: how far the burst has spread
uniform float star = 0.0;     // the jagged star's size (1: as it stays)
uniform float turn = 0.0;     // how far the rays have turned (radians)
uniform float gold = 0.0;     // 0..1: gold among them
uniform float soft = 0.0;     // 1: Photosensitive mode: a dimmer star
uniform float seed = 0.0;

const float TURN = 6.2831853;

float hash(float n) { return fract(sin(n * 12.9898 + seed * 3.1) * 43758.5453); }
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7)) + seed) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1.0, 0.0)), f.x), mix(hash2(i + vec2(0.0, 1.0)), hash2(i + vec2(1.0, 1.0)), f.x), f.y);
}

// how far inside a star of n uneven points we are (its points up to `far`, its dents at `near`)
float spiky(float r, float a, float n, float near, float far, float salt) {
	float u = (a / TURN + 0.5) * n;
	float k = mod(floor(u), n);
	float f = abs(fract(u) - 0.5) * 2.0;   // 0: on the point, 1: in the dent
	float tip = mix(near, far, 0.45 + 0.55 * hash(k + salt));
	return 1.0 / mix(1.0 / tip, 1.0 / near, f) - r;   // (1 / r runs straight between the two, as a cut edge does)
}

void fragment() {
	vec2 p = (UV - 0.5) * size / 540.0;
	float pix = length(vec2(dFdx(p.x), dFdy(p.x))) + 0.0001;
	float r = length(p);
	float a = atan(p.y, p.x);
	vec2 way = p / max(r, 0.001);
	vec3 pale = mix(col.rgb, vec3(1.0), 0.35);
	vec3 ink = vec3(0.03, 0.025, 0.05);

	// The dark page, and the light getting out from behind the card
	vec3 page = mix(col.rgb * 0.2, vec3(0.012, 0.01, 0.028), smoothstep(0.1, 1.5, r));
	float shaft = smoothstep(0.42, 0.9, noise(way * 4.2 + vec2(seed, rush * 0.22))) * exp(-r * 1.25) * 1.9;
	page += pale * light * (shaft + exp(-r * r * 3.2) * 0.5);
	// Speed lines, wedges pointing at the card, hand-drawn: they jump about a little, twelve times a second
	for (int layer = 0; layer < 2; layer++) {
		float n = layer == 0 ? 58.0 : 97.0;
		float u = (a / TURN + 0.5) * n;
		float id = mod(floor(u), n) + float(layer) * 131.0;
		float h = hash(id), h2 = hash(id + 41.0), h3 = hash(id + floor(rush * 5.0) * 7.0);
		float tip = 0.6 + 0.5 * h + 0.07 * h3;
		float wide = smoothstep(tip, tip + 1.5, r) * (0.1 + 0.34 * h2);
		float aa = pix * n / (TURN * max(r, 0.05));
		float line = (1.0 - smoothstep(wide - aa, wide + aa, abs(fract(u) - 0.5))) * step(0.42, h2) * smoothstep(tip, tip + 0.06, r);
		float run = fract(r * 0.5 + rush * (0.55 + 0.4 * h) + h * 5.0);   // (light running in along them)
		float lit = 0.22 + 0.78 * smoothstep(0.0, 0.3, run) * smoothstep(1.0, 0.55, run);
		page = mix(page, mix(col.rgb, pale, h3) * lit, line * 0.72 * smoothstep(2.9, 1.0, r));
	}

	// The burst: rays in two tones, an ink line between them
	float n2 = 26.0;
	float u2 = ((a + turn) / TURN + 1.0) * n2;
	float id2 = mod(floor(u2), n2);
	float even = mod(id2, 2.0);
	vec3 lite = col.rgb * 0.78 + 0.06;
	vec3 deep = col.rgb * 0.3;
	vec3 sun = mix(vec3(1.0, 0.74, 0.2), vec3(1.0, 0.88, 0.5), exp(-r));
	lite = mix(lite, sun * 0.86, gold * step(mod(id2, 4.0), 1.5));
	vec3 b = mix(deep, lite, even);
	vec2 g = mat2(vec2(0.7071, 0.7071), vec2(-0.7071, 0.7071)) * p * 30.0;
	float cell = length(fract(g) - 0.5);
	float ga = pix * 30.0;
	float big = mix(0.08, 0.5, smoothstep(0.55, 1.9, r));   // (print dots: the dark ones grow toward the page's edge, the pale ones toward its middle)
	b = mix(b, deep, even * 0.5 * (1.0 - smoothstep(big - ga, big + ga, cell)));
	float small = 0.42 * (1.0 - smoothstep(0.5, 1.35, r));
	b = mix(b, lite, (1.0 - even) * 0.5 * (1.0 - smoothstep(small - ga, small + ga, cell)) * step(0.04, small));
	float gap = min(fract(u2), 1.0 - fract(u2)) * TURN * r / n2;
	float pen = 0.0035 + 0.004 * noise(vec2(id2 * 3.0, r * 5.0));
	b = mix(b, ink, 1.0 - smoothstep(pen, pen + pix * 1.5, gap));
	b += pale * exp(-r * r * 1.5) * 0.35;
	b *= mix(1.0, 0.22, smoothstep(0.95, 2.2, r));

	// The jagged star right behind the card: its shadow, its ink, its paper with dots round the rim
	float line2 = 0.013;
	if (star > 0.001) {
		float a3 = a - turn * 0.35;
		vec2 q = p - vec2(0.03, 0.045);
		float r3 = length(q);
		float shade = spiky(r3, atan(q.y, q.x) - turn * 0.35, 19.0, 0.56 * star, 0.95 * star, 3.0);
		if (gold > 0.0) {
			float back = spiky(r, a3 + 0.11, 23.0, 0.66 * star, 1.22 * star, 57.0);
			float q2 = spiky(r3, atan(q.y, q.x) - turn * 0.35 + 0.11, 23.0, 0.66 * star, 1.22 * star, 57.0);
			b = mix(b, ink, 0.55 * gold * smoothstep(0.0, pix * 2.0, q2));
			b = mix(b, ink, gold * smoothstep(-line2 - pix, -line2 + pix, back));
			b = mix(b, mix(vec3(1.0, 0.66, 0.12), vec3(1.0, 0.86, 0.36), smoothstep(0.35, 0.0, back)), gold * smoothstep(-pix, pix, back));
		}
		b = mix(b, ink, 0.5 * smoothstep(0.0, pix * 2.0, shade));
		float in_ = spiky(r, a3, 19.0, 0.56 * star, 0.95 * star, 3.0);
		vec3 paper = mix(vec3(1.0, 0.965, 0.87), pale, 0.22) * mix(0.96, 0.62, soft);
		float rim = 0.44 * smoothstep(0.3, 0.0, in_);
		paper = mix(paper, mix(paper, col.rgb, 0.75), 1.0 - smoothstep(rim - ga, rim + ga, cell));
		b = mix(b, ink, smoothstep(-line2 - pix, -line2 + pix, in_));
		b = mix(b, paper, smoothstep(-pix, pix, in_));
	}

	float edge = burst * 3.3 - r - (noise(way * 7.0 + seed) - 0.5) * 0.34 * step(burst, 0.999);
	float there = smoothstep(0.0, 0.02, edge) * step(0.0001, burst);
	page = mix(page, ink, smoothstep(-0.05, 0.0, edge) * step(0.0001, burst) * step(burst, 0.999));   // (its ragged, inked front)
	COLOR = vec4(mix(page, b, there), max(gather * mix(0.95, 0.8, smoothstep(0.9, 2.2, r)), there * 0.98) * COLOR.a);
}
