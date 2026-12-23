// Dark water with a swell on it: it shines back every lamp and the sky.
shader_type spatial;
#include "res://shaders/set3d.gdshaderinc"
uniform vec3 tint : source_color = vec3(0.05, 0.15, 0.2);
uniform vec3 sky : source_color = vec3(0.12, 0.12, 0.25);
uniform float speed = 1.0;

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
}
