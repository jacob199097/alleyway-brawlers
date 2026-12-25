shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// Lava thrown out of the turf map's volcano (scripts/ui/turf_life.gd): each a gob that goes up, over and down again, cooling, its tail behind it. All of it's
// worked out here from the time. Every now and then (`burst`) a lot of it goes up at once, higher.
uniform float still = 0.0;
varying float hot;
varying vec2 at;

float hash1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }

void vertex() {
	float id = float(INSTANCE_ID);
	bool big = INSTANCE_ID % 3 != 0;                          // (two in three only go up in a burst)
	float every = big ? 12.0 : 2.6 + 1.6 * hash1(id + 3.0);
	float t = TIME / every + (big ? 0.0 : hash1(id));
	float n = floor(t);
	float late = big ? 0.9 * hash1(id * 1.7 + n) : 0.0;
	float s = fract(t) * every - late;                        // seconds since it left
	float r1 = hash1(id + n * 7.3), r2 = hash1(id * 2.1 + n * 3.1), r3 = hash1(id * 3.7 + n);
	float a = 6.2832 * r1;
	float up = big ? 5.6 + 4.2 * r2 : 3.4 + 1.6 * r2, out_ = (0.35 + 1.35 * r3) * (big ? 1.0 : 0.6);
	const float G = 5.2;
	float life = 2.0 * up / G + 0.12;
	float go = s / life;
	vec3 v = vec3(cos(a) * out_, up - G * s, sin(a) * out_);
	vec3 p = MODEL_MATRIX[3].xyz + vec3(cos(a) * out_, up, sin(a) * out_) * s - vec3(0.0, 0.5 * G * s * s, 0.0);
	hot = 1.0 - go;
	float size = (0.11 + 0.10 * r3) * (big ? 1.25 : 0.85) * (go < 0.0 || go > 1.0 ? 0.0 : 1.0) * (1.0 - 0.35 * go) * (1.0 - 0.5 * still);
	vec3 to = normalize(CAMERA_POSITION_WORLD - p);
	vec3 along = v - to * dot(v, to);
	float fast = length(along);
	along /= max(fast, 0.001);
	vec3 across = cross(along, to);
	at = VERTEX.xy;
	float tail = VERTEX.y < 0.0 ? 1.0 + 0.55 * fast : 1.0;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(p + (across * VERTEX.x + along * VERTEX.y * tail) * size, 1.0));
}

void fragment() {
	float wide = at.y > 0.0 ? sqrt(max(1.0 - at.y * at.y, 0.0)) : pow(max(1.0 + at.y, 0.0), 0.7);
	float in_ = wide - abs(at.x);
	if (in_ < 0.0) {
		discard;
	}
	vec3 c = mix(vec3(0.55, 0.035, 0.01), vec3(1.0, 0.24, 0.02), smoothstep(0.15, 0.45, hot));
	c = mix(c, vec3(1.0, 0.62, 0.12), smoothstep(0.25, 0.5, in_ * (0.35 + hot)));
	ALBEDO = mix(c, vec3(1.0, 0.92, 0.55), smoothstep(0.55, 0.75, in_ * (0.2 + hot)));
}
