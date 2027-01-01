shader_type canvas_item;
// An evolving card breaking open from the inside (scripts/duel/evolve.gd), drawn over it: cracks run out from its middle,
// inked, light in them; some of the pieces between them already show the form it's becoming. The pieces are the same
// ones it then flies apart in.

uniform sampler2D next_tex : filter_linear_mipmap, repeat_disable;   // the form it's becoming
uniform vec2 seeds[30];      // the pieces' middles (across 0..1, down 0..tall)
uniform float open[30];      // how open each is
uniform int count = 24;
uniform float tall = 1.4016;
uniform vec2 from = vec2(0.5, 0.52);
uniform float front = 0.0;   // how far the cracks have run (1.1: everywhere)
uniform float heat = 0.0;    // 0..1: how much light is in them
uniform vec4 col : source_color = vec4(0.6, 0.35, 1.0, 1.0);

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	vec2 uv = UV;
	vec2 p = vec2(uv.x, uv.y * tall);
	vec2 q = p + (vec2(noise(p * 17.0), noise(p * 17.0 + 31.0)) - 0.5) * 0.022;   // (not ruled with a ruler)
	int at = 0;
	float best = 1e9;
	for (int i = 0; i < count; i++) {
		float d = distance(q, seeds[i]);
		if (d < best) {
			best = d;
			at = i;
		}
	}
	float e = 1e9;   // how far to the nearest crack
	for (int i = 0; i < count; i++) {
		if (i != at) {
			vec2 to = seeds[i] - seeds[at];
			e = min(e, dot(0.5 * (seeds[i] + seeds[at]) - q, to / max(length(to), 0.0001)));
		}
	}
	float run = front - distance(p, from) - (noise(p * 6.0) - 0.5) * 0.16;
	float on = smoothstep(0.0, 0.16, run);
	float wide = mix(0.0025, 0.0135, heat) * on;
	float pix = length(vec2(dFdx(p.x), dFdy(p.x))) + 0.0001;
	float core = on * (1.0 - smoothstep(wide - pix, wide + pix, e));
	float ink = on * (1.0 - smoothstep(wide * 2.1 - pix, wide * 2.1 + pix + 0.003, e));
	float glow = on * heat * (exp(-e * 26.0) * 0.75 + exp(-e * 9.0) * 0.28);
	vec3 pale = mix(col.rgb, vec3(1.0), 0.6);
	// A piece that's come open: the new form, seen through the light
	float o = open[at] * smoothstep(0.0, 0.3, run);
	vec3 peek = texture(next_tex, uv).rgb * 1.12 + col.rgb * 0.22 + pale * exp(-e * 20.0) * 0.5;
	// (drawn over the card: colour and how much of it)
	vec3 c = vec3(0.02, 0.015, 0.04);
	float al = 0.3 * heat;
	c = mix(c, peek, o);
	al = mix(al, 1.0, o);
	c = mix(c, vec3(0.02, 0.015, 0.04), ink * (1.0 - o * 0.4));
	al = max(al, ink);
	c = mix(c, pale, core);
	al = max(al, core);
	float add = glow * (1.0 - core);
	c = (c * al + mix(col.rgb, pale, 0.35) * add) / max(al + add * (1.0 - al), 0.001);
	al = al + add * (1.0 - al);
	COLOR = vec4(c, clamp(al, 0.0, 1.0) * texture(next_tex, uv).a * COLOR.a);
}
