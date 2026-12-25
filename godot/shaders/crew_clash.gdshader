shader_type canvas_item;
// Two crews head to head (screens/crew_battle.gd, screens/crew.gd's strip): a comic panel torn in two, each half in its crew's
// colour, with printed dots and speed lines that run to the tear. The tear sits by the score, and sparks where they meet.

uniform vec2 size = vec2(1800.0, 220.0);
uniform vec4 left_col : source_color = vec4(0.2, 0.5, 1.0, 1.0);
uniform vec4 right_col : source_color = vec4(0.9, 0.2, 0.2, 1.0);
uniform float split = 0.5;       // where they meet, 0..1
uniform float slant = 0.22;      // how far the panel leans
uniform float calm = 0.0;        // 1: nothing flickers
uniform float dots = 13.0;       // the print's dots, apart

float hash1(float n) {
	return fract(sin(n * 127.1) * 43758.5453);
}

float hash2(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

// The tear: long teeth with small ones on them, moving a step at a time like drawn frames
float tear(float y, float frame) {
	float out_ = 0.0;
	float step_ = 46.0;
	for (int i = 0; i < 3; i++) {
		float k = y / step_ + hash1(float(i) * 7.3) * 9.0;
		float a = hash1(floor(k) + float(i) * 31.0 + frame * 0.37) - 0.5;
		float b = hash1(floor(k) + 1.0 + float(i) * 31.0 + frame * 0.37) - 0.5;
		out_ += mix(a, b, fract(k)) * step_ * 0.8;
		step_ *= 0.42;
	}
	return out_;
}

void fragment() {
	vec2 p = UV * size;
	float lean = (size.y * 0.5 - p.y) * slant;
	// The panel: a leaning slab with an ink edge and a paper one round it
	float inset = min(min(p.x - lean - size.y * 0.5 * slant, size.x - size.y * 0.5 * slant - (p.x - lean)), min(p.y, size.y - p.y));
	float soft = max(fwidth(p.x), 0.6);
	float shape = smoothstep(0.0, soft, inset);

	float frame = floor(TIME * 7.0) * (1.0 - calm);
	float meet = size.x * split + lean + tear(p.y, frame);
	float d = p.x - meet;                     // < 0: ours
	bool ours = d < 0.0;
	vec3 col = ours ? left_col.rgb : right_col.rgb;
	float away = abs(d) / size.x;

	// Light comes from where they meet, and falls off to the ends
	float lit = exp(-away * 3.2);
	vec3 c = mix(col * 0.20, col * 0.95, lit);
	c = mix(c, col * 0.34, smoothstep(0.55, 1.0, p.y / size.y) * 0.45);
	// Speed lines, run from the middle of the tear
	vec2 from = vec2(size.x * split, size.y * 0.5);
	vec2 q = p - from;
	float ang = atan(q.y, abs(q.x));
	float ray = hash1(floor(ang * 34.0) + (ours ? 0.0 : 57.0));
	float thick = abs(fract(ang * 34.0) - 0.5);
	float line = step(0.55, ray) * smoothstep(0.5, 0.1, thick) * smoothstep(90.0, 420.0, length(q));
	c = mix(c, col * 1.25 + 0.05, line * 0.22);
	// The print's dots: bigger towards the tear
	vec2 g = mat2(vec2(0.7071, -0.7071), vec2(0.7071, 0.7071)) * p / dots;
	float dot_r = 0.56 * smoothstep(0.42, 0.0, away);
	float dot_ = smoothstep(dot_r, dot_r - 0.16, length(fract(g) - 0.5));
	c = mix(c, min(col * 1.55 + 0.12, vec3(1.0)), dot_ * 0.42);

	// Where they meet: white hot, inked either side
	float ad = abs(d);
	float ink = smoothstep(15.0, 12.0, ad);
	c = mix(c, vec3(0.02, 0.02, 0.05), ink);
	float hot = smoothstep(6.5, 4.0, ad);
	c = mix(c, vec3(1.0, 0.97, 0.86), hot);
	c += mix(col, vec3(1.0), 0.5) * exp(-max(ad - 14.0, 0.0) / 34.0) * 0.55 * (1.0 - ink);
	// Splinters thrown off it
	vec2 cell = vec2(floor(p.x / 26.0), floor(p.y / 22.0));
	float bit = hash2(cell + frame * 0.13);
	vec2 in_cell = fract(p / vec2(26.0, 22.0)) - 0.5;
	float near = exp(-ad / 90.0);
	float shard = step(1.0 - near * 0.42, bit) * smoothstep(0.34, 0.24, abs(in_cell.x) + abs(in_cell.y) * (0.7 + bit));
	c = mix(c, vec3(1.0, 0.95, 0.8), shard * (1.0 - ink) * 0.9);

	// The edge: paper, then ink
	c = mix(vec3(0.02, 0.02, 0.05), c, smoothstep(4.0, 5.2, inset));
	COLOR = vec4(c, shape * COLOR.a);
}
