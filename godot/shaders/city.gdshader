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
	vec2 at = UV;
	if (abs(lean.x) + abs(lean.y) > 1e-5) {     // what's seen here: the nearest thing that has slid this far
		float level = 1.0, was = 1.0, short_ = 0.0;
		for (int i = 0; i < 10; i++) {
			at = UV - lean * (level - 0.35);
			float near = 1.0 - textureLod(map, at, 0.0).r;
			if (near >= level) {
				float over = near - level;
				level = mix(level, was, over / max(over + short_, 1e-4));
				at = UV - lean * (level - 0.35);
				break;
			}
			was = level;
			short_ = level - near;
			level -= 0.1;
		}
	}
	vec3 what = texture(map, at).rgb;
	float t = TIME;
	float wave = smooth_noise(at * vec2(60.0, 260.0) + vec2(t * 0.30, -t * 0.7)) - 0.5;
	vec2 wet = at + vec2(0.0005, 0.0030) * wave * what.g * alive;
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
	vec3 lit = texture(TEXTURE, wet).rgb - off;
	float breath = 1.0 + 0.16 * (smooth_noise(at * vec2(26.0, 14.0) + vec2(t * 0.6, -t * 0.4)) - 0.5) * alive;
	COLOR = vec4(off + lit * power * breath, 1.0) * tint;
}
