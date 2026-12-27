// A ghost (scripts/ui/ghost_look.gd): somebody's picture while the CPU plays their deck. Printed in one cold ink from
// dark to light, swaying like something under water, light climbing through it, and coming apart into the comic's dots
// toward its feet.
//   here  how much of a ghost it is (0: the picture as it was)
//   calm  1: nothing moves (Settings, reduced flashing)
shader_type canvas_item;

uniform vec2 size = vec2(100.0);
uniform float here : hint_range(0.0, 1.0) = 1.0;
uniform float calm = 0.0;
uniform float inked : hint_range(0.0, 1.0) = 1.0;   // how much of its colour is the ink's (0: its own)
uniform float dots = 6.0;     // from one dot to the next, in pixels
uniform float fade = 0.62;    // how far down it starts to come apart
uniform vec4 ink : source_color = vec4(0.012, 0.05, 0.12, 1.0);
uniform vec4 mid : source_color = vec4(0.07, 0.47, 0.56, 1.0);
uniform vec4 lit : source_color = vec4(0.85, 1.0, 0.96, 1.0);

varying vec2 at;
varying vec4 tone;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float lum(vec3 c) { return smoothstep(0.03, 0.82, dot(c, vec3(0.3, 0.59, 0.11))); }

void vertex() {
	at = VERTEX / size;
	tone = COLOR;
}

void fragment() {
	float t = TIME * (1.0 - calm);
	float low = smoothstep(0.35, 1.0, at.y);
	float sway = (sin(at.y * 10.0 - t * 1.9) + 0.5 * sin(at.y * 21.0 + t * 2.7)) * (0.003 + 0.016 * low * low) * here;
	vec4 c = texture(TEXTURE, UV + vec2(sway, 0.0));
	float l = lum(c.rgb);
	float echo = lum(texture(TEXTURE, UV + vec2(sway * 2.0 + 0.035 * sin(t * 0.8), 0.018)).rgb);   // (itself again, a little behind)
	vec3 g = mix(mix(ink.rgb, mid.rgb, smoothstep(0.0, 0.55, l)), lit.rgb, smoothstep(0.42, 1.0, l));
	g += mid.rgb * max(echo - l, 0.0) * 0.7;
	float wisp = noise(vec2(at.x * 3.5, at.y * 2.6 + t * 0.5)) * noise(vec2(at.x * 8.0 + 3.0, at.y * 5.0 + t * 0.85));
	g += lit.rgb * wisp * wisp * (0.35 + 0.9 * low);
	// Its feet: dots, smaller the further down, until there's none of it
	vec2 p = mat2(vec2(0.866, 0.5), vec2(-0.5, 0.866)) * at * size / dots;
	float gone = smoothstep(fade, 1.08, at.y + 0.10 * (noise(vec2(at.x * 4.0, t * 0.6)) - 0.5));
	float r = length(fract(p) - 0.5);
	float dot_ = 1.0 - smoothstep(-0.09, 0.09, r - 0.80 * (1.0 - gone));
	COLOR = vec4(mix(c.rgb, g, here * inked), c.a * mix(1.0, dot_ * (0.93 + 0.07 * sin(t * 2.3)), here)) * tone;
}
