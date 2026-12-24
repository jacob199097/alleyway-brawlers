shader_type canvas_item;
// A menu's backdrop with room in it (scripts/ui/living_bg.gd): its picture, and a small map of it (assets/film/<picture>_z.png:
// how far off everything is, what's wet, what's lit). Near things slide past far ones, wet floors shiver, lamps breathe.
uniform sampler2D map : filter_linear, repeat_disable;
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
	// What's seen here: the nearest thing that has slid this far
	vec2 at = UV;
	float level = 1.0, was = 1.0, short_ = 0.0;
	for (int i = 0; i < 12; i++) {
		at = UV - lean * (level - 0.35);
		float near = 1.0 - textureLod(map, at, 0.0).r;
		if (near >= level) {   // (between this step and the last)
			float over = near - level;
			level = mix(level, was, over / max(over + short_, 1e-4));
			at = UV - lean * (level - 0.35);
			break;
		}
		was = level;
		short_ = level - near;
		level -= 1.0 / 12.0;
	}
	vec3 what = texture(map, at).rgb;
	float t = TIME;
	// Water on the floor: what's in it wavers, more up and down than across
	float wave = smooth_noise(at * vec2(70.0, 190.0) + vec2(t * 0.35, -t * 0.9)) - 0.5;
	at += vec2(0.0006, 0.0034) * wave * what.g * alive;
	vec3 c = texture(TEXTURE, at).rgb;
	// Lamps: they ebb a little, each patch of them in its own time; one here and there isn't well
	vec2 patch = at * vec2(9.0, 5.0);
	float breath = 0.22 * (smooth_noise(patch + vec2(t * 0.45, -t * 0.3)) - 0.5);
	float ill = smoothstep(0.68, 0.86, smooth_noise(patch * 0.8 + 11.0)) * step(0.72, smooth_noise(vec2(t * 7.0, 3.0))) * 0.30;
	c *= 1.0 + (breath - ill) * what.b * alive;
	COLOR = vec4(c, 1.0) * tint;
}
