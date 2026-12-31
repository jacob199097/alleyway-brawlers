// A card, drawn: card.gdshader is this, card_live.gdshader is this with LIVE (living art).
// A flat card shown in 3D. The sprite's quad is enlarged by `margin`, and each pixel casts a ray
// onto the card plane rotated by y_rot / x_rot (degrees), so the card can lean toward the mouse,
// into its motion, or turn over (y_rot ±90) without the warping of a skewed quad.
// glare: light sheen that follows the tilt. foil: holographic rainbow for rare cards.
// galaxy: the nebula on a clan card back turns slowly around the crest (the Nebula back).

uniform float y_rot = 0.0;
uniform float x_rot = 0.0;
uniform float dist = 3.2;      // camera distance, in card widths (smaller = stronger perspective)
uniform float margin = 0.35;   // must match CardView.SHADER_MARGIN
uniform float glare = 0.0;
uniform float foil = 0.0;
uniform float holo = 0.0;     // 0..1: hovered Epic/Legendary: a strong rainbow sweep and twinkling glints
uniform float flash = 0.0;     // white hit-flash
uniform float shine = 0.0;        // Rare and up: a soft glint sweeps across the card every few seconds
uniform float shine_seed = 0.0;   // 0..1, so cards don't all glint at once
uniform float sparkle = 0.0;      // Legendary: a few faint twinkles, all the time
uniform float calm = 0.0;         // Photosensitive mode (UI.rarity_fx): no glints, twinkles or sweeping shine; animated art moves slower, without a flash or a flicker
// A veteran card (scripts/ui/veteran_look.gd): its clan's metalwork round it (tools/blender/render_veterans.py), 1 bronze, 2 steel, 3 gold.
// Only a border: its picture is left alone.
uniform float veteran = 0.0;
uniform sampler2D vet_sheet : filter_linear_mipmap, repeat_disable;    // left: the metalwork; right: which way it faces (red, green), what glows (blue)
uniform sampler2D vet_scars : filter_linear_mipmap, repeat_disable;    // a hurt leader's marks (wounds.gdshaderinc, make_scars.py), eight kinds, 4 x 2: which way (red, green), how deep, what it covers
uniform vec4 vet_glow : source_color = vec4(1.0, 0.6, 0.2, 1.0);
uniform float vet_in = 1.0;           // 0..1: the metal being forged on, from the foot up (the results screen), 1: all there
const vec2 VET_SPAN = vec2(1.12, 1.64);    // what the sheet shows, in card widths (render_veterans.py SPAN)
// art_fx: the card's art itself moves. 1 = Epic: its glowing parts (neon, eyes, energy, crystals) throb,
// with energy rippling up through them and a halo that breathes. 2 = Legendary: stronger, the glow
// shifts colour, the scene drifts gently and sparks rise. Only inside art_rect (the Forge card's art
// window, centred uv), so the frame and text stay still.
uniform float art_fx = 0.0;
uniform vec4 art_rect = vec4(-0.455, -0.374, 0.455, 0.07);
// art_anim: the card's own animated art, chosen per card in the Forge (card.artFx, UI.rarity_fx): the picture
// moves inside art_rect. 1 water (rippling), 2 heat (shimmer), 3 sway (cloth, leaves, smoke), 4 drift (fog,
// stars, a slow breath through the scene); and kinds that light the art rather than move it: 5 fire (flames
// flicker), 6 neon (lights hum and stutter), 7 energy (bands run through glowing parts), 8 storm (lightning),
// 9 fog (smoke rolls across), 10 stars (the dark sky twinkles), 11 wisps (spirit ribbons rise), 12 glitch. art_amp: how far it moves; art_speed: how fast. What moves:
// art_mask 0 all of it, 1 its glowing parts (glowness), 2 pixels near art_key (within art_tol).
// art_sparks: glints twinkling over the moving parts (0 none .. 1 many), in art_spark's colour.
uniform float art_anim = 0.0;
uniform float art_amp = 1.0;
uniform float art_speed = 1.0;
uniform float art_mask = 0.0;
uniform vec4 art_key : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float art_tol = 0.25;
uniform float art_sparks = 0.0;
uniform vec4 art_spark : source_color = vec4(1.0, 0.95, 0.8, 1.0);
uniform vec4 art_tint : source_color = vec4(1.0, 0.8, 0.5, 1.0);   // the light the effect adds: flames, neon, bands, lightning, fog, stars, wisps
// art_parts: particles over the picture (1 embers rising, 2 ash, 3 snow, 4 rain, 5 bubbles, 6 motes), art_parts_amt 0..1 how many
uniform float art_parts = 0.0;
uniform float art_parts_amt = 0.0;
uniform vec4 art_parts_col : source_color = vec4(1.0, 0.7, 0.35, 1.0);
uniform float galaxy = 0.0;
uniform float galaxy_angle = 0.0;     // how far the swirl has turned (radians; CardView turns it)
uniform float galaxy_glow = 0.0;      // 0..1: brighter swirl and crest (hovered)
// radar: a beam sweeps around the emblem's rings (the Militia back), lighting blips as it passes.
// It turns by galaxy_angle and brightens with galaxy_glow, like the galaxy.
uniform float radar = 0.0;
uniform float radar_center_y = -0.044;   // the emblem's centre, as uv.y (card centre = 0)
uniform float radar_radius = 0.335;      // the outer ring, in card widths
// roulette: the wheel behind the crest turns (the Wildcard back), with a ball rolling the other way.
// roulette_tex: the wheel band as its own layer (RGB; A = how much of each pixel turns: the band, not
// the chips lying on it or the crest), the size of the card. It turns by galaxy_angle.
uniform float roulette = 0.0;
#ifndef LIVE   // (only backs have one, and a phone's graphics chip takes no more pictures than the living art's and a veteran's)
uniform sampler2D roulette_tex : filter_linear;
#endif
uniform vec2 roulette_center = vec2(0.0, -0.035);   // the wheel's centre, as uv (card centre = 0)
// hellfire: the Underworld back: its red cracks pulse, violet mist drifts up around the horned skull,
// and the skull's eyes glow. Brighter while hovered (galaxy_glow).
uniform float hellfire = 0.0;
uniform vec2 hell_eyes = vec2(0.056, -0.025);   // the skull's eyes: ±x and y, as uv (card centre = 0)
// embers: the Arsonists back: sparks drift up past the Molotov, swaying, each fading slowly in and out,
// and the fire in the art breathes. Brighter while hovered (galaxy_glow). Slow on purpose: no flicker.
uniform float embers = 0.0;
// The Molotov's flame on that back: its centre and radii, as uv (card centre = 0): it licks upward
uniform vec4 molotov_flame = vec4(0.03, -0.175, 0.16, 0.095);
// streetlight: the generic AlleyWay Brawlers back (Neutral cards'): rain falls through the warm light
// over the logo, the light hums, a glint slides across the logo now and then, and drops ripple the
// puddles at the bottom. Brighter while hovered (galaxy_glow). Slow on purpose: no flicker.
uniform float streetlight = 0.0;
uniform float street_light_y = -0.04;   // the light's (and the logo's) centre, as uv.y (card centre = 0)
// tide: the Pirates back: the night sea around the ship's-wheel emblem swells, its waves rolling across
// the card, light runs along the wave crests, the emblem's teal glow breathes and a glint runs over its brass every few seconds.
// Brighter while hovered (galaxy_glow). Slow on purpose: no flicker.
uniform float tide = 0.0;
uniform float tide_center_y = -0.033;   // the emblem's centre, as uv.y (card centre = 0)
uniform float reveal = 1.0;   // 0..1: the card burning into view from the bottom up (Underworld's rise), 1 = whole
uniform vec4 reveal_color : source_color = vec4(0.75, 0.35, 1.0, 1.0);   // the glowing edge of the reveal
uniform vec2 quad_size = vec2(0.0);   // Controls (TextureRect): the drawn size; sprites use the texture size
// The match's light on the card (CardView): the arena's colour (scene_light, a = strength) coming from
// scene_dir (card space, y down: (0, 1) = from below), brighter on that side and along that edge, and
// stronger as the card tilts toward it; a big effect nearby (burst_light) flashes its colour from its side.
uniform vec4 scene_light : source_color = vec4(0.0);
uniform vec2 scene_dir = vec2(0.0, -1.0);
uniform vec4 burst_light : source_color = vec4(0.0);
uniform vec2 burst_dir = vec2(0.0);
uniform float parallax = 0.0;   // 0..1: the art sits a little behind its window, shifting against the frame as the card tilts
uniform float smoulder = 0.0;   // 0..1: a Downed card's edges charred, with embers creeping along them (CardView)

#ifdef LIVE
// ── Living art (card_live.gdshader; scripts/ui/live_art.gd sets it from data/live_art.json) ─────────────────────
// The picture as a relief (live_depth: how near each part is), looked at from wherever the card is tilted, with what's
// behind its near parts (live_behind); parts of it moving (zones), Blender's effects burning in it (sprites), and
// things in the air at every depth, some of them out over the frame.
uniform sampler2D live_art : filter_linear_mipmap, repeat_disable;      // the picture with its painted lights taken out (live_own: its own)
uniform float live_own = 0.0;
uniform sampler2D live_depth : filter_linear, repeat_disable;
uniform sampler2D live_behind : filter_linear, repeat_disable;
uniform sampler2D live_fx : filter_linear_mipmap, repeat_disable;              // tools/live_art/pack_fx.py
uniform sampler2D live_props : filter_linear_mipmap, repeat_disable;
uniform int live_steps = 32;
uniform float live_deep = 1.0;
uniform float live_breath = 1.0;
const int SPRITES = 7;
uniform int live_n = 0;
uniform vec4 live_sa[7];     // where (0..1 of the art: its foot, or middle), how tall (1: the art's height), turned (radians)
uniform vec4 live_sb[7];     // kind, how near (-1: as near as the picture is there), seed, palette
uniform vec4 live_sc[7];     // free of the frame, behind what's nearer, strength, mirrored
uniform vec3 live_pal[20];   // up to four palettes: outline, low, mid, high, core
const int ZONES = 6;
uniform int live_zn = 0;
uniform vec4 live_za[6];     // middle, half width and height (0..1 of the art)
uniform vec4 live_zb[6];     // kind, x, y (or how much), mask
uniform vec4 live_zc[6];     // key colour, 1: only far things, 2: only near ones
uniform vec4 live_air = vec4(0.0);      // kind, amount, wind, _
uniform vec3 live_air_col = vec3(1.0, 0.6, 0.25);
uniform vec4 live_drop = vec4(-1.0);    // the two things that tumble (rows of live_props), how many, how big
uniform vec2 live_drop_dir = vec2(0.0, 1.0);
uniform vec3 live_face = vec3(0.0);     // whose picture it is: across, down, how tall (0..1 of the art; 0: nobody's): nothing tumbles over it
#endif

const vec4 LIVE_WIN = vec4(-0.4568, -0.3790, 0.4559, 0.0741);   // the frame's window (from the card's middle), the same on every clan's
varying vec2 s;
varying vec4 vcol;
varying float aspect;

void vertex() {
	vec2 qs = quad_size.x > 0.0 ? quad_size : 1.0 / TEXTURE_PIXEL_SIZE;
	aspect = qs.y / qs.x;   // height / width
	s = (UV - 0.5) * (1.0 + margin) * vec2(1.0, aspect);
	VERTEX += (UV - 0.5) * qs * margin;
	vcol = COLOR;
}

// The Nebula crest: a disc with a cross of spikes (in card widths, centred)
float crest(vec2 p) {
	float disc = 1.0 - smoothstep(0.24, 0.29, length(p));
	float vbar = (1.0 - smoothstep(0.045, 0.085, abs(p.x))) * (1.0 - smoothstep(0.42, 0.48, abs(p.y + 0.04)));
	float hbar = (1.0 - smoothstep(0.04, 0.08, abs(p.y))) * (1.0 - smoothstep(0.3, 0.36, abs(p.x)));
	return max(disc, max(vbar, hbar));
}

float hash21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x), mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x), f.y);
}

// How much a colour looks like flame: bright, warm (red over blue), not yet white
float fireness(vec3 c) {
	return smoothstep(0.45, 0.8, c.r) * smoothstep(0.12, 0.4, c.r - c.b) * (1.0 - smoothstep(0.92, 1.0, min(c.g, c.b)));
}

// How much a colour looks like a light source: bright and saturated (neon, glowing eyes), or near white
float glowness(vec3 c) {
	float mx = max(c.r, max(c.g, c.b));
	float mn = min(c.r, min(c.g, c.b));
	float sat = (mx - mn) / max(mx, 0.001);
	return max(smoothstep(0.55, 0.85, mx) * smoothstep(0.35, 0.65, sat), smoothstep(0.86, 0.97, mx) * 0.6);
}

// The card's frame, plus a little inside it
float frame_mask(vec2 p, float asp) {
	return max(smoothstep(0.395, 0.435, abs(p.x)), smoothstep(0.405, 0.445, abs(p.y / asp)));
}

#ifdef LIVE
const float LIVE_ZOOM = 0.945;   // how much of the picture the window shows: the rest is for looking round things as the card tilts
const vec2 LIVE_PAD = vec2(0.0275, 0.018);   // (less of it at the top, where heads are)
float dep(vec2 q) {
	return textureLod(live_depth, clamp(q, vec2(0.002), vec2(0.998)), 0.0).r;
}

