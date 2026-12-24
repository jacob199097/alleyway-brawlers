shader_type canvas_item;
// A menu's backdrop with room in it (scripts/ui/living_bg.gd): its picture, and a small map of it (assets/film/<picture>_z.png:
// how far off everything is, what's wet, what's lit). Near things slide past far ones, wet floors shiver, lamps breathe.
uniform sampler2D map : filter_nearest, repeat_disable;   // (nearest: halfway between two things there's nothing)
uniform vec2 lean = vec2(0.0);      // how far the nearest things move, against the farthest (in the picture's uv)
uniform float alive = 1.0;          // 0: nothing moves by itself

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float smooth_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

varying vec4 tint;   // (COLOR in fragment() has the picture in it already)

void vertex() {
	tint = COLOR;
}

void fragment() {
	// What's seen here: from the nearest there could be to the farthest, the first thing that has slid to this very place.
	// (Something found on the way that belongs elsewhere is passed behind: a wire is a wire, not the edge of a wall.)
	vec2 at = UV;
	bool found = false;
	int steps = clamp(int(ceil(length(lean * vec2(textureSize(map, 0))) / 2.5)), 4, 36);   // (never past a thin thing in one step)
	for (int i = 0; i <= steps; i++) {
		float level = 1.0 - float(i) / float(steps);
		at = UV - lean * (level - 0.35);
		float near = 1.0 - textureLod(map, at, 0.0).r;
		if (near >= level - 0.002) {
			float there = 1.0 - textureLod(map, UV - lean * (near - 0.35), 0.0).r;
			if (abs(there - near) < 0.04) {
				at = UV - lean * (there - 0.35);
				found = true;
				break;
			}
		}
	}
	// What was behind something that has slid away isn't in the picture: what's seen beside it is drawn across, clear of its outline
	vec3 across = vec3(0.0);
	if (!found) {
		float sum = 0.0, was = 0.0, clear = 0.0;
		for (int i = 0; i <= steps; i++) {
			float level = 1.0 - float(i) / float(steps);
			vec2 by = UV - lean * (level - 0.35);
			float under = level + 0.002 - (1.0 - textureLod(map, by, 0.0).r);
			clear = under > 0.0 ? clear + 1.0 : 0.0;
			if (clear > 0.0) {
				float w = exp(-under * 9.0) * (clear > 2.0 ? 1.0 : 0.02);
				across += textureLod(TEXTURE, by, 0.0).rgb * w;
				sum += w;
				if (w > was) {
					was = w;
					at = by;
				}
			}
		}
		across /= max(sum, 1e-5);
		found = sum <= 0.0;
	}
	vec3 what = texture(map, at).rgb;
	float t = TIME;
	// Water on the floor: what's in it wavers, more up and down than across
	float wave = smooth_noise(at * vec2(70.0, 190.0) + vec2(t * 0.35, -t * 0.9)) - 0.5;
	at += vec2(0.0006, 0.0034) * wave * what.g * alive;
	vec3 c = found ? textureLod(TEXTURE, at, 0.0).rgb : across;
	// Lamps: they ebb a little, each patch of them in its own time; one here and there isn't well
	vec2 patch = at * vec2(9.0, 5.0);
	float breath = 0.22 * (smooth_noise(patch + vec2(t * 0.45, -t * 0.3)) - 0.5);
	float ill = smoothstep(0.68, 0.86, smooth_noise(patch * 0.8 + 11.0)) * step(0.72, smooth_noise(vec2(t * 7.0, 3.0))) * 0.30;
	c *= 1.0 + (breath - ill) * what.b * alive;
	COLOR = vec4(c, 1.0) * tint;
}
