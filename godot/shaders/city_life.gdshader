shader_type canvas_item;
// What goes about in Story Mode's city (scripts/ui/city_life.gd): drawn over the city's picture, but behind whatever stands nearer in it.
// Each thing's colour isn't one: r says how near it is, g how much light it's in, a how much of it there is.
#include "res://shaders/city_life.gdshaderinc"

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	COLOR = vec4(c.rgb * tell.g, c.a * tell.a * in_front(tell.r));
}