vec3 art_at(sampler2D card_tex, vec2 q, float lod) {   // the picture at q (0..1 of the art window)
	q = clamp(q, vec2(0.003), vec2(0.997));
	return live_own > 0.5 ? textureLod(card_tex, art_rect.xy + 0.5 + q * (art_rect.zw - art_rect.xy), lod).rgb : textureLod(live_art, q, lod).rgb;
}

// The same for a zone that moves only what's far: where something near stands, what's behind it
vec3 zone_at(sampler2D card_tex, vec2 q, float lod, float far) {
	vec3 c = art_at(card_tex, q, lod);
	if (far < 0.5 || far > 1.5) return c;
	float k = smoothstep(0.26, 0.36, dep(q));
	return k > 0.0 ? mix(c, textureLod(live_behind, clamp(q, vec2(0.003), vec2(0.997)), 0.0).rgb, k) : c;
}

#endif
const vec3 LUM = vec3(0.30, 0.59, 0.11);
#include "res://shaders/card_cover.gdshaderinc"
#include "res://shaders/wounds.gdshaderinc"
#ifdef LIVE
// One frame of an effect: r heat or thickness, g light. e: which (its three rows on the sheet), q: 0..1, foot at the bottom
vec2 fx_cell(float e, float f, vec2 q, float l) {   // (l: how much smaller than the sheet it's drawn, as a mip level)
	vec2 c = vec2(mod(f, 16.0), e * 3.0 + floor(f / 16.0));
	vec2 in_ = vec2(0.012) + (exp2(l) - 1.0) * 0.004;
	return textureLod(live_fx, (c + clamp(q, in_, 1.0 - in_)) / vec2(16.0, 18.0), l).rg;
}

vec2 fx_at(float e, vec2 q, float t, float l) {   // looping, between two frames
	if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return vec2(0.0);
	float f = mod(t * 20.0, 48.0);
	return mix(fx_cell(e, floor(f), q, l), fx_cell(e, mod(floor(f) + 1.0, 48.0), q, l), fract(f));
}

vec2 fx_once(float e, vec2 q, float t, float rate, float l) {   // once through, then nothing
	float f = t * rate;
	if (f < 0.0 || f >= 47.0 || q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return vec2(0.0);
	return mix(fx_cell(e, floor(f), q, l), fx_cell(e, floor(f) + 1.0, q, l), fract(f));
}

// Which pixels a zone moves: 0 all, 1 fire, 2 glowing, 3 smoke (greyish, not black), 4 near its key colour, 5 pale
float zone_mask(float kind, vec3 c, vec3 key) {
	if (kind < 0.5) return 1.0;
	if (kind < 1.5) return smoothstep(0.35, 0.65, c.r) * smoothstep(0.12, 0.35, c.r - c.b);
	if (kind < 2.5) return glowness(c);
	float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
	if (kind < 3.5) return smoothstep(0.08, 0.2, mx) * (1.0 - smoothstep(0.3, 0.55, (mx - mn) / max(mx, 0.01)));
	if (kind < 4.5) return 1.0 - smoothstep(0.22, 0.42, distance(normalize(c + 0.02), normalize(key + 0.02)) + 0.35 * abs(mx - max(key.r, max(key.g, key.b))));
	return smoothstep(0.5, 0.75, mn);
}

// Fire as the paintings have it: light, hotter inward, no outline (rgb, how solid)
vec4 painted(float h, float pal) {
	int p = int(pal + 0.5) * 5;
	vec3 c = mix(live_pal[p + 1] * 0.85, live_pal[p + 2], smoothstep(0.06, 0.32, h));
	c = mix(c, live_pal[p + 3], smoothstep(0.30, 0.62, h));
	c = mix(c, live_pal[p + 4], smoothstep(0.60, 0.95, h));
	return vec4(c, smoothstep(0.03, 0.34, h));
}

// Heat in bands, with an ink outline (rgb, how solid)
vec4 inked(float h, float pal) {
	int p = int(pal + 0.5) * 5;
	float aa = clamp(fwidth(h), 0.004, 0.12);
	vec3 c = mix(live_pal[p], live_pal[p + 1], smoothstep(0.10 - aa, 0.10 + aa, h));
	c = mix(c, live_pal[p + 2], smoothstep(0.24 - aa, 0.24 + aa, h));
	c = mix(c, live_pal[p + 3], smoothstep(0.46 - aa, 0.46 + aa, h));
	c = mix(c, live_pal[p + 4], smoothstep(0.72 - aa, 0.72 + aa, h));
	return vec4(c, smoothstep(0.045 - aa * 0.5, 0.045 + aa, h));
}

// A light that comes and goes: how bright a sprite is right now (what it throws on the picture)
float live_glow(int i, float t) {
	float k = live_sb[i].x, sd = live_sb[i].z;
	if (calm > 0.5) {   // (Photosensitive mode: every light breathes slowly, what would flash glows softly)
		if ((k > 0.5 && k < 1.5) || (k > 2.5 && k < 3.5) || k > 9.5 && k < 10.5) return 0.0;
		return ((k > 1.5 && k < 2.5) || (k > 3.5 && k < 5.5) || (k > 8.5 && k < 9.5) ? 0.5 : 0.8) + 0.12 * sin(t * 1.6 + sd * 6.0);
	}
	if (k < 0.5 || k > 10.5) return 0.8 + 0.2 * sin(t * 11.0 + sd * 9.0) * sin(t * 6.3) + 0.2 * (vnoise(vec2(t * 7.0, sd * 31.0)) - 0.5);
	if (k < 1.5 || (k > 2.5 && k < 3.5)) return 0.0;
	if (k < 2.5) { float u = mod(t + sd * 5.0, 5.0); return 1.6 * exp(-u * 3.0) * min(1.0, u * 24.0); }   // burst
	if (k < 4.5) { float slot = floor((t + sd * 3.0) / 1.9); float u = mod(t + sd * 3.0, 1.9); return 2.0 * exp(-u * 9.0) * step(0.25, hash21(vec2(slot, sd))); }   // bolt
	if (k < 5.5) return 0.45 + 0.35 * vnoise(vec2(t * 9.0, sd * 17.0));                                    // sparks
	if (k < 6.5) return 0.75 + 0.25 * sin(t * 1.9 + sd * 6.0) - 0.6 * step(0.94, hash21(vec2(floor(t * 9.0), sd)));   // lamp
	if (k < 7.5) return 0.65 + 0.35 * sin(t * 2.1 + sd * 6.0);                                             // glint
	if (k < 8.5) return 0.8 + 0.25 * sin(t * 3.0 + sd * 6.0);                                              // orb
	if (k < 9.5) { float u = mod(t + sd * 2.3, 2.3); return u < 1.02 ? 1.5 * exp(-mod(u, 0.34) * 9.0) : 0.0; }   // muzzle: three shots, a rest (never quicker than 3 a second: easy on the eyes)
	return 0.0;
}
#endif

void fragment() {
	float a = radians(y_rot);
	float b = radians(x_rot);
	mat3 ry = mat3(vec3(cos(a), 0.0, -sin(a)), vec3(0.0, 1.0, 0.0), vec3(sin(a), 0.0, cos(a)));
	mat3 rx = mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, cos(b), sin(b)), vec3(0.0, -sin(b), cos(b)));
	mat3 r = ry * rx;
	vec3 c = vec3(0.0, 0.0, dist);
	vec3 rd = vec3(s, dist);
	vec3 n = r[2];
	float den = dot(n, rd);
	float lam = abs(den) < 1e-5 ? -1.0 : dot(n, c) / den;
	vec3 x = transpose(r) * (lam * rd - c);
	vec2 uv = x.xy / vec2(1.0, aspect);
	vec2 cuv = uv;                       // (where on the card, whatever its picture does)
	vec2 cdx = dFdx(cuv), cdy = dFdy(cuv);
	vec2 pic_at = uv;                    // where in its picture this is, for a variant cover to look round it
#ifndef LIVE   // (living art looks round its picture by itself)
	if (parallax > 0.0) {
		// Parallax: inside the art window the picture is zoomed in a touch and slides against the tilt, easing to
		// nothing at the window's edge, so the art reads as behind the frame (everything after follows the art)
		vec2 lo = art_rect.xy, hi = art_rect.zw;
		float edge = min(min(uv.x - lo.x, hi.x - uv.x), min(uv.y - lo.y, hi.y - uv.y));
		if (edge > 0.0) {
			float k = smoothstep(0.0, 0.05, edge) * parallax;
			vec2 mid = (lo + hi) * 0.5;
			vec2 slide = clamp(vec2(-y_rot, x_rot) / 24.0, vec2(-1.0), vec2(1.0)) * vec2(0.018, 0.012);
			uv = mix(uv, mid + (uv - mid) * 0.955 + slide, k);
			pic_at = uv;
		}
	}
#endif
	float inside = step(0.0, lam) * step(max(abs(uv.x), abs(uv.y)), 0.5);
	vec4 col = textureGrad(TEXTURE, uv + 0.5, cdx * 0.71, cdy * 0.71);   // (a touch sharper than the graphics card would have it: cards are drawn small)
