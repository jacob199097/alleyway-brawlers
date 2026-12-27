shader_type canvas_item;
// The pack opening's stage (scripts/ui/pack_opening.gd), on a full-screen rect: a dark room lit from
// the centre in the clan's colour, with drifting haze, a pool of light on the floor, slow god rays
// (stronger as the pack tears open and for rare cards) and an edge glow that pulses before a big reveal.
// The room's a picture (assets/bg_pack.jpg, tools/blender/render_rooms.py), filmed by a plain white light hanging where the
// pack does: here that light has the pack's colour, then the cards', as strong as they shine. A second picture is the same room by its own
// lamps (bg_pack_lamp.jpg): they're turned down when something's about to happen, and swing when something lands on the table.

uniform vec4 glow_color : source_color = vec4(0.6, 0.35, 1.0, 1.0);
uniform vec4 ray_color : source_color = vec4(1.0, 0.85, 0.45, 1.0);
uniform float glow = 0.6;
uniform float rays = 0.0;
uniform float pulse = 0.0;
uniform vec2 center = vec2(0.5, 0.45);
uniform float aspect = 1.7777778;
uniform sampler2D room : filter_linear_mipmap, repeat_disable;
uniform float furnished = 0.0;   // 1: there is a room
uniform vec2 lean = vec2(0.0);   // the mouse
uniform sampler2D room_lamp : filter_linear_mipmap, repeat_disable;
uniform float lamp = 0.0;        // how far up its own lamps are
uniform float swing = 0.0;       // which way they hang just now (-1 to 1)
// The stockroom's cat (tools/blender/clips.py STAY "pack"), every frame of it cut out: where this one goes in the picture (x, y, wide, high, of 1), and where it is on the sheet
uniform sampler2D cat : filter_linear, repeat_disable;
uniform vec4 cat_at = vec4(0.0);
uniform vec4 cat_from = vec4(0.0);

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	vec2 p = (UV - center) * vec2(aspect, 1.0);
	float r = length(p);
	float a = atan(p.y, p.x);
	vec3 col = vec3(0.012, 0.012, 0.03);
	// Light from the centre, through drifting haze
	float haze = noise(p * 2.6 + vec2(TIME * 0.035, -TIME * 0.025)) * 0.6 + noise(p * 6.5 - vec2(TIME * 0.06, 0.0)) * 0.4;
	col += glow_color.rgb * glow * (exp(-r * 2.3) * 0.5 + haze * 0.07 * exp(-r * 1.1));
	if (furnished > 0.5) {
		vec2 at = (UV - 0.5) / 1.05 + 0.5 + lean;
		vec3 there = texture(room, at).rgb;
		vec3 warm = lamp > 0.0 ? texture(room_lamp, at).rgb : vec3(0.0);
		vec2 q = (at - cat_at.xy) / max(cat_at.zw, vec2(1e-5));
		if (cat_at.z > 0.0 && q.x > 0.0 && q.y > 0.0 && q.x < 1.0 && q.y < 1.0) {
			vec4 k = textureLod(cat, cat_from.xy + q * cat_from.zw, 0.0);
			there = mix(there, k.rgb, k.a);
			warm = mix(warm, k.rgb * vec3(0.62, 0.46, 0.32), k.a);
		}
		vec3 light = mix(vec3(dot(glow_color.rgb, vec3(0.3, 0.6, 0.1))), glow_color.rgb, 0.8) * glow * 2.1 * exp(-r * 0.75)
			+ ray_color.rgb * rays * 0.9 * exp(-r * 0.9) + vec3(0.13, 0.12, 0.19);
		light *= 0.94 + 0.12 * noise(vec2(TIME * 1.7, 3.0));   // (it isn't quite steady)
		col = col * 0.55 + there * light + warm * lamp * (1.0 + swing * clamp((UV.x - 0.5) * 2.4, -1.0, 1.0)) * (0.97 + 0.05 * noise(vec2(TIME * 5.0, 9.0)));
	}
	// God rays: a few sets of soft bands turning slowly (whole numbers of bands, so no seam)
	float b = pow(max(0.0, sin(a * 7.0 + TIME * 0.32)), 8.0)
		+ pow(max(0.0, sin(a * 11.0 - TIME * 0.45 + 1.7)), 12.0) * 0.8
		+ pow(max(0.0, sin(a * 4.0 + TIME * 0.18 + 0.6)), 16.0) * 0.6;
	b *= 0.6 + 0.4 * noise(vec2(a * 3.0, TIME * 0.5));
	col += ray_color.rgb * rays * b * exp(-r * 1.05) * smoothstep(0.02, 0.14, r);
	// A pool of light on the floor under the stage
	float fy = UV.y - 0.88;
	col += glow_color.rgb * glow * 0.16 * (1.0 - furnished) * exp(-fy * fy * 80.0) * exp(-abs(p.x) * 1.5);
	// Vignette, and the edges glowing in time with a build-up
	col *= mix(0.22, 1.0, smoothstep(1.3, 0.22, r));
	col += glow_color.rgb * pulse * smoothstep(0.5, 1.15, r) * 0.6;
	COLOR = vec4(col, 1.0);
}
