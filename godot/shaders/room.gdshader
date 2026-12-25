shader_type canvas_item;
#include "res://shaders/sway.gdshaderinc"
// A menu's backdrop with room in it (scripts/ui/living_bg.gd): its picture, and a small map of it (assets/film/<picture>_z.png:
// how far off everything is, what's wet, what's lit). Near things slide past far ones, wet floors shiver, lamps breathe.
uniform sampler2D map : filter_nearest, repeat_disable;   // (nearest: halfway between two things there's nothing)
uniform bool deep = true;           // false: there's no map of it (a phone)
uniform vec2 lean = vec2(0.0);      // how far the nearest things move, against the farthest (in the picture's uv)
uniform float alive = 1.0;          // 0: nothing moves by itself
uniform sampler2D sways : filter_linear, repeat_disable;        // what moves by itself in it, how far (sway.gdshaderinc)
uniform sampler2D sway_kinds : filter_nearest, repeat_disable;  // the same map: whose, and how
uniform bool swaying = false;
uniform sampler2D clip : filter_linear, repeat_disable;         // somebody going about in it (tools/blender/clips.py): every frame of them, cut out
uniform vec4 clip_at = vec4(0.0);     // where this frame goes in the picture (x, y, wide, high, of 1)
uniform vec4 clip_from = vec4(0.0);   // and where it is on the sheet
uniform float clip_much = 0.0;        // 0: nobody there
uniform int clip_order = 0;           // which of those who stay (below) they go behind
// Who's there all the time (the farthest first), every frame of them on a sheet of their own
const int MANY = 34;
uniform sampler2D stay : filter_linear, repeat_disable;
uniform vec4 stay_at[MANY];
uniform vec4 stay_from[MANY];
uniform int stay_n = 0;
// What burns: where its foot is, how tall (of the picture's height), how far off (as the map has it); behind which of them it is; its colour, and which frame it starts at
const int FIRES = 8;
uniform sampler2D flames : filter_linear, repeat_disable;       // (assets/live/fx.webp: 48 frames of fire, the first three rows of its eighteen)
uniform vec4 fire_at[FIRES];
uniform vec4 fire_tint[FIRES];
uniform int fire_order[FIRES];
uniform int fire_n = 0;
// What steams: where, how big, how thick
const int STEAMS = 4;
uniform vec4 steam_at[STEAMS];
uniform int steam_n = 0;
const float EDGE = 3.0;             // how wide an ink line is, in the map's dots

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float smooth_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float burning(float f, vec2 q) {
	return textureLod(flames, (vec2(mod(f, 16.0), floor(f / 16.0)) + clamp(q, vec2(0.02), vec2(0.98))) / vec2(16.0, 18.0), 0.0).r;
}

// Everything a flame is, drawn as the arenas' are (fire3d.gdshader)
vec4 flame(vec2 q, float f, vec3 hue) {
	float h = mix(burning(floor(f), q), burning(mod(floor(f) + 1.0, 48.0), q), fract(f));
	vec3 c = mix(vec3(0.03, 0.01, 0.01), hue * hue * vec3(0.75, 0.5, 0.6), smoothstep(0.07, 0.13, h));
	c = mix(c, hue, smoothstep(0.21, 0.27, h));
	c = mix(c, mix(hue, vec3(1.0, 0.95, 0.7), 0.55), smoothstep(0.43, 0.49, h));
	c = mix(c, vec3(1.0, 0.98, 0.88), smoothstep(0.69, 0.75, h));
	return vec4(c, smoothstep(0.03, 0.075, h));
}

varying vec4 tint;   // (COLOR in fragment() has the picture in it already)

void vertex() {
	tint = COLOR;
}

