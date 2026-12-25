shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
// Smoke over the turf map's chimneys, its ships' funnels and the volcano (scripts/ui/turf_life.gd): the same as Story Mode's city's. A square standing where
// it starts, facing us: nine of its mouths wide, from two below it to nine above.
#include "res://shaders/puffs.gdshaderinc"
uniform float own = 0.0;
uniform float power = 0.0;      // how much fire there is under it
uniform float pale = 0.0;
uniform float thick = 1.0;
uniform float lean = 0.0;       // a boat's trails behind it: how far to the right it leans, going up
uniform float rate = 1.0;

void vertex() {
	vec3 mid = MODEL_MATRIX[3].xyz;
	float big = length(MODEL_MATRIX[0].xyz);
	vec3 to = CAMERA_POSITION_WORLD - mid;
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to));
	vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), normalize(cross(to, side)), 0.6));
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(mid + (side * VERTEX.x + up * VERTEX.y) * big, 1.0));
}

void fragment() {
	vec2 p = vec2((UV.x - 0.5) * 9.0, 9.0 - UV.y * 11.0);
	p.x -= lean * max(p.y, 0.0);
	vec4 c = puffs(p, own, power, pale, TIME * rate);
	ALBEDO = pow(max(c.rgb, 0.0), vec3(2.2)) * (2.2 + 1.2 * power);          // (the film's look darkens what's dark)
	ALPHA = c.a * thick * smoothstep(0.0, 0.06, UV.x) * smoothstep(1.0, 0.94, UV.x);
}
