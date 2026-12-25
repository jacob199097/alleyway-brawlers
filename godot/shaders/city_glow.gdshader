shader_type canvas_item;
render_mode blend_add;
// The lights that go about in Story Mode's city (scripts/ui/city_life.gd): lamps, searchlights, sparks. rgb: the light; a: how near it is.
#include "res://shaders/city_life.gdshaderinc"

void fragment() {
	COLOR = vec4(tell.rgb * texture(TEXTURE, UV).a, in_front(tell.a));
}