#ifdef LIVE
	{
		float t = TIME * (1.0 - 0.45 * calm) + shine_seed * 20.0;   // (Photosensitive mode: gentler)
		vec2 span = art_rect.zw - art_rect.xy;
		vec2 q = (uv - art_rect.xy) / span;      // 0..1 in the art window
		float wh = span.x / (span.y * aspect);   // the window's width over its height
		vec2 look = clamp(vec2(-y_rot, x_rot) / 16.0, vec2(-1.2), vec2(1.2)) + vec2(sin(t * 0.7), cos(t * 0.53)) * 0.24;
		vec2 off = look * vec2(0.031, 0.022) * live_deep;
		vec2 zq = LIVE_PAD + q * LIVE_ZOOM;
		vec2 rim = smoothstep(vec2(0.0), vec2(0.0008), min(uv - LIVE_WIN.xy, LIVE_WIN.zw - uv));   // (up to the frame's own edge)
		float win = rim.x * rim.y;
		vec3 pic = col.rgb;
		float hitd = 0.0;
		vec2 sq = vec2(1.0, 1.0 / wh);
		float px = max(length(dFdx(q) * sq), length(dFdy(q) * sq));   // one pixel, in widths of the art
		float lod = max(0.0, log2(px * LIVE_ZOOM * span.x * float(textureSize(TEXTURE, 0).x)) - 0.6);   // (crisp: a card on the table is small)
		float small = smoothstep(0.0030, 0.0072, px);            // drawn small (on the table): fewer, bolder things, a shallower picture
		off *= 1.0 - 0.4 * small;
		if (win > 0.0) {
			// The relief: from the nearest layer back, the first thing met
			float st = 1.0 / float(live_steps);
			float h = 1.0;
			vec2 at = zq;
			for (int i = 0; i < live_steps; i++) {
				at = zq - off * (h - 0.35);
				if (dep(at) >= h) break;
				h -= st;
			}
			h = max(h, 0.0);
			float h0 = h + st;
			for (int i = 0; i < 5; i++) {
				float mid = (h + h0) * 0.5;
				vec2 am = zq - off * (mid - 0.35);
				if (dep(am) >= mid) { h = mid; at = am; } else h0 = mid;
			}
			hitd = dep(at);
			vec2 on = off / max(length(off), 0.0001);
			float ahead = max(dep(at + on * 0.003), dep(at + on * 0.007));
			float wall = smoothstep(0.05, 0.11, max(hitd, ahead) - h) * smoothstep(0.002, 0.006, length(off));   // the side of something nearer: what's behind it shows
			at.y += sin(t * 1.7) * 0.0032 * live_breath * smoothstep(0.25, 0.6, hitd) * (1.0 - at.y);   // (whoever's there breathes)
			// The painted fire burns (tools/live_art/burn.py: how far it may lick from here is what's behind's alpha): it
			// leans and stretches with the heat rising through it, held at its foot
			vec2 src = at;
			float heat = 0.0, seen = 1.0, amp = (1.0 - textureLod(live_behind, clamp(at, vec2(0.003), vec2(0.997)), 0.0).a) * 1.25;
			if (amp > 0.03) {
				vec2 way = vec2(0.0, -1.0), pa = at * vec2(wh, 1.0);
				for (int i = 0; i < live_zn; i++) {
					if (live_zb[i].x > 7.5) way = mix(way, vec2(sin(live_zb[i].y), -cos(live_zb[i].y)), 1.0 - smoothstep(0.9, 1.15, length((at - live_za[i].xy) / live_za[i].zw)));
				}
				for (int i = 0; i < live_n; i++) {
					vec4 sa = live_sa[i];
					if (live_sb[i].x > 10.5 && abs(sa.w) > 0.01) {
						vec2 w1 = vec2(sin(sa.w), -cos(sa.w));
						way = mix(way, w1, 1.0 - smoothstep(0.55, 0.85, length(pa - sa.xy * vec2(wh, 1.0) - w1 * sa.z * 0.5) / sa.z));
					}
				}
				way = normalize(way + vec2(0.0001));
				vec2 side = vec2(-way.y, way.x);
				float al = dot(pa, way), ac = dot(pa, side);
				float lean = vnoise(vec2(ac * 8.0, al * 5.0 - t * 2.3)) - 0.5, lick = (vnoise(vec2(ac * 21.0 + 5.0, al * 12.0 - t * (5.4 - 2.4 * calm))) - 0.5) * (1.0 - 0.6 * calm);
				float tall = vnoise(vec2(ac * 13.0 + 11.0, al * 6.5 - t * 3.9)) - 0.5;
				vec2 go = (side * (lean * 0.070 + lick * 0.032) + way * (tall * 0.105 + lick * 0.02)) * amp * (1.0 - 0.35 * calm) / vec2(wh, 1.0);
				float dn = dep(at - go);
				go *= smoothstep(-0.14, -0.05, dn - hitd);   // (nothing near is carried off by a fire behind it)
				src = at - go;
				seen = 1.0 - smoothstep(0.07, 0.13, dn - hitd);   // (nor carried into it)
				heat = smoothstep(0.03, 0.30, amp) * (vnoise(vec2(ac * 7.0 + 3.0, al * 4.0 - t * 3.2)) * 0.9 - 0.36) * (1.0 - 0.65 * calm);
			}
			for (int i = 0; i < live_n; i++) {   // (a burst's wave runs through what's behind)
				if (live_sb[i].x < 1.5 || live_sb[i].x > 2.5 || calm > 0.5) continue;
				vec4 sa = live_sa[i];
				float u = mod(t + live_sb[i].z * 5.0, 5.0);
				if (u > 1.2) continue;
				vec2 to = (at - sa.xy) * vec2(wh, 1.0) / sa.z - vec2(sin(sa.w), -cos(sa.w)) * 0.35;
				float r = length(to), w = (r - u * 1.5) * 5.5;
				src -= to / max(r, 0.02) * exp(-w * w) * exp(-u * 3.2) * 0.034 * sa.z / vec2(wh, 1.0) * live_sc[i].z * (1.0 - smoothstep(0.34, 0.52, hitd));
			}
			vec3 raw = art_at(TEXTURE, src, lod);
			if (seen < 1.0) raw = mix(textureLod(live_behind, clamp(src, vec2(0.003), vec2(0.997)), 0.0).rgb, raw, seen);
			if (heat != 0.0) raw *= 1.0 + heat * smoothstep(0.25, 0.7, max(raw.r, max(raw.g, raw.b))) * 0.75;
			pic = raw;
			pic_at = at;
			if (small > 0.0) pic = max(vec3(0.0), pic + (pic - art_at(TEXTURE, src, lod + 1.6)) * 0.32 * small * seen);   // (its edges picked out)
			// What moves in the picture itself
			for (int i = 0; i < live_zn; i++) {
				vec4 za = live_za[i], zb = live_zb[i], zc = live_zc[i];
				vec2 e = (at - za.xy) / za.zw;
				float kind = zb.x;
				if (kind > 7.5) continue;   // (burn: which way a painted fire goes, above)
				float box = kind > 2.5 && kind < 3.5 ? step(max(abs(e.x), abs(e.y)), 1.0) : 1.0 - smoothstep(0.72, 1.0, length(e));
				if (box <= 0.0) continue;
				if (zc.w > 1.5) box *= smoothstep(0.28, 0.4, hitd); else if (zc.w > 0.5) box *= 1.0 - smoothstep(0.20, 0.30, hitd);
				if (kind < 1.5 || (kind > 4.5 && kind < 6.5)) {
					// flow: the painted fire, smoke or water streams along; swirl: round its middle; ripple: to and fro
					float m = zb.w < 0.5 ? 1.0 : max(zone_mask(zb.w, raw, zc.rgb), zone_mask(zb.w, art_at(TEXTURE, at, lod + 4.0), zc.rgb));
					vec2 dir = zb.yz;
					if (kind > 5.5) { vec2 r = (at - za.xy) * vec2(wh, 1.0 * za.z * wh / za.w); dir = (vec2(-r.y, r.x) * zb.y - r * 0.35 * abs(zb.y)) * vec2(1.0 / wh, 1.0) * 1.6; }
					vec2 run = (kind > 5.5 ? vec2(0.05, -0.12) : dir) * t;   // (the same everywhere: one that differs from place to place tears itself to grain in time)
					vec2 lick = (vec2(vnoise(at * vec2(24.0, 13.0) - run * 9.0), vnoise(at * vec2(17.0, 21.0) - run * 9.0 + 7.0)) - 0.5);
					if (kind > 4.5 && kind < 5.5) {
						float w1 = sin(at.y * 60.0 + t * 2.4 + lick.x * 5.0), w2 = sin(at.x * 34.0 - t * 1.7 + lick.y * 6.0);
						pic = mix(pic, zone_at(TEXTURE, at + vec2(w1, w2 * 0.6) * 0.0055 * zb.y * (1.0 - 0.45 * calm), lod, zc.w), box * m);
						pic += pic * smoothstep(0.75, 1.0, w1 * w2) * (0.55 - 0.45 * calm) * box * m;
					} else {
						float p1 = fract(t * (0.55 - 0.2 * calm) + vnoise(at * 5.0) * 0.7), p2 = fract(p1 + 0.5);
						vec2 d1 = dir * (p1 - 0.5) * 0.10 + lick * 0.016, d2 = dir * (p2 - 0.5) * 0.10 + lick.yx * 0.016;
						vec3 a1 = zone_at(TEXTURE, at - d1, lod, zc.w), a2 = zone_at(TEXTURE, at - d2, lod, zc.w);
						vec3 fl = mix(a1, a2, abs(p1 * 2.0 - 1.0));
						if (zb.w > 0.5 && zb.w < 2.5) fl *= 0.86 + 0.5 * vnoise(at * vec2(11.0, 6.0) - run * 5.0);   // (light in it, rising)
						pic = mix(pic, fl, box * m);
					}
				} else if (kind < 2.5) {   // spin: a wheel, a fan, a galaxy, turning in its own ellipse
					float a2 = t * (calm > 0.5 ? clamp(zb.y, -0.8, 0.8) : zb.y), c2 = cos(a2), s2 = sin(a2);
					vec2 r = mat2(vec2(c2, s2), vec2(-s2, c2)) * e;
					float m = zb.w < 0.5 ? 1.0 : zone_mask(zb.w, raw, zc.rgb);
					pic = mix(pic, zone_at(TEXTURE, za.xy + r * za.zw, lod, zc.w), (1.0 - smoothstep(0.93, 1.0, length(e))) * m * (zc.w > 0.5 ? box : 1.0));
				} else if (kind < 3.5) {   // scroll: reels and screens rolling round
					vec2 r = fract((at - za.xy) / za.zw * 0.5 + 0.5 + zb.yz * t * (1.0 - 0.6 * calm));
					pic = mix(pic, zone_at(TEXTURE, za.xy + (r - 0.5) * 2.0 * za.zw, lod, zc.w), box);
				} else if (kind < 4.5) {   // sway: cloth, hair, chains, held at one end (y: -1 the top, 1 the bottom, 0 neither)
					float hold = zb.z < -0.5 ? clamp(e.y * 0.5 + 0.5, 0.0, 1.0) : zb.z > 0.5 ? clamp(0.5 - e.y * 0.5, 0.0, 1.0) : 1.0;
					float m = zb.w < 0.5 ? 1.0 : zone_mask(zb.w, raw, zc.rgb);
					vec2 w = vec2(sin(t * 1.9 + at.y * 13.0 + at.x * 4.0) + 0.5 * sin(t * 3.1 + at.y * 21.0), 0.4 * sin(t * 2.3 + at.x * 16.0));
					pic = mix(pic, zone_at(TEXTURE, at + w * 0.0062 * zb.y * hold * box, lod, zc.w), m * (zc.w > 0.5 ? smoothstep(0.0, 0.3, box) : 1.0));
				} else {   // hum: lights throb, and now and then one stutters (y 1: steady breathing only)
					float g = max(glowness(raw), zone_mask(zb.w, raw, zc.rgb) * step(0.5, zb.w));
					float th = 0.5 + 0.5 * sin(t * (2.0 + zb.z) + za.x * 40.0);
					float stut = zb.z > 0.5 || calm > 0.5 ? 0.0 : step(0.93, hash21(vec2(floor(t * 8.0), za.x * 77.0 + za.y * 13.0)));
					pic += pic * g * box * zb.y * (0.6 * th * (1.0 - 0.6 * dot(pic, vec3(0.333))) - 0.7 * stut);
				}
			}
			if (wall > 0.0) {
				pic = mix(pic, textureLod(live_behind, clamp(zq + off * 0.28, vec2(0.0), vec2(1.0)), 0.0).rgb, wall);
				hitd *= 1.0 - wall;
			}
			// What its lights throw on it, by the way each part faces (in steps, like the inks)
			vec2 e1 = vec2(0.006, 0.0);
			vec3 nn = normalize(vec3((dep(at - e1.xy) - dep(at + e1.xy)) * 7.0, (dep(at - e1.yx) - dep(at + e1.yx)) * 7.0, 0.35));
			vec3 thrown = vec3(0.0);
			for (int i = 0; i < live_n; i++) {
				float g = live_glow(i, t) * live_sc[i].z * (live_sb[i].x > 6.5 && live_sb[i].x < 7.5 ? 0.45 : 1.0);
				if (g <= 0.02) continue;
				vec4 sa = live_sa[i];
				float kd = live_sb[i].x;
				vec2 mid = kd < 5.5 || kd > 10.5 ? vec2(sin(sa.w), -cos(sa.w)) * sa.z * 0.35 : vec2(0.0);
				vec2 to = (sa.xy + mid * vec2(1.0 / wh, 1.0) - at) * vec2(wh, 1.0);
				float reach = exp(-dot(to, to) / (0.02 + 0.22 * sa.z));
				float face = clamp(dot(nn, normalize(vec3(to, 0.2))), 0.0, 1.0);
				float lit = mix(floor(face * face * reach * 5.0 + 0.5) / 5.0, face * reach, 0.5);
				int p = int(live_sb[i].w + 0.5) * 5;
				thrown += mix(live_pal[p + 2], live_pal[p + 1], 0.3) * (pic * 1.5 + 0.08) * lit * g * (kd > 5.5 && kd < 6.5 ? 0.8 : kd > 10.5 ? 0.7 : 1.2) * smoothstep(0.08, 0.35, hitd + (kd > 3.5 && kd < 4.5 ? 0.3 : 0.0));
			}
			pic += thrown / (1.0 + dot(thrown, vec3(0.6))) * (1.0 - 0.75 * clamp(pic, 0.0, 1.0));   // (never washed out)
		}
		col.rgb = mix(col.rgb, pic, win);
		float near_win = smoothstep(0.17, 0.02, max(-q.y, max(q.y - 1.0, max(-q.x, q.x - 1.0) * wh)));   // (over the frame, not over the words)
		// The effects, each at its own depth
		for (int i = 0; i < live_n; i++) {
			vec4 sa = live_sa[i], sb = live_sb[i], sc = live_sc[i];
			float z = sb.y < 0.0 ? dep(sa.xy) : sb.y;
			vec2 foot = (sa.xy + off * (z - 0.35) - LIVE_PAD) / LIVE_ZOOM;
			float hgt = sa.z / LIVE_ZOOM;
			vec2 d = (q - foot) * vec2(wh, 1.0) / hgt;        // from its foot, 1: its height
			if (dot(d, d) > 2.6) continue;
			float cs = cos(sa.w), sn = sin(sa.w);
			d = vec2(d.x * cs + d.y * sn, -d.x * sn + d.y * cs);
			if (sc.w > 0.5) d.x = -d.x;
			float shown = (sc.x > 0.5 ? mix(near_win, 1.0, win) : win) * (sc.y > 0.5 ? step(hitd, z + 0.05) : 1.0);
			if (shown <= 0.0) continue;
			float k = sb.x, ts = t * (1.0 - 0.3 * calm) + sb.z * 7.3;
			vec2 cq = vec2(d.x / 0.8 + 0.5, 1.0 + d.y);      // in its frame (128 x 160)
			float g = live_glow(i, t);
			vec4 add = vec4(0.0);
			float fl_ = clamp(log2(px * wh / hgt * 160.0) - 0.4, 0.0, 3.0);
			int p = int(sb.w + 0.5) * 5;
			if (calm > 0.5 && ((k > 1.5 && k < 2.5) || (k > 3.5 && k < 4.5) || (k > 8.5 && k < 9.5))) {   // (Photosensitive mode: an explosion, lightning or a gun's flash is a soft light)
				d.y += 0.35;
				col.rgb += live_pal[p + 2] * exp(-dot(d, d) * 5.0) * 0.34 * g * shown * sc.z * (1.0 - 0.8 * clamp(col.rgb, 0.0, 1.0));
				continue;
			}
			if (k > 10.5) {   // flame: the painting's own, burning above: only the air round it glows
				d.y += 0.35;
				col.rgb += live_pal[p + 2] * exp(-dot(d, d) * 7.0) * 0.17 * g * shown * sc.z * (1.0 - 0.8 * clamp(col.rgb, 0.0, 1.0));
				continue;
			}
			if (k < 0.5) {   // fire: three tongues out of step make a wild one
				float up = clamp(-d.y, 0.0, 1.3);
				if (d.y < 0.0) {
					float gust = 0.13 + 0.09 * sin(ts * 1.3) + 0.05 * sin(ts * 3.1);
					cq.x += (vnoise(vec2(up * 4.0 - ts * 2.2, sb.z * 7.0)) - 0.5) * 0.14 * up;
					float f1 = fx_at(0.0, vec2((cq.x - 0.5) / 1.2 + 0.5 - gust * up, cq.y), ts, fl_).r;
					if (sa.z > 0.24) {
						float f2 = fx_at(0.0, vec2((cq.x - 0.59) / 1.1 + 0.5 - (gust + 0.30) * up, 1.0 - up * 1.28), ts * 1.13 + 1.1, fl_).r;
						float f3 = fx_at(0.0, vec2(0.5 - (cq.x - 0.42) / 1.1 + (gust - 0.27) * up, 1.0 - up * 1.55), ts * 0.94 + 1.9, fl_).r;
						f1 = max(f1, max(f2 * 0.92, f3 * 0.86)) + 0.25 * min(f1, max(f2, f3));
					}
					add = painted(f1 * smoothstep(0.0, 0.05, up) * smoothstep(0.0, 0.06, 0.10 + up * 1.6 - abs(cq.x - 0.5)), sb.w);
					add.a *= smoothstep(0.02, sa.z > 0.24 ? 0.30 : 0.12, up + 0.10 * (vnoise(vec2(cq.x * 9.0, ts * 3.0)) - 0.5));   // (no foot: it comes out of what burns)
				}
			} else if (k < 1.5) {   // smoke: lit from above, in the palette's three greys
				float up = clamp(-d.y, 0.0, 1.0);
				float lean = (vnoise(vec2(up * 3.0 - ts * 0.5, sb.z * 9.0)) - 0.5) * 0.45 * up - 0.16 * up, wide = 0.62 + 1.25 * up;
				vec2 s1 = fx_at(1.0, vec2((cq.x - 0.5 - lean) / wide + 0.5, 1.0 - up * 0.92), ts * 0.55, fl_);
				vec2 s2 = fx_at(1.0, vec2(0.5 - (cq.x - 0.5 - lean * 0.6) / (wide * 1.25), 1.0 - up * 1.1), ts * 0.42 + 1.3, fl_);
				s1 = vec2(max(s1.r, s2.r * 0.75), s1.r > s2.r * 0.75 ? s1.g : s2.g);
				float aa = 0.13;
				vec3 c = mix(live_pal[p + 1], live_pal[p + 2], smoothstep(0.44 - aa, 0.44 + aa, s1.g));
				c = mix(c, live_pal[p + 3], smoothstep(0.62 - aa, 0.62 + aa, s1.g));
				add = vec4(c, smoothstep(0.08, 0.55, s1.r) * smoothstep(0.0, 0.10, up) * (1.0 - up) * (1.0 - 0.3 * up) * 0.72);
			} else if (k < 2.5) {   // burst: it goes up every few seconds: a flash, light flung outward in streaks, a wave (which pushes what's painted behind: above)
				float u = mod(t + sb.z * 5.0, 5.0);
				if (u < 1.7) {
					vec2 b = d + vec2(0.0, 0.35);
					float r = length(b), up = min(1.0, u * 24.0), shot = floor((t + sb.z * 5.0) / 5.0);
					vec2 way = b / max(r, 0.001);
					float ray = vnoise(way * 8.0 + shot * 3.7 + sb.z) * 0.55 + vnoise(way * 21.0 - shot * 2.3) * 0.45;
					float run = r - (0.10 + (1.0 - exp(-u * 3.4)) * (0.45 + 1.1 * ray));     // how far past its streak's head
					float blaze = exp(-r * r * (11.0 + 14.0 * u)) * exp(-u * 4.2) * 0.95;
					blaze += pow(smoothstep(0.42, 0.86, ray), 1.8) * smoothstep(0.05, -0.02, run) * smoothstep(-0.55, 0.0, run) * exp(-u * 2.4) * (0.35 + 0.65 * smoothstep(0.0, 0.25, u)) * 0.8;
					float w = (r - u * 1.5) * (11.0 - 4.0 * u);
					blaze += exp(-w * w) * exp(-u * 4.0) * 0.32;
					blaze *= up;
					col.rgb += (live_pal[p + 2] * blaze * 0.95 + live_pal[p + 4] * blaze * blaze * 0.55 + live_pal[p + 1] * exp(-r * 2.8) * 0.42 * up * exp(-u * 2.2)) * shown * sc.z * (1.0 - 0.55 * clamp(col.rgb, 0.0, 1.0));
				}
				continue;
			} else if (k < 3.5) {   // splash: water thrown up
				vec2 s1 = fx_once(3.0, cq, mod(ts, 2.6), 30.0, fl_);
				add = vec4(mix(live_pal[p + 2], live_pal[p + 4], smoothstep(0.1, 0.6, s1.g)) * mix(clamp(art_at(TEXTURE, clamp(q, vec2(0.0), vec2(1.0)), 5.0) * 2.4, 0.0, 1.0), vec3(1.0), 0.5), clamp(s1.r * 1.15, 0.0, 0.92) * (1.0 - 0.6 * calm));
			} else if (k < 4.5) {   // bolt: it strikes, flickers out, and another finds another way
				float slot = floor((t + sb.z * 3.0) / 1.9), u = mod(t + sb.z * 3.0, 1.9);
				if (u < 0.34 && hash21(vec2(slot, sb.z)) >= 0.25 && abs(cq.x - 0.5) < 0.5 && cq.y > 0.0 && cq.y < 1.0) {
					float b = floor(hash21(vec2(slot, sb.z + 3.0)) * 11.99);
					vec2 s1 = fx_cell(4.0, b * 4.0 + min(3.0, floor(u / 0.085)), cq, fl_);
					add = vec4(mix(live_pal[p + 2], live_pal[p + 4], s1.g), clamp(s1.r * 1.3, 0.0, 1.0));
				}
			} else if (k < 5.5) {   // sparks
				vec2 s1 = fx_at(5.0, cq, ts * 1.25, fl_);
				add = vec4(mix(live_pal[p + 2], live_pal[p + 4], s1.g), clamp(s1.r * 1.5, 0.0, 1.0) * (1.0 - 0.5 * calm));
			} else if (k < 6.5) {   // lamp: only its light
				col.rgb += live_pal[p + 2] * exp(-dot(d, d) * 5.0) * 0.34 * g * shown * sc.z * (1.0 - 0.8 * clamp(col.rgb, 0.0, 1.0));
				continue;
			} else if (k < 7.5) {   // glint: an eye, a blade, a jewel
				float r = length(d);
				float ray = exp(-abs(d.x) * 26.0) * exp(-abs(d.y) * 3.6) + exp(-abs(d.y) * 26.0) * exp(-abs(d.x) * 3.2);
				float pulse = pow(0.5 + 0.5 * sin(t * 1.4 + sb.z * 6.0), 4.0);
				col.rgb += (live_pal[p + 2] * exp(-r * 6.0) * 0.38 * g * (1.0 - 0.7 * clamp(col.rgb, 0.0, 1.0)) + live_pal[p + 3] * ray * (0.2 + 0.7 * pulse)) * shown * sc.z;
				continue;
			} else if (k < 8.5) {   // orb: a ball of power, with arcs crawling round it
				vec2 b = d / 0.42;
				float r = length(b), ball = smoothstep(1.0, 0.93, r);
				if (r < 2.6) {
					float zz = sqrt(max(0.0, 1.0 - r * r));
					vec2 m = vec2(atan(b.x, zz + 0.05), asin(clamp(b.y, -1.0, 1.0))) * 1.7;   // (round the ball)
					m += (vnoise(m * 1.7 + ts * 0.35) - 0.5) * 1.1;
					float n1 = vnoise(m * 2.6 + vec2(ts * 0.8, -ts * 0.35)), n2 = vnoise(m * 5.3 - vec2(ts * 0.55, ts * 0.7));
					float web = pow(1.0 - abs(n1 * 1.3 + n2 * 0.7 - 1.0), 7.0), edge = pow(min(r, 1.0), 5.0);
					vec3 lt = live_pal[p + 1] * (0.55 + 0.4 * n1) + live_pal[p + 2] * (edge * 0.7 + web * 0.8) + live_pal[p + 4] * (web * web * 0.6 + exp(-r * r * 9.0) * 0.35);
					float there = ball * shown * min(sc.z, 1.0);
					col.rgb = col.rgb * (1.0 - 0.22 * there) + lt * there * 0.55 * (1.0 - 0.6 * clamp(col.rgb, 0.0, 1.0));   // (light round what's painted there, never over it)
					col.rgb += live_pal[p + 2] * exp(-max(r - 0.95, 0.0) * 4.5) * (1.0 - ball) * 0.42 * g * shown * sc.z;
				}
				continue;
			} else if (k < 9.5) {   // muzzle: a flash along its angle: a white heart, a tongue, light flung out in streaks
				if (g > 0.02) {
					float r = length(d), an = atan(d.x, -d.y), sh = floor(mod(t + sb.z * 2.3, 2.3) / 0.34);
					float ray = vnoise(vec2(an * 7.0 + sh * 5.3, sh * 3.1 + r * 1.4));
					float tongue = exp(-pow(abs(an) * (1.5 + r * 1.5), 2.0)) * smoothstep(1.05, 0.10, r * (1.25 - 0.5 * ray));
					float blaze = exp(-r * r * 26.0) + tongue * 0.75 + ray * ray * exp(-r * 4.6) * 0.8;
					blaze *= min(1.0, g);
					col.rgb += (live_pal[p + 2] * blaze * 0.9 + live_pal[p + 4] * blaze * blaze * 0.55 + live_pal[p + 1] * exp(-r * 3.2) * 0.35 * min(1.0, g)) * shown * sc.z * (1.0 - 0.55 * clamp(col.rgb, 0.0, 1.0));
				}
				continue;
			} else {   // ring: a shockwave running outward
				float u = mod(ts, 3.2) / 1.3, r = length(d * vec2(1.0, 1.0 + 1.2 * sc.w));
				if (u < 1.0) {   // (light: a thin front, a glow behind it, broken here and there)
					float past = r - u * 0.95, br = 0.55 + 0.6 * vnoise(d / max(r, 0.001) * 3.4 + floor(ts / 3.2) * 2.7);
					float w = exp(-past * past * 1500.0) * 0.8 + smoothstep(0.02, -0.01, past) * smoothstep(-0.26, 0.0, past) * 0.34;
					col.rgb += mix(live_pal[p + 2], live_pal[p + 3], 0.45) * w * br * (1.0 - u) * smoothstep(0.0, 0.12, u) * (0.9 - 0.65 * calm) * shown * sc.z * (1.0 - 0.6 * clamp(col.rgb, 0.0, 1.0));
				}
				continue;
			}
			if (k < 0.5 || (k > 3.5 && k < 6.0)) col.rgb += live_pal[p + 2] * exp(-dot(d + vec2(0.0, 0.35), d + vec2(0.0, 0.35)) * 9.0) * 0.28 * g * shown * sc.z;
			add.a *= shown * min(sc.z, 1.0);
			if (k < 0.5) add.rgb = 1.0 - (1.0 - add.rgb) * (1.0 - clamp(col.rgb, 0.0, 1.0) * 0.6);   // (fire is light: what's behind it shows in it)
			col.rgb = mix(col.rgb, add.rgb, add.a);
		}
		// What tumbles through: far ones behind the figures, near ones out over the frame
		if (live_drop.x >= 0.0) {
			for (int L = 0; L < 3; L++) {
				float fl = float(L), z = 0.12 + fl * 0.46, per = (7.5 - fl * 2.4) / live_drop.w * (1.0 - 0.26 * small);
				vec2 g = (q - off * (z - 0.35) / LIVE_ZOOM) * vec2(wh, 1.0) * per - live_drop_dir * t * (0.55 + 0.35 * fl) + vec2(fl * 3.7, fl * 1.9);
				vec2 cell = floor(g);
				float r = hash21(cell + fl * 23.0);
				if (r > live_drop.z * (L == 2 ? 0.35 : 0.85) * (1.0 - 0.45 * small) || (L == 0 && small > 0.7)) continue;
				vec2 f = fract(g) - 0.5 - (vec2(hash21(cell + 4.0), hash21(cell + 9.0)) - 0.5) * 0.34;
				float sz = 0.27 + 0.05 * hash21(cell + 2.0);
				vec2 u = f / sz * 0.5 + 0.5;
				float seen = L == 2 ? near_win * mix(0.0, 1.0, max(win, near_win)) : win * step(hitd, z);
				if (max(abs(f.x), abs(f.y)) > sz || seen <= 0.0) continue;
				if (L > 0 && live_face.z > 0.0) {   // (the whole thing goes as its middle nears the face, not a bite out of it)
					vec2 mid = (q - f / per / vec2(wh, 1.0) - (live_face.xy - LIVE_PAD) / LIVE_ZOOM) * vec2(wh, 1.0) / (live_face.z * vec2(0.62, 0.78) + sz / per);
					seen *= smoothstep(0.85, 1.25, length(mid));
					if (seen <= 0.0) continue;
				}
				float row = hash21(cell + 6.0) < 0.5 ? live_drop.x : live_drop.y;
				float iced = step(16.5, row);   // (ice: the crystal's row, in ice blue)
				row = mix(row, 7.0, iced);
				float fr = floor(mod(t * (7.0 + 6.0 * hash21(cell + 1.0)) * (1.0 - 0.6 * calm) + r * 160.0, 16.0));
				vec4 pc = textureLod(live_props, (vec2(fr, row) + clamp(u, vec2(0.01), vec2(0.99))) / vec2(16.0, 17.0), clamp(log2(px * wh * per / (2.0 * sz) * 128.0) - 0.4, 0.0, 3.0));
				pc.rgb = mix(pc.rgb, mix(vec3(0.03, 0.20, 0.32), vec3(0.80, 1.0, 1.05), smoothstep(0.04, 0.72, dot(pc.rgb, vec3(0.40, 0.42, 0.18)) * 1.5)), iced);
				vec3 amb = art_at(TEXTURE, clamp(q, vec2(0.0), vec2(1.0)), 6.0);   // (in the light of where it is)
				pc.rgb *= mix(vec3(1.0), amb / max(0.25, dot(amb, vec3(0.333))), 0.55) * (L == 0 ? 0.5 : L == 1 ? 0.85 : 1.0);
				col.rgb = mix(col.rgb, pc.rgb, pc.a * seen);
			}
		}
		// What's in the air: embers, ash, rain, bubbles, motes, snow, stars
		if (live_air.x > 0.5) {
			float ak = live_air.x;
			if (ak > 2.5 && ak < 3.5) {   // rain: strokes of the pen, nearer ones longer and quicker
				for (int L = 0; L < 3; L++) {
					float fl = float(L), z = 0.1 + fl * 0.45;
					vec2 g = (q - off * (z - 0.35) / LIVE_ZOOM) * vec2(wh, 1.0);
					g.x += g.y * (0.16 + live_air.z);
					g = g * vec2(34.0 - fl * 9.0, 3.4 - fl * 0.8) * vec2(1.0 - 0.35 * small, 1.0) + vec2(fl * 7.7, -t * (6.5 + fl * 1.8) * (1.0 - 0.4 * calm));
					vec2 cell = floor(g);
					g.y += hash21(vec2(cell.x, fl)) * 7.0;
					cell = floor(g);
					vec2 f = fract(g) - 0.5;
					float on = step(hash21(cell + fl * 11.0), live_air.y * 0.42);
					col.rgb += live_air_col * smoothstep(0.10 + 0.03 * fl, 0.0, abs(f.x)) * smoothstep(0.5, 0.05, abs(f.y)) * on * (0.22 + 0.13 * fl) * (1.0 - 0.65 * calm) * win * step(hitd, z + 0.12);
				}
			} else if (ak > 6.5) {   // stars: the dark far sky twinkles
				float dark = (1.0 - smoothstep(0.12, 0.4, dot(col.rgb, vec3(0.333)))) * (1.0 - smoothstep(0.05, 0.16, hitd));
				vec2 g = (q - off * -0.35 / LIVE_ZOOM) * vec2(wh, 1.0) * 26.0, cell = floor(g);
				float r = hash21(cell);
				vec2 f = fract(g) - 0.5 - (vec2(hash21(cell + 3.0), hash21(cell + 13.0)) - 0.5) * 0.6;
				float tw = pow(0.5 + 0.5 * sin(t * (1.2 + r * 2.0) + r * 60.0), 3.0);
				float star = exp(-abs(f.x) * 40.0) * exp(-abs(f.y) * 9.0) + exp(-abs(f.y) * 40.0) * exp(-abs(f.x) * 9.0) + smoothstep(0.09, 0.0, length(f));
				col.rgb += live_air_col * star * tw * step(1.0 - live_air.y * 0.45, r) * dark * win;
			} else {
				bool rise = ak < 1.5 || (ak > 3.5 && ak < 5.5);
				for (int L = 0; L < 4; L++) {
					float fl = float(L), z = 0.12 + fl * 0.32;
					vec2 mv = rise ? vec2(sin(t * 0.6 + fl) * 0.3 - t * (0.2 + live_air.z), t * (0.8 + 0.35 * fl) * (ak > 4.5 ? 0.25 : 1.0)) : vec2(sin(t * 0.5 + fl * 2.0) * 0.5 - t * live_air.z, -t * (0.45 + 0.2 * fl));
					vec2 g = (q - off * (z - 0.35) / LIVE_ZOOM) * vec2(wh, 1.0) * (11.0 - fl * 2.3) + mv;
					vec2 cell = floor(g);
					float r = hash21(cell + fl * 19.0);
					vec2 f = fract(g) - 0.5 - (vec2(hash21(cell + 4.0), hash21(cell + 8.0)) - 0.5) * 0.6;
					float on = step(1.0 - live_air.y * 0.42, r) * (L == 3 ? near_win : win * step(hitd, z));
					if (on <= 0.0) continue;
					float sz = 0.030 + 0.010 * fl;
					if (ak < 2.5) {   // embers and ash: chips that turn
						float a2 = t * (1.0 + r * 3.0) + r * 30.0;
						f = mat2(vec2(cos(a2), sin(a2)), vec2(-sin(a2), cos(a2))) * f;
						float dd = abs(f.x) * 1.5 + abs(f.y) * 0.8;
						if (ak < 1.5) col.rgb = mix(col.rgb, mix(live_air_col, vec3(1.0, 0.95, 0.8), smoothstep(sz * 0.8, 0.0, dd) * fl * 0.33), smoothstep(sz, sz * 0.5, dd) * (0.55 + (0.45 - 0.35 * calm) * sin(t * 6.0 + r * 60.0)) * on);
						else col.rgb = mix(col.rgb, live_air_col * (0.6 + 0.4 * sin(a2)), smoothstep(sz * 1.2, sz * 0.9, dd) * 0.9 * on);
					} else if (ak < 4.5) {   // bubbles: a ring, and a gleam
						float rr = length(f), br = 0.10 + 0.08 * r;
						col.rgb += live_air_col * (smoothstep(0.022, 0.0, abs(rr - br)) * 0.75 + smoothstep(0.035, 0.0, length(f + br * 0.45)) * 0.9) * (1.0 - 0.6 * calm) * on;
					} else {   // motes, snow
						col.rgb += live_air_col * (ak < 5.5 ? exp(-dot(f, f) * 260.0) * (0.35 + 0.65 * sin(t * 1.5 + r * 40.0) * sin(t * 1.5 + r * 40.0)) : smoothstep(sz * 1.3, sz * 0.7, length(f)) * 0.85) * on;
					}
				}
			}
		}
	}
