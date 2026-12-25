// For card_core.gdshaderinc: a variant cover (scripts/ui/cover_look.gd; data/variants.json): the picture printed another way. 1 noir (black and white, one colour
// left in), 2 pencils, 3 newsprint (four inks out of line on cheap paper), 4 blacklight poster, 5 gold foil. cover_tint: its one colour.
uniform float cover = 0.0;
uniform vec4 cover_tint : source_color = vec4(0.95, 0.20, 0.30, 1.0);
vec3 art_lod(sampler2D card_tex, vec2 at, float lod) {     // (at: 0..1 of the living picture, or the card's own uv)
#ifdef LIVE
	return art_at(card_tex, at, lod);
#else
	return textureLod(card_tex, clamp(at, art_rect.xy + 0.002, art_rect.zw - 0.002) + 0.5, lod).rgb;
#endif
}

vec2 art_step(vec2 d) {     // so many card widths, as a step in it
#ifdef LIVE
	return d / vec2(1.0, aspect) / (art_rect.zw - art_rect.xy);
#else
	return d / vec2(1.0, aspect);
#endif
}

// A printer's screen: how much ink (0..1) as dots, `fine` card widths apart, never finer than can be drawn (px: a pixel)
float screen_of(vec2 p, vec2 cs, float per, float ink, float px) {
	vec2 g = vec2(p.x * cs.x + p.y * cs.y, -p.x * cs.y + p.y * cs.x) / per * 6.28318;
	float w = clamp(1.9 * px / per, 0.03, 0.5);
	return smoothstep(-w, w, ink * 1.16 - 0.08 - (0.5 + 0.25 * (cos(g.x) + cos(g.y))));
}

float dots(vec2 p, float ang, float ink, float px, float fine) {
	float l = max(0.0, log2(px * 3.4 / fine)), f = floor(l);
	vec2 cs = vec2(cos(ang), sin(ang));
	float d = screen_of(p, cs, fine * exp2(f), ink, px);
	float k = smoothstep(0.6, 0.95, l - f);
	return k > 0.0 ? mix(d, screen_of(p, cs, fine * exp2(f + 1.0), ink, px), k) : d;
}

// Strokes of a pencil, one way
float strokes(vec2 p, float ang, float per, float px) {
	per *= exp2(floor(max(0.0, log2(px * 4.0 / per)) + 0.5));
	vec2 d = vec2(p.x * cos(ang) + p.y * sin(ang), -p.x * sin(ang) + p.y * cos(ang));
	d.y += (vnoise(d * vec2(9.0, 4.0)) - 0.5) * per * 1.6;
	float g = abs(fract(d.y / per) - 0.5) * 2.0;
	float w = clamp(px / per, 0.06, 0.4);
	float press = 0.55 + 0.45 * vnoise(vec2(d.x * 26.0, floor(d.y / per) * 3.7));
	return smoothstep(0.42 + w, 0.42 - w, g) * press;
}

