shader_type canvas_item;
// Smoke over Story Mode's city, and the flame under it on the chimneys (scripts/ui/city_life.gd): a picture-less square for each, as wide as nine of
// its mouths and as tall as eleven. COLOR: r how near it is, g how much of the district's power is on, b its own number, a: 1 when it has a flame.
#include "res://shaders/city_life.gdshaderinc"
#include "res://shaders/puffs.gdshaderinc"

void fragment() {
	float near = tell.r, power = tell.g, own = tell.b * 61.0;
	vec2 p = vec2((UV.x - 0.5) * 9.0, 9.0 - UV.y * 11.0);      // in mouths: 0, 0 is where the smoke starts
	// (the volcano's is a slimmer one, from down in the crater)
	vec4 c = puffs(tell.a > 0.5 ? p : (p + vec2(0.0, 0.75)) * vec2(1.45, 1.22), own, power, 0.0, TIME);
	if (tell.a > 0.5) {
		vec4 f = flame(p, own, power, TIME);
		c = vec4(mix(c.rgb, f.rgb, f.a), max(c.a, f.a));
	}
	COLOR = vec4(c.rgb, c.a * in_front(near));
}
