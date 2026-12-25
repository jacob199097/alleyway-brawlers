// Where a thing drawn over the city is in the city's picture, and whether what's there stands before it.
uniform sampler2D map : filter_linear, repeat_disable;     // (city.gdshader's: r: how far off)
uniform vec2 on = vec2(1.0);                               // the picture's size
uniform vec2 lean = vec2(0.0);                             // how far near things have slid (city_view.gd)
varying vec2 at;
varying vec4 tell;

void vertex() {
	at = VERTEX / on;
	tell = COLOR;
}

float in_front(float near) {
	float here = 1.0 - texture(map, at + lean * (near - 0.35)).r;
	return 1.0 - smoothstep(0.013, 0.024, here - near);
}
