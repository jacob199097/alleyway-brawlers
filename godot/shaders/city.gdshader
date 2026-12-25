shader_type canvas_item;
// Story Mode's city (scripts/ui/city_view.gd): the same picture with every light on and with none, and whose light is where, so each
// district's power is its own. Windows come on one by one. Near things slide past far ones, the harbour shivers.
uniform sampler2D dark : filter_linear, repeat_disable;     // with the power out
uniform sampler2D whose : filter_linear, repeat_disable;    // each district's part of the light: the first three on top, the others under them; the rest's the town's
uniform sampler2D map : filter_linear, repeat_disable;      // r: how far off, g: water, b: which window (0: none)
uniform vec3 on_a = vec3(1.0);
uniform vec3 on_b = vec3(1.0);
uniform float town = 1.0;
uniform vec2 lean = vec2(0.0);      // how far the nearest things move, against the farthest (in the picture's uv)
uniform float alive = 1.0;          // 0: nothing moves by itself
uniform sampler2D stir : filter_linear, repeat_disable, hint_default_black;        // what stirs, how far and how (sway.gdshaderinc)
uniform sampler2D stir_kind : filter_nearest, repeat_disable, hint_default_black;
uniform float stirs = 0.0;
uniform sampler2D wheel : filter_linear, repeat_disable;     // the big wheel going round, frame by frame
uniform vec4 wheel_box = vec4(0.0);                          // where in the picture
uniform vec4 wheel_cell = vec4(1.0);                         // a frame's size on its sheet; how many across; how many
uniform float wheel_at = 0.0;                                // which frame, and how far on to the next
uniform mat3 disc_out = mat3(1.0);                           // the roulette wheel: from it to the picture, and back
uniform mat3 disc_in = mat3(0.0);
uniform float disc_turn = 0.0;
#include "res://shaders/sway.gdshaderinc"

