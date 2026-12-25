// What moves by itself in a filmed place: people shift their weight and breathe, cloth fills, leaves stir, lamps swing.
// Its map (assets/film/<place>_s.png, tools/blender/sways.py): r: how far (1: MOST of the picture's height), g: which kind, b: its own beat.
// sway(): how far what's seen at `at` has gone, in the picture's uv; look there less that much.
const float SWAY_MOST = 0.010;

vec2 sway(sampler2D far_map, sampler2D kind_map, vec2 at, float t, float gust, float shape) {
	float far = textureLod(far_map, at, 0.0).r;
	if (far < 0.004) {
		return vec2(0.0);
	}
	vec2 k = textureLod(kind_map, at, 0.0).gb;
	float b = k.y * 44.0;
	float wind = 0.75 + 0.35 * sin(t * 0.23) + 0.20 * sin(t * 0.61 + 1.7) + 1.6 * gust;
	vec2 go;
	if (k.x < 0.3) {            // somebody: from one foot to the other, breathing; one in three can't keep still; on their feet at a blow
		go.x = 0.62 * sin(t * 0.67 + b) + 0.34 * sin(t * 1.27 + b * 2.3) + 0.10 * sin(t * 2.9 + b * 1.7);
		go.y = 0.13 * sin(t * 1.9 + b * 3.1) - 0.5 * step(0.66, fract(k.y * 7.0)) * abs(sin(t * 3.4 + b)) - 1.5 * gust * abs(sin(t * 8.5 + b));
	} else if (k.x < 0.5) {     // cloth: a wave down it, another across
		float along = at.x * shape * 34.0 + at.y * 21.0;
		go.x = (0.55 * sin(along - t * 1.7 + b) + 0.30 * sin(along * 2.3 + t * 2.6)) * wind;
		go.y = (0.45 * sin(along * 0.8 - t * 2.1 + b + 1.0) + 0.20 * sin(at.x * shape * 70.0 - t * 3.3)) * wind;
	} else if (k.x < 0.7) {     // leaves and grass: all of it one way, each a little for itself
		go.x = (0.60 * sin(t * 0.83 + at.x * shape * 5.0 + b * 0.25) + 0.34 * sin(t * 2.1 + at.x * shape * 61.0 + at.y * 47.0 + b)) * wind;
		go.y = 0.22 * sin(t * 1.7 + at.x * shape * 53.0 - at.y * 31.0 + b) * wind;
	} else {                    // hanging
		go = vec2(0.75 * sin(t * 1.15 + b) + 0.25 * sin(t * 1.9 + b * 2.0), 0.0) * wind;
	}
	return go * far * SWAY_MOST * vec2(1.0 / shape, 1.0);
}
