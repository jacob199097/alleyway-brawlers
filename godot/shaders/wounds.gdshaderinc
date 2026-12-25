// The marks of a fight, on a leader's card (card_core.gdshaderinc) and on their picture by their Morale (hurt.gdshader): scripts/duel/leader_hurt.gd.
// Whoever includes this has vet_scars (the sheet they're cut from: tools/live_art/make_scars.py), hash21 and LUM.
// where (widths from the middle, down), how big (half its side; less than 0: mirrored), kind + turn (0..1); kinds 0-7 are the sheet's, 8 a splash of ink.
uniform int hurt_n = 0;
uniform vec4 hurt_at[8];
uniform float hurt = 0.0;          // 0..1: how badly, all in all: the colour going, soot at the edges
uniform float hurt_new = 0.0;      // 1 the moment the last mark's made, and gone soon after

// One mark of the fight: u in its own square (-1..1), px: a pixel in card widths. Cut into the card, showing its paper; or a splash of ink
vec3 wounded(vec3 col, vec4 k, vec2 p, float px, vec3 hl, float fresh) {
	float wide = abs(k.z), turn = fract(k.w) * 6.28318, kind = floor(k.w);
	vec2 d = (p - k.xy) / wide, cs = vec2(cos(turn), sin(turn));
	vec2 u = vec2(d.x * cs.x + d.y * cs.y, -d.x * cs.y + d.y * cs.x);
	if (max(abs(u.x), abs(u.y)) >= 0.99) return col;
	if (k.z < 0.0) u.x = -u.x;
	if (kind > 7.5) {     // ink: a blot with its spatter, wet
		float w = 1.5 * px / wide, a = atan(u.y, u.x), r = length(u);
		float edge = 0.31 + 0.030 * sin(a * 3.0 + k.x * 40.0) + 0.022 * sin(a * 7.0 + k.y * 70.0), drops = 0.0;
		for (int i = 0; i < 11; i++) {      // (thrown out of it: long thin runs, a drop at the end of each)
			float f = float(i) + floor(k.x * 57.0), da = (float(i) + 0.8 * hash21(vec2(f, 1.7))) / 11.0 * 6.28318 - 3.14159;
			float far = 0.12 + 0.50 * hash21(vec2(f, 5.1)) * hash21(vec2(f, 7.7)), wide_ = 0.07 + 0.10 * hash21(vec2(f, 3.3));
			float off = abs(mod(a - da + 3.14159, 6.28318) - 3.14159);
			edge += far * exp(-off * off / (wide_ * wide_)) * (1.0 - 0.4 * smoothstep(0.35, 0.7, r));
			float s_ = 0.020 + 0.045 * hash21(vec2(f, 9.3));
			drops = max(drops, smoothstep(s_ + w, s_ - w, length(u - vec2(cos(da), sin(da)) * min(0.93, 0.44 + far * 1.15))));
		}
		float b = max(smoothstep(edge + w, edge - w, r), drops);
		float wet = smoothstep(0.10, 0.0, abs(r - 0.21)) * smoothstep(0.2, 0.9, dot(u / max(r, 0.01), normalize(vec2(-0.6, -0.8))));
		return mix(col, vec3(0.018, 0.014, 0.026) + vec3(0.55, 0.60, 0.72) * wet * 0.55, b * 0.97);
	}
	vec2 cell = vec2(mod(kind, 4.0), floor(kind / 4.0));
	float l = clamp(log2(px * 384.0 / (2.0 * wide)) - 0.4, 0.0, 5.0);
	vec4 c = textureLod(vet_scars, (cell + clamp(u * 0.5 + 0.5, 0.01, 0.99)) * vec2(0.25, 0.5), l);
	vec2 n = c.rg * 2.0 - 1.0;
	if (k.z < 0.0) n.x = -n.x;
	n = vec2(n.x * cs.x + n.y * cs.y, -n.x * cs.y + n.y * cs.x);
	float lit = dot(n, normalize(hl.xy + 0.001));
	vec3 hot = vec3(1.0, 0.55, 0.16) * fresh;
	if (kind > 5.5 && kind < 6.5) {     // (scorched)
		vec3 coal = mix(col * vec3(0.30, 0.17, 0.12), vec3(0.055, 0.036, 0.040), smoothstep(0.35, 0.85, c.a)) + vec3(0.17, 0.14, 0.13) * max(lit, 0.0) * smoothstep(0.4, 0.9, c.a);
		return mix(col, coal, c.a) + (vec3(1.0, 0.26, 0.03) * (0.25 + fresh) + hot) * c.b;
	}
	vec3 torn = col * 0.20 + vec3(0.86, 0.80, 0.72) * clamp(lit * 0.8 + 0.52, 0.0, 1.0);
	col = mix(col, mix(torn, vec3(0.020, 0.012, 0.024), smoothstep(0.25, 0.70, c.b)), smoothstep(0.04, 0.55, c.a));
	return col + hot * (c.b * 1.6 + c.a * 0.35);
}
