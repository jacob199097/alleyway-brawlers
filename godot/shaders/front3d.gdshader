// A building's front: concrete and rows of windows, some of them lit (`on`: the city's power).
shader_type spatial;
#include "res://shaders/set3d.gdshaderinc"
uniform vec3 tint : source_color = vec3(0.4);
uniform float on = 1.0;
uniform float share = 0.30;     // how many windows are lit
uniform vec2 cell = vec2(1.7, 2.7);
uniform vec3 warm : source_color = vec3(1.0, 0.72, 0.42);
uniform vec3 cool : source_color = vec3(0.55, 0.75, 1.0);

void fragment() {
	vec3 n = normalize(out_way);
	vec3 col = tint * (0.16 + 0.10 * lump(at.xy * 0.4 + at.z * 0.4));
	float rough = 0.85;
	vec3 glow = vec3(0.0);
	if (abs(n.y) < 0.5) {
		vec2 p = (abs(n.x) > abs(n.z) ? vec2(at.z, at.y) : vec2(at.x, at.y)) / cell;
		vec2 id = floor(p), f = fract(p);
		float block = floor(id.x / 7.0) + floor(at.x / 9.0) * 13.0 + floor(at.z / 9.0) * 7.0;
		float r = hash3(vec3(id, block));
		vec2 e = smoothstep(vec2(0.0), fwidth(p) * 1.2, min(f - vec2(0.20, 0.24), vec2(0.80, 0.86) - f));
		float pane = e.x * e.y;
		float bar = 1.0 - smoothstep(0.0, fwidth(p.x) * 1.5, abs(f.x - 0.5) - 0.018);
		bar = max(bar, 1.0 - smoothstep(0.0, fwidth(p.y) * 1.5, abs(f.y - 0.62) - 0.012));
		float sill = smoothstep(0.17, 0.19, f.y) * smoothstep(0.25, 0.235, f.y) * step(0.15, f.x) * step(f.x, 0.85);
		col = mix(col * (0.75 + 0.25 * smoothstep(0.0, 0.2, f.y)), col * 1.7, sill);
		float lit = step(1.0 - share, r) * smoothstep(r * 0.9, r * 0.9 + 0.06, on * 1.02);
		vec3 lamp = mix(warm, cool, step(0.72, hash3(vec3(id, block + 5.0)))) * (0.35 + 0.9 * hash3(vec3(id, block + 9.0)));
		float blind = step(0.55, hash3(vec3(id, block + 2.0))) * step(f.y, 0.86) * step(0.86 - 0.5 * hash3(vec3(id, block + 3.0)), f.y);
		lamp *= mix(0.65 + 0.6 * f.y, 0.4, blind);
		// (what's behind the glass, close to: curtains drawn back, the ceiling lamp, somebody's furniture)
		float drape = smoothstep(0.10, 0.04, min(f.x - 0.20, 0.80 - f.x) - 0.05 * hash3(vec3(id, block + 4.0))) * step(0.4, hash3(vec3(id, block + 6.0)));
		lamp *= mix(1.0, 0.45 + 0.2 * sin(f.x * 190.0), drape);
		vec2 bulb = (f - vec2(0.35 + 0.3 * hash3(vec3(id, block + 7.0)), 0.76)) * cell;
		lamp *= 0.72 + 0.9 * exp(-dot(bulb, bulb) * 7.0);
		float room = lump(vec2(f.x * 5.0 + id.x * 9.0, id.y * 3.0)) * 0.34 + 0.22;
		lamp *= mix(1.0, 0.38, smoothstep(room + 0.02, room, f.y) * step(0.3, hash3(vec3(id, block + 8.0))));
		glow = lamp * lit * pane * (1.0 - bar * 0.85);
		col = mix(col, vec3(0.012, 0.014, 0.02), pane * (1.0 - bar));
		rough = mix(rough, 0.12, pane);
	}
	ALBEDO = col;
	ROUGHNESS = rough;
	AO = COLOR.a;
	EMISSION = glow + col * baked(COLOR);
}
