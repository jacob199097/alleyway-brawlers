shader_type canvas_item;
// A leader's picture by their Morale (a match's plates), the worse for wear as it falls: scripts/duel/leader_hurt.gd.

uniform sampler2D vet_scars : filter_linear_mipmap, repeat_disable;
uniform vec2 size = vec2(64.0);

const vec3 LUM = vec3(0.30, 0.59, 0.11);
varying vec2 at;

float hash21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

#include "res://shaders/wounds.gdshaderinc"

void vertex() {
	at = VERTEX / size - 0.5;
}

void fragment() {
	vec4 col = texture(TEXTURE, UV);
	float px = max(length(dFdx(at)), 1e-5);
	float e = 0.5 - max(abs(at.x), abs(at.y));
	col.rgb = mix(col.rgb, vec3(dot(col.rgb, LUM)) * vec3(1.06, 0.90, 0.88), 0.45 * hurt) * (1.0 - 0.55 * smoothstep(0.20, 0.0, e) * hurt);
	for (int i = 0; i < hurt_n; i++) col.rgb = wounded(col.rgb, hurt_at[i], at, px, normalize(vec3(-0.4, 0.62, 1.0)), i == hurt_n - 1 ? hurt_new : 0.0);
	COLOR = col * COLOR.a;
	COLOR.a = col.a * COLOR.a;
}
