shader_type spatial;
// The foil pack (assets/models/pack.glb, shown by scripts/ui/pack_3d.gd): the booster picture printed on creased
// foil that mirrors the room round it. As it's torn, the strip along the top curls back off it toward the viewer
// and the mouth under it opens. The outline is the picture's own (its see-through parts are cut away).
render_mode cull_disabled, depth_draw_opaque;

uniform sampler2D art : source_color, filter_linear_mipmap;
uniform sampler2D crinkle : filter_linear_mipmap_anisotropic;   // the foil's fine creases (make_pack.py)
uniform bool creased = false;          // (the picture is there)
uniform bool strip = false;            // the top strip (else the rest of the pack)
uniform float tear : hint_range(0, 1) = 0.0;
uniform float dir = 1.0;               // which way it's being torn (1: left to right)
uniform float half_span = 0.54;        // half the foil's width, in the model's units
uniform float mouth_y = 0.79;          // where the strip meets the pack
uniform vec3 inside : source_color = vec3(1.0);
uniform float light = 0.0;             // how brightly the light inside shines out
uniform float crush = 0.0;             // the empty pack crumpling as it falls away

varying float back_face;
varying float at_mouth;

void vertex() {
	back_face = step(NORMAL.z, 0.0);
	at_mouth = smoothstep(0.35, 0.0, mouth_y - VERTEX.y);
	float head = dir * half_span * (tear * 2.0 - 1.0);
	float behind = max(0.0, (head - VERTEX.x) * dir);   // (how far behind the tear this bit is)
	behind = tear > 0.0 ? min(behind, 2.0 * half_span) : 0.0;
	if (strip) {
		// Torn foil rolls up on itself: round a curl, then straight on
		float r = 0.17;
		float a = min(behind / r, 2.3);
		float rest = max(0.0, behind - 2.3 * r);
		if (behind > 0.0) {
			float x = r * sin(a) + rest * cos(2.3);
			float z = r * (1.0 - cos(a)) + rest * sin(2.3);
			VERTEX.x = head - dir * x;
			VERTEX.y += behind * 0.16;
			float s = sin(a) * dir, c = cos(a);
			vec3 n = NORMAL;
			NORMAL = vec3(n.x * c + n.z * s, n.y, n.z * c - n.x * s);
			VERTEX.z = VERTEX.z * c + z;
		}
	} else {
		float open = smoothstep(0.0, 0.3, behind) * smoothstep(0.24, 0.0, mouth_y - VERTEX.y);
		VERTEX.z += (back_face > 0.5 ? -0.07 : 0.10) * open;
		VERTEX.x += crush * 0.12 * sin(VERTEX.y * 9.0);
		VERTEX.z *= 1.0 - 0.6 * crush;
	}
}

void fragment() {
	vec2 uv = back_face > 0.5 ? vec2(1.0 - UV.x, UV.y) : UV;
	vec4 t = texture(art, uv);
	if (t.a < 0.5) {
		discard;
	}
	float shade = 1.0;
	float raised = 0.0;
	if (creased) {
		vec4 k = texture(crinkle, UV);
		vec2 lean = k.xy * 2.0 - 1.0;
		shade = mix(0.35, 1.12, k.z);
		// The print stands up off the foil where it's bright, as if it was stamped into it
		vec2 px = vec2(2.6) / vec2(textureSize(art, 0));
		vec3 w = vec3(0.30, 0.59, 0.11);
		float here = dot(t.rgb, w);
		vec2 stamp = vec2(here - dot(texture(art, uv + vec2(px.x, 0.0)).rgb, w), dot(texture(art, uv + vec2(0.0, px.y)).rgb, w) - here);
		lean += clamp(stamp, -0.35, 0.35) * (back_face > 0.5 ? vec2(-1.0, 1.0) : vec2(1.0)) * 0.26;
		raised = smoothstep(0.35, 0.85, here);
		vec3 side_x = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz);
		vec3 side_y = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
		NORMAL = normalize(NORMAL + (side_x * lean.x * (back_face > 0.5 ? -1.0 : 1.0) + side_y * lean.y) * 1.15);
	}
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	bool lining = (back_face > 0.5) == FRONT_FACING;   // (the silver inside of the foil)
	if (lining) {
		ALBEDO = vec3(0.75, 0.76, 0.8) * shade;
		METALLIC = 0.9;
		ROUGHNESS = 0.32;
		EMISSION = inside * light * (strip ? 0.16 : 0.35 + 0.65 * at_mouth);
	} else {
		// A faint rainbow slides over the creases as it turns
		vec3 rainbow = 0.5 + 0.5 * cos(6.2832 * (facing * 1.6 + uv.y * 0.7 + vec3(0.0, 0.33, 0.67)));
		ALBEDO = t.rgb * mix(vec3(1.0), 0.6 + rainbow, 0.22) * shade;
		METALLIC = mix(0.55, 0.72, raised);
		ROUGHNESS = creased ? mix(0.30, 0.16, raised) : 0.27;
		EMISSION = t.rgb * 0.30 * shade + rainbow * pow(1.0 - facing, 3.0) * 0.22 + inside * light * at_mouth * 0.25;
	}
	SPECULAR = 0.6;
}
