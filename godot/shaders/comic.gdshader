shader_type canvas_item;
// A panel of Story Mode's comic pages (ui/comic_panel.gd): the card art printed on paper. It's inked first, then the
// colour washes in from whoever the panel is about; dots in the half-lights, as cheap ink on cheap paper has them.
uniform vec2 focus = vec2(0.5);         // what the panel is about, in the texture
uniform float push = 0.0;               // how far in the picture has crept
uniform float wash : hint_range(0.0, 1.0) = 1.0;    // how much of the colour is on
uniform float dark : hint_range(0.0, 1.0) = 0.0;    // the power's out
uniform float glow : hint_range(0.0, 1.0) = 0.0;    // and coming back on
uniform float rush : hint_range(0.0, 1.0) = 0.0;    // lines rushing at whoever is shouting
uniform vec4 tint : source_color = vec4(1.0);
uniform vec3 paper : source_color = vec3(0.95, 0.92, 0.84);
uniform float pitch = 5.0;              // the dots' spacing, in the frame's own pixels
uniform float size = 600.0;             // the texture's pixels across the panel
varying vec2 at;

void vertex() {
	at = VERTEX;
}

float hash(float n) {
	return fract(sin(n * 91.345) * 47453.5453);
}

void fragment() {
	vec2 uv = focus + (UV - focus) * (1.0 - push);
	vec2 px = TEXTURE_PIXEL_SIZE;
	vec3 c = texture(TEXTURE, uv).rgb;
	vec3 soft = (texture(TEXTURE, uv + vec2(px.x, 0.0) * 1.6).rgb + texture(TEXTURE, uv - vec2(px.x, 0.0) * 1.6).rgb
			+ texture(TEXTURE, uv + vec2(0.0, px.y) * 1.6).rgb + texture(TEXTURE, uv - vec2(0.0, px.y) * 1.6).rgb) * 0.25;
	c = clamp(c + (c - soft) * 0.9, 0.0, 1.0);          // (drawn large: its lines kept crisp)
	float lum = dot(c, vec3(0.3, 0.59, 0.11));
	// The dots, at 45 degrees
	vec2 g = mat2(vec2(0.7071, 0.7071), vec2(-0.7071, 0.7071)) * at / pitch;
	float d = length(fract(g) - 0.5);
	float mid = smoothstep(0.03, 0.2, lum) * (1.0 - smoothstep(0.3, 0.75, lum));
	float dots = 1.0 - smoothstep(0.30, 0.42, d);
	vec3 col = c * (1.0 + 0.10 * mid) - c * dots * mid * 0.30;
	col = mix(col, pow(col, vec3(0.88)) * 1.06, 0.7);
	// The power's out: moonlight, and only the brightest things keep a little of their own colour
	vec3 night = vec3(0.16, 0.22, 0.42) * lum * 1.25 + col * smoothstep(0.55, 1.0, lum) * 0.25;
	col = mix(col, night, dark);
	col += c * c * glow * 1.4;
	col *= tint.rgb;
	// Rushing lines from the edges in
	if (rush > 0.001) {
		vec2 v = (UV - focus) / px / size;
		float a = atan(v.y, v.x);
		float k = floor(a * 38.0);
		float r = length(v);
		float from = 0.34 + 0.3 * hash(k) + 0.03 * sin(TIME * 21.0 + k);
		float line = step(0.62, hash(k + 7.0)) * smoothstep(from, from + 0.16, r) * (1.0 - smoothstep(0.25, 0.5, abs(fract(a * 38.0) - 0.5) / max(0.05, smoothstep(from, from + 0.6, r))));
		col = mix(col, vec3(0.02, 0.015, 0.03), line * rush * 0.85);
	}
	// Ink on paper, before the colour's on
	float edge = length(c - soft) * 3.2;
	float ink = clamp(smoothstep(0.30, 0.12, lum) + edge, 0.0, 1.0);
	vec3 inked = mix(paper, vec3(0.05, 0.04, 0.08), ink);
	float reach = length((UV - focus) / px / size) + 0.10 * (hash(floor(at.x / 7.0) + floor(at.y / 7.0) * 57.0) - 0.5);
	float on = smoothstep(reach, reach + 0.16, wash * 1.75);
	COLOR = vec4(mix(inked, col, on), COLOR.a);
}