#endif
	if (art_fx > 0.0 && art_anim < 0.5) {   // (a card with its own animation, art_anim, shows that instead)
		float in_art = smoothstep(art_rect.x, art_rect.x + 0.012, uv.x) * (1.0 - smoothstep(art_rect.z - 0.012, art_rect.z, uv.x))
				* smoothstep(art_rect.y, art_rect.y + 0.01, uv.y) * (1.0 - smoothstep(art_rect.w - 0.01, art_rect.w, uv.y));
		if (in_art > 0.0) {
			float t = TIME + shine_seed * 20.0;
			bool legend = art_fx > 1.5;
			vec2 auv = uv;
			if (legend) {   // the whole scene drifts very slightly, like air moving through it
				vec2 w = vec2(vnoise(uv * 5.0 + vec2(t * 0.3, 0.0)), vnoise(uv * 5.0 + vec2(3.7, t * 0.25))) - 0.5;
				auv += w * 0.005 * in_art;
				col = mix(col, texture(TEXTURE, auv + 0.5), in_art);
			}
			vec3 base = col.rgb;
			float g = glowness(base);
			// Glowing parts nearby, for a halo that spills past their edges
			float halo = 0.0;
			vec3 hc = vec3(0.0);
			for (int i = 0; i < 8; i++) {
				float ang = float(i) * 0.7854;
				vec2 o = vec2(cos(ang), sin(ang) / aspect) * 0.014;
				vec3 sc = texture(TEXTURE, auv + 0.5 + o).rgb;
				float sg = glowness(sc);
				halo += sg;
				hc += sc * sg;
			}
			hc /= max(halo, 0.001);
			halo /= 8.0;
			float flow = vnoise(vec2(uv.x * 10.0, uv.y * 10.0 * aspect) + vec2(0.0, t * 0.9));   // energy rising
			float pulse = 0.5 + 0.5 * sin(t * 2.1 + flow * 6.28318);
			float k = legend ? 1.25 : 0.75;
			vec3 lit = base;
			if (legend) {   // the glow drifts through neighbouring hues
				vec3 rb = 0.5 + 0.5 * cos(6.28318 * (flow * 0.6 + t * 0.07 + vec3(0.0, 0.33, 0.67)));
				lit = mix(base, rb * max(base.r, max(base.g, base.b)), 0.35);
			}
			col.rgb += lit * g * (0.3 * pulse + 0.2 * flow) * k * in_art;
			col.rgb += hc * halo * (0.12 + 0.3 * pulse) * k * in_art;
			if (legend) {   // sparks rising through the art
				for (int L = 0; L < 2; L++) {
					float fl = float(L);
					vec2 q = vec2(uv.x, uv.y * aspect) * (9.0 + fl * 5.0) + vec2(fl * 3.1, t * (0.55 + fl * 0.3));
					vec2 cell = floor(q);
					float r = hash21(cell + fl * 17.0);
					vec2 f = fract(q) - 0.5 - vec2((hash21(cell + 5.0) - 0.5) * 0.6 + 0.12 * sin(t + r * 30.0), 0.0);
					float mote = smoothstep(0.11, 0.0, length(f)) * step(0.72, r) * (0.55 + 0.45 * sin(t * 3.0 + r * 40.0));
					col.rgb += mix(vec3(1.0, 0.85, 0.6), hc + 0.3, 0.5) * mote * 1.1 * in_art;
				}
			}
		}
	}
	if (art_anim > 0.5) {
		float in_art = smoothstep(art_rect.x, art_rect.x + 0.012, uv.x) * (1.0 - smoothstep(art_rect.z - 0.012, art_rect.z, uv.x))
				* smoothstep(art_rect.y, art_rect.y + 0.01, uv.y) * (1.0 - smoothstep(art_rect.w - 0.01, art_rect.w, uv.y));
		if (in_art > 0.0) {
			float t = (TIME * (1.0 - 0.45 * calm) + shine_seed * 20.0) * art_speed;
			vec2 p = vec2(uv.x, uv.y * aspect);   // card widths, centred
			int kind = int(art_anim + 0.5);
			// What moves: the Forge's mask (all / glowing parts / near a colour); the light-only kinds have their own
			// (fire: the flames' colours; neon and energy: the glowing parts) unless keyed to a colour
			float m = 1.0;
			if (art_mask > 1.5) m = 1.0 - smoothstep(art_tol * 0.5, art_tol, distance(col.rgb, art_key.rgb));
			else if (art_mask > 0.5 || kind == 6 || kind == 7) m = glowness(col.rgb);
			else if (kind == 5) m = fireness(col.rgb);
			// The picture itself only ever moves a little (a warp much past this tears it apart)
			vec2 off = vec2(0.0);
			if (kind == 1) {   // water: two drifting noise fields, like light through ripples
				off = (vec2(vnoise(p * 12.0 + vec2(t * 0.4, t * 0.12)), vnoise(p * 12.0 + vec2(3.7, -t * 0.35))) - 0.5) * 0.012;
			} else if (kind == 2) {   // heat: a fine horizontal shimmer rising through the picture
				float h = vnoise(p * 9.0 + vec2(0.0, -t * 0.9));
				off = vec2(sin(p.y * 70.0 + t * 3.0 + h * 6.0) * (0.3 + 0.7 * h) * 0.0035, h * 0.0015);
			} else if (kind == 3) {   // sway: a slow side-to-side wave, like wind through cloth or leaves
				float g = 0.5 + 0.5 * vnoise(p * 4.0 + vec2(t * 0.2, 0.0));
				off = vec2(sin(t * 1.2 + p.y * 6.0) * g * 0.005, cos(t * 0.9 + p.x * 5.0) * g * 0.0018);
			} else if (kind == 4) {   // drift: the scene breathes, as if fog or starlight moved through it
				off = (vec2(vnoise(p * 4.0 + vec2(t * 0.25, 0.0)), vnoise(p * 4.0 + vec2(5.1, t * 0.2))) - 0.5) * 0.008;
			} else if (kind == 5) {   // fire: the flames lick upward a touch
				off = vec2((vnoise(p * vec2(14.0, 6.0) + vec2(0.0, t * 1.6)) - 0.5) * 0.002, -vnoise(p * vec2(10.0, 5.0) + vec2(2.0, t * 2.2)) * 0.003);
			} else if (kind == 9) {   // fog: the scene sways with the smoke, barely
				off = (vec2(vnoise(p * 3.0 + vec2(t * 0.12, 0.0)), vnoise(p * 3.0 + vec2(4.2, t * 0.1))) - 0.5) * 0.004;
			}
			off *= min(art_amp, 2.0) * in_art;
			// Sample inside the art window only: the frame never bleeds into the moving picture
			vec2 suv = clamp(uv + off * m, art_rect.xy + 0.002, art_rect.zw - 0.002);
			if (kind == 12) {   // glitch: now and then the rows tear sideways and the colours split, like a bad signal
				float gk = floor(t * 0.35);
				float burst = step(0.55, hash21(vec2(gk, 3.0))) * step(fract(t * 0.35), 0.06) * (1.0 - calm);
				float row = floor(uv.y * 46.0);
				suv.x += (hash21(vec2(row, floor(t * 24.0))) - 0.5) * 0.03 * burst * min(art_amp, 2.0);
				vec2 split = vec2(0.004 * burst + 0.0008, 0.0) * min(art_amp, 2.0);
				vec4 mid = texture(TEXTURE, clamp(suv, art_rect.xy + 0.002, art_rect.zw - 0.002) + 0.5);
				float rr = texture(TEXTURE, clamp(suv + split, art_rect.xy + 0.002, art_rect.zw - 0.002) + 0.5).r;
				float bb = texture(TEXTURE, clamp(suv - split, art_rect.xy + 0.002, art_rect.zw - 0.002) + 0.5).b;
				col = mix(col, vec4(rr, mid.g, bb, mid.a), in_art);
				col.rgb *= 1.0 - 0.05 * in_art * (0.5 + 0.5 * sin(uv.y * 1400.0 + t * 8.0));   // scanlines
				col.rgb += art_tint.rgb * 0.18 * in_art * smoothstep(0.985, 1.0, sin(uv.y * 9.0 - t * 2.5));   // a band rolling down
			} else {
				col = mix(col, texture(TEXTURE, suv + 0.5), in_art);
			}
			float la = min(art_amp, 2.0) * m * in_art;
			float lum = dot(col.rgb, vec3(0.299, 0.587, 0.114));
			if (kind == 1) {   // caustics dancing on water
				float ca = 1.0 - abs(vnoise(p * 18.0 + vec2(t * 0.5, t * 0.2)) - vnoise(p * 18.0 + vec2(-t * 0.4, 2.3 + t * 0.3)));
				col.rgb += col.rgb * pow(ca, 7.0) * 0.55 * la;
			} else if (kind == 4) {   // a slow swell of light drifting through fog and starlight
				float sw = vnoise(p * 2.2 + vec2(t * 0.18, -t * 0.07));
				col.rgb *= 1.0 + (sw - 0.45) * 0.4 * la;
			} else if (kind == 5) {   // fire: the flames flicker, brightest where the noise rising through them peaks
				float n = vnoise(p * vec2(7.0, 3.5) + vec2(0.0, t * 2.4)) * 0.65 + vnoise(p * vec2(15.0, 8.0) + vec2(1.7, t * 3.6)) * 0.35;
				col.rgb *= 1.0 + (n - 0.45) * 0.55 * la;
				col.rgb += mix(vec3(1.0, 0.55, 0.15), art_tint.rgb, 0.5) * pow(n, 3.0) * 0.35 * la;
			} else if (kind == 6) {   // neon: the lights hum, and now and then one stutters
				vec2 cell = floor(p * 3.0);
				float hum = 0.5 + 0.5 * sin(t * 2.2 + hash21(cell) * 6.28);
				float stutter = step(0.93, hash21(cell + floor(t * 7.0))) * (1.0 - calm);
				col.rgb *= 1.0 + (0.28 * hum - 0.45 * stutter) * la;
				col.rgb += art_tint.rgb * col.rgb * 0.25 * hum * la;
			} else if (kind == 7) {   // energy: bright bands run through the glowing parts
				float wv = sin((p.x * 0.5 + p.y) * 16.0 - t * 3.2 + vnoise(p * 6.0 + vec2(0.0, t * 0.5)) * 5.0);
				float band = smoothstep(0.55, 1.0, wv);
				col.rgb += mix(col.rgb, art_tint.rgb, 0.5) * band * 0.75 * la;
				col.rgb *= 1.0 + 0.12 * sin(t * 1.7) * la;
			} else if (kind == 8) {   // storm: lightning lights the whole scene for a moment, every few seconds
				float k = floor(t / 4.3);
				float lt = fract(t / 4.3) * 4.3;
				float bolt = (exp(-lt * 10.0) + 0.7 * step(0.16, lt) * exp(-(lt - 0.16) * 12.0)) * step(0.3, hash21(vec2(k, 9.0)));
				bolt = mix(bolt, 0.2 + 0.1 * sin(t * 0.9), calm);   // (Photosensitive mode: a far glow, no lightning)
				col.rgb += art_tint.rgb * bolt * (0.12 + lum * 0.8) * min(art_amp, 2.0) * 0.7 * m * in_art;
			} else if (kind == 9) {   // fog: smoke rolls slowly across the picture in its own colour
				float fg = vnoise(p * 2.6 + vec2(t * 0.09, -t * 0.03)) * 0.6 + vnoise(p * 5.5 + vec2(-t * 0.14, t * 0.02)) * 0.4;
				col.rgb = mix(col.rgb, art_tint.rgb * (0.55 + 0.45 * lum), smoothstep(0.42, 0.85, fg) * 0.3 * la);
			} else if (kind == 10) {   // stars: the dark sky twinkles, and light swells slowly through it
				float dark = 1.0 - smoothstep(0.1, 0.3, lum);
				for (int L = 0; L < 2; L++) {
					float fl = float(L);
					vec2 q = p * (34.0 + fl * 22.0) + vec2(fl * 5.3, 0.0);
					vec2 cell = floor(q);
					float r = hash21(cell + fl * 31.0);
					vec2 f = fract(q) - 0.5 - (vec2(hash21(cell + 3.0), hash21(cell + 13.0)) - 0.5) * 0.5;
					float tw = 0.5 + 0.5 * sin(t * (1.3 + r * 2.0) + r * 50.0);
					col.rgb += art_tint.rgb * smoothstep(0.12, 0.0, length(f)) * step(0.8, r) * tw * tw * dark * la;
				}
				col.rgb *= 1.0 + (vnoise(p * 1.8 + vec2(t * 0.1, 0.0)) - 0.45) * 0.2 * la;
			} else if (kind == 11) {   // wisps: pale ribbons of spirit rise and curl through the picture
				float w = vnoise(vec2(p.x * 11.0 + sin(p.y * 6.0 + t * 0.8) * 0.5, p.y * 3.5 + t * 0.45));
				float rib = smoothstep(0.66, 0.72, w) * (1.0 - smoothstep(0.72, 0.8, w));
				rib *= smoothstep(0.45, 0.75, vnoise(p * 2.0 + vec2(0.0, t * 0.15)));   // (in patches, not everywhere)
				col.rgb += art_tint.rgb * rib * 0.4 * la;
				col.rgb *= 1.0 + 0.1 * sin(t * 1.1) * la;
			}
			if (art_sparks > 0.0 && calm < 0.5) {   // glints twinkling over the moving parts
				float dens = 0.95 - art_sparks * 0.35;
				for (int L = 0; L < 2; L++) {
					float fl = float(L);
					vec2 q = p * (11.0 + fl * 6.0) + vec2(fl * 2.3, 0.0);
					vec2 cell = floor(q);
					float r = hash21(cell + fl * 23.0);
					vec2 f = fract(q) - 0.5 - (vec2(hash21(cell + 7.0), hash21(cell + 11.0)) - 0.5) * 0.6;
					float tw = 0.5 + 0.5 * sin(t * (1.6 + fl * 0.7) + r * 40.0);
					float glint = smoothstep(0.09, 0.0, length(f)) * step(dens, r) * tw * tw;
					col.rgb += art_spark.rgb * glint * m * in_art * 0.9;
				}
			}
			// Particles over the whole picture: 1 embers rising, 2 ash and 3 snow falling, 4 rain, 5 bubbles, 6 motes floating
			int pk = int(art_parts + 0.5);
			if (pk > 0 && art_parts_amt > 0.0) {
				float dens = 0.93 - art_parts_amt * 0.25;
				for (int L = 0; L < 2; L++) {
					float fl = float(L);
					float add = 0.0;
					if (pk == 4) {   // rain: thin slanted streaks
						vec2 q = vec2((p.x + p.y * 0.12) * (46.0 + fl * 24.0), p.y * (3.0 + fl) - t * (2.6 + fl * 0.8));
						vec2 cell = floor(q);
						float r = hash21(cell + fl * 41.0);
						vec2 f = fract(q);
						add = (1.0 - smoothstep(0.0, 0.11, abs(f.x - 0.5 - (r - 0.5) * 0.5))) * smoothstep(0.0, 0.25, f.y) * (1.0 - smoothstep(0.25, 0.7, f.y))
								* step(dens - 0.06, r) * (0.24 + 0.2 * fl);
					} else {
						float sc = (pk == 6 ? 9.0 : 14.0) + fl * 8.0;
						float vy = pk == 1 ? -0.5 : pk == 5 ? -0.35 : pk == 6 ? -0.06 : pk == 2 ? 0.22 : 0.3;
						vec2 q = p * sc + vec2(fl * 4.1 + sin(t * 0.7 + p.y * 3.0 + fl) * (pk == 6 ? 0.6 : 0.35), -t * vy * sc * 0.25);
						vec2 cell = floor(q);
						float r = hash21(cell + fl * 19.0);
						vec2 f = fract(q) - 0.5 - (vec2(hash21(cell + 5.0), hash21(cell + 9.0)) - 0.5) * 0.6;
						float d = length(f * vec2(1.0, pk == 1 ? 0.7 : 1.0));
						float sz = pk == 5 ? 0.16 : pk == 3 ? 0.11 : pk == 2 ? 0.08 : 0.07;
						float shape = pk == 5 ? smoothstep(sz, sz * 0.75, d) * smoothstep(sz * 0.45, sz * 0.75, d) + smoothstep(sz * 0.3, 0.0, length(f + sz * 0.35)) * 0.6
								: smoothstep(sz, 0.0, d);
						float tw = pk == 1 || pk == 6 ? 0.45 + 0.55 * sin(t * (2.0 + r * 3.0) + r * 30.0) : 1.0;
						add = shape * step(dens, r) * tw * (pk == 2 ? 0.5 : 0.85);
					}
					col.rgb += art_parts_col.rgb * add * in_art * (pk == 1 || pk == 6 ? 1.2 : 1.0);
				}
			}
		}
	}

	if (galaxy > 0.0) {
		// Turn the swirl around the crest. The crest (a disc plus a cross of spikes) and the frame are
		// masked by shape on both ends: they stay put, and the turning swirl never drags copies of them
		vec2 p = vec2(uv.x, uv.y * aspect);   // card widths, centred
		float ang = -galaxy_angle;
		// The swirl is painted as a tall oval, like the card, so it turns along that oval (in texture
		// space): it rolls onto itself instead of being squashed sideways as it goes round
		vec2 te = mat2(vec2(cos(ang), sin(ang)), vec2(-sin(ang), cos(ang))) * uv;
		vec4 spun = texture(TEXTURE, te + 0.5);
		vec2 q = vec2(te.x, te.y * aspect);
		// ...and towards the edges it hands back to the still art, so the turning part flows into it
		float re = length(uv) * 2.0;   // 0 at the centre, 1 at the middle of each edge
		float settle = 1.0 - smoothstep(0.6, 0.98, re);
		float w = (1.0 - crest(p)) * (1.0 - crest(q)) * (1.0 - frame_mask(p, aspect)) * (1.0 - frame_mask(q, aspect)) * settle;
		col.rgb = mix(col.rgb, spun.rgb * (1.0 + 0.35 * galaxy_glow), w * galaxy);
		float rr = length(p);
		// The crest breathes
		col.rgb += vec3(0.55, 0.4, 1.0) * galaxy * (0.05 + 0.07 * (0.5 + 0.5 * sin(TIME * 1.6))) * (1.0 + 3.0 * galaxy_glow) * exp(-rr * rr * 60.0);
	}

	if (radar > 0.0) {
		vec2 p = vec2(uv.x, uv.y * aspect);
		vec2 pc = vec2(0.0, radar_center_y * aspect);
		vec2 q = p - pc;
		float r = length(q);
		float inside_r = 1.0 - smoothstep(radar_radius - 0.01, radar_radius + 0.004, r);
		float behind = mod(galaxy_angle - atan(q.y, q.x), 6.28318);   // 0 at the beam, growing behind it
		vec3 lime = vec3(0.66, 1.0, 0.25);
		col.rgb += lime * radar * inside_r * (exp(-behind * 2.4) * (0.2 + 0.22 * galaxy_glow) + smoothstep(0.035, 0.0, behind) * 0.4);
		for (int i = 0; i < 6; i++) {   // blips the beam lights up
			float fi = float(i);
			float ba = fi * 2.39 + 0.6;
			vec2 bp = pc + vec2(cos(ba), sin(ba)) * (0.07 + 0.042 * fi);
			float bb = mod(galaxy_angle - ba, 6.28318);
			col.rgb += lime * radar * exp(-bb * 2.6) * smoothstep(0.013, 0.0, length(p - bp)) * 0.95;
		}
		col.rgb += lime * radar * (0.06 + 0.06 * galaxy_glow) * (0.5 + 0.5 * sin(TIME * 2.2)) * smoothstep(0.006, 0.0, abs(r - radar_radius));
	}

