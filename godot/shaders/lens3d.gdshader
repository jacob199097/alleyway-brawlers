// The camera of Story Mode's cutscenes (scripts/ui/stage_3d.gd): a sheet right in front of the lens that takes the
// picture so far (everything solid; flames, rain and glass go on over it) and gives it what a real one has: what's near
// or far from whoever is talking goes soft, corners and creases go dark where light can't reach, and a breath of grain.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_test_disabled, depth_draw_never, fog_disabled, shadows_disabled;
uniform sampler2D shot : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D deep : hint_depth_texture, repeat_disable, filter_nearest;
uniform float focus = 3.0;       // metres to what's sharp
uniform float open = 0.0;        // how wide the lens is open: 0 all sharp
uniform float shade = 1.0;       // how dark the creases go
uniform float grain = 0.02;
uniform int taps = 22;

float far_(vec2 uv, mat4 inv) {
	vec4 v = inv * vec4(vec3(uv, texture(deep, uv).r) * 2.0 - 1.0, 1.0);
	return -v.z / v.w;
}

vec3 place(vec2 uv, mat4 inv) {
	vec4 v = inv * vec4(vec3(uv, texture(deep, uv).r) * 2.0 - 1.0, 1.0);
	return v.xyz / v.w;
}

float soft(float d) {            // how far out of focus: the blur's radius, as a share of the picture's height
	float c = (d - focus) / max(d, 0.05) * open;
	return clamp(c - sign(c) * 0.0009, -0.011, 0.0135) * step(0.0009, abs(c));
}

float noise(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 px = 1.0 / VIEWPORT_SIZE;
	float wide = VIEWPORT_SIZE.y / VIEWPORT_SIZE.x;
	vec3 at = place(uv, INV_PROJECTION_MATRIX);
	float d = -at.z;
	float spin = noise(FRAGCOORD.xy) * 6.2831853;
	// Shade: how much of what's round a place stands in front of it
	float dark = 0.0;
	if (shade > 0.0 && d < 60.0) {
		vec3 a = place(uv + vec2(px.x, 0.0), INV_PROJECTION_MATRIX) - at, a2 = at - place(uv - vec2(px.x, 0.0), INV_PROJECTION_MATRIX);
		vec3 b = place(uv + vec2(0.0, px.y), INV_PROJECTION_MATRIX) - at, b2 = at - place(uv - vec2(0.0, px.y), INV_PROJECTION_MATRIX);
		a = abs(a.z) < abs(a2.z) ? a : a2;
		b = abs(b.z) < abs(b2.z) ? b : b2;
		vec3 n = normalize(cross(a, b));
		n *= sign(dot(n, -at));
		for (int ring = 0; ring < 2; ring++) {
			float r = ring == 0 ? 0.05 : 0.32;                 // metres: a fold's crease; where things meet the floor
			float reach = min(r * PROJECTION_MATRIX[1][1] * 0.5 / d, 0.16);
			float sum = 0.0;
			for (int i = 0; i < 14; i++) {
				float t = (float(i) + 0.5) / 14.0;
				float g = spin * 0.1 + float(i) * 2.399963;
				vec2 o = vec2(cos(g) * wide, sin(g)) * reach * (0.12 + 0.88 * t);
				vec3 v = place(uv + o, INV_PROJECTION_MATRIX) - at;
				float l = length(v);
				sum += max(0.0, dot(v, n) / max(l, 1e-4) - 0.12) * smoothstep(r * 1.6, r * 0.5, l);
			}
			dark += sum / 14.0 * (ring == 0 ? 0.9 : 1.5);
		}
		dark = clamp(dark * shade, 0.0, 0.85);
	}
	// Focus: a disc of the picture round each place, as wide as it's out of focus
	for (int i = 0; i < 4; i++) {        // (the edge of a hair belongs to the hair, not to what's behind it)
		d = min(d, far_(uv + vec2(float(i == 0) - float(i == 1), float(i == 2) - float(i == 3)) * px, INV_PROJECTION_MATRIX));
	}
	float mine = soft(d);
	vec3 c = texture(shot, uv).rgb;
	if (open > 0.0) {
		vec3 sum = c;
		float n = 1.0;
		float reach = max(abs(mine), 0.004);
		for (int i = 1; i <= taps; i++) {
			float g = spin + float(i) * 2.399963;
			float rr = sqrt(float(i) / float(taps));
			vec2 o = vec2(cos(g) * wide, sin(g)) * rr * reach;
			float od = far_(uv + o, INV_PROJECTION_MATRIX);
			float his = abs(soft(od));
			if (od > d) { his = min(his, abs(mine)); }          // (what's behind doesn't spill over what's in front)
			float w = smoothstep(rr * reach - 0.0008, rr * reach + 0.0008, his);
			vec3 s = texture(shot, uv + o).rgb;
			w *= 1.0 + 2.0 * smoothstep(0.7, 1.0, max(s.r, max(s.g, s.b)));      // (lights far off open into discs)
			sum += s * w;
			n += w;
		}
		c = sum / n;
	}
	c *= 1.0 - dark;
	vec2 q = uv - 0.5;
	c *= 1.0 - 0.55 * dot(q, q);
	c *= 1.0 + (noise(FRAGCOORD.xy + vec2(fract(TIME * 7.3) * 91.0, fract(TIME * 3.1) * 53.0)) - 0.5) * grain * 2.0;
	ALBEDO = c;
}
