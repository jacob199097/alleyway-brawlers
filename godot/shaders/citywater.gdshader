// The sea round the city: the city stands upside down under it (city_3d.gd), and this breaks that up on its waves.
shader_type spatial;
#include "res://shaders/set3d.gdshaderinc"
uniform sampler2D screen : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(0.05, 0.12, 0.17);
uniform vec3 sky : source_color = vec3(0.12, 0.10, 0.25);

float wave(vec2 p, float t) {
	return lump(p * 0.07 + vec2(t * 0.06, t * 0.03)) * 1.2 + lump(p * 0.27 - vec2(t * 0.13, -t * 0.10)) * 0.8 + lump(p * 0.85 + vec2(-t * 0.30, t * 0.26)) * 0.42;
}

void fragment() {
	float t = TIME;
	vec2 p = at.xz;
	float far = length(VERTEX);
	float e = 0.35 + far * 0.002;
	float h = wave(p, t);
	vec3 n = normalize(vec3(h - wave(p + vec2(e, 0.0), t), e * 5.0, h - wave(p + vec2(0.0, e), t)));
	n = normalize(mix(n, vec3(0.0, 1.0, 0.0), clamp(far / 900.0, 0.0, 0.75)));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	float face = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float edge = 0.10 + 0.90 * pow(1.0 - face, 2.6);
	vec3 view_n = (VIEW_MATRIX * vec4(n - vec3(0.0, 1.0, 0.0), 0.0)).xyz;
	vec2 off = view_n.xy * vec2(0.10, 0.30) * clamp(60.0 / far, 0.12, 1.0);
	vec3 under = textureLod(screen, SCREEN_UV + off, 0.0).rgb * 0.6 + textureLod(screen, SCREEN_UV + off * 1.8, 1.5).rgb * 0.4;
	ALBEDO = tint * 0.2;
	ROUGHNESS = 0.24;
	SPECULAR = 0.6;
	EMISSION = tint * tint * 0.5 + under * (0.30 + 0.62 * edge) + sky * edge * 0.10 + tint * smoothstep(1.9, 2.7, h) * 0.05;
}