#ifndef LIVE
	if (roulette > 0.0) {
		// The wheel band turns around its centre (in card widths, so it stays round); the chips on it and
		// the crest don't (the layer's alpha, read where the pixel is)
		vec2 d = (uv - roulette_center) * vec2(1.0, aspect);
		float ang = galaxy_angle;
		vec2 rd = mat2(vec2(cos(ang), sin(ang)), vec2(-sin(ang), cos(ang))) * d;
		vec3 wheel = texture(roulette_tex, roulette_center + rd / vec2(1.0, aspect) + 0.5).rgb;
		float w = texture(roulette_tex, uv + 0.5).a * roulette;
		col.rgb = mix(col.rgb, wheel * (1.0 + 0.3 * galaxy_glow), w);
		// The ball runs round the track the other way, faster
		float ba = -galaxy_angle * 2.7 + 1.3;
		vec2 bp = vec2(cos(ba), sin(ba)) * 0.318;
		float ball = smoothstep(0.016, 0.009, length(d - bp));
		float glint = smoothstep(0.006, 0.0, length(d - bp - vec2(-0.004, -0.004)));
		col.rgb = mix(col.rgb, vec3(0.95, 0.92, 0.85) + 0.3 * glint, ball * w);
		// Lights round the rim chase the turn, brighter while hovered
		float r = length(d);
		float rim = smoothstep(0.012, 0.0, abs(r - 0.37)) * (0.5 + 0.5 * sin(atan(d.y, d.x) * 18.0 - galaxy_angle * 9.0));
		col.rgb += vec3(1.0, 0.75, 0.3) * rim * w * (0.12 + 0.25 * galaxy_glow);
	}