// The picture's colour here (c), printed as this cover has it. at: where in the picture; p: where on the card (its widths); lean: how it's tilted
vec3 covered(sampler2D card_tex, vec3 c, vec2 at, vec2 p, float px, vec2 lean) {
	float lod = max(0.0, log2(px * float(textureSize(card_tex, 0).x)));
	vec3 near = art_lod(card_tex, at, lod + 1.9), wide = art_lod(card_tex, at, lod + 3.6);
	// How dark a picture it is, all in all: a black night would leave a cover with nothing on it, so its light's brought up first
	vec2 a0 = vec2(0.0), a1 = vec2(1.0);
#ifndef LIVE
	a0 = art_rect.xy; a1 = art_rect.zw;
#endif
	float mean = 0.0, big = log2(float(textureSize(card_tex, 0).x)) - 2.6;
	for (int i = 0; i < 4; i++) mean += dot(art_lod(card_tex, mix(a0, a1, vec2(i % 2 == 0 ? 0.3 : 0.7, i < 2 ? 0.3 : 0.7)), big), LUM);
	vec3 up = vec3(clamp(log(0.33) / log(clamp(mean * 0.25, 0.02, 0.9)), 0.42, 1.0));
	c = pow(max(c, 0.0), up); near = pow(max(near, 0.0), up); wide = pow(max(wide, 0.0), up);
	float L = dot(c, LUM), ln = dot(near, LUM), lw = dot(wide, LUM);
	float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
	float sat = (mx - mn) / max(mx, 0.02);
	float line = smoothstep(0.025, 0.17, ln - L);                      // what's drawn in it: its dark lines
	float local = clamp(L + (L - lw) * 0.55, 0.0, 1.0);                // (its light and shade, picked out)
	float paper = 0.94 + 0.12 * (vnoise(p * 150.0) - 0.5) + 0.05 * (vnoise(p * 31.0) - 0.5);
	float t = TIME * (1.0 - calm);
	if (cover < 1.5) {                                                 // noir
		float v = smoothstep(0.10, 0.60, local) * (1.0 - 0.75 * line);
		float d = 1.0 - dots(p, 0.7854, 1.0 - v, px, 0.0085);
		v = mix(smoothstep(0.30, 0.62, v), d, 0.62 * smoothstep(0.02, 0.2, v) * smoothstep(1.0, 0.75, v));
		vec3 o = mix(vec3(0.022, 0.020, 0.032), vec3(0.93, 0.92, 0.89) * paper, v);
		float hue = max(0.0, dot(normalize(c - mn + 0.004), normalize(cover_tint.rgb - min(cover_tint.r, min(cover_tint.g, cover_tint.b)) + 0.02)));
		float spot = smoothstep(0.42, 0.72, sat) * smoothstep(0.42, 0.78, mx) * smoothstep(0.80, 0.94, hue);
		return mix(o, cover_tint.rgb * (0.30 + 0.95 * smoothstep(0.1, 0.8, local)) * (1.0 - 0.8 * line), spot * 0.95);
	}
	if (cover < 2.5) {                                                 // pencils
		vec3 o = vec3(0.925, 0.895, 0.825) * paper;
		vec2 sq = abs(fract(p / 0.09) - 0.5);                          // (the pencil grid it was laid out on)
		o = mix(o, vec3(0.45, 0.66, 0.86), 0.16 * smoothstep(0.5 - 1.6 * max(px, 0.0012) / 0.09, 0.5, max(sq.x, sq.y)));
		o *= mix(vec3(1.0), clamp(c / max(mx, 0.05), 0.0, 1.0), 0.50 * smoothstep(0.25, 0.7, sat) * smoothstep(0.12, 0.5, mx) * (0.5 + 0.5 * strokes(p, 0.5, 0.0095, px)));
		float dark = 1.0 - smoothstep(0.0, 0.42, local);               // (the pictures are of the night: only their real shadows get the pencil)
		float h = strokes(p, 0.85, 0.0100, px) * smoothstep(0.38, 0.62, dark) * 0.50;
		h = max(h, strokes(p, -0.65, 0.0088, px) * smoothstep(0.62, 0.80, dark) * 0.72);
		h = max(h, strokes(p, 0.15, 0.0070, px) * smoothstep(0.80, 0.93, dark) * 0.90);
		h = max(h, smoothstep(0.86, 1.0, dark) * 0.74);
		float edge = max(smoothstep(0.015, 0.10, ln - L), 0.8 * smoothstep(0.04, 0.16, abs(ln - L)));
		h = max(h, edge * (0.80 + 0.2 * vnoise(p * 90.0)));
		return mix(o, vec3(0.13, 0.135, 0.18), clamp(h, 0.0, 0.94));
	}
	if (cover < 3.5) {                                                 // newsprint
		vec3 still = pow(art_lod(card_tex, at, lod), up);
		vec3 q = vec3(c.r + pow(art_lod(card_tex, at + art_step(vec2(0.0062, 0.0020)), lod).r, up.r) - still.r,     // (each ink a little out of line)
				c.g + pow(art_lod(card_tex, at + art_step(vec2(-0.0048, 0.0036)), lod).g, up.g) - still.g, c.b);
		q = pow(clamp(mix(vec3(dot(q, LUM)), q, 1.35), 0.0, 1.0), vec3(0.60));             // (lighter than it's painted: night, on cheap paper, is a blue)
		float k = smoothstep(0.21, 0.03, local);
		vec3 ink = clamp((1.0 - q) * 1.08 - 0.06, 0.0, 1.0) * (1.0 - 0.35 * k);
		vec3 o = vec3(0.93, 0.865, 0.72) * paper;
		o *= mix(vec3(1.0), vec3(0.99, 0.86, 0.14), dots(p, 0.0, ink.b, px, 0.0105) * 0.95);
		o *= mix(vec3(1.0), vec3(0.90, 0.20, 0.44), dots(p, 1.309, ink.g, px, 0.0105) * 0.92);
		o *= mix(vec3(1.0), vec3(0.08, 0.62, 0.84), dots(p, 0.2618, ink.r, px, 0.0105) * 0.92);
		o *= mix(vec3(1.0), vec3(0.13, 0.115, 0.13), max(dots(p, 0.7854, k * 0.94, px, 0.0105), smoothstep(0.02, 0.12, ln - L) * 0.94));
		float fold = exp(-pow((p.y + 0.16 + 0.004 * sin(p.x * 40.0)) / 0.0035, 2.0)) + exp(-pow((p.x - 0.11 + 0.003 * sin(p.y * 50.0)) / 0.003, 2.0));
		return mix(o, vec3(0.93, 0.87, 0.75), fold * 0.42 * (0.4 + 0.6 * vnoise(p * 70.0)));
	}
	if (cover < 4.5) {                                                 // blacklight
		vec3 hue = pow(clamp((c - mn * 0.85) / max(mx - mn * 0.85, 0.05), 0.0, 1.0), vec3(1.5));
		hue = mix(cover_tint.rgb, hue, smoothstep(0.12, 0.45, sat));
		hue = max(hue, vec3(0.10, 0.02, 0.22));
		float flat_ = floor(smoothstep(0.10, 0.72, local) * 3.0 + 0.5) / 3.0;
		vec3 o = mix(vec3(0.045, 0.010, 0.115), hue * 0.95, flat_ * 0.92);
		o = mix(o, vec3(0.020, 0.004, 0.060), line * 0.92);
		float rim = smoothstep(0.05, 0.20, L - ln);
		float pulse = 0.85 + 0.15 * sin(t * 1.7 + p.y * 5.0);
		o += (hue * 0.9 + 0.25) * rim * pulse;
		float haze = max(wide.r, max(wide.g, wide.b));
		return o + vec3(0.30, 0.05, 0.75) * haze * haze * 0.30 * pulse;
	}
	// gold foil: stamped into it
	vec2 e = vec2(max(px * 1.4, 0.0022), 0.0);
	float hx = dot(art_lod(card_tex, at + art_step(e.xy), lod + 1.1) - art_lod(card_tex, at - art_step(e.xy), lod + 1.1), LUM);
	float hy = dot(art_lod(card_tex, at + art_step(e.yx), lod + 1.1) - art_lod(card_tex, at - art_step(e.yx), lod + 1.1), LUM);
	vec3 n = normalize(vec3(-hx * 2.6, hy * 2.6, 0.75));
	vec3 hl = normalize(vec3(-0.40 + lean.x + 0.22 * sin(t * 0.45), 0.62 + lean.y + 0.10 * cos(t * 0.31), 1.0));
	float df = max(dot(n, hl), 0.0);
	float roll = 0.5 + 0.5 * sin((p.x + p.y * 1.25) * 11.0 + n.x * 4.0 + n.y * 5.0 + lean.x * 3.0 + lean.y * 2.0);
	float g = smoothstep(0.05, 0.75, local) * 0.62 + smoothstep(0.35, 0.95, df) * 0.30 + (roll - 0.5) * 0.24;
	vec3 o = mix(vec3(0.115, 0.045, 0.012), vec3(0.62, 0.32, 0.055), smoothstep(0.02, 0.36, g));
	o = mix(o, vec3(1.0, 0.74, 0.27), smoothstep(0.32, 0.72, g));
	o = mix(o, vec3(1.0, 0.95, 0.74), smoothstep(0.74, 1.04, g));
	o *= 1.0 - 0.86 * line;
	return o + vec3(1.0, 0.93, 0.72) * pow(df, 26.0) * 0.45;
}

