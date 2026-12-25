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
const float EDGE = 3.0;             // how wide an ink line is, in the map's dots

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float smooth_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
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
	if (clip_much > 0.0) {
		vec2 p = (there - clip_at.xy) / clip_at.zw;
		if (p.x > 0.0 && p.y > 0.0 && p.x < 1.0 && p.y < 1.0) {
			vec4 k = textureLod(clip, clip_from.xy + p * clip_from.zw, 0.0);
			c = mix(c, k.rgb, k.a * clip_much);
		}
	}
	// Lamps: they ebb a little, each patch of them in its own time; one here and there isn't well
	vec2 patch = at * vec2(9.0, 5.0);
	float breath = 0.22 * (smooth_noise(patch + vec2(t * 0.45, -t * 0.3)) - 0.5);
	float ill = smoothstep(0.68, 0.86, smooth_noise(patch * 0.8 + 11.0)) * step(0.72, smooth_noise(vec2(t * 7.0, 3.0))) * 0.30;
	c *= 1.0 + (breath - ill) * what.b * alive;
	COLOR = vec4(c, 1.0) * tint;
}