#endif

	if (hellfire > 0.0) {
		vec2 p = vec2(uv.x, uv.y * aspect);
		// The red cracks throb, unevenly
		float red = clamp((col.r - max(col.g, col.b)) * 3.0, 0.0, 1.0);
		float throb = 0.5 + 0.5 * sin(TIME * 2.2 + vnoise(p * 6.0) * 5.0);
		col.rgb += vec3(1.0, 0.15, 0.22) * red * throb * 0.6 * hellfire * (1.0 + 0.8 * galaxy_glow);
		// Violet mist rising, thinner over the skull
		float mist = vnoise(vec2(p.x * 5.0, p.y * 4.0 + TIME * 0.35)) * vnoise(vec2(p.x * 3.0 + 1.7, p.y * 2.5 + TIME * 0.22));
		float away = smoothstep(0.12, 0.42, length(p - vec2(0.0, hell_eyes.y * aspect)));
		col.rgb += vec3(0.55, 0.25, 0.95) * mist * (0.4 + 0.3 * galaxy_glow) * away * hellfire;
		// The skull's eyes glow
		for (int i = 0; i < 2; i++) {
			vec2 e = vec2((i == 0 ? -1.0 : 1.0) * hell_eyes.x, hell_eyes.y * aspect);
			float g = exp(-pow(length(p - e) / 0.03, 2.0));
			col.rgb += vec3(0.85, 0.45, 1.0) * g * (0.55 + 0.45 * sin(TIME * 3.0 + float(i) * 0.7)) * hellfire * (1.0 + 1.2 * galaxy_glow);
		}
	}

	if (embers > 0.0) {
		vec2 p = vec2(uv.x, uv.y * aspect);
		// The Molotov's flame burns: inside it the art is redrawn rippling upward like real fire (most at
		// the tips, none at the rag), and its hot colours flare and settle
		vec2 fd = (uv - molotov_flame.xy) / molotov_flame.zw;
		float fm = smoothstep(1.0, 0.55, length(fd)) * embers;
		if (fm > 0.0) {
			float rise = clamp(0.5 - fd.y * 0.5, 0.0, 1.0);   // 0 at the bottom of the flame, 1 at the top
			vec2 fq = vec2(uv.x * 22.0, uv.y * 14.0 + TIME * 2.4);
			vec2 off = vec2(vnoise(fq) - 0.5, (vnoise(fq + vec2(5.2, 1.3)) - 0.5) * 0.6) * 0.022 * rise * fm;
			off.y += 0.006 * rise * fm * (0.5 + 0.5 * sin(TIME * 3.1 + uv.x * 30.0));   // (tongues licking up)
			col = mix(col, texture(TEXTURE, uv + 0.5 + off), fm);
			float hot = clamp((col.r - col.b) * 1.6 - 0.35, 0.0, 1.0) * smoothstep(0.35, 0.8, col.r);
			float flick = 0.5 + 0.5 * sin(TIME * 5.0 + vnoise(vec2(TIME * 2.0, uv.y * 18.0)) * 6.0);
			col.rgb += vec3(1.0, 0.6, 0.2) * hot * flick * 0.28 * fm * (1.0 + 0.6 * galaxy_glow);
		}
		// The fire in the art (its hot orange and yellow) swells and settles, unevenly
		float fire = clamp((col.r - col.b) * 1.6 - 0.35, 0.0, 1.0) * smoothstep(0.35, 0.8, col.r);
		float breathe = 0.5 + 0.5 * sin(TIME * 1.7 + vnoise(p * 5.0 + vec2(0.0, TIME * 0.4)) * 4.0);
		col.rgb += vec3(1.0, 0.45, 0.1) * fire * breathe * 0.35 * embers * (1.0 + 0.8 * galaxy_glow);
		// Sparks drifting up: one to a cell of a grid that rises, two layers (near: bigger and faster)
		for (int l = 0; l < 2; l++) {
			float sc = l == 0 ? 9.0 : 15.0;
			vec2 q = p * sc + vec2(0.0, TIME * (l == 0 ? 0.8 : 0.9));
			vec2 cell = floor(q);
			float rnd = fract(sin(dot(cell, vec2(12.9898, 78.233)) + float(l) * 7.1) * 43758.5453);
			vec2 c = vec2(0.5 + 0.3 * sin(TIME * 1.3 + rnd * 20.0 + q.y * 0.7), 0.5 + 0.35 * (fract(rnd * 7.3) - 0.5));
			float spark = smoothstep(l == 0 ? 0.09 : 0.07, 0.0, length(fract(q) - c)) * step(0.72, rnd);
			float glow = 0.5 + 0.5 * sin(TIME * 0.9 + rnd * 30.0);
			col.rgb += vec3(1.0, 0.55, 0.15) * spark * glow * embers * (0.55 + 0.4 * galaxy_glow);
		}
	}

	if (streetlight > 0.0) {
		vec2 p = vec2(uv.x, uv.y * aspect);
		float inner = (1.0 - smoothstep(0.44, 0.452, abs(uv.x))) * (1.0 - smoothstep(0.456, 0.466, abs(uv.y)));   // (inside the steel border)
		// The light over the logo hums: its warm pool swells and settles, slowly and a little unevenly
		vec2 lc = vec2(0.0, street_light_y * aspect);
		float pool = exp(-pow(length((p - lc) * vec2(1.0, 0.8)) / 0.42, 2.0));
		float hum = 0.5 + 0.5 * sin(TIME * 1.3 + 1.5 * vnoise(vec2(TIME * 0.6, 0.0)));
		col.rgb += vec3(1.0, 0.62, 0.3) * pool * (0.05 + 0.07 * hum) * (1.0 + 1.5 * galaxy_glow) * inner * streetlight;
		// Rain: thin slanted streaks, one to a cell of a falling grid, two layers (near: longer and faster),
		// brightest where they pass through the light
		for (int l = 0; l < 2; l++) {
			vec2 q = vec2(p.x + p.y * 0.18, p.y) * (l == 0 ? vec2(34.0, 2.6) : vec2(56.0, 4.2));
			q.y -= TIME * (l == 0 ? 3.0 : 2.4);
			vec2 cell = floor(q);
			float rnd = hash21(cell + float(l) * 31.0);
			vec2 f = fract(q);
			float o = fract(rnd * 7.13) * 0.5;
			float streak = smoothstep(0.07, 0.0, abs(f.x - 0.5 - (fract(rnd * 3.7) - 0.5) * 0.6))
					* smoothstep(o, o + 0.08, f.y) * (1.0 - smoothstep(o + (l == 0 ? 0.32 : 0.22), o + (l == 0 ? 0.42 : 0.3), f.y)) * step(0.55, rnd);
			col.rgb += vec3(0.8, 0.86, 1.0) * streak * (0.07 + 0.32 * pool) * (l == 0 ? 1.0 : 0.6) * (1.0 + 0.6 * galaxy_glow) * inner * streetlight;
		}
		// The logo (its white and red letters) catches the light: a glint slides across it every few
		// seconds (not in Photosensitive mode), and the red glows with the hum
		float lum = dot(col.rgb, vec3(0.299, 0.587, 0.114));
		float red = clamp((col.r - max(col.g, col.b)) * 2.5 - 0.4, 0.0, 1.0);
		float letters = max(smoothstep(0.6, 0.85, lum), red) * (1.0 - smoothstep(0.36, 0.4, abs(uv.x))) * (1.0 - smoothstep(0.13, 0.15, abs(uv.y - street_light_y)));
		float sweep = fract(TIME * 0.16 + 0.3) / 0.35;   // (crosses in the first third of each turn)
		float d = uv.x + (uv.y - street_light_y) * 0.6 - mix(-0.55, 0.55, sweep);
		col.rgb += vec3(1.0, 0.95, 0.85) * exp(-d * d * 320.0) * step(sweep, 1.0) * letters * (0.45 + 0.3 * galaxy_glow) * (1.0 - calm) * streetlight;
		col.rgb += vec3(1.0, 0.2, 0.15) * red * letters * (0.08 + 0.1 * hum) * (1.0 + galaxy_glow) * streetlight;
		// Drops ripple the wet ground at the bottom: rings spreading, seen at an angle (flattened)
		vec2 rq = vec2(p.x, p.y * 2.6) * 6.0;
		vec2 rc = floor(rq);
		float rr = hash21(rc + 3.3);
		float age = fract(TIME * 0.45 + rr * 7.0);
		float rdist = length(fract(rq) - 0.5 - (vec2(hash21(rc + 1.1), hash21(rc + 2.2)) - 0.5) * 0.4);
		float ring = smoothstep(0.035, 0.0, abs(rdist - age * 0.42)) * (1.0 - age) * step(0.6, rr);
		col.rgb += vec3(1.0, 0.78, 0.55) * ring * smoothstep(0.14, 0.32, uv.y) * inner * 0.2 * (1.0 + galaxy_glow) * streetlight;
	}

	if (tide > 0.0) {
		vec2 p = vec2(uv.x, uv.y * aspect);
		vec2 ec = vec2(0.0, tide_center_y * aspect);
		float r = length(p - ec);
		float inner = (1.0 - smoothstep(0.44, 0.452, abs(uv.x))) * (1.0 - smoothstep(0.458, 0.468, abs(uv.y)));   // (inside the brass border)
		// The emblem is brass and bone (warm); the sea is teal and navy (cool)
		float warm = smoothstep(0.02, 0.12, col.r - col.b);
		// The sea swells: the art redrawn through waves that roll across the card, each rising and
		// falling as it passes, over a slow drifting chop (none on the emblem or the border)
		float calm_edge = (1.0 - smoothstep(0.40, 0.44, abs(uv.x))) * (1.0 - smoothstep(0.42, 0.458, abs(uv.y)));   // (fades out at the border)
		float open_sea = smoothstep(0.33, 0.40, r);   // (and round the wheel)
		vec2 sq = vec2(p.x * 3.0, p.y * 5.0);
		vec2 off = vec2(vnoise(sq + vec2(TIME * 0.35, 0.0)) - 0.5, vnoise(sq + vec2(3.7, TIME * 0.25)) - 0.5) * vec2(0.018, 0.010);
		float roll = TIME * 1.1 - p.x * 11.0 + p.y * 3.0;
		off.y += 0.008 * sin(roll) + 0.004 * sin(roll * 1.9 + 1.3 - p.y * 7.0);
		off.x += 0.010 * cos(roll * 0.8 + p.y * 5.0);
		off *= calm_edge * open_sea;
		vec4 rolled = texture(TEXTURE, uv + 0.5 + off);
		float sea = (1.0 - warm) * (1.0 - smoothstep(0.02, 0.12, rolled.r - rolled.b)) * inner;
		col.rgb = mix(col.rgb, rolled.rgb, sea * tide);
		// Light slides along the crests (the brighter teal), in long slow bands
		float crest = smoothstep(0.18, 0.45, col.g) * (1.0 - warm);
		float band = 0.5 + 0.5 * sin(p.x * 7.0 - p.y * 2.0 - TIME * 0.9 + vnoise(p * 4.0 + TIME * 0.2) * 4.0);
		col.rgb += vec3(0.45, 1.0, 0.9) * crest * band * band * 0.26 * inner * (1.0 + 0.8 * galaxy_glow) * tide;
		// ...and foam glints on the swell as each wave peaks
		float peak = smoothstep(0.75, 1.0, sin(roll)) * smoothstep(0.12, 0.35, col.g);
		col.rgb += vec3(0.6, 1.0, 0.95) * peak * 0.12 * calm_edge * open_sea * (1.0 - warm) * tide;
		// The emblem's teal glow breathes: the halo round the wheel swells and settles
		float halo = exp(-pow((r - 0.30) / 0.09, 2.0)) * (1.0 - warm);
		float breathe = 0.5 + 0.5 * sin(TIME * 1.2);
		col.rgb += vec3(0.25, 0.95, 0.85) * halo * (0.05 + 0.07 * breathe) * (1.0 + 2.0 * galaxy_glow) * tide;
		// A glint runs over the brass every few seconds (not in Photosensitive mode)
		float sweep = fract(TIME * 0.14 + 0.5) / 0.35;   // (crosses in the first third of each turn)
		float d = uv.x + (uv.y - tide_center_y) * 0.7 - mix(-0.5, 0.5, sweep);
		float brass = warm * (1.0 - smoothstep(0.44, 0.47, r));
		col.rgb += vec3(1.0, 0.9, 0.65) * exp(-d * d * 180.0) * step(sweep, 1.0) * brass * (0.7 + 0.3 * galaxy_glow) * (1.0 - calm) * tide;
	}

	vec2 cp = vec2(cuv.x, cuv.y * aspect);
	float cpx = max(length(cdx), 1e-5);
	if (cover > 0.5) {
		vec2 lean = clamp(vec2(-y_rot, x_rot) / 18.0, vec2(-1.5), vec2(1.5));
		vec2 rim = smoothstep(vec2(0.0), vec2(max(0.0008, cpx)), min(cuv - LIVE_WIN.xy, LIVE_WIN.zw - cuv));
		float win = rim.x * rim.y;
		if (win < 1.0) col.rgb = mix(cover_frame(col.rgb, cp, lean), col.rgb, win);
		if (win > 0.0) col.rgb = mix(col.rgb, covered(TEXTURE, col.rgb, pic_at, cp, cpx, lean), win);
	}
	// A soft diagonal band of light that slides across as the card tilts
	float band = uv.x * 0.8 + uv.y * 0.55 + y_rot / 40.0 - x_rot / 55.0;
	float sheen = exp(-band * band * 14.0);
	col.rgb += sheen * glare * 0.32;
	if (foil > 0.0) {
		float h = fract(band * 1.3 + uv.y * 0.4 + TIME * 0.04);
		vec3 rainbow = 0.5 + 0.5 * cos(6.28318 * (h + vec3(0.0, 0.33, 0.67)));
		float lum = dot(col.rgb, vec3(0.299, 0.587, 0.114));
		col.rgb += rainbow * foil * (cover > 1.5 && cover < 3.5 ? 0.35 : 1.0) * (0.04 + 0.2 * sheen + 0.22 * glare) * (0.3 + lum);     // (less of it on paper)
	}
	if (holo > 0.0) {
		// Rainbow bands that slide as the card tilts, plus scattered glints that twinkle
		float h2 = fract(uv.x * 0.9 - uv.y * 0.6 + y_rot / 30.0 + x_rot / 40.0 + TIME * 0.12);
		vec3 rb = 0.5 + 0.5 * cos(6.28318 * (h2 + vec3(0.0, 0.33, 0.67)));
		float lum2 = dot(col.rgb, vec3(0.299, 0.587, 0.114));
		col.rgb += rb * holo * (0.12 + 0.22 * lum2);
		vec2 cell = floor((uv + 0.5) * vec2(16.0, 23.0));
		float rnd = fract(sin(dot(cell, vec2(12.9898, 78.233))) * 43758.5453);
		float tw = pow(max(0.0, sin(TIME * 2.6 + rnd * 40.0)), 22.0);
		vec2 gq = fract((uv + 0.5) * vec2(16.0, 23.0)) * 2.0 - 1.0;   // (a four-pointed star in the middle of its cell, gone before the cell's edge)
		gq *= 1.0 + 0.8 * fract(rnd * 17.0);
		float star = exp(-dot(gq, gq) * 22.0) + 0.7 * exp(-abs(gq.x) * 16.0 - abs(gq.y) * 3.2) + 0.7 * exp(-abs(gq.y) * 16.0 - abs(gq.x) * 3.2);
		col.rgb += vec3(1.0, 0.97, 0.9) * tw * step(0.72, rnd) * star * smoothstep(1.0, 0.45, length(gq)) * holo * 1.1 * (1.0 - calm);
	}
	if (veteran >= 1.0) {
		float t = TIME * (1.0 - calm) + shine_seed * 20.0;
		vec2 lean = clamp(vec2(-y_rot, x_rot) / 18.0, vec2(-1.5), vec2(1.5));      // (the light stays where it is as the card tilts)
		vec3 hl = normalize(vec3(-0.40 + lean.x + 0.22 * sin(t * 0.45), 0.62 + lean.y + 0.10 * cos(t * 0.31), 1.0));
		float pulse = 0.5 + 0.5 * sin(t * 2.1);
		float card_a = col.a * inside;
		// The metalwork, round the edge and out past it
		vec2 mu = vec2(cuv.x, cuv.y * aspect) / VET_SPAN + 0.5;
		vec2 mdx = vec2(cdx.x, cdx.y * aspect) / VET_SPAN * 0.75, mdy = vec2(cdy.x, cdy.y * aspect) / VET_SPAN * 0.75;
		if (min(min(mu.x, 1.0 - mu.x), min(mu.y, 1.0 - mu.y)) > 0.002 + 1.4 * length(mdx)) {        // (not up to its edge: the sheet's other half is there)
			vec4 m = textureGrad(vet_sheet, vec2(mu.x * 0.66667, mu.y), mdx * vec2(0.66667, 1.0), mdy * vec2(0.66667, 1.0));
			vec3 f = textureGrad(vet_sheet, vec2(0.66667 + clamp(mu.x, 0.004, 0.996) * 0.33333, mu.y * 0.5), mdx * vec2(0.33333, 0.5), mdy * vec2(0.33333, 0.5)).rgb;
			if (vet_in < 1.0) {        // being forged: from the foot up, white hot where it's just come
				float up = 1.0 - mu.y + (vnoise(mu * vec2(22.0, 30.0)) - 0.5) * 0.05;
				float edge = vet_in * 1.5;
				float heat = exp(-max(edge - up, 0.0) * 7.0) * smoothstep(1.5, 1.2, edge);
				m.a *= smoothstep(0.0, 0.012, edge - up);
				m.rgb = mix(m.rgb, mix(vec3(1.0, 0.30, 0.05), vec3(1.0, 0.95, 0.75), heat * heat), clamp(heat * 1.4, 0.0, 1.0));
			}
			if (m.a > 0.003) {
				vec3 n = vec3(f.rg * 2.0 - 1.0, 0.0);
				n.z = sqrt(max(0.02, 1.0 - dot(n.xy, n.xy)));
				float sp = pow(max(dot(n, hl), 0.0), 26.0) * (1.0 - smoothstep(0.985, 1.0, n.z) * 0.6);
				vec3 tone = veteran >= 3.0 ? vec3(1.0, 0.86, 0.52) : (veteran >= 2.0 ? vec3(0.88, 0.94, 1.0) : vec3(1.0, 0.72, 0.48));
				m.rgb += tone * sp * 0.5 * (1.0 - 0.5 * dot(m.rgb, vec3(0.333)));
				if (veteran >= 2.0) {      // a gleam that runs over it now and then
					float gl = cuv.x * 0.7 + cuv.y * 0.6 - mix(-1.6, 1.6, fract(t / 6.0 + 0.3));
					m.rgb += tone * m.rgb * exp(-gl * gl * 90.0) * 0.6 * (1.0 - calm);
				}
				m.rgb += vet_glow.rgb * f.b * (0.10 + 0.20 * pulse) * (0.4 + 0.3 * veteran);
				if (scene_light.a > 0.0) m.rgb += scene_light.rgb * max(dot(n.xy, vec2(scene_dir.x, -scene_dir.y)), 0.0) * 0.35 * scene_light.a * m.rgb * 2.0;
				if (burst_light.a > 0.0) m.rgb += burst_light.rgb * burst_light.a * max(dot(n, normalize(vec3(burst_dir.x, -burst_dir.y, 0.35))), 0.0) * 0.8 * m.rgb;
				m.a *= step(0.0, lam);
				float sum = m.a + card_a * (1.0 - m.a);
				col.rgb = (m.rgb * m.a + col.rgb * card_a * (1.0 - m.a)) / max(sum, 0.001);
				card_a = sum;
			}
		}
		col.a = card_a;
		inside = 1.0;
	}
	if (hurt_n > 0) {
		// A leader the worse for wear: its colour going, soot round the edges, and every blow that told
		float e = min(0.5 - abs(cuv.x), (0.5 - abs(cuv.y)) * aspect);
		float soot = smoothstep(0.16, 0.0, e - 0.05 * vnoise(cp * 9.0) - 0.03 * vnoise(cp * 31.0)) * hurt;
		col.rgb = mix(col.rgb, vec3(dot(col.rgb, LUM)) * vec3(1.02, 0.93, 0.90), 0.38 * hurt) * (1.0 - 0.62 * soot);
		vec3 hl = normalize(vec3(-0.40 + clamp(-y_rot / 18.0, -1.5, 1.5), 0.62 + clamp(x_rot / 18.0, -1.5, 1.5), 1.0));
		if (cp.y > -0.548) for (int i = 0; i < hurt_n; i++) col.rgb = wounded(col.rgb, hurt_at[i], cp, cpx, hl, i == hurt_n - 1 ? hurt_new : 0.0);     // (never over its name)
	}
	if (shine > 0.0 && calm < 0.5) {
		// A glint crosses the card in the first ~2 s of every 6.5 s, then rests
		float t = fract(TIME / 6.5 + shine_seed);
		float pos = mix(-1.4, 1.4, smoothstep(0.0, 0.32, t));
		float d = uv.x * 0.75 + uv.y * 0.45 - pos;
		float lum3 = dot(col.rgb, vec3(0.299, 0.587, 0.114));
		col.rgb += vec3(1.0, 0.95, 0.85) * exp(-d * d * 60.0) * shine * (0.26 + 0.42 * lum3) * (1.0 - smoothstep(0.3, 0.34, t));
	}
	if (sparkle > 0.0) {
		vec2 cell2 = floor((uv + 0.5) * vec2(11.0, 16.0));
		float rnd2 = fract(sin(dot(cell2, vec2(41.31, 17.77)) + shine_seed * 9.0) * 24634.6345);
		float tw2 = pow(max(0.0, sin(TIME * 1.7 + rnd2 * 50.0)), 30.0);
		vec2 inc = fract((uv + 0.5) * vec2(11.0, 16.0)) - 0.5;
		col.rgb += vec3(1.0, 0.93, 0.7) * tw2 * step(0.86, rnd2) * sparkle * 0.6 * smoothstep(0.3, 0.0, length(inc));
	}
	if (smoulder > 0.0) {
		float e = min(0.5 - abs(uv.x), (0.5 - abs(uv.y)) * aspect);   // how far in from the nearest edge
		float n = vnoise(vec2(uv.x * 26.0, uv.y * 26.0 * aspect) + vec2(0.0, -TIME * 0.7));
		float n2 = vnoise(vec2(uv.x * 64.0, uv.y * 64.0 * aspect) + vec2(TIME * 0.3, -TIME * 1.3));
		float reach = 0.03 + 0.035 * n;   // a ragged burnt rim
		float burnt = 1.0 - smoothstep(reach * 0.5, reach, e);
		col.rgb *= 1.0 - burnt * 0.6 * smoulder;   // charred
		float line = 1.0 - smoothstep(0.0, reach * 0.45, abs(e - reach * 0.6));
		float ember = line * smoothstep(0.42, 0.78, n2) * (0.55 + 0.45 * sin(TIME * 4.0 + n * 14.0));
		col.rgb += vec3(1.0, 0.42, 0.1) * ember * 1.5 * smoulder * (calm > 0.5 ? 0.5 : 1.0);
	}
	if (scene_light.a > 0.0) {
		vec2 dir = normalize(scene_dir + vec2(1e-4));
		float side = dot(uv, dir) * 2.0;   // -1 the far edge, 1 the edge facing the light
		float facing = clamp(1.0 + dot(r[2].xy, dir) * 2.5, 0.5, 1.8);   // tilted toward it: more
		float key = smoothstep(-0.7, 1.0, side) * facing;
		float rim = pow(clamp(side, 0.0, 1.0), 7.0);
		col.rgb *= mix(vec3(1.0), 0.7 + scene_light.rgb * 0.45, scene_light.a * 0.6);   // the arena's colour over it
		col.rgb += scene_light.rgb * (key * 0.24 + rim * 0.5) * scene_light.a;
	}
	if (burst_light.a > 0.0) {
		float bl = length(burst_dir);
		float near_side = bl > 0.01 ? smoothstep(-0.9, 1.0, dot(uv, burst_dir / bl) * 2.0) : 1.0;
		col.rgb += burst_light.rgb * burst_light.a * (0.1 + 0.4 * near_side);
	}
	col.rgb = mix(col.rgb, vec3(1.0), flash);
	if (reveal < 1.0) {
		// a ragged line of embers climbs the card; below it the card is there, above it not yet
		float h = 0.5 - uv.y / aspect;
		float edge = reveal * 1.25 - 0.12 + (vnoise(vec2(uv.x * 11.0, TIME * 2.0)) - 0.5) * 0.1 + (vnoise(uv * 26.0) - 0.5) * 0.05;
		float d = edge - h;
		float band = 1.0 - smoothstep(0.0, 0.07, d);
		col.rgb = col.rgb * smoothstep(-0.02, 0.09, d) + reveal_color.rgb * band * 2.2 * step(0.0, d);
		col.a *= smoothstep(0.0, 0.012, d);
	}
	col.a *= inside;
	COLOR = col * vcol;
}
