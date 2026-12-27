shader_type canvas_item;
#include "res://shaders/sway.gdshaderinc"
#include "res://shaders/caught.gdshaderinc"
// A menu's backdrop with room in it (scripts/ui/living_bg.gd): its picture, and a small map of it (assets/film/<picture>_z.png:
// how far off everything is, what's wet, what's lit). Near things slide past far ones, wet floors shiver, lamps breathe.
uniform sampler2D map : filter_linear, repeat_disable;
uniform bool deep = true;           // false: there's no map of it (a phone)
uniform vec2 lean = vec2(0.0);      // how far the nearest things move, against the farthest (in the picture's uv)
uniform float alive = 1.0;          // 0: nothing moves by itself
uniform sampler2D sways : filter_linear, repeat_disable;        // what moves by itself in it, how far (sway.gdshaderinc)
uniform sampler2D sway_kinds : filter_nearest, repeat_disable;  // the same map: whose, and how
uniform bool swaying = false;
uniform sampler2D faces : filter_linear, repeat_disable;        // which way everything in it faces (r: across, g: up), b: how open it is
uniform bool faced = false;
uniform vec3 pointer = vec3(0.5, 0.5, 0.0);                     // a soft light that goes with it: where in the picture, how bright
uniform sampler2D clip_faces : filter_linear, repeat_disable;   // ... and which way those people do, laid out as their sheets
uniform bool clip_faced = false;
uniform sampler2D stay_faces : filter_linear, repeat_disable;
uniform bool stay_faced = false;
uniform sampler2D clip : filter_linear, repeat_disable;         // somebody going about in it (tools/blender/clips.py): every frame of them, cut out
uniform vec4 clip_at = vec4(0.0);     // where this frame goes in the picture (x, y, wide, high, of 1)
uniform vec4 clip_from = vec4(0.0);   // and where it is on the sheet
uniform float clip_much = 0.0;        // 0: nobody there
uniform int clip_order = 0;           // which of those who stay (below) they go behind
// Who's there all the time (the farthest first), every frame of them on a sheet of their own
const int MANY = 44;
uniform sampler2D stay : filter_linear, repeat_disable;
uniform vec4 stay_at[MANY];
uniform vec4 stay_from[MANY];
uniform float stay_far[MANY];
uniform int stay_n = 0;
// What burns: where its foot is, how tall (of the picture's height), how far off (as the map has it); behind which of them it is; its colour, and which frame it starts at
const int FIRES = 8;
uniform sampler2D flames : filter_linear, repeat_disable;       // (assets/live/fx.webp: 48 frames of fire, the first three rows of its eighteen)
uniform vec4 fire_at[FIRES];
uniform vec4 fire_tint[FIRES];      // (its fourth: how much of its foot is behind what it burns in)
uniform int fire_order[FIRES];
uniform int fire_n = 0;
// What steams: where, how big, how thick
const int STEAMS = 4;
uniform vec4 steam_at[STEAMS];
uniform int steam_n = 0;
uniform sampler2D under : filter_linear, repeat_disable;        // the picture without its thin things (wires, railings, bulbs): what's behind them
uniform bool has_under = false;
#include "res://shaders/slide.gdshaderinc"

// What's there. shift: how it's moved by itself (water, wind)
vec3 look(sampler2D picture, vec2 p, vec2 shift, bool below) {
	vec4 u = has_under ? textureLod(under, p, 0.0) : vec4(0.0);
	if (below) {
		return u.rgb;
	}
	vec3 c = textureLod(picture, p + shift, 0.0).rgb;
	if (u.a > 0.52) {                             // (right beside something thin: the wall, without its ink)
		vec4 m = textureLod(map, p, 0.0);
		c = mix(c, u.rgb, (u.a * 2.0 - 1.0) * (1.0 - smoothstep(0.006, 0.014, (m.a - 0.1) / 0.9 - m.r)));
	}
	return c;
}

