// A match's arena, filmed in Blender (tools/blender/render_arena.py) and laid back on its own shapes from where the
// camera stood: every light, shadow and reflection is in the picture, and because the shapes are real it all shifts as
// the camera leans. What it leans past shows what was behind. On top of the picture: standing water ripples, the lamps
// breathe and flare, and a blow lights up what's near it.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;
#include "res://shaders/sway.gdshaderinc"
#include "res://shaders/caught.gdshaderinc"
uniform sampler2D pic : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D back : source_color, filter_linear_mipmap, repeat_disable;     // what's behind what stands in front
uniform sampler2D lamps : source_color, filter_linear, repeat_disable;           // only what the lamps give
uniform sampler2D marks : filter_linear, repeat_disable;                         // r: how far off (2 to 60 m, by its log), g: water, b: what burns
uniform sampler2D faces : filter_linear, repeat_disable;                         // which way everything in it faces, so a blow lights it from its own side
uniform bool faced = false;
uniform sampler2D sways : filter_linear, repeat_disable;                         // what moves by itself in it, how far (sway.gdshaderinc)
uniform sampler2D sway_kinds : filter_nearest, repeat_disable;                   // the same map: whose, and how
uniform bool swaying = false;
uniform float gust = 0.0;       // a blow: it all jumps
uniform float shape = 2.2;      // how wide the picture is for its height
uniform mat4 seen;              // the world -> the picture
uniform bool moves = false;     // it moves by itself: where each corner stood when it was filmed is in its uvs
uniform bool thing = false;     // or it's one of the three that break: home says where it stood
uniform mat4 home;
uniform float behind = 1.0;     // 0: there's no picture of what's behind (the turf map: its camera hardly leans)
uniform float flare = 0.0;      // the lamps, all of them
uniform float still = 0.0;      // 1: nothing breathes or ripples (photosensitive)
uniform float rain = 0.0;       // rings on the water
uniform vec4 burst[8];          // a blow, a lamp touched, what lights up by itself: where, how bright
uniform vec3 burst_col[8];
const vec2 BESIDE = vec2(0.0010, 0.0022);
varying vec3 stood;
varying vec3 now;

float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	now = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	stood = thing ? (home * vec4(VERTEX, 1.0)).xyz : (moves ? vec3(UV.x, UV.y, UV2.x) : now);
}

// Rings where drops land: how the water leans
vec2 rings(vec2 p, float t) {
	vec2 out_ = vec2(0.0);
	for (int k = 0; k < 2; k++) {
		vec2 q = p * (1.7 + 1.1 * float(k)) + float(k) * 3.7;
		vec2 id = floor(q);
		float r = hash2(id + float(k) * 7.0);
		float at = fract(t * (0.7 + 0.5 * r) + r * 9.0);
		vec2 o = fract(q) - 0.5 - (vec2(hash2(id + 1.3), hash2(id + 4.1)) - 0.5) * 0.5;
		float d = length(o);
		out_ += o / max(d, 0.02) * sin((d - at * 0.42) * 70.0) * smoothstep(0.07, 0.0, abs(d - at * 0.42)) * (1.0 - at);
	}
	return out_;
}

void fragment() {
	vec4 p = seen * vec4(stood, 1.0);
	vec2 uv = vec2(p.x, -p.y) / p.w * 0.5 + 0.5;
	vec3 c;
	float hidden = 0.0;
	vec3 m = texture(marks, uv).rgb;
	if (moves) {
		c = texture(pic, uv).rgb;
	} else {
		float near = m.r;       // (and right beside what stands in front: the outer half of its ink line is on the ground, and would stay there)
		for (int i = 0; i < 4 && stood.y < 0.12; i++) {
			near = min(near, textureLod(marks, uv + vec2(i < 2 ? BESIDE.x : -BESIDE.x, i % 2 == 0 ? BESIDE.y : -BESIDE.y), 0.0).r);
		}
		float met = 2.0 * exp(near * 3.4011974);
		hidden = behind * smoothstep(0.035, 0.07, (p.w - met) / p.w);
		vec2 go = vec2(0.0);
		if (m.g > 0.03 && still < 0.5) {
			vec2 w = stood.xz;
			go = vec2(lump(w * 2.3 + vec2(TIME * 0.5, 0.0)) - 0.5, lump(w * 2.3 + vec2(7.0, -TIME * 0.45)) - 0.5) * 0.0035;
			go += vec2(lump(w * 7.0 - TIME * 0.8) - 0.5, lump(w * 7.0 + TIME * 0.7 + 3.0) - 0.5) * 0.0016;
			if (rain > 0.0) { go += rings(w, TIME) * 0.0022 * rain; }
			go *= m.g;
			go *= smoothstep(0.02, 0.3, texture(marks, uv + go * 2.0).g);          // (only what's water shows in it)
		}
		vec2 gone = swaying && still < 0.5 ? sway(sways, sway_kinds, uv, TIME, gust, shape) : vec2(0.0);
		c = texture(pic, uv + go - gone).rgb;
		c *= 1.0 + 16.0 * (go.x + go.y);
		if (hidden > 0.0) { c = mix(c, texture(back, uv).rgb, hidden); }
	}
	vec3 l = texture(lamps, uv).rgb;
	float breathe = still > 0.5 ? 0.0 : (lump(vec2(TIME * 1.3, uv.x * 5.0)) - 0.5) * 0.10;
	c += l * (breathe * 0.6 + flare * 0.7) * (1.0 - hidden);
	c *= 1.0 + m.b * (still > 0.5 ? 0.0 : 0.5 * (lump(stood.xz * 1.3 + vec2(TIME * 0.25, TIME * 0.1)) - 0.45));
	vec3 n = vec3(0.0), see = normalize(CAMERA_POSITION_WORLD - now);
	for (int i = 0; i < 8; i++) {
		if (burst[i].w > 0.001) {
			vec3 d = burst[i].xyz - now;
			float k = 1.0 / (1.0 + dot(d, d) * 0.9);
			if (faced) {
				if (n == vec3(0.0)) {
					n = moves ? normalize(cross(dFdy(now), dFdx(now))) : normalize(textureLod(faces, uv, 0.0).rgb * 2.0 - 1.0);
					n *= moves && dot(n, see) < 0.0 ? -1.0 : 1.0;
				}
				k = caught(d + vec3(0.0, 0.5, 0.0), n, see, 0.12 + 0.88 * m.g, 0.9);       // (it lights from a little over where it lands)
			}
			c += (c * 2.2 + 0.03) * burst_col[i] * burst[i].w * k;
		}
	}
	ALBEDO = c;
}
