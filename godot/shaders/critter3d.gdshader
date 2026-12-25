// An arena's animals (scripts/duel/arena_critters.gd, tools/blender/make_critters.py). COLOR: the paint, its nooks darker; UV, in quarters: x what it is
// (0 painted, 1 its ink outline), y how it glows; UV2.x, in 16ths: which part of it that is (PART in make_critters.py): each turns about its own pivot.
// INSTANCE_CUSTOM: how far on in its step it is (0 to 1, round and round), how much it's walking, how much it's flying, its head (1 down, -1 up).
// They're lit by the arena's own film (film3d.gdshader): what the ground round their feet looks like there.
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
uniform sampler2D pic : source_color, filter_linear, repeat_disable;      // the film, and how the world lies in it
uniform mat4 seen;
uniform vec4 burst[8];          // film3d.gdshader's: a blow, a lamp: where, how bright
uniform vec3 burst_col[8];
uniform float flare = 0.0;
uniform vec3 pivot[13];
uniform float stride = 0.55;    // how far its legs swing
uniform float bob = 0.0;        // how high its steps bounce it, metres
uniform float waddle = 0.0;     // from side to side
uniform float wriggle = 0.0;    // all along it
uniform float hop = 0.0;        // 1: both back legs together
uniform float crawl = 0.0;      // 1: its legs lift sideways (a crab)
uniform float beat = 1.0;       // how far its wings go
varying vec3 face;
varying vec3 now;
varying flat vec3 lit;

vec2 turned(vec2 p, vec2 about, float a) {
	p -= about;
	return about + vec2(p.x * cos(a) - p.y * sin(a), p.x * sin(a) + p.y * cos(a));
}

void vertex() {
	int part = int(UV2.x * 16.0 + 0.5);
	float t = INSTANCE_CUSTOM.x * 6.2831853, going = INSTANCE_CUSTOM.y, fly = INSTANCE_CUSTOM.z;
	vec3 v = VERTEX, n = NORMAL, o = part < 13 ? pivot[part] : vec3(0.0);
	if (part == 1) {
		float a = INSTANCE_CUSTOM.w * (crawl > 0.5 ? -0.8 : 0.9) + 0.06 * going * sin(t * 2.0);
		v.zy = turned(v.zy, o.zy, a);
		n.zy = turned(n.zy, vec2(0.0), a);
	} else if (part == 2 || part == 3) {
		float side = part == 2 ? -1.0 : 1.0, out_ = max((v.x - o.x) * side, 0.0);
		float a = (sin(t) * 0.95 + 0.15 + 0.7 * out_ * sin(t - 0.9)) * beat;     // (its tips a little behind)
		v = o + vec3(side * out_ * cos(a), out_ * sin(a) + (v.y - o.y), v.z - o.z);
		v = mix(vec3(0.0, o.y, 0.0), v, step(0.02, fly) * min(1.0, 0.3 + fly));
	} else if (part == 4) {
		v = mix(v, o, step(0.02, fly));
	} else if (part >= 5 && part <= 8) {
		float with = hop > 0.5 ? 0.0 : (part == 5 || part == 8 ? 0.0 : 3.1415927);
		float a = going * stride * sin(t + with);
		if (crawl > 0.5) {
			v.xy = turned(v.xy, o.xy, a * 0.5);
			v.z += going * 0.35 * cos(t + with) * abs(v.x - o.x) * 0.5;
		} else {
			v.zy = turned(v.zy, o.zy, a);
		}
		v = mix(v, o + vec3(0.0, -0.02, 0.05) + (v - o) * 0.35, fly);
	} else if (part == 9) {
		float far = max(length(v.xz - o.xz), 0.0);
		v.x += far * (0.16 + 0.12 * going) * sin(t * (going > 0.05 ? 1.0 : 0.0) + TIME * 1.4 - far * 7.0) * (1.0 - fly);
	} else if (part == 10) {
		float a = TIME * (0.6 + 5.0 * going);
		v.xz = turned(v.xz, o.xz, a);
		n.xz = turned(n.xz, vec2(0.0), a);
	} else if (part == 11 || part == 12) {
		float side = part == 11 ? -1.0 : 1.0;
		v.xy = turned(v.xy, o.xy, side * (0.10 + 0.35 * going + 0.25 * going * sin(t * 2.0)));
	}
	v.x += wriggle * going * sin(t + v.z * 9.0) * (0.35 + abs(v.z) * 2.0);
	float roll = waddle * going * sin(t);
	v.xy = turned(v.xy, vec2(0.0), roll);
	v.y += bob * going * abs(sin(t));
	VERTEX = v;
	NORMAL = n;
	face = mat3(MODEL_MATRIX) * n;
	now = (MODEL_MATRIX * vec4(v, 1.0)).xyz;
	// The light where it is: five looks at the ground about it
	vec3 at = MODEL_MATRIX[3].xyz;
	vec3 sum = vec3(0.0);
	for (int i = 0; i < 5; i++) {
		vec3 p = at + (i == 0 ? vec3(0.0) : vec3(i < 3 ? 0.28 : -0.28, 0.0, i % 2 == 0 ? 0.28 : -0.28));
		vec4 q = seen * vec4(p, 1.0);
		sum += textureLod(pic, clamp(vec2(q.x, -q.y) / q.w * 0.5 + 0.5, vec2(0.01), vec2(0.99)), 0.0).rgb;
	}
	sum *= 0.2;
	float most = max(sum.r, max(sum.g, sum.b));
	lit = mix(vec3(1.0), sum / max(most, 0.004), 0.62) * (0.42 + 0.86 * smoothstep(0.0, 0.36, most));
}

void fragment() {
	float kind = floor(UV.x * 4.0 + 0.5), glow = UV.y * 4.0;
	if (kind == 1.0 && FRONT_FACING) {
		discard;
	}
	vec3 n = normalize(face) * (FRONT_FACING ? 1.0 : -1.0);
	float key = max(dot(n, normalize(vec3(-0.45, 1.0, 0.35))), 0.0);
	float edge = 1.0 - abs(dot(normalize(NORMAL), VIEW));                     // (what light there is catches its edges: black fur isn't a hole)
	vec3 c = COLOR.rgb * lit * (0.62 + 0.22 * n.y + 0.42 * key + 0.34 * smoothstep(0.62, 0.72, key)) * (1.0 + 0.25 * flare);
	c += lit * (0.030 + 0.075 * smoothstep(0.66, 0.74, key) + 0.22 * smoothstep(0.52, 0.66, edge) * smoothstep(-0.2, 0.5, n.y)) * (1.0 - 0.75 * max(COLOR.r, max(COLOR.g, COLOR.b)));
	if (glow > 0.01) {
		c = COLOR.rgb * (0.5 + 0.6 * glow);
	}
	if (kind == 1.0) {
		c = COLOR.rgb;
	} else {
		for (int i = 0; i < 8; i++) {
			if (burst[i].w > 0.001) {
				vec3 d = now - burst[i].xyz;
				c += (COLOR.rgb * 0.9 + 0.02) * burst_col[i] * burst[i].w / (1.0 + dot(d, d) * 0.9);
			}
		}
	}
	ALBEDO = c;
}
