shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// Gulls over the turf map's river (scripts/ui/turf_life.gd): each goes round the middle of its flock (INSTANCE_CUSTOM: how far out, how high, how fast, where on the
// round), beating its wings and gliding in turn. UV: x how light a side of it is, y how far out on the wing it is.
void vertex() {
	vec4 me = INSTANCE_CUSTOM;
	float who = me.w * 6.2832, t = TIME * me.z + who;
	vec3 mid = MODEL_MATRIX[3].xyz;
	float r = me.x * (1.0 + 0.22 * sin(t * 0.7 + who * 3.0));
	vec3 at = mid + vec3(cos(t) * r * 1.35, me.y + 0.45 * sin(t * 1.3 + who), sin(t) * r);
	vec3 ahead = normalize(vec3(-sin(t) * 1.35, 0.25 * cos(t * 1.3 + who), cos(t)));
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), ahead));
	vec3 lean = normalize(cross(ahead, side) + side * 0.45);          // (banked into the turn)
	side = normalize(cross(lean, ahead));
	float beat = smoothstep(-0.2, 0.35, sin(TIME * 0.55 + who * 2.0));
	float flap = sin(TIME * 9.0 + who * 5.0) * beat + 0.28 * (1.0 - beat);
	vec3 v = VERTEX;
	v.y += UV.y * UV.y * 0.17 * flap + UV.y * 0.05 * flap;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(at + side * v.x + lean * v.y + ahead * v.z, 1.0));
}

void fragment() {
	ALBEDO = vec3(0.60, 0.62, 0.86) * UV.x;
}
