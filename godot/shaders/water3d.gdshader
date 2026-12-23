// Dark water with a swell on it: it shines back every lamp and the sky.
shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/set3d.gdshaderinc"
uniform vec3 tint : source_color = vec3(0.05, 0.15, 0.2);
uniform vec3 sky : source_color = vec3(0.12, 0.12, 0.25);
uniform float speed = 1.0;
uniform float town = 0.0;       // a city's lights on it, drawn out long by the swell (the turf map's river)

float wave(vec2 p, float t) {
	return lump(p * 0.6 + vec2(t * 0.25, t * 0.1)) * 1.4 + lump(p * 1.7 - vec2(t * 0.3, -t * 0.22)) * 0.5 + lump(p * 4.9 + vec2(-t * 0.6, t * 0.5)) * 0.16;
}

void fragment() {
	float t = TIME * speed;
	vec2 p = at.xz;
	float e = 0.07 + length(VERTEX) * 0.004;
	float h = wave(p, t);
	vec3 n = normalize(vec3(h - wave(p + vec2(e, 0.0), t), e * 5.5, h - wave(p + vec2(0.0, e), t)));
	n = normalize(mix(n, vec3(0.0, 1.0, 0.0), clamp(length(VERTEX) / 90.0, 0.0, 0.7)));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	ALBEDO = tint * 0.25;
	ROUGHNESS = 0.09;
	SPECULAR = 0.6;
	EMISSION = tint * tint * 0.35 + sky * edge * 0.6 + tint * smoothstep(1.35, 1.9, h) * 0.05;
	if (town > 0.0) {
		float run = lump(vec2(p.x * 1.1 + n.x * 1.6, p.y * 0.10));
		float warm = smoothstep(0.52, 0.86, run) * (0.45 + 0.9 * smoothstep(0.7, 1.5, h));
		float cold = smoothstep(0.55, 0.85, lump(vec2(p.x * 0.9 + n.x * 1.6 + 40.0, p.y * 0.09))) * (0.4 + 0.9 * smoothstep(0.7, 1.5, h));
		EMISSION = EMISSION * (1.0 - 0.85 * warm) + town * (vec3(1.0, 0.36, 0.05) * warm * 0.8 + vec3(0.55, 0.14, 0.95) * cold * 0.55 + tint * (0.10 + 0.30 * smoothstep(0.9, 1.7, h)));
	}
	if (painted > 0.0) {            // (the bottom of it, painted, and the swell bends it; bright where that gathers the light)
		vec3 q = on_paint(at);
		vec3 art = texture(paint, q.xy + n.xz * 0.012).rgb;
		float net = pow(1.0 - abs(lump(p * 2.3 + vec2(t * 0.5, -t * 0.3)) - lump(p * 2.6 - vec2(t * 0.4, t * 0.35) + 9.0)), 9.0);
		EMISSION = mix(EMISSION, art * (0.80 + 0.55 * net) + sky * edge * 0.3, q.z);
	}
}
