shader_type canvas_item;
// Smoke over Story Mode's city, and the flame under it on the chimneys (scripts/ui/city_life.gd): a picture-less square for each, as wide as nine of
// its mouths and as tall as eleven. COLOR: r how near it is, g how much of the district's power is on, b its own number, a: 1 when it has a flame.
#include "res://shaders/city_life.gdshaderinc"

float hash1(vec2 p) {
	return fract(sin(dot(p, vec2(41.3, 289.1))) * 23758.5453);
}

float lump(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash1(i), hash1(i + vec2(1.0, 0.0)), f.x), mix(hash1(i + vec2(0.0, 1.0)), hash1(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	float near = tell.r, power = tell.g, own = tell.b * 61.0;
	vec2 p = vec2((UV.x - 0.5) * 9.0, 9.0 - UV.y * 11.0);      // in mouths: 0, 0 is where the smoke starts
	float t = TIME * 0.62 + own;
	// Round puffs, each inked, rolling up out of it and growing as they go; they lean with the wind and thin out. The young ones are behind.
	vec4 c = vec4(0.0);
	vec2 at_smoke = tell.a > 0.5 ? p : (p + vec2(0.0, 0.75)) * vec2(1.45, 1.22);      // (the volcano's is a slimmer one, from down in the crater)
	float beat = t * 1.25;
	const int PUFFS = 13;
	for (int i = 0; i < PUFFS * 2; i++) {
		float age = (float(i / 2) + fract(beat)) / float(PUFFS);
		vec2 who = vec2(floor(beat) - float(i / 2) + own, float(i & 1) * 7.0);
		float a = hash1(who), b = hash1(who + 3.7);
		float up = 7.4 * pow(age, 0.86);
		float r = (0.40 + 0.235 * up) * (0.72 + 0.56 * b);
		vec2 mid = vec2(0.050 * up * up + (float(i & 1) * 1.1 - 0.55 + (a - 0.5) * 0.8) * (0.34 + 0.24 * up), up + (b - 0.5) * 0.7);
		vec2 d = (at_smoke - mid) / r;
		float far_ = dot(d, d);
		if (far_ > 1.7) {
			continue;
		}
		float curl = lump(d * 1.9 + who.x * 3.1 + vec2(0.0, -t * 0.8)) * 0.65 + lump(d * 4.3 + who.x * 5.7) * 0.35;
		float out_ = sqrt(far_) + (curl - 0.5) * 0.46;
		float soft = max(fwidth(out_), 0.008);
		float ink = clamp(soft * 5.0, 0.025, 0.085);
		float in_ = smoothstep(0.98, 0.98 - soft * 1.5, out_);
		if (in_ <= 0.0) {
			continue;
		}
		float moon = dot(d, vec2(-0.55, 0.83)) + (curl - 0.5) * 0.9, under = dot(d, vec2(0.20, -0.98)) + (curl - 0.5) * 0.9;
		vec3 smoke = mix(vec3(0.090, 0.074, 0.145), vec3(0.175, 0.146, 0.245), smoothstep(-0.20, -0.20 + soft * 2.0, moon));
		smoke = mix(smoke, vec3(0.300, 0.260, 0.395), smoothstep(0.40, 0.40 + soft * 2.0, moon));
		vec3 glow = mix(vec3(0.33, 0.060, 0.045), vec3(0.74, 0.200, 0.055), smoothstep(-0.35, -0.35 + soft * 2.0, under));
		glow = mix(glow, vec3(1.0, 0.55, 0.16), smoothstep(0.30, 0.30 + soft * 2.0, under));
		smoke = mix(smoke, glow, power * clamp(1.45 * exp(-up * 0.80) + 0.42 * exp(-up * 0.35) * smoothstep(0.25, 0.7, under), 0.0, 0.95));
		smoke = mix(smoke, vec3(0.035, 0.022, 0.055), smoothstep(0.98 - ink - soft, 0.98 - ink + soft * 0.5, out_) * 0.80);      // (its ink)
		in_ *= smoothstep(0.0, 0.05, age) * (1.0 - smoothstep(0.30, 0.94, age));
		c.rgb = mix(c.rgb, smoke, in_ / max(in_ + c.a * (1.0 - in_), 1e-4));
		c.a = in_ + c.a * (1.0 - in_);
	}
	// The flame, from the chimney's mouth up
	if (tell.a > 0.5) {
		float y = (p.y + 1.78) / 2.75;
		if (y > 0.0 && y < 1.2) {
			float f = TIME * 2.4 + own;
			float side = p.x + (lump(vec2(y * 2.6 - f, own)) - 0.5) * 0.62 * y;
			float lick = lump(vec2(side * 3.4 + own, y * 3.0 - f * 1.6)) * 0.6 + lump(vec2(side * 7.0, y * 6.0 - f * 2.7)) * 0.4;
			float half_ = 0.66 * pow(max(1.0 - y, 0.0), 0.62) * smoothstep(-0.16, 0.13, y);
			float in_ = 1.0 - abs(side) / max(half_, 0.001) + (lick - 0.5) * 1.1 * smoothstep(0.05, 0.6, y);
			float fe = max(fwidth(in_), 0.02);
			float fire = smoothstep(0.0, fe * 1.5, in_) * step(0.001, half_);
			vec3 hot = mix(vec3(0.93, 0.22, 0.04), vec3(1.0, 0.56, 0.09), smoothstep(0.22, 0.22 + fe, in_));
			hot = mix(hot, vec3(1.0, 0.86, 0.36), smoothstep(0.50, 0.50 + fe, in_));
			hot = mix(hot, vec3(1.0, 0.98, 0.80), smoothstep(0.80, 0.80 + fe, in_) * (1.0 - y));
			fire *= smoothstep(0.25, 0.6, power);
			c = vec4(mix(c.rgb, hot, fire), max(c.a, fire));
		}
	}
	COLOR = vec4(c.rgb, c.a * in_front(near));
}
