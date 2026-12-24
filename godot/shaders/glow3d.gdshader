// Whatever gives light on a set: lamps, paper walls, screens, and (kind) lava running down, a tank of something, a way
// through to somewhere else, a mirror of another sky.
shader_type spatial;
render_mode unshaded, cull_disabled;
#include "res://shaders/set3d.gdshaderinc"
uniform vec3 tint : source_color = vec3(1.0);
uniform float power = 1.0;
uniform float on = 1.0;         // (the city's: below 1 its lights go out, each at its own moment)
uniform int kind = 0;           // 0 a lamp, 1 lava, 2 a tank, 3 a portal, 4 a mirror

float fbm(vec2 p) { return lump(p) * 0.5 + lump(p * 2.1 + 7.3) * 0.3 + lump(p * 4.3 - 3.1) * 0.2; }

void fragment() {
	if (cleared(at)) { discard; }
	vec3 n = normalize(out_way);
	vec2 p = abs(n.y) > 0.7 ? at.xz : abs(n.x) > abs(n.z) ? vec2(at.z, at.y) : vec2(at.x, at.y);
	float face = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
	vec3 c = tint * power;
	if (kind == 0) {
		float cloth = 0.80 + 0.34 * fbm(p * 1.7) + 0.05 * sin(p.y * 95.0) * smoothstep(3.0, 0.5, length(VERTEX) * 0.2);
		c *= mix(0.42, 1.12, pow(face, 0.7)) * mix(cloth, 1.0, clamp(power - 1.5, 0.0, 1.0));
		c += clamp(power - 1.4, 0.0, 3.0) * 0.22 * pow(face, 2.0);        // (white in the middle of the bright ones)
	} else if (kind == 1) {
		float flow = abs(n.y) > 0.7 ? 0.05 : 0.55;
		vec2 q = vec2(p.x * 1.4, p.y * 0.35 + TIME * flow);
		q.x += 0.5 * (fbm(vec2(p.x, p.y * 0.5 + TIME * flow * 0.6)) - 0.5);
		float h = fbm(q * 1.6) * 0.65 + fbm(q * vec2(5.0, 1.6) + 9.0) * 0.35;
		float crust = smoothstep(0.50, 0.38, h);
		c = mix(vec3(1.0, 0.26, 0.02), vec3(1.0, 0.74, 0.22), smoothstep(0.42, 0.72, h)) * (0.55 + 1.5 * h) * max(1.0, power);
		c = mix(c, vec3(0.10, 0.02, 0.01), crust * 0.88);
	} else if (kind == 2) {
		float h = fbm(vec2(p.x * 2.0 + sin(p.y * 2.0 + TIME * 0.5) * 0.3, p.y * 1.1 - TIME * 0.12));
		c *= (0.35 + 1.1 * h) * mix(0.25, 1.35, pow(face, 1.4)) * (0.6 + 0.35 * p.y);
		for (int i = 0; i < 3; i++) {
			vec2 b = p * (7.0 + 4.0 * float(i)) + vec2(sin(p.y * 6.0 + TIME + float(i)) * 0.25, -TIME * (1.1 + 0.5 * float(i)));
			vec2 id = floor(b);
			vec2 o = fract(b) - 0.5 - (vec2(hash2(id), hash2(id + 3.0)) - 0.5) * 0.5;
			float r = 0.10 + 0.14 * hash2(id + 9.0);
			float d = length(o);
			c += tint * step(0.72, hash2(id + 5.0)) * (smoothstep(r, r - 0.05, d) * 0.35 + smoothstep(0.05, 0.0, abs(d - r)) * 0.9) * face;
		}
	} else if (kind == 3) {
		vec2 q = p - vec2(0.0, 2.3);
		float r = length(q * vec2(1.0, 0.75));
		float a = atan(q.y, q.x) + r * 1.8 - TIME * 0.35;
		float h = fbm(vec2(cos(a), sin(a)) * 2.2 + vec2(r * 2.6 - TIME * 0.5)) ;
		float h2 = fbm(vec2(cos(a * 2.0), sin(a * 2.0)) * 1.4 - vec2(r * 4.0 - TIME * 0.8));
		c = tint * (0.10 + 1.3 * pow(h, 2.6) + 0.6 * pow(h2, 3.0)) * power + vec3(0.9, 0.7, 1.0) * pow(h * h2 * 2.0, 5.0) * 0.5;
		c *= smoothstep(2.6, 0.9, r) * 0.75 + 0.35;
	} else {
		vec3 r = reflect(-(CAMERA_POSITION_WORLD - at) * -1.0, n);
		r = normalize(r);
		vec2 q = r.xy / max(0.25, abs(r.z)) * 1.6;
		float neb = pow(fbm(q * 1.4 + 4.0), 1.6);
		c = tint * (0.25 + 1.6 * neb) + vec3(0.45, 0.12, 0.6) * pow(fbm(q * 2.3 - 2.0), 3.0) * 1.3;
		vec2 id = floor(q * 26.0);
		vec2 o = fract(q * 26.0) - 0.5;
		c += vec3(0.85, 0.85, 1.0) * step(0.965, hash2(id)) * smoothstep(0.16, 0.0, length(o)) * 1.4;
		c += vec3(0.5, 0.35, 0.8) * smoothstep(0.10, 0.0, abs(fract((p.x + p.y * 0.55) * 0.42) - 0.5) - 0.02) * 0.10;
		c += vec3(0.7, 0.5, 1.0) * pow(1.0 - face, 3.0) * 0.5;
	}
	if (on < 1.0) {
		float r = hash3(floor((at + 12.0) / 24.0));
		c *= mix(kind == 1 ? 0.3 : 0.02, 1.0, smoothstep(r * 0.92, r * 0.92 + 0.08, on));
	}
	ALBEDO = c * mix(0.45, 1.0, lamps);
}
