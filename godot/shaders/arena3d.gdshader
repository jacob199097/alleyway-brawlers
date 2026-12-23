// A match's 3D arena on its way to the screen (scripts/duel/arena_3d.gd), made to sit with the painted ones: ink in the
// hollows and along the edges, deep blacks, light in pools; the ground under the cards turned down so they read, the
// edges of the picture falling into the dark, and what the fight and the weather do to all of it.
shader_type canvas_item;
uniform float light = 1.0;
uniform float calm = 0.4;        // how far the ground under the cards is turned down
uniform float rich = 1.0;        // its colours: 0 grey
uniform float ink = 1.0;         // the painter's hand: outlines, detail brought up
uniform float deep = 1.0;        // contrast: blacks go black
uniform float dark = 1.0;        // the weather
uniform float flare = 0.0;       // a hit
uniform float sky = 0.0;         // lightning

float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

void fragment() {
	vec2 px = TEXTURE_PIXEL_SIZE;
	vec3 c = texture(TEXTURE, UV).rgb;
	if (ink > 0.0) {
		// What stands out from round it, near (2 px) and wider (9): drawn up. Where dark meets light: a line of ink
		vec3 near = vec3(0.0), wide = vec3(0.0);
		float low = 9.0, high = 0.0;
		for (int i = 0; i < 6; i++) {
			float a = float(i) * 1.0472 + 0.3;
			vec2 d = vec2(cos(a), sin(a));
			vec3 s = texture(TEXTURE, UV + d * px * 1.6).rgb;
			near += s;
			wide += texture(TEXTURE, UV + d.yx * px * 9.0).rgb;
			float l = lum(s);
			low = min(low, l);
			high = max(high, l);
		}
		near /= 6.0;
		wide /= 6.0;
		float l0 = lum(c);
		float line = smoothstep(0.10, 0.45, (high - low) / (high + 0.10)) * smoothstep(0.62, 0.30, l0 / (high + 0.02));
		float up = clamp((l0 - lum(near)) * 0.9 + (l0 - lum(wide)) * 0.55, -0.22, 0.22);
		c *= clamp(1.0 + ink * up / (l0 + 0.12), 0.45, 1.8);
		c *= 1.0 - 0.6 * ink * line;
	}
	float g = lum(c);
	c = max(vec3(0.0), mix(vec3(g), c, rich * 1.12)) * light;
	// Deeper: what's dark goes darker than what's light goes light
	float l = max(c.r, max(c.g, c.b));
	float k = l * l * (3.2 - 1.6 * min(l, 1.2)) ;
	c *= mix(1.0, (k + 0.02) / (l + 0.02), 0.62 * deep);
	// The board: the middle of the screen, a little right of it (the card panel's on the left)
	vec2 b = abs((UV - vec2(0.5625, 0.405)) / vec2(0.335, 0.43));
	float table = 1.0 - smoothstep(0.45, 1.35, pow(pow(b.x, 3.0) + pow(b.y, 3.0), 0.3333));
	l = max(c.r, max(c.g, c.b));
	c = mix(c, c * (1.0 - calm * (0.35 + 0.65 * smoothstep(0.05, 0.6, l))), table);      // (what's brightest goes down most)
	vec2 q = (UV - vec2(0.53, 0.44)) * vec2(1.0, 0.86);
	c *= 1.0 - 0.72 * smoothstep(0.16, 0.85, dot(q, q) * 1.9);
	c *= dark * (1.0 + 0.35 * flare);
	c += (0.25 + c) * vec3(0.72, 0.80, 1.0) * sky * 0.75;
	COLOR = vec4(c, COLOR.a);
}
