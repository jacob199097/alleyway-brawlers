// For card_core.gdshaderinc: a variant cover (scripts/ui/cover_look.gd; data/variants.json): the picture printed another way. 1 noir (black and white, one colour
// left in), 2 pencils, 3 newsprint (four inks out of line on cheap paper), 4 blacklight poster, 5 gold foil, 6 comic book, 7 pop art, 8 a mural sprayed on
// brick, 9 stained glass, 10 woodblock print, 11 prismatic foil, 13 in a haunted mirror, 14 blueprint (12: none). cover_tint: its one colour.
uniform float cover = 0.0;
uniform vec4 cover_tint : source_color = vec4(0.95, 0.20, 0.30, 1.0);
uniform vec3 cover_face = vec3(0.0);     // where the face is in the picture (across, down, how tall): stained glass gives it a pane of its own, a mural keeps its paint there, tarnish stays off it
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

// A colour as the full-strength ink it's nearest to: its hue alone, as strong as it goes (grey stays grey)
vec3 pure(vec3 c, float k) {
	float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
	return pow(clamp((c - mn * k) / max(mx - mn * k, 0.04), 0.0, 1.0), vec3(1.0 + 0.6 * k));
}

// Bricks: x: which part of its brick (0 the mortar, 1 the middle), y: that brick's own number
vec2 bricks(vec2 p, float px) {
	vec2 g = p / vec2(0.098, 0.040);
	g.x += 0.5 * mod(floor(g.y), 2.0);
	vec2 id = floor(g), e = 0.5 - abs(fract(g) - 0.5);
	e *= vec2(0.098, 0.040);
	float d = min(e.x, e.y) + (vnoise(p * 170.0) - 0.5) * 0.0022;
	return vec2(smoothstep(0.0016 - px * 0.5, 0.0042 + px, d), hash21(id));
}

