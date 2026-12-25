shader_type canvas_item;
// Frosted glass behind a panel (UI.glass): what's behind it, blurred and tinted, in a rounded rect,
// with a faint sheen along the top. Drawn by a node behind the panel's own box (show_behind_parent).

uniform sampler2D screen_tex : hint_screen_texture, filter_linear, repeat_disable;
uniform vec2 rect_size = vec2(100.0, 100.0);
uniform float radius = 12.0;
uniform float cut = 0.0;                                    // a cut plate (UI.box): its top-left and bottom-right cuts, px
uniform float blur = 9.0;                                   // px
uniform vec4 tint : source_color = vec4(0.03, 0.03, 0.08, 0.6);
uniform float sheen = 0.05;
uniform vec4 ink : source_color = vec4(0.6, 0.7, 1.0, 0.0); // the comic's dots in its bottom-right corner (as ui/plate.gd's), its alpha how strongly

varying vec2 local;

void vertex() {
	local = VERTEX;
}

float rounded_box(vec2 p, vec2 half_size, float r) {
	vec2 q = abs(p) - half_size + r;
	return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void fragment() {
	vec2 half_size = rect_size * 0.5;
	float d = rounded_box(local - half_size, half_size, cut > 0.0 ? 0.0 : radius);
	if (cut > 0.0) {
		d = max(d, (cut - (local.x + local.y)) * 0.7071);
		d = max(d, (cut - (rect_size.x - local.x + rect_size.y - local.y)) * 0.7071);
	}
	float mask = clamp(0.5 - d, 0.0, 1.0);
	// A disc of taps around the pixel: the centre, then three rings of eight (turned against each other)
	vec2 px = SCREEN_PIXEL_SIZE * blur;
	vec3 acc = texture(screen_tex, SCREEN_UV).rgb;
	float wsum = 1.0;
	for (int ring = 1; ring <= 3; ring++) {
		float rr = float(ring) / 3.0;
		float w = 1.0 - rr * 0.55;
		for (int k = 0; k < 8; k++) {
			float a = (float(k) + float(ring) * 0.5) * 0.7853982;
			acc += texture(screen_tex, SCREEN_UV + vec2(cos(a), sin(a)) * rr * px).rgb * w;
			wsum += w;
		}
	}
	vec3 col = mix(acc / wsum, tint.rgb, tint.a);
	col += sheen * smoothstep(0.4, 0.0, local.y / max(rect_size.y, 1.0));
	if (ink.a > 0.0) {
		vec2 reach = min(vec2(720.0, 450.0), rect_size * vec2(0.8, 0.85));
		float pitch = 11.0 * clamp(min(rect_size.x / 900.0, rect_size.y / 560.0), 0.62, 1.0);
		vec2 q = rect_size - local;
		vec2 g = (floor(vec2(q.x + q.y, q.x - q.y) * 0.70711 / pitch) + 0.5) * pitch;
		vec2 c = vec2(g.x + g.y, g.x - g.y) * 0.70711;
		float v = pow(clamp(1.0 - (c.x / reach.x + c.y / reach.y), 0.0, 1.0), 0.8);
		float aa = max(fwidth(local.x), 0.35);
		float dot_ = clamp((v * pitch * 0.52 - length(q - c)) / aa + 0.5, 0.0, 1.0) * clamp(v * 6.0, 0.0, 1.0);
		col += ink.rgb * ink.a * dot_;
	}
	COLOR = vec4(col, mask);
}
