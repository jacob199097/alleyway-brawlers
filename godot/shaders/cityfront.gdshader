// The front of one of the city's buildings (tools/blender/make_city.py). UV counts windows across and floors up, every
// wall from numbers of its own, so no two are lit alike; what's between the windows is one of assets/surfaces.
shader_type spatial;
#include "res://shaders/set3d.gdshaderinc"
uniform sampler2D color_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_map : filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.737);
uniform vec3 sky : source_color = vec3(0.16, 0.14, 0.30);  // what the glass shines back
uniform vec3 clan : source_color = vec3(1.0, 0.4, 0.6);    // the district's colour: a few windows have it
uniform float on = 1.0;         // the district's power
uniform float size = 2.6;       // metres a tile
uniform vec2 cell = vec2(2.1, 3.1);
uniform int style = 0;          // 0 windows in a wall, 1 glass from edge to edge, 2 long ribbons of it, 3 shops, 4 a church

float box2(vec2 f, vec2 lo, vec2 hi, vec2 w) {
	vec2 e = smoothstep(vec2(0.0), w, min(f - lo, hi - f));
	return e.x * e.y;
}

void fragment() {
	vec2 uv = vec2(UV.x, 1.0 - UV.y);       // (glTF counts them from the top)
	vec3 n = normalize(out_way);
	vec3 across = normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(1e-5, 0.0, 0.0));
	vec2 wall = vec2(uv.x * cell.x, -uv.y * cell.y) / size;
	vec3 base = texture(color_map, wall).rgb * tint * 2.0;
	vec3 orm = texture(orm_map, wall).rgb;
	vec3 t = texture(normal_map, wall).rgb * 2.0 - 1.0;
	t.z = sqrt(max(0.0, 1.0 - dot(t.xy, t.xy)));
	vec2 id = floor(uv), f = fract(uv), w = fwidth(uv) * 1.2 + 0.002;
	float r = hash2(id), r2 = hash2(id + 31.7), r3 = hash2(id - 17.3);
	float floor_r = hash2(vec2(floor(uv.x / 32.0), id.y));       // (a whole floor working late)
	float pane = 0.0, bar = 0.0, proud = 0.0, share = 0.34, deep = 1.0;
	if (style == 0) {
		pane = box2(f, vec2(0.24, 0.24), vec2(0.76, 0.82), w);
		bar = max(1.0 - smoothstep(0.0, w.x, abs(f.x - 0.5) - 0.018), 1.0 - smoothstep(0.0, w.y, abs(f.y - 0.55) - 0.012));
		proud = max(box2(f, vec2(0.15, 0.17), vec2(0.85, 0.235), w), box2(f, vec2(0.17, 0.83), vec2(0.83, 0.90), w));
	} else if (style == 1) {
		pane = box2(f, vec2(0.03, 0.20), vec2(0.97, 0.985), w);
		bar = 1.0 - smoothstep(0.0, w.y, abs(f.y - 0.74) - 0.008);
		share = 0.12 + 0.62 * step(0.55, floor_r);
	} else if (style == 2) {
		pane = box2(vec2(0.5, f.y), vec2(0.0, 0.34), vec2(1.0, 0.80), w);
		bar = 1.0 - smoothstep(0.0, w.x, min(f.x, 1.0 - f.x) - 0.03);
		share = 0.22 + 0.35 * step(0.6, floor_r);
		proud = box2(vec2(0.5, f.y), vec2(0.0, 0.28), vec2(1.0, 0.33), w);
	} else if (style == 3) {
		pane = box2(f, vec2(0.06, 0.10), vec2(0.94, 0.72), w);
		bar = 1.0 - smoothstep(0.0, w.x, abs(f.x - 0.5) - 0.012);
		share = 0.74;
	} else {
		vec2 q = vec2(abs(f.x - 0.5), f.y);
		float half_w = 0.20 * (q.y > 0.62 ? sqrt(max(0.0, 1.0 - pow((q.y - 0.62) / 0.28, 1.6))) : 1.0);
		pane = smoothstep(0.0, w.x, half_w - q.x) * smoothstep(0.0, w.y, q.y - 0.14);
		bar = max(1.0 - smoothstep(0.0, w.x, q.x - 0.015), 1.0 - smoothstep(0.0, w.y, abs(fract(f.y * 5.0) - 0.5) * 0.2 - 0.008));
		proud = smoothstep(0.0, w.x, half_w + 0.07 - q.x) * smoothstep(0.0, w.y, q.y - 0.09) * (1.0 - pane);
		share = 0.6;
	}
	float edge = step(0.5, mod(uv.x, 32.0) - 0.5);           // (the bare strip before the first window)
	pane *= edge * step(1.0, mod(uv.y, 32.0));
	// Who's in, and what lamp they sit by
	float awake = step(1.0 - share, r) * smoothstep(r2 * 0.92, r2 * 0.92 + 0.08, on);
	vec3 lamp = mix(vec3(1.0, 0.66, 0.34), vec3(0.62, 0.80, 1.0), step(style == 1 || style == 2 ? 0.45 : 0.80, r3));
	lamp = mix(lamp, clan, step(0.90, hash2(id + 5.5)) * 0.85);
	lamp *= 0.30 + 1.15 * r2 * r2;
	if (style == 3) {
		lamp = mix(vec3(1.0, 0.74, 0.44), mix(clan, vec3(0.5, 0.85, 1.0), step(0.6, r2)), step(0.45, r3)) * (0.7 + 0.8 * r2);
		float shelves = 0.72 + 0.28 * step(0.35, fract(f.y * 5.5 + r)) * step(0.3, hash2(floor(f * vec2(9.0, 5.5)) + id));
		lamp *= shelves * (0.55 + 0.7 * f.y);
	} else if (style == 4) {
		vec2 g = floor(f * vec2(14.0, 26.0));
		float glass_r = hash2(g + id * 3.0);
		lamp = mix(mix(vec3(0.75, 0.16, 0.9), vec3(0.2, 0.3, 1.0), step(0.4, glass_r)), vec3(1.0, 0.5, 0.15), step(0.75, glass_r)) * (0.35 + 0.8 * glass_r);
	} else {
		float blind = step(0.55, hash2(id + 2.1)) * step(0.84 - 0.45 * hash2(id + 3.3), f.y);
		lamp *= mix(0.6 + 0.7 * f.y, 0.42, blind);
		lamp *= mix(1.0, 0.42, step(0.35, hash2(id + 8.1)) * smoothstep(0.02, 0.0, f.y - 0.30 - 0.20 * lump(vec2(f.x * 6.0 + id.x * 9.0, id.y * 3.0))));
		lamp += lamp * 1.3 * exp(-dot((f - vec2(0.35 + 0.3 * r3, 0.74)) * cell, (f - vec2(0.35 + 0.3 * r3, 0.74)) * cell) * 9.0);
	}
	float flick = hash2(id + 77.0) > 0.985 ? 0.4 + 0.6 * step(0.35, hash2(vec2(floor(TIME * 9.0), id.x))) : 1.0;
	vec3 glow = lamp * awake * flick * pane * (1.0 - bar * 0.85) * 1.15;
	// A shop's name over its window
	if (style == 3) {
		float band = box2(f, vec2(0.10, 0.79), vec2(0.90, 0.95), w) * edge * step(0.35, hash2(id + 12.0));
		vec2 g = vec2(f.x * 13.0, (f.y - 0.79) / 0.16);
		float words = step(0.25, fract(g.x)) * step(0.30, hash2(vec2(floor(g.x), id.x))) * step(0.24, g.y) * step(g.y, 0.76);
		vec3 paint = mix(clan, vec3(hash2(id + 1.0), hash2(id + 2.0), hash2(id + 3.0)) * vec3(1.2, 0.9, 1.4), 0.45);
		glow += band * paint * (0.25 + 1.7 * words) * smoothstep(r3 * 0.92, r3 * 0.92 + 0.08, on);
		base = mix(base, vec3(0.03), band);
	}
	float glass = pane * (1.0 - bar);
	base *= 0.80 + 0.30 * lump(vec2(uv.x * 0.35, uv.y * 0.22)) - 0.22 * smoothstep(0.24, 0.0, f.y) * (1.0 - glass) * step(float(style), 0.5);   // (streaks under the sills)
	base = mix(base, base * 1.45 + 0.02, proud);
	base = mix(base, vec3(0.020, 0.024, 0.034), glass);
	vec3 bump = normalize(across * t.x + vec3(0.0, 1.0, 0.0) * t.y + n * t.z);
	vec3 lean = normalize(n + (across * (hash2(id + 0.4) - 0.5) + vec3(0.0, 1.0, 0.0) * (hash2(id + 0.9) - 0.5)) * 0.045);
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(bump, lean, glass), 0.0)).xyz);
	float grazing = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	vec3 back = reflect(-normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz), lean);
	vec3 mirrored = sky * (0.35 + 1.5 * exp(-max(back.y, 0.0) * 4.0)) * (0.16 + 0.84 * grazing) * (0.6 + 0.8 * hash2(id + 0.2));
	float nook = COLOR.a * mix(orm.r, 1.0, glass);
	ALBEDO = base;
	ROUGHNESS = mix(clamp(orm.g, 0.3, 1.0), 0.07, glass);
	METALLIC = 0.0;
	AO = nook;
	AO_LIGHT_AFFECT = 0.35;
	EMISSION = glow + mirrored * glass + base * baked(COLOR) * nook;
}