// How near this is to the face: 1 on it, 0 well off it (or when there's none)
float by_face(vec2 p, float from, float to) {
	vec2 fc = mix(LIVE_WIN.xy, LIVE_WIN.zw, cover_face.xy) * vec2(1.0, aspect);
	float fr = cover_face.z * (LIVE_WIN.w - LIVE_WIN.y) * aspect;
	return fr > 0.0 ? smoothstep(fr * to, fr * from, length(p - fc)) : 0.0;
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
	if (cover > 5.5 && cover < 6.5) {                                  // comic book
		vec2 w = (vec2(p.x, p.y / aspect) - LIVE_WIN.xy) / (LIVE_WIN.zw - LIVE_WIN.xy);     // (0..1 of the frame's window)
		vec3 hue = pure(mix(near, c, 0.35), 0.62);
		hue = mix(vec3(0.80, 0.82, 0.90), hue, smoothstep(0.08, 0.34, sat));                // (its greys: a cool paper grey)
		float v = clamp(local * 0.72 + ln * 0.42, 0.0, 1.0);
		vec3 deep = hue * hue * 0.30 + vec3(0.015, 0.012, 0.050), mid = hue * 0.94 + 0.03;
		vec3 o = mix(mid, deep, dots(p, 0.7854, smoothstep(0.62, 0.20, v) * 1.02, px, 0.0105));     // the shade's in dots
		float warm = smoothstep(0.10, 0.45, c.r - c.b) * smoothstep(0.10, 0.30, sat);
		vec3 lit = mix(mix(hue, vec3(1.0), 0.50), vec3(1.0, 0.86, 0.20), warm * smoothstep(0.55, 0.85, c.r) * smoothstep(0.20, 0.45, c.g));     // (fire: yellow)
		o = mix(o, lit, smoothstep(0.60, 0.66, v));
		o = mix(o, vec3(1.0, 0.995, 0.97), max(smoothstep(0.035, 0.10, L - ln) * smoothstep(0.42, 0.62, L) * (1.0 - 0.75 * warm), smoothstep(0.80, 0.90, mn)));   // lights left white
		o = mix(o, vec3(0.018, 0.014, 0.030), smoothstep(0.155, 0.095, v));                 // blacks, filled in
		float pen = smoothstep(0.016, 0.066, ln - L) + 0.8 * smoothstep(0.10, 0.20, lw - L);
		o = mix(o, vec3(0.018, 0.014, 0.030), clamp(pen, 0.0, 1.0));
		o *= 0.985 + 0.03 * vnoise(p * 150.0);
		// its panel: a white gutter, a line drawn by hand round the picture
		vec2 q = min(w, 1.0 - w) * (LIVE_WIN.zw - LIVE_WIN.xy) * vec2(1.0, aspect);
		float wob = 0.0016 * (vnoise(w * 13.0) - 0.5) + 0.0010 * (vnoise(w * 41.0) - 0.5);
		float d = min(q.x, q.y) + wob, a = max(px, 0.0010);
		o = mix(o, vec3(0.018, 0.014, 0.030), smoothstep(0.0205 + a, 0.0205 - a, d));
		return mix(o, vec3(0.955, 0.945, 0.905) * paper, smoothstep(0.0150 + a, 0.0150 - a, d));
	}
	if (cover > 6.5 && cover < 7.5) {                                  // pop art: loud flat inks and big dots, whatever colour it was
		vec3 hv = mix(near, c, 0.35);
		hv -= min(hv.r, min(hv.g, hv.b));
		float much = max(hv.r, max(hv.g, hv.b));
		hv /= max(length(hv), 0.02);
		vec3 WAY[5] = { vec3(0.96, 0.28, 0.0), vec3(0.70, 0.71, 0.0), vec3(0.0, 0.70, 0.71), vec3(0.26, 0.10, 0.96), vec3(0.78, 0.0, 0.62) };
		vec3 MID[5] = { vec3(1.00, 0.17, 0.47), vec3(0.06, 0.74, 0.62), vec3(1.00, 0.44, 0.05), vec3(0.00, 0.62, 0.92), vec3(0.99, 0.50, 0.03) };
		vec3 LIT[5] = { vec3(1.00, 0.87, 0.16), vec3(0.98, 0.96, 0.50), vec3(1.00, 0.90, 0.40), vec3(0.62, 0.93, 0.95), vec3(1.00, 0.78, 0.84) };
		vec3 mid = vec3(0.0), lit = vec3(0.0);
		float all_ = 1e-4;
		for (int i = 0; i < 5; i++) {
			float k = exp(34.0 * (dot(hv, WAY[i]) - 1.0));
			mid += MID[i] * k;
			lit += LIT[i] * k;
			all_ += k;
		}
		float dull = smoothstep(0.16, 0.06, much);                                           // (greys: a violet and a mint)
		mid = mix(mid / all_, vec3(0.45, 0.22, 0.80), dull);
		lit = mix(lit / all_, vec3(0.80, 0.97, 0.88), dull);
		float v = clamp(local * 0.72 + ln * 0.40, 0.0, 1.0);
		vec3 o = mix(mid, lit, dots(p, 0.5236, smoothstep(0.30, 0.70, v) * 1.06, px, 0.0165));
		o = mix(o, vec3(0.10, 0.03, 0.26), max(smoothstep(0.215, 0.170, v), smoothstep(0.018, 0.075, ln - L)));
		return mix(o, vec3(1.0, 0.99, 0.95), smoothstep(0.05, 0.13, L - ln) * smoothstep(0.55, 0.75, L) * 0.85);
	}
	if (cover > 7.5 && cover < 8.5) {                                  // a mural, sprayed on the alley's bricks
		vec2 b = bricks(p, px);
		float rough = vnoise(p * 95.0), blot = vnoise(p * 23.0);
		vec3 wall = mix(vec3(0.20, 0.175, 0.17), mix(vec3(0.36, 0.17, 0.125), vec3(0.50, 0.26, 0.185), b.y), b.x) * (0.72 + 0.5 * rough);
		vec3 hue = pure(mix(near, c, 0.6), 0.55);
		hue = mix(vec3(0.74, 0.76, 0.84), hue, smoothstep(0.08, 0.34, sat));
		float v = clamp(local * 0.70 + ln * 0.40, 0.0, 1.0);
		float tone = mix(floor(v * 5.0 + 0.5) / 5.0, v, 0.45);                               // (a few cans, sprayed over each other)
		vec3 coat = mix(hue * hue * 0.22 + vec3(0.02, 0.015, 0.05), hue, smoothstep(0.10, 0.62, tone));
		coat = mix(coat, vec3(1.0, 0.99, 0.96), smoothstep(0.62, 0.92, tone) * 0.72);
		// where it ran: a few streaks down from what's bright
		float per = 0.034, lane = floor(p.x / per), lr = hash21(vec2(lane, 7.0));
		float len = 0.045 + 0.10 * hash21(vec2(lane, 3.0)), top = -0.36 + 0.40 * hash21(vec2(lane, 11.0));
		float dx = p.x - (lane + 0.25 + 0.5 * lr) * per, dy = p.y - top;
		float run = step(0.35, lr) * smoothstep(0.0024 + px, 0.0024 - px, abs(dx) - 0.0010 * smoothstep(0.86, 0.97, dy / len)) * step(0.0, dy) * step(dy, len);
		vec3 wet = pow(max(art_lod(card_tex, at + art_step(vec2(-dx, -dy)), lod + 1.5), 0.0), up);
		float lively = max(wet.r, max(wet.g, wet.b));
		coat = mix(coat, pure(wet, 0.5) * 0.92, run * smoothstep(0.34, 0.60, lively));
		coat = mix(coat, vec3(0.030, 0.022, 0.050), clamp(smoothstep(0.020, 0.080, ln - L), 0.0, 1.0) * 0.94);
		coat += vec3(0.9, 0.95, 1.0) * smoothstep(0.05, 0.16, L - ln) * 0.40;
		vec2 fc = mix(LIVE_WIN.xy, LIVE_WIN.zw, cover_face.xy) * vec2(1.0, aspect);
		float fr = cover_face.z * (LIVE_WIN.w - LIVE_WIN.y) * aspect, bare = fr > 0.0 ? smoothstep(fr * 0.62, fr * 1.05, length(p - fc)) : 1.0;     // (never worn off a face)
		float cover_ = clamp(0.95 - 0.80 * smoothstep(0.62, 0.74, blot * 0.62 + rough * 0.38) * smoothstep(0.75, 0.35, v) * bare - 0.10 * (1.0 - b.x), 0.0, 1.0);     // worn off here and there, thin in the joints
		vec3 o = mix(wall, coat * (0.86 + 0.20 * rough) * (0.93 + 0.12 * b.y), cover_);
		return o * mix(0.74, 1.0, b.x);
	}
	if (cover > 8.5 && cover < 9.5) {                                  // stained glass: leaded, with the light behind it
		const float SIZE = 0.047;
		vec2 g = p / SIZE, ig = floor(g), fg = fract(g), mid = vec2(0.0);
		float f1 = 9.0, f2 = 9.0, pane = 0.0, own = 0.0;
		vec2 fc = mix(LIVE_WIN.xy, LIVE_WIN.zw, cover_face.xy) * vec2(1.0, aspect), oval = vec2(1.24, 1.0);
		float fr = cover_face.z * (LIVE_WIN.w - LIVE_WIN.y) * aspect * 0.60;
		if (fr > 0.0) {                                                // (the face: one pane, whole)
			f1 = pow(max(0.0, length((p - fc) * oval) - fr) / SIZE + 0.24, 2.0);
			mid = vec2(0.0);
			pane = 0.6;
			own = 1.0;
		}
		for (int i = 0; i < 9; i++) {
			vec2 o = vec2(float(i % 3) - 1.0, float(i / 3) - 1.0);
			vec2 cell = ig + o, d = o + 0.18 + 0.64 * vec2(hash21(cell), hash21(cell + 31.7)) - fg;
			if (fr > 0.0 && length((p + d * SIZE - fc) * oval) < fr + 0.30 * SIZE) continue;
			float m = dot(d, d);
			if (m < f1) { f2 = f1; f1 = m; mid = d; pane = hash21(cell + 5.3); own = 0.0; }
			else if (m < f2) f2 = m;
		}
		float gap = (sqrt(f2) - sqrt(f1)) * SIZE;
		vec3 whole = pow(max(art_lod(card_tex, at + art_step(mid * SIZE), lod + 3.2), 0.0), up);
		vec3 hue = pure(mix(whole, near, mix(0.30, 0.90, own)), 0.62);
		hue = mix(vec3(0.80, 0.84, 0.90), hue, smoothstep(0.06, 0.30, sat));
		float v = clamp(mix(local * 0.42 + dot(whole, LUM) * 0.80, local * 0.80 + ln * 0.42, own), 0.0, 1.0);
		float seed = vnoise(p * vec2(60.0, 210.0) + pane * 40.0);                            // (the streaks in old glass)
		vec2 sun = vec2(lean.x * 0.30 + 0.10 * sin(t * 0.30), -0.17 + lean.y * 0.22);
		float glow_ = 0.72 + 0.75 * exp(-dot(p - sun, p - sun) * 9.0);
		vec3 o = mix(hue * hue * 0.10 + vec3(0.010, 0.008, 0.030), hue * 1.06, smoothstep(0.06, 0.60, v)) * (0.80 + 0.30 * pane) * (0.86 + 0.28 * seed);
		o = mix(o, vec3(1.0, 0.98, 0.92), smoothstep(0.58, 0.95, v) * 0.55) * glow_;
		o = mix(o, vec3(0.030, 0.022, 0.040), clamp(smoothstep(0.018, 0.085, ln - L), 0.0, 1.0) * 0.90);   // (painted on it)
		float a = max(px, 0.0006), lead = smoothstep(0.0046 + a, 0.0046 - a, gap);
		vec3 came = vec3(0.030, 0.030, 0.040) + vec3(0.26, 0.27, 0.31) * smoothstep(0.0018, 0.0003, abs(gap - 0.0012)) * clamp(0.40 + dot(normalize(mid + vec2(1e-4)), vec2(-0.5, -0.7)) * 0.6, 0.0, 1.0);
		return mix(o * (1.0 - 0.35 * smoothstep(0.0090, 0.0030, gap)), came, lead);
	}
	if (cover > 9.5 && cover < 10.5) {                                 // a woodblock print: a few old inks, the block's grain in them
		vec3 hv = c - mn;
		hv /= max(length(hv), 0.02);
		vec3 INKS[6] = { vec3(0.10, 0.23, 0.40), vec3(0.84, 0.22, 0.11), vec3(0.95, 0.62, 0.15), vec3(0.35, 0.50, 0.33), vec3(0.42, 0.27, 0.46), vec3(0.24, 0.52, 0.56) };
		vec3 WAYS_[6] = { vec3(0.0, 0.35, 0.94), vec3(0.99, 0.12, 0.05), vec3(0.83, 0.55, 0.0), vec3(0.25, 0.95, 0.20), vec3(0.62, 0.05, 0.78), vec3(0.0, 0.72, 0.70) };
		vec3 sum = vec3(0.0);
		float all_ = 1e-4;
		for (int i = 0; i < 6; i++) {
			float k = exp(14.0 * (dot(hv, WAYS_[i]) - 1.0));
			sum += INKS[i] * k;
			all_ += k;
		}
		vec3 ink = mix(vec3(0.36, 0.38, 0.40), sum / all_, smoothstep(0.10, 0.36, sat));
		float v = clamp(local * 0.74 + ln * 0.36, 0.0, 1.0);
		float grain = vnoise(vec2(p.x * 5.0 + 2.0 * vnoise(p * 6.0), p.y * 120.0 + 5.0 * vnoise(vec2(p.x * 3.0, p.y * 9.0))));
		vec3 washi = vec3(0.945, 0.905, 0.800) * paper;
		float put = floor(clamp(1.06 - v * 1.25, 0.0, 1.0) * 3.0 + 0.5 + (grain - 0.5) * 0.16) / 3.0;     // three pulls of it, each darker
		vec3 o = washi * mix(vec3(1.0), ink * 1.12, clamp(0.34 + put * 0.72, 0.0, 1.0) * (0.84 + 0.22 * grain) * smoothstep(0.97, 0.70, v));
		o = mix(o, ink * vec3(0.30, 0.32, 0.42), smoothstep(0.26, 0.15, v) * 0.85);
		float sky = smoothstep(-0.20, -0.385, p.y) * (0.75 + 0.35 * grain) * (1.0 - 0.85 * smoothstep(0.08, 0.35, c.r - c.b));                 // (the sky: one ink, wiped away downwards)
		o = mix(o, o * vec3(0.38, 0.52, 0.72), sky * 0.80);
		return mix(o, vec3(0.055, 0.060, 0.095), clamp(smoothstep(0.017, 0.072, ln - L), 0.0, 1.0) * (0.86 + 0.14 * grain));
	}
	if (cover > 12.5 && cover < 13.5) {                                // haunted: by candlelight, in a mirror nobody's cleaned
		float face_ = by_face(p, 0.70, 1.30);
		vec2 w = (vec2(p.x, p.y / aspect) - LIVE_WIN.xy) / (LIVE_WIN.zw - LIVE_WIN.xy);
		// what else is in it: the picture again, a little off, drifting
		vec2 off = vec2(0.030 + 0.010 * sin(t * 0.41), -0.020 + 0.008 * cos(t * 0.33)) + lean * 0.02;
		vec3 ghost = pow(max(art_lod(card_tex, at + art_step(off), lod + 2.2), 0.0), up);
		float gl = dot(ghost, LUM);
		float v = pow(smoothstep(0.0, 0.70, clamp(L * 0.55 + local * 0.35 + ln * 0.22, 0.0, 1.0)), 0.86);
		vec3 o = mix(vec3(0.020, 0.028, 0.034), vec3(0.56, 0.70, 0.50), v);                   // old silver, gone green
		o = mix(o, c * vec3(1.10, 1.08, 0.88), 0.50);
		o += vec3(0.28, 0.62, 0.34) * smoothstep(0.30, 0.85, gl) * 0.30 * (1.0 - 0.7 * face_);
		float flick = 1.0 + 0.05 * sin(t * 5.3) * sin(t * 3.1 + 1.0) + 0.03 * sin(t * 8.7);      // (a candle's: never a flash)
		vec2 cp = p - vec2(-0.20 + lean.x * 0.10, 0.36);
		float glow_ = exp(-dot(cp, cp) * 3.4) * flick;
		o *= 0.80 + 0.85 * glow_ + 0.35 * face_;
		o += vec3(1.0, 0.46, 0.10) * (v * v * 0.70 + 0.10) * glow_ * 0.72;
		o = mix(o, vec3(1.0, 0.90, 0.66), smoothstep(0.55, 0.98, v) * 0.42 * flick);
		o *= 1.0 - 0.55 * line;
		// tarnish: black creeping in from the edges, spots of it further in, long scratches
		vec2 q = min(w, 1.0 - w);
		float d = min(q.x, q.y * 1.15), blot = vnoise(p * 13.0) * 0.55 + vnoise(p * 34.0) * 0.30 + vnoise(p * 90.0) * 0.15;
		float rot = smoothstep(0.150, 0.0, d - 0.20 * (blot - 0.46));
		float spot = smoothstep(0.66, 0.80, vnoise(p * 52.0 + 7.0) * 0.52 + vnoise(p * 150.0) * 0.20 + 0.36 * smoothstep(0.34, 0.0, d)) * 0.62;
		rot = max(rot, spot) * (1.0 - face_);
		vec3 brown = mix(vec3(0.115, 0.070, 0.030), vec3(0.008, 0.007, 0.010), smoothstep(0.25, 0.85, rot + 0.25 * (blot - 0.5)));
		o = mix(o, brown * (0.6 + 0.9 * glow_), clamp(rot, 0.0, 0.96));
		float sl = p.x * 0.86 + p.y * 0.51, sa = floor(sl / 0.043), sj = hash21(vec2(sa, 4.0));
		float sx = abs(sl - (sa + 0.2 + 0.6 * sj) * 0.043), run = p.y * 0.86 - p.x * 0.51;
		o += vec3(0.75, 0.80, 0.62) * step(0.62, sj) * smoothstep(px * 1.1 + 0.0004, 0.0, sx) * smoothstep(0.55, 0.75, vnoise(vec2(run * 5.0, sa))) * 0.22 * (1.0 - face_);
		return o;
	}
	if (cover > 13.5) {                                                // blueprint: a cyanotype, with what it was laid out by still on it
		vec3 a_ = pow(max(art_lod(card_tex, at, lod + 0.9), 0.0), up), b_ = pow(max(art_lod(card_tex, at, lod + 2.5), 0.0), up);
		float la = dot(a_, LUM), lb = dot(b_, LUM), a = max(px, 0.0009);
		vec3 blue = mix(vec3(0.024, 0.115, 0.330), vec3(0.045, 0.185, 0.450), smoothstep(0.55, -0.45, p.y + 0.4 * p.x)) * (0.94 + 0.12 * vnoise(p * 140.0)) * (0.92 + 0.16 * vnoise(p * 5.0));
		vec3 chalk = vec3(0.90, 0.965, 1.0);
		float v = clamp(la * 0.80 + ln * 0.20 + (la - lw) * 0.45, 0.0, 1.0);
		vec3 o = mix(blue * 0.62, blue, smoothstep(0.03, 0.18, v));
		o = mix(o, vec3(0.200, 0.440, 0.760), smoothstep(0.16, 0.44, v) * 0.92);
		o = mix(o, chalk, smoothstep(0.42, 0.90, v) * 0.90);
		vec2 f = abs(fract(p / 0.022) - 0.5) * 0.022, h5 = abs(fract(p / 0.110) - 0.5) * 0.110;     // the paper's squares
		float dim = 1.0 - 0.75 * smoothstep(0.25, 0.60, v);
		o = mix(o, vec3(0.55, 0.78, 1.0), (smoothstep(0.011 - a, 0.011, max(f.x, f.y)) * 0.13 * smoothstep(0.009, 0.003, px) + smoothstep(0.055 - 1.3 * a, 0.055 - 0.3 * a, max(h5.x, h5.y)) * 0.30) * dim);
		o = mix(o, chalk, strokes(p, 0.785, 0.0098, px) * smoothstep(0.20, 0.34, v) * smoothstep(0.62, 0.44, v) * 0.22);
		float rough = 0.70 + 0.30 * vnoise(p * 130.0);
		o = mix(o, blue * 0.42, smoothstep(0.030, 0.110, lb - la) * smoothstep(0.10, 0.26, lb) * 0.88);     // its lines: dark where it's light, white where it's dark
		o = mix(o, chalk, clamp(smoothstep(0.022, 0.085, la - lb) + 0.8 * smoothstep(0.030, 0.100, lb - la) * smoothstep(0.24, 0.10, lb), 0.0, 1.0) * rough * 0.82);
		// the draughtsman's circles and centre lines, about the face (or the middle), never over it
		vec2 mid = (LIVE_WIN.xy + LIVE_WIN.zw) * 0.5 * vec2(1.0, aspect);
		float fr = cover_face.z * (LIVE_WIN.w - LIVE_WIN.y) * aspect, ro = fr > 0.0 ? clamp(fr * 0.85, 0.055, 0.21) : 0.17;
		if (fr > 0.0) mid = mix(LIVE_WIN.xy, LIVE_WIN.zw, cover_face.xy) * vec2(1.0, aspect);
		vec2 m = p - mid;
		float rr = length(m), dash = smoothstep(0.42, 0.50, abs(fract((abs(m.x) > abs(m.y) ? m.x : m.y) / 0.034) - 0.5) + 0.12);
		float drawn = smoothstep(0.0011 + a, 0.0004, abs(rr - ro)) * 0.75 + smoothstep(0.0008 + a, 0.0002, abs(rr - ro * 1.32)) * 0.45 * step(0.5, fract(atan(m.y, m.x) * 9.0));
		drawn += smoothstep(0.0008 + a, 0.0002, min(abs(m.x), abs(m.y))) * step(ro, rr) * (1.0 - dash) * 0.42;
		o = mix(o, chalk, clamp(drawn, 0.0, 1.0));
		// a sheet that's been folded, its edges ruled
		vec2 w = (vec2(p.x, p.y / aspect) - LIVE_WIN.xy) / (LIVE_WIN.zw - LIVE_WIN.xy), q = min(w, 1.0 - w) * (LIVE_WIN.zw - LIVE_WIN.xy) * vec2(1.0, aspect);
		float d = min(q.x, q.y);
		o = mix(o, blue * 0.92, smoothstep(0.0190, 0.0175, d) * 0.80);
		o = mix(o, chalk, smoothstep(0.0016 + a, 0.0010, abs(d - 0.020)) * 0.85 + smoothstep(0.0008 + a, 0.0005, abs(d - 0.026)) * 0.55);
		float fold = exp(-pow((p.x + 0.13 + 0.004 * sin(p.y * 30.0)) / 0.0028, 2.0)) + exp(-pow((p.y + 0.02 + 0.003 * sin(p.x * 34.0)) / 0.0028, 2.0));
		return mix(o, vec3(0.70, 0.84, 0.98), fold * 0.22 * (0.3 + 0.7 * vnoise(p * 80.0)));
	}
	if (cover > 10.5) {                                                // prismatic: the picture in foil that breaks the light up
		vec2 e2 = vec2(max(px * 1.4, 0.0022), 0.0);
		float gx = dot(art_lod(card_tex, at + art_step(e2.xy), lod + 1.1) - art_lod(card_tex, at - art_step(e2.xy), lod + 1.1), LUM);
		float gy = dot(art_lod(card_tex, at + art_step(e2.yx), lod + 1.1) - art_lod(card_tex, at - art_step(e2.yx), lod + 1.1), LUM);
		vec2 n2 = vec2(-gx, gy) * 2.4;
		vec2 fc = floor(p / 0.030), ff = fract(p / 0.030);                                  // (facets, cut into the foil: each catches it its own way)
		float tri = step(ff.x + (mod(fc.x + fc.y, 2.0) < 0.5 ? ff.y : 1.0 - ff.y) , 1.0);
		float facet = hash21(fc * 2.0 + tri * 17.0);
		float h = (p.x * 0.9 + p.y * 1.3) * 1.5 + lean.x * 0.55 + lean.y * 0.40 + n2.x * 0.35 + n2.y * 0.35 + facet * 0.20 + t * 0.035;
		vec3 rain = 0.56 + 0.44 * cos(6.28318 * (h + vec3(0.0, 0.33, 0.67)));
		float v = clamp(local * 0.80 + ln * 0.30, 0.0, 1.0);
		vec3 o = mix(vec3(0.030, 0.022, 0.075), mix(c * 1.25, rain, 0.62), smoothstep(0.07, 0.46, v));
		o = mix(o, mix(vec3(1.0), rain, 0.30), smoothstep(0.52, 0.92, v) * 0.75);
		float glint = pow(0.5 + 0.5 * sin(6.28318 * (facet + h * 0.8)), 14.0);
		o += (rain * 0.5 + 0.5) * glint * (0.10 + 0.42 * smoothstep(0.15, 0.6, v)) * (1.0 - 0.6 * calm);
		return o * (1.0 - 0.88 * clamp(line * 1.2, 0.0, 1.0));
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
	if (cover > 5.5 && cover < 6.5) return mix(mix(vec3(L), c, 1.35) * 1.12, c, words);
	if (cover > 6.5 && cover < 7.5) return mix(mix(c, mix(vec3(0.13, 0.04, 0.34), vec3(1.0, 0.28, 0.56), smoothstep(0.02, 0.60, L)), 0.62), c, words);
	if (cover > 7.5 && cover < 8.5) return mix(mix(c, vec3(L * 0.95 + 0.02) * vec3(1.06, 0.95, 0.88), 0.62) * (0.86 + 0.28 * vnoise(p * 120.0)), c, words);
	if (cover > 8.5 && cover < 9.5) return mix(mix(c, vec3(L) * vec3(0.80, 0.86, 0.98) * 0.92, 0.70), c, words);
	if (cover > 9.5 && cover < 10.5) {
		float grain = vnoise(vec2(p.x * 160.0 + 5.0 * vnoise(p * 7.0), p.y * 6.0));
		return mix(mix(c, mix(vec3(0.090, 0.050, 0.030), vec3(0.80, 0.60, 0.38), smoothstep(0.0, 0.66, L)) * (0.82 + 0.34 * grain), 0.70), c, words);
	}
	if (cover > 12.5 && cover < 13.5) {
		float tarn = vnoise(p * 11.0) * 0.6 + vnoise(p * 42.0) * 0.4;
		return mix(mix(c, mix(vec3(0.020, 0.020, 0.018), vec3(0.60, 0.56, 0.34), smoothstep(0.02, 0.70, L)) * mix(vec3(0.62, 0.80, 0.56), vec3(1.10, 0.92, 0.66), tarn), 0.74), c, words);
	}
	if (cover > 13.5) return mix(mix(c, mix(vec3(0.020, 0.085, 0.250), vec3(0.72, 0.88, 1.0), smoothstep(0.02, 0.72, L)), 0.80), c, words);
	if (cover > 10.5) {
		vec3 rain = 0.56 + 0.44 * cos(6.28318 * ((p.x + p.y * 1.25) * 1.3 + lean.x * 0.5 + lean.y * 0.35 + vec3(0.0, 0.33, 0.67)));
		return mix(mix(c, rain * smoothstep(0.02, 0.55, L), 0.58), c, words);
	}
	float roll = 0.5 + 0.5 * sin((p.x + p.y * 1.25) * 9.0 + lean.x * 3.0 + lean.y * 2.0);
	vec3 g = mix(vec3(0.10, 0.045, 0.012), vec3(1.0, 0.76, 0.30), smoothstep(0.0, 0.62, L * 1.15 + (roll - 0.5) * 0.10));
	return mix(mix(c, g, 0.72), c, words);
}
