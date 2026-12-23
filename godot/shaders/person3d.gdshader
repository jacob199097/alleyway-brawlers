// The people of Story Mode's cutscenes, and what they wear (scripts/ui/model_fx.gd, person). Their baked pictures give
// the colour and the folds; up close a second picture goes on at its real size: pores, threads, grain, scratches
// (assets/surfaces/micro_*, tools/blender/make_micro.py). Each corner's colour (make_cast.py, upclose) says which one,
// and how many metres the baked picture is across there. Light falls on each as it does on the real thing: into skin,
// over cloth's fuzz, off velvet's edges, in the wet of an eye.
shader_type spatial;
render_mode cull_disabled;

uniform sampler2D color_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_map : filter_linear_mipmap_anisotropic;
uniform sampler2D glow_map : source_color, hint_default_black, filter_linear_mipmap;
uniform sampler2DArray micro : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float power = 1.6;          // the glow map's brightest
uniform float fine = 1.0;           // how much of the close-up picture

const float WIDE[9] = {1.0, 0.016, 0.032, 0.048, 0.030, 0.060, 0.020, 0.024, 0.020};       // metres across, each one
const float DEEP[9] = {0.0, 0.42, 0.55, 0.75, 0.50, 0.22, 0.50, 0.65, 0.35};               // how far it tilts the surface
const float DARK[9] = {0.0, 0.10, 0.34, 0.46, 0.22, 0.08, 0.20, 0.40, 0.08};               // how dark its hollows are

varying flat float kind;
varying flat float across;

void vertex() {
	kind = floor(COLOR.r * 16.0 + 0.5);
	across = COLOR.g * 8.0;
}

void fragment() {
	vec4 c = texture(color_map, UV);
	vec3 orm = texture(orm_map, UV).rgb;
	vec3 n = texture(normal_map, UV).rgb * 2.0 - 1.0;
	int k = kind > 8.5 ? 0 : int(kind);
	float rough = orm.g;
	if (k > 0 && across > 0.01) {
		vec3 m = texture(micro, vec3(UV * across / WIDE[k], float(k - 1))).rgb;
		n.xy += (m.xy * 2.0 - 1.0) * DEEP[k] * fine;
		float low = 1.0 - m.b;
		c.rgb *= 1.0 - DARK[k] * (low - 0.35) * fine;
		rough = clamp(rough + (low - 0.4) * 0.16 * fine, 0.05, 1.0);
	}
	if (k == 1) {              // (blood under it: deeper, never chalky)
		float l = dot(c.rgb, vec3(0.3, 0.6, 0.1));
		c.rgb = max(mix(vec3(l), c.rgb, 1.22), 0.0) * vec3(0.86, 0.80, 0.77);
	}
	ALBEDO = c.rgb;
	NORMAL_MAP = vec3(n.xy * 0.5 + 0.5, 1.0);
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.6;
	ROUGHNESS = kind == 9.0 ? min(rough, 0.16) : rough;
	METALLIC = orm.b;
	SPECULAR = kind == 1.0 ? 0.42 : kind == 9.0 ? 0.6 : (kind == 2.0 || kind == 3.0 || kind == 6.0 || kind == 7.0) ? 0.2 : 0.5;
	EMISSION = texture(glow_map, UV).rgb * power;
	if (!FRONT_FACING) {
		ALBEDO *= 0.55;            // (the inside of a coat)
	}
}

float ggx(float nh, float r) {
	float a = r * r;
	float d = (nh * a - nh) * nh + 1.0;
	return a / (PI * d * d + 1e-6);
}

float seen(float nl, float nv, float r) {
	float a = r * r;
	return 0.5 / mix(2.0 * nl * nv, nl + nv, a);
}

void light() {
	float nl0 = dot(NORMAL, LIGHT);
	float nl = clamp(nl0, 0.0, 1.0);
	float nv = max(dot(NORMAL, VIEW), 0.04);
	vec3 h = normalize(LIGHT + VIEW);
	float nh = clamp(dot(NORMAL, h), 0.0, 1.0);
	float lh = clamp(dot(LIGHT, h), 0.0, 1.0);
	float fr = pow(1.0 - lh, 5.0);
	vec3 lit = LIGHT_COLOR * ATTENUATION;
	float r = max(ROUGHNESS, 0.08);
	vec3 f0 = mix(vec3(0.04), ALBEDO, METALLIC);
	if (kind == 1.0) {
		// Skin: light goes in and comes out redder a little further on, so the shadow's edge is soft and warm
		vec3 wrap = vec3(0.42, 0.16, 0.10);
		vec3 d = clamp((vec3(nl0) + wrap) / (1.0 + wrap), 0.0, 1.0);
		d = mix(d, d * d * (3.0 - 2.0 * d), 0.35);
		DIFFUSE_LIGHT += d * lit / PI;
		// (two shines: the skin's, and the thin oil over it)
		float s = ggx(nh, min(1.0, r * 1.25)) * 0.72 + ggx(nh, r * 0.62) * 0.28;
		SPECULAR_LIGHT += s * seen(nl, nv, r) * mix(0.030, 1.0, fr) * nl * lit;
	} else if (kind == 2.0 || kind == 3.0 || kind == 7.0) {
		// Cloth: rough, with a fuzz that catches light along its outline
		float d = clamp((nl0 + 0.12) / 1.12, 0.0, 1.0);
		float fuzz = pow(1.0 - nv, 3.0) * (kind == 3.0 ? 0.9 : 0.5);
		DIFFUSE_LIGHT += (d + fuzz * d) * lit / PI;
		SPECULAR_LIGHT += ggx(nh, max(r, 0.55)) * seen(nl, nv, r) * 0.03 * nl * lit;
	} else if (kind == 6.0) {
		// Velvet: dark where it faces you, bright at its edges
		float rim = pow(1.0 - nv, 2.2);
		float d = clamp((nl0 + 0.25) / 1.25, 0.0, 1.0);
		DIFFUSE_LIGHT += d * (0.62 + 2.4 * rim) * lit / PI;
		SPECULAR_LIGHT += (ALBEDO * 0.7 + 0.03) * rim * d * lit / PI;
	} else {
		DIFFUSE_LIGHT += nl * lit / PI;
		SPECULAR_LIGHT += ggx(nh, r) * seen(nl, nv, r) * mix(f0, vec3(1.0), fr) * nl * lit;
		if (kind == 9.0) {         // (the wet over an eye: one hard glint)
			SPECULAR_LIGHT += ggx(nh, 0.12) * 0.045 * nl * lit;
		}
	}
}
