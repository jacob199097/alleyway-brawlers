shader_type spatial;
// Fire on the 3D models: every flame is three crossed sheets (tools/blender/make_totems.py fire()), drawn here as
// tongues of fire climbing and breaking up. colour is its outermost colour; the heart runs to white-hot.
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_mix;

uniform vec3 colour : source_color = vec3(1.0, 0.27, 0.0);
uniform float speed = 1.0;        // (slower in Photosensitive mode)
uniform float power = 1.0;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float fbm(vec2 p) {
	return noise(p) * 0.55 + noise(p * 2.1 + 3.7) * 0.28 + noise(p * 4.3 + 9.1) * 0.17;
}

varying vec3 side;

void vertex() {
	side = normalize(NORMAL);
}

void fragment() {
	float which = floor(UV.x);
	float x0 = (UV.x - which - 0.05) / 0.9 * 2.0 - 1.0;
	float y = 1.0 - UV.y;
	float t = TIME * speed;
	float seed = which * 7.31 + side.x * 3.0;
	// Curls: the whole flame leans and rolls more the higher it gets, and tears into tongues that break away
	float roll = fbm(vec2(x0 * 0.8 + seed, y * 1.5 - t * 1.15)) - 0.5;
	float curl = fbm(vec2(x0 * 2.4 - seed, y * 3.2 - t * 1.9)) - 0.5;
	float x = x0 + (roll * 1.25 + curl * 0.55) * y;
	float tongues = fbm(vec2(x * 3.4 + seed * 2.0, y * 2.0 - t * 1.7));
	float licks = fbm(vec2(x * 7.0 + seed, y * 3.6 - t * 2.9));
	float wide = smoothstep(-0.03, 0.2, y) * (0.60 - 0.42 * y);
	float body = 1.0 - pow(abs(x) / wide, 1.4);
	float heat = body * (1.0 - 0.35 * y) + (tongues - 0.5) * (0.5 + 2.6 * y) + (licks - 0.5) * (0.35 + 0.9 * y) - 0.55 * y * y;
	heat *= smoothstep(1.0, 0.72, abs(x0)) * smoothstep(1.0, 0.8, y);
	float a = smoothstep(0.0, 0.42, heat);
	// Sheets seen edge on fade away, so the flame has no flat sides
	float facing = abs(dot(normalize(NORMAL), normalize(VIEW)));
	a *= smoothstep(0.3, 0.95, facing);
	float core = clamp(heat * 0.95 - y * 0.62 + (tongues - 0.5) * 0.7, 0.0, 1.0);
	vec3 deep = pow(colour, vec3(2.2)) * vec3(0.75);
	vec3 mid = pow(colour, vec3(1.7));
	vec3 white = mix(vec3(1.0, 0.82, 0.42), vec3(0.9, 0.92, 1.0), clamp(colour.b * 1.4, 0.0, 1.0));
	vec3 c = mix(deep, mid, smoothstep(0.05, 0.4, heat));
	c = mix(c, colour * mix(vec3(1.05, 0.8, 1.0), vec3(1.05), clamp(colour.b, 0.0, 1.0)) + 0.01, smoothstep(0.12, 0.42, core));
	c = mix(c, white * 1.25, smoothstep(0.4, 0.82, core));
	ALBEDO = c * power;
	ALPHA = a * (0.5 + 0.5 * smoothstep(0.1, 0.6, heat));
}
