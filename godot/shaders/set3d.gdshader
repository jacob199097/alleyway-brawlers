// A set's walls and floors: one of assets/surfaces, laid on whichever way each face looks, tinted, wet if it's raining.
shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/set3d.gdshaderinc"
uniform sampler2D color_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_map : filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.737);
uniform float size = 2.0;       // metres a tile
uniform float wet = 0.0;
uniform float grime = 1.0;      // dirt: in the nooks, along the foot of a wall, run down it
uniform float loose = 0.0;      // earth, ice, sand: no pattern to break, so it's laid twice, across itself, and never repeats
uniform float around = 1.0;     // and past it, how bright the ground is
uniform vec3 hot : source_color = vec3(0.0);   // what glows down in the cracks (lava)

void fragment() {
	if (cleared(at)) { discard; }
	vec3 n = normalize(out_way) * (FRONT_FACING ? 1.0 : -1.0);      // (some of the floors were laid face down)
	vec3 w = pow(abs(n), vec3(8.0));
	w /= w.x + w.y + w.z;
	vec4 c = vec4(0.0);
	vec3 bump = vec3(0.0), orm = vec3(0.0);
	vec2 sheet[3] = { vec2(at.z, -at.y), at.xz, vec2(at.x, -at.y) };
	for (int i = 0; i < 3; i++) {
		if (w[i] < 0.02) { continue; }
		vec2 uv = sheet[i] / size;
		vec4 got = texture(color_map, uv);
		if (loose > 0.0 && w[i] > 0.45) {
			vec2 across = vec2(uv.x * 0.36 - uv.y * 0.27, uv.x * 0.27 + uv.y * 0.36) + 0.31;
			got = mix(got, texture(color_map, across), loose * smoothstep(0.30, 0.70, lump(sheet[i] * 0.42 + 7.0)));
		}
		c += got * w[i];
		orm += texture(orm_map, uv).rgb * w[i];
		vec3 t = texture(normal_map, uv).rgb * 2.0 - 1.0;
		t.z = sqrt(max(0.0, 1.0 - dot(t.xy, t.xy)));
		vec3 g = sign(n);
		if (w[i] > 0.45) {      // (its own grain again, finer: close to, it isn't a blur)
			vec3 d = texture(normal_map, uv * 4.3 + 0.37).rgb * 2.0 - 1.0;
			t = normalize(vec3(t.xy + d.xy * 0.42, t.z));
			c.rgb *= mix(1.0, 0.72 + 0.56 * smoothstep(0.35, 0.95, d.z), 0.5);
		}
		bump += (i == 0 ? vec3(t.z * g.x, t.y, t.x) : i == 1 ? vec3(t.x, t.z * g.y, -t.y) : vec3(t.x, t.y, t.z * g.z)) * w[i];
	}
	// (the same tile over and over doesn't show: it's lighter and darker in patches bigger than it is)
	float patches = lump(at.xz * 0.23 + at.y * 0.31) * 0.6 + lump(at.zx * 0.71 - at.y * 0.5) * 0.4;
	vec3 col = c.rgb * tint * 2.0 * (0.72 + 0.56 * patches);
	float rough = orm.g;
	float side = 1.0 - smoothstep(0.35, 0.7, abs(n.y));
	float along = at.x + at.z;
	float foot = smoothstep(1.1, 0.0, at.y + 0.9 * lump(vec2(along * 1.7, at.y * 1.2))) * step(-0.2, at.y);
	float run = smoothstep(0.52, 0.95, lump(vec2(along * 7.0, at.y * 0.45)) * 0.7 + lump(vec2(along * 1.3 + 5.0, at.y * 0.3)) * 0.5);
	float dirt = grime * clamp(side * (foot * 0.55 + run * 0.38) + (1.0 - COLOR.a) * 0.45, 0.0, 0.8);
	col = mix(col, col * vec3(0.36, 0.31, 0.27), dirt);
	rough = mix(rough, 0.92, dirt * 0.7);
	vec3 m = normalize(bump);
	float up = smoothstep(0.75, 0.97, n.y);
	float pool = up * smoothstep(0.50, 0.60, lump(at.xz * 0.55 + 3.7) * 0.65 + lump(at.xz * 1.9) * 0.35 + (0.4 - dot(c.rgb, vec3(0.5))) * 0.12) * wet;
	float damp = wet * mix(0.55, 1.0, up);
	col *= 1.0 - 0.45 * damp;
	rough = mix(mix(rough, rough * 0.55, damp), 0.045, pool);
	m = normalize(mix(m, n, pool * 0.93));
	float ours = 0.0;
	vec3 art = vec3(0.0);
	if (painted > 0.0 && n.y > 0.8 && at.y < 0.2) {
		vec3 p = on_paint(at);
		vec2 from = p.xy;
		ours = p.z;
		art = texture(paint, from).rgb;
		// (its own light's in it: ours only leans on it. Its grain stands up a little)
		vec3 fine = textureLod(paint, from + vec2(0.0007, 0.0010), 0.5).rgb;
		float lift = dot(art - fine, vec3(0.6));
		m = normalize(mix(m, normalize(vec3(-lift * 5.0, 1.0, -lift * 5.0)), ours));
		col = mix(col * around, art, ours);
		rough = mix(rough, 0.78, ours * (1.0 - pool * 0.6));
	}
	ALBEDO = col * mix(1.0, 0.55, ours);
	ROUGHNESS = clamp(rough, 0.04, 1.0);
	METALLIC = orm.b * (1.0 - pool);
	SPECULAR = mix(0.5, 0.2, ours);
	NORMAL = normalize((VIEW_MATRIX * vec4(m, 0.0)).xyz);
	AO = COLOR.a * orm.r;
	AO_LIGHT_AFFECT = 0.35;
	// (the baked light has no direction: lean it on the bumps a little, so they still show)
	float relief = 1.0 + 0.9 * (dot(m, normalize(n + vec3(0.25, 0.55, 0.35))) - dot(n, normalize(n + vec3(0.25, 0.55, 0.35))));
	EMISSION = col * mix(1.0, 0.45, METALLIC) * baked(COLOR) * orm.r * clamp(relief, 0.2, 1.8) * mix(1.0, 0.35, ours) + art * ours * (0.42 + 0.55 * min(baked(COLOR), vec3(2.0))) + hot * hot * (1.0 - c.a) * (1.0 - c.a) * 3.2 * (1.0 - 0.9 * ours);
}