void fragment() {
	// What's seen here: from the nearest there could be to the farthest, the first thing that has slid to this very place.
	// (Something found on the way that belongs elsewhere is passed behind: a wire is a wire, not the edge of a wall.)
	vec2 at = UV;
	bool found = false;
	float seen = 0.0;   // (how near it is)
	int steps = clamp(int(ceil(length(lean * vec2(textureSize(map, 0))) / 2.5)), 4, 36);   // (never past a thin thing in one step)
	for (int i = 0; i <= steps && deep; i++) {
		float level = 1.0 - float(i) / float(steps);
		at = UV - lean * (level - 0.35);
		float near = 1.0 - textureLod(map, at, 0.0).r;
		if (near >= level - 0.002) {
			float there = 1.0 - textureLod(map, UV - lean * (near - 0.35), 0.0).r;
			if (abs(there - near) < 0.04) {
				at = UV - lean * (there - 0.35);
				seen = there;
				found = true;
				break;
			}
		}
	}
	// What was behind something that has slid away isn't in the picture, nor should its ink line stay behind: both show what's
	// beside them turned over, as in a mirror standing just clear of that line (EDGE), so the ground carries on without a seam.
	vec2 texel = 1.0 / vec2(textureSize(map, 0));
	float slide = length(lean / texel);          // (how far apart the nearest and the farthest are, in the map's dots)
	vec2 onward = lean / max(slide, 1e-4);       // (one dot, towards what has slid away)
	if (found && slide > 2.0) {
		for (float k = 0.0; k <= EDGE; k++) {
			float beside = 1.0 - textureLod(map, at + onward * k, 0.0).r;
			if (beside - seen > 0.05 && (beside - seen) * slide > 1.5) {
				at -= onward * 2.0 * (EDGE + 1.0 - k);
				break;
			}
		}
	} else if (!found && deep) {
		float open = 1.0, shut = 1.0, behind = 0.0, least = 10.0;
		float last = 1.0, last_near = 0.0;
		bool was = false;
		for (int i = 0; i <= steps; i++) {
			float level = 1.0 - float(i) / float(steps);
			float near = 1.0 - textureLod(map, UV - lean * (level - 0.35), 0.0).r;
			bool clear = near < level - 0.002;
			if (was && !clear && last - last_near < least) {   // (the nearest miss: what would have been seen there)
				least = last - last_near;
				open = last;
				shut = level;
				behind = last_near;
			}
			was = clear;
			last = level;
			last_near = near;
		}
		for (int i = 0; i < 5; i++) {   // (exactly where it's cut off)
			float mid = (open + shut) * 0.5;
			float near = 1.0 - textureLod(map, UV - lean * (mid - 0.35), 0.0).r;
			if (near < mid - 0.002) {
				open = mid;
				behind = near;
			} else {
				shut = mid;
			}
		}
		vec2 edge = UV - lean * (open - 0.35);
		float back = max(open - behind, 0.0) * slide;
		for (int i = 0; i < 4; i++) {   // (not into the next thing along)
			at = edge - onward * (back + 2.0 * EDGE);
			if (abs(1.0 - textureLod(map, at, 0.0).r - behind) < 0.08) {
				break;
			}
			back *= 0.5;
		}
	}
	vec3 what = deep ? texture(map, at).rgb : vec3(0.0);
	float t = TIME;
	vec2 there = at;
	// Water on the floor: what's in it wavers, more up and down than across
	float wave = smooth_noise(at * vec2(70.0, 190.0) + vec2(t * 0.35, -t * 0.9)) - 0.5;
	at += vec2(0.0006, 0.0034) * wave * what.g * alive;
	if (swaying) {
		at -= sway(sways, sway_kinds, at, t, 0.0, 16.0 / 9.0) * alive;
	}
	vec3 c = textureLod(TEXTURE, at, 0.0).rgb;
	// The fires, and how they flicker on what's round them
	vec4 fire = vec4(0.0);
	int behind_ = MANY + 1;
	float warm = 0.0;
	for (int i = 0; i < fire_n; i++) {
		vec4 f = fire_at[i];
		vec2 from = (there - f.xy) * vec2(16.0 / 9.0, 1.0) / f.z;   // (in flames' heights, from its foot)
		float own = float(i) * 11.0;
		float flick = smooth_noise(vec2(t * 7.0 + own, own)) - 0.5 + 0.5 * (smooth_noise(vec2(t * 17.0, own + 5.0)) - 0.5);
		warm += flick * alive * exp(-dot(from + vec2(0.0, 0.5), from + vec2(0.0, 0.5)) * 0.10);
		vec2 q = vec2(from.x / 0.8 + 0.5, from.y + 0.96);
		if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0 && (!deep || what.r > f.w)) {
			vec4 k = flame(q, mod(t * alive * 20.0 + own, 48.0), fire_tint[i].rgb);
			fire = vec4(mix(fire.rgb, k.rgb, k.a), max(fire.a, k.a));
			behind_ = fire_order[i];
		}
	}
	c *= 1.0 + 0.26 * warm;
	for (int i = 0; i <= stay_n; i++) {
		if (i == behind_) {
			c = mix(c, fire.rgb, fire.a);
		}
		if (i == clip_order && clip_much > 0.0) {   // (whoever's going by)
			vec2 p = (there - clip_at.xy) / clip_at.zw;
			if (p.x > 0.0 && p.y > 0.0 && p.x < 1.0 && p.y < 1.0) {
				vec4 k = textureLod(clip, clip_from.xy + p * clip_from.zw, 0.0);
				c = mix(c, k.rgb, k.a * clip_much);
			}
		}
		if (i < stay_n) {
			vec2 p = (there - stay_at[i].xy) / stay_at[i].zw;
			if (p.x > 0.0 && p.y > 0.0 && p.x < 1.0 && p.y < 1.0) {
				vec4 k = textureLod(stay, stay_from[i].xy + p * stay_from[i].zw, 0.0);
				c = mix(c, k.rgb, k.a);
			}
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