// Where in the picture what's seen here is; below: it's behind something thin, so in the picture without them
vec2 seen_at(vec2 uv, vec2 px, out bool below) {
	vec2 at = slid_by(uv, px, 40.0, true, below);
	below = below && has_under;
	if (below) {
		bool hid;
		at = slid_by(uv, px, 40.0, false, hid);
		vec4 m = textureLod(map, at, 0.0);
		below = (m.a - 0.1) / 0.9 - m.r > 0.006;     // (nothing thin just there: it's in the picture itself, and sharper)
	}
	return at;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float smooth_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// (smoothed between its dots, so its edges are lines at any size)
float burning(float f, vec2 q) {
	vec2 many = vec2(textureSize(flames, 0));
	vec2 p = (vec2(mod(f, 16.0), floor(f / 16.0)) + clamp(q, vec2(0.02), vec2(0.98))) / vec2(16.0, 18.0) * many - 0.5;
	vec2 i = floor(p), x = p - i;
	vec2 w0 = (1.0 - x) * (1.0 - x) * (1.0 - x) / 6.0, w1 = (4.0 - 6.0 * x * x + 3.0 * x * x * x) / 6.0;
	vec2 w3 = x * x * x / 6.0, w2 = 1.0 - w0 - w1 - w3;
	vec2 g0 = w0 + w1, g1 = w2 + w3;
	vec2 a = (i - 0.5 + w1 / g0) / many, b = (i + 1.5 + w3 / g1) / many;
	return g0.y * (g0.x * textureLod(flames, a, 0.0).r + g1.x * textureLod(flames, vec2(b.x, a.y), 0.0).r)
		+ g1.y * (g0.x * textureLod(flames, vec2(a.x, b.y), 0.0).r + g1.x * textureLod(flames, b, 0.0).r);
}

// Everything a flame is, drawn as the arenas' are (fire3d.gdshader)
vec4 flame(vec2 q, float f, vec3 hue) {
	float h = mix(burning(floor(f), q), burning(mod(floor(f) + 1.0, 48.0), q), fract(f));
	float aa = clamp(fwidth(h) * 0.8, 0.012, 0.12);
	vec3 c = mix(vec3(0.03, 0.01, 0.01), hue * hue * vec3(0.75, 0.5, 0.6), smoothstep(0.09 - aa, 0.09 + aa, h));
	c = mix(c, hue, smoothstep(0.23 - aa, 0.23 + aa, h));
	c = mix(c, mix(hue, vec3(1.0, 0.95, 0.7), 0.55), smoothstep(0.46 - aa, 0.46 + aa, h));
	c = mix(c, vec3(1.0, 0.98, 0.88), smoothstep(0.72 - aa, 0.72 + aa, h));
	return vec4(c, smoothstep(0.045 - aa * 0.5, 0.045 + aa, h));
}

// Where in the picture this place would be for somebody (or a flame) this far off: all of them slides as one, whatever's behind them.
vec2 with(float far, vec2 uv) {
	return deep ? uv - lean * (0.654 - far) : uv;
}

varying vec4 tint;   // (COLOR in fragment() has the picture in it already)
varying flat vec3 lamp;      // the pointer's light: where

// Where a place in the picture is, as we see it (metres, across, up, towards us); far: as the map has it
vec3 stands(vec2 at, float far) {
	return vec3((at.x - 0.5) * 1.51, (0.5 - at.y) * 0.85, -1.0) * 1.5 * exp(far * 3.4011974);
}

void vertex() {
	tint = COLOR;
	lamp = vec3(0.0);
	if (faced && pointer.z > 0.0) {     // (nearer than what's round there, and it doesn't jump at every edge)
		float far = 0.0;
		for (int i = 0; i < 25; i++) {
			far += textureLod(map, pointer.xy + (vec2(float(i % 5), float(i / 5)) - 2.0) * vec2(0.045, 0.08), 0.0).r / 25.0;
		}
		lamp = stands(pointer.xy, far) * 0.74;
	}
}

void fragment() {
	vec2 at = UV;
	vec2 right = dFdx(UV), down = dFdy(UV);
	bool below = false;
	bool slides = deep && abs(lean.x) + abs(lean.y) > 1e-5;
	if (slides) {
		at = seen_at(UV, lean * vec2(textureSize(TEXTURE, 0)), below);
	}
	vec4 what = deep ? textureLod(map, at, 0.0) : vec4(0.0);
	if (below) {
		what.r = (what.a - 0.1) / 0.9;
	}
	float t = TIME;
	vec2 there = at;
	// Water on the floor: what's in it wavers, more up and down than across
	float wave = smooth_noise(at * vec2(70.0, 190.0) + vec2(t * 0.35, -t * 0.9)) - 0.5;
	at += vec2(0.0006, 0.0034) * wave * what.g * alive;
	if (swaying && !below) {
		at -= sway(sways, sway_kinds, at, t, 0.0, 16.0 / 9.0) * alive;
	}
	vec3 c = slides ? look(TEXTURE, there, at - there, below) : textureLod(TEXTURE, at, 0.0).rgb;
	if (slides) {                                // (along the edge of something nearer, three looks for one: no steps in it)
		vec2 dot_ = 3.0 / vec2(textureSize(TEXTURE, 0));
		float here = what.r, off = 0.0;
		for (int i = 0; i < 4; i++) {
			off = max(off, abs(textureLod(map, there + dot_ * vec2(i < 2 ? 1.0 : -1.0, i % 2 == 0 ? 1.0 : -1.0), 0.0).r - here));
		}
		if (off > 0.02) {
			vec2 px = lean * vec2(textureSize(TEXTURE, 0));
			for (int i = 0; i < 2; i++) {
				bool below_;
				vec2 p = seen_at(UV + (right + down * 0.45) * (i == 0 ? 0.36 : -0.36), px, below_);
				c += look(TEXTURE, p, at - there, below_);
			}
			c /= 3.0;
		}
	}
	// The fires, and how they flicker on what's round them
	vec4 fire = vec4(0.0);
	int behind_ = MANY + 1;
	float warm = 0.0;
	float flicks[FIRES];
	vec3 side = faced ? textureLod(faces, there, 0.0).rgb * vec3(2.0, 2.0, 1.0) - vec3(1.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0);
	float off_ = what.r;
	for (int i = 0; i < fire_n; i++) {
		vec4 f = fire_at[i];
		vec2 from = (with(f.w, UV) - f.xy) * vec2(16.0 / 9.0, 1.0) / f.z;   // (in flames' heights, from its foot)
		float own = float(i) * 11.0;
		float flick = smooth_noise(vec2(t * 7.0 + own, own)) - 0.5 + 0.5 * (smooth_noise(vec2(t * 17.0, own + 5.0)) - 0.5);
		flicks[i] = flick * alive;
		warm += flick * alive * exp(-dot(from + vec2(0.0, 0.5), from + vec2(0.0, 0.5)) * 0.10);
		vec2 q = vec2(from.x / 0.8 + 0.5, from.y + 0.96);
		if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0 && (-from.y > fire_tint[i].a || fire_tint[i].a < 0.001) && (!deep || what.r > f.w - 0.012)) {
			vec4 k = flame(q, mod(t * alive * 20.0 + own, 48.0), fire_tint[i].rgb);
			fire = vec4(mix(fire.rgb, k.rgb, k.a), max(fire.a, k.a));
			behind_ = fire_order[i];
		}
	}
	c *= faced ? 1.0 : 1.0 + 0.26 * warm;
	for (int i = 0; i <= stay_n; i++) {
		if (i == behind_) {
			c = mix(c, fire.rgb, fire.a);
			side.z *= 1.0 - fire.a;
		}
		if (i == clip_order && clip_much > 0.0) {   // (whoever's going by)
			float far = deep ? textureLod(map, clip_at.xy + clip_at.zw * vec2(0.5, 0.86), 0.0).r : 0.0;      // (as far off as the floor by their feet)
			vec2 p = (with(far, UV) - clip_at.xy) / clip_at.zw;
			if (p.x > 0.0 && p.y > 0.0 && p.x < 1.0 && p.y < 1.0) {
				vec4 k = textureLod(clip, clip_from.xy + p * clip_from.zw, 0.0);
				c = mix(c, k.rgb, k.a * clip_much);
				if (clip_faced && k.a > 0.01) {
					vec3 f = textureLod(clip_faces, clip_from.xy + p * clip_from.zw, 0.0).rgb;
					side = mix(side, vec3(f.rg * 2.0 - 1.0, 1.0), f.b * k.a * clip_much);
					off_ = mix(off_, far, f.b);
				}
			}
		}
		if (i < stay_n) {
			vec2 p = (with(stay_far[i], UV) - stay_at[i].xy) / stay_at[i].zw;
			if (p.x > 0.0 && p.y > 0.0 && p.x < 1.0 && p.y < 1.0 && (!deep || what.r > stay_far[i] - 0.035)) {
				vec4 k = textureLod(stay, stay_from[i].xy + p * stay_from[i].zw, 0.0);
				c = mix(c, k.rgb, k.a);
				if (stay_faced && k.a > 0.01) {
					vec3 f = textureLod(stay_faces, stay_from[i].xy + p * stay_from[i].zw, 0.0).rgb;
					side = mix(side, vec3(f.rg * 2.0 - 1.0, 1.0), f.b * k.a);
					off_ = mix(off_, stay_far[i], f.b);
				}
			}
		}
	}
	// What lights it from its own side: the fires, as they flicker, and the pointer
	if (faced) {
		vec3 n = normalize(vec3(side.xy, sqrt(max(0.05, 1.0 - dot(side.xy, side.xy)))));
		vec3 now = stands(there, off_), see = normalize(-now);
		float glow = 0.0;
		for (int i = 0; i < fire_n; i++) {
			vec4 f = fire_at[i];
			vec3 from = stands(f.xy - vec2(0.0, f.z * 0.5), f.w), to = from - now;
			glow += flicks[i] * caught(to, n, see, 0.4 * what.g, 0.9 / max(0.2, f.z * f.z * from.z * from.z));
		}
		c *= 1.0 + 0.34 * glow * side.z;
		if (pointer.z > 0.0) {
			float wide = 0.42 * -lamp.z;
			c += (c * 1.5 + 0.010) * vec3(1.0, 0.92, 0.80) * pointer.z * (0.35 + 0.65 * side.z) * caught(lamp - now, n, see, 0.15 + 0.85 * what.g, 1.0 / (wide * wide));
		}
	}
	// Steam: it rises, wanders and thins
	for (int i = 0; i < steam_n; i++) {
		vec2 p = (there - steam_at[i].xy) * vec2(16.0 / 9.0, 1.0) / steam_at[i].z;
		float y = -p.y * 0.5;
		if (y > 0.0 && y < 1.0 && abs(p.x) < 1.0) {
			float s = t * alive * 0.5 + float(i) * 7.0;
			float x = p.x + (smooth_noise(vec2(y * 2.2 - s * 1.1, float(i))) - 0.5) * 0.9 * y;
			float body = smoothstep(1.0, 0.15, abs(x) / mix(0.24, 0.86, pow(y, 0.7))) * smoothstep(0.0, 0.10, y) * pow(1.0 - y, 0.8);
			float n = smooth_noise(vec2(x * 2.4, y * 3.2 - s * 1.7)) * 0.6 + smooth_noise(vec2(x * 5.0 + 3.0, y * 6.4 - s * 2.6)) * 0.4;
			float h = body * (0.35 + 1.1 * n);
			c = mix(c, vec3(0.80, 0.80, 0.86), (smoothstep(0.16, 0.30, h) * 0.16 + smoothstep(0.34, 0.48, h) * 0.14 + smoothstep(0.55, 0.72, h) * 0.12) * steam_at[i].w);
		}
	}
	// Lamps: they ebb a little, each patch of them in its own time; one here and there isn't well
	vec2 patch = at * vec2(9.0, 5.0);
	float breath = 0.22 * (smooth_noise(patch + vec2(t * 0.45, -t * 0.3)) - 0.5);
	float ill = smoothstep(0.68, 0.86, smooth_noise(patch * 0.8 + 11.0)) * step(0.72, smooth_noise(vec2(t * 7.0, 3.0))) * 0.30;
	c *= 1.0 + (breath - ill) * what.b * alive;
	COLOR = vec4(c, 1.0) * tint;
}