vec3 wheel_frame(vec2 in_box, float n) {
	vec2 cell = vec2(mod(n, wheel_cell.z), floor(n / wheel_cell.z));
	vec2 half_ = 0.5 / vec2(textureSize(wheel, 0));
	return texture(wheel, clamp((cell + in_box) * wheel_cell.xy, cell * wheel_cell.xy + half_, (cell + 1.0) * wheel_cell.xy - half_)).rgb;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float smooth_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float nearness(vec2 p) {
	return 1.004 - textureLod(map, p, 0.0).r;      // (a hair over: the farthest is at 0, and has to be found)
}

varying vec4 tint;   // (COLOR in fragment() has the picture in it already)

void vertex() {
	tint = COLOR;
}

void fragment() {
	vec2 at = UV;
	if (abs(lean.x) + abs(lean.y) > 1e-5) {     // what's seen here: the nearest thing that has slid this far
		vec2 px = lean * vec2(textureSize(TEXTURE, 0));
		int steps = int(clamp(length(px) * 0.25, 4.0, 22.0));
		float down = 1.0 / float(steps), thick = max(0.08, down * 1.3);
		float level = 1.0, was = 1.0, outside = -1.0, inside = -1.0;
		bool hit = false;
		for (int i = 0; i <= steps; i++) {
			float over = nearness(UV - lean * (level - 0.35)) - level;
			if (over >= 0.0 && over < thick) {
				hit = true;
				break;
			}
			if (over >= 0.0 && outside < 0.0) {   // (gone in behind something: what's there isn't in the picture)
				outside = was;
				inside = level;
			}
			was = level;
			level -= down;
		}
		if (hit || outside < 0.0) {
			for (int i = 0; i < 5; i++) {         // (and just where: a tower's edge stays one edge)
				float mid = (level + was) * 0.5;
				float over = nearness(UV - lean * (mid - 0.35)) - mid;
				if (over >= 0.0 && over < thick) {
					level = mid;
				} else {
					was = mid;
				}
			}
			at = UV - lean * (level - 0.35);
			if (nearness(at) - level > 0.014) {   // (no: gone in behind an edge after all)
				at = UV - lean * (was - 0.35 + 3.5 / length(px));
			}
		} else {                                  // (so what's right beside it, farther off, goes on behind it)
			for (int i = 0; i < 6; i++) {
				float mid = (inside + outside) * 0.5;
				if (nearness(UV - lean * (mid - 0.35)) >= mid) {
					inside = mid;
				} else {
					outside = mid;
				}
			}
			at = UV - lean * (outside - 0.35 + 3.5 / length(px));
		}
		vec2 size = wheel_box.zw - wheel_box.xy;
		if (size.y > 0.25) {                      // (the big wheel seen from near: its spokes are never where the map has them, so all of it slides as one)
			vec2 in_ = min(UV - wheel_box.xy, wheel_box.zw - UV) / size;
			float k = smoothstep(0.0, 0.10, min(in_.x, in_.y));
			at = mix(at, UV - lean * (nearness(wheel_box.xy + size * 0.5) - 0.35), k);
		}
	}
	float t = TIME;
	if (stirs > 0.5) {
		at -= sway(stir, stir_kind, at, t, 0.0, 4608.0 / 2160.0);
	}
	vec3 what = texture(map, at).rgb;
	float wave = smooth_noise(at * vec2(60.0, 260.0) + vec2(t * 0.30, -t * 0.7)) - 0.5;
	vec2 wet = at + vec2(0.0005, 0.0030) * wave * what.g * alive;
	vec3 on_disc = disc_in * vec3(at, 1.0);
	if (on_disc.z > 0.0) {
		vec2 d = on_disc.xy / on_disc.z;
		if (dot(d, d) < 1.0) {
			float c = cos(disc_turn), s = sin(disc_turn);
			vec3 from = disc_out * vec3(d.x * c + d.y * s, d.y * c - d.x * s, 1.0);
			wet = from.xy / from.z;
		}
	}
	// Whose light it is, and how much of it there is
	vec2 half_ = vec2(at.x, clamp(at.y * 0.5, 0.002, 0.498));
	vec3 a = texture(whose, half_).rgb, b = texture(whose, half_ + vec2(0.0, 0.5)).rgb;
	float power = dot(a, on_a) + dot(b, on_b) + max(0.0, 1.0 - dot(a + b, vec3(1.0))) * town;
	power = clamp(power, 0.0, 1.0);
	if (power > 0.001 && power < 0.999) {       // a window is on or off, each at its own share of the power (between two, a bit of both)
		ivec2 most = textureSize(map, 0) - ivec2(1);
		vec2 spot = at * vec2(most + ivec2(1)) - 0.5;
		vec2 part = fract(spot);
		float got = 0.0;
		for (int i = 0; i < 4; i++) {
			ivec2 step_ = ivec2(i & 1, i >> 1);
			vec3 here = texelFetch(map, clamp(ivec2(floor(spot)) + step_, ivec2(0), most), 0).rgb;
			float who = here.b - 0.08;
			float on = here.b > 0.05 ? mix(smoothstep(who, who + 0.08, power), power, here.g) : power;
			got += on * (step_.x == 1 ? part.x : 1.0 - part.x) * (step_.y == 1 ? part.y : 1.0 - part.y);
		}
		power = got;
	}
	vec3 off = texture(dark, wet).rgb;
	vec3 lit = texture(TEXTURE, wet).rgb;
	vec2 in_box = (at - wheel_box.xy) / max(wheel_box.zw - wheel_box.xy, vec2(1e-5));
	vec2 to_edge = min(in_box, 1.0 - in_box);
	if (min(to_edge.x, to_edge.y) > 0.0) {
		float n = floor(wheel_at);
		vec3 now = mix(wheel_frame(in_box, n), wheel_frame(in_box, mod(n + 1.0, wheel_cell.w)), smoothstep(0.0, 1.0, wheel_at - n));
		lit = mix(lit, now, smoothstep(0.0, 0.03, min(to_edge.x, to_edge.y)));
	}
	lit -= off;
	float breath = 1.0 + 0.16 * (smooth_noise(at * vec2(26.0, 14.0) + vec2(t * 0.6, -t * 0.4)) - 0.5) * alive;
	COLOR = vec4(off + lit * power * breath, 1.0) * tint;
}
