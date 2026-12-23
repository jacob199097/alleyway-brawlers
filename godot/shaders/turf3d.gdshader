// A district's border on the turf map (scripts/ui/turf_3d.gd): a wall of light round it in its holder's colour, standing
// higher and brighter under the pointer; flickering with alarm while it's fought over.
shader_type spatial;
render_mode unshaded, blend_mix, fog_disabled, cull_disabled, shadows_disabled, depth_draw_never;
uniform vec3 tint : source_color = vec3(0.6);
uniform float held = 1.0;       // 0: nobody's but the local gang's
uniform float hot = 0.0;        // pointed at
uniform float fight = 0.0;      // contested
uniform float far = 1.0;        // 1 from right up high, where it has to be told at a glance
uniform float calm = 0.0;       // (Photosensitive mode)

void fragment() {
	float up = clamp(1.0 - UV.y, 0.0, 1.0);
	float t = TIME * (1.0 - 0.8 * calm);
	float line = smoothstep(0.10 + 0.16 * far, 0.0, abs(up - 0.03)) * (1.5 + 0.6 * far);
	float haze = pow(1.0 - up, 2.2 - 1.2 * far) * (0.42 + 0.30 * far);
	float run = pow(0.5 + 0.5 * sin(UV.x * TAU * 3.0 - t * 1.6), 6.0);
	float scan = 0.85 + 0.15 * sin(up * 60.0 - t * 5.0);
	float k = (line + haze * scan) * (0.8 + 0.8 * run);
	k *= mix(0.30, 1.0, held) * (1.0 + 1.6 * hot);
	vec3 own = pow(tint / max(max(tint.r, max(tint.g, tint.b)), 0.01), vec3(1.7));      // (deep enough that it stays its colour over a lit street)
	vec3 c = mix(own, vec3(1.0, 0.16, 0.14), fight * mix(0.5 + 0.5 * sin(t * 6.0 + UV.x * 20.0), 0.6, calm));
	// (laid over what's there, not added to it: orange on a blue street stays orange)
	ALBEDO = c * (0.75 + 0.55 * min(k, 1.6)) + vec3(0.25) * smoothstep(1.4, 3.0, k);
	ALPHA = clamp(k * 0.8, 0.0, 0.92);
}