// The rest of the card, a little in keeping with it (its words stay as they are)
vec3 cover_frame(vec3 c, vec2 p, vec2 lean) {
	float L = dot(c, LUM);
	float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
	float words = smoothstep(0.55, 0.85, mn);
	if (cover < 1.5) return mix(mix(c, vec3(L) * vec3(0.98, 0.99, 1.06), 0.80), c, words);
	if (cover < 2.5) return mix(mix(c, vec3(L * 0.92 + 0.03) * vec3(1.03, 1.0, 0.94), 0.55), c, words);
	if (cover < 3.5) return mix(mix(vec3(L), c, 0.72) * vec3(1.02, 0.95, 0.80) + vec3(0.030, 0.022, 0.006), c, words * 0.6);
	if (cover < 4.5) return mix(c * vec3(0.72, 0.50, 1.08) + vec3(0.030, 0.0, 0.075), c, words);
	float roll = 0.5 + 0.5 * sin((p.x + p.y * 1.25) * 9.0 + lean.x * 3.0 + lean.y * 2.0);
	vec3 g = mix(vec3(0.10, 0.045, 0.012), vec3(1.0, 0.76, 0.30), smoothstep(0.0, 0.62, L * 1.15 + (roll - 0.5) * 0.10));
	return mix(mix(c, g, 0.72), c, words);
}
