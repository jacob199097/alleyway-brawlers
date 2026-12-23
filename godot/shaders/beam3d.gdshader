// A searchlight's beam: brightest where it leaves the lamp, gone at its far end (UV.y: along it).
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
uniform vec3 tint : source_color = vec3(1.0);
uniform float power = 0.30;
uniform float on = 1.0;
uniform float reach = 62.0;
varying float far;
void vertex() { far = clamp(length(VERTEX) / reach, 0.0, 1.0); }
void fragment() {
	float face = abs(dot(normalize(NORMAL), VIEW));
	ALBEDO = tint * power * on * pow(1.0 - far, 1.7) * smoothstep(0.0, 0.75, face);
}
