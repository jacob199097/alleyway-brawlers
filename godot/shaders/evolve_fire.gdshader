shader_type canvas_item;
// Fire drawn as a comic draws it (scripts/duel/evolve.gd): flat tones from deep red to white heat, an ink line round
// them, tongues tearing off at the top. "life" is how high it burns.

uniform vec4 low : source_color = vec4(0.72, 0.1, 0.03, 1.0);
uniform vec4 mid : source_color = vec4(1.0, 0.38, 0.05, 1.0);
uniform vec4 high : source_color = vec4(1.0, 0.76, 0.16, 1.0);
uniform vec4 core : source_color = vec4(1.0, 0.96, 0.72, 1.0);
uniform float life = 0.0;
uniform float wide = 1.7;     // its width over its height
uniform float clock = 0.0;    // (its own time: slower in Photosensitive mode)
uniform float seed = 0.0;
uniform float bare = 0.0;     // how low it burns in the middle, in front of a card (0: as high as the rest)

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7)) + seed) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	float h = 1.0 - UV.y;                       // up from its foot
	float x = (UV.x - 0.5) * 2.0;               // -1..1 across
	vec2 p = vec2((UV.x - 0.5) * wide, h);
	float t = clock;
	p.x += (noise(vec2(p.x * 3.0 + seed, h * 3.2 - t * 1.7)) - 0.5) * 0.3 * h;   // (it sways, more the higher up)
	// tongues: noise drawn out upward, climbing
	float big = noise(vec2(p.x * 7.0, h * 1.5 - t * 1.5));
	float small = noise(vec2(p.x * 16.0 + 9.0, h * 3.6 - t * 2.7));
	float lick = big * 0.68 + small * 0.32;
	float tall = (0.3 + 0.95 * lick) * life * (1.0 - 0.42 * x * x) * mix(1.0, 1.0 - bare, smoothstep(0.75, 0.3, abs(x)));
	float v = tall - h;                         // how deep inside the fire
	v -= 0.5 * smoothstep(0.55, 0.9, noise(vec2(p.x * 9.0, h * 5.0 - t * 2.2))) * smoothstep(0.2, 0.75, h);   // (gaps where it tears)
	v -= 0.9 * smoothstep(0.66, 1.0, abs(x) + 0.1 * (noise(vec2(h * 6.0 - t * 2.0, seed)) - 0.5));   // (it burns low toward its ends)
	float foot = 0.03 + 0.11 * x * x + 0.07 * noise(vec2(p.x * 5.0 + 3.0, t * 0.7));
	v = min(v, (h - foot) * 2.2);               // (and closes under itself in tongues, never on a straight line)
	float aa = fwidth(v) + 0.0015;
	float ink = 0.016;
	vec3 c = vec3(0.05, 0.015, 0.02);
	c = mix(c, low.rgb, smoothstep(ink - aa, ink + aa, v));
	c = mix(c, mid.rgb, smoothstep(0.075 - aa, 0.075 + aa, v));
	c = mix(c, high.rgb, smoothstep(0.2 - aa, 0.2 + aa, v));
	c = mix(c, core.rgb, smoothstep(0.38 - aa, 0.38 + aa, v));
	COLOR = vec4(c, smoothstep(-aa, aa, v) * COLOR.a);
}
