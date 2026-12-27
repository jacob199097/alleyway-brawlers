// A picture with depth, seen from a little to one side: near things slide past far ones (the menus' rooms, room.gdshader; Story Mode's city, city.gdshader).
// Before including it: uniform sampler2D map (r: how far off, smooth; a: the same without the thin things in it, tools/live_art/make_under.py)
// and uniform vec2 lean (how far the nearest things move, against the farthest).
float nearness(vec2 p) {
	return 1.004 - textureLod(map, p, 0.0).r;      // (a hair over: the farthest is at 0, and has to be found)
}

// ... thin: true with them, false without
float near_of(vec2 p, bool thin) {
	vec4 m = textureLod(map, p, 0.0);
	return 1.004 - (thin ? m.r : (m.a - 0.1) / 0.9);
}

// Where in the picture what's seen here is. px: how far the lean is in the picture's own dots; most: how many steps to look for it in, at most.
// The look goes in from the nearest there could be to the farthest. Where it meets something it either lands on it, or goes in behind its edge
// (then on, till it comes out again: past a wire there's the wall behind it).
// thin: false looks as if the thin things weren't there. hid: what should be seen here is behind something, so it isn't in the picture.
vec2 slid_by(vec2 uv, vec2 px, float most, bool thin, out bool hid) {
	const float INK = 7.0;                    // (how far beside a thing its ink goes, in the picture's dots)
	float far = max(length(px), 1.0);
	int steps = int(clamp(far * 0.25, 4.0, most));
	float down = 1.0 / float(steps);
	float was = 1.0, outside = -1.0;
	bool behind = false;
	hid = false;
	for (int i = 0; i <= steps; i++) {
		float level = 1.0 - float(i) * down;
		if (near_of(uv - lean * (level - 0.35), thin) < level) {
			behind = false;
		} else if (!behind) {
			float clear = was, met = level;
			for (int k = 0; k < 5; k++) {     // (just where)
				float mid = (clear + met) * 0.5;
				if (near_of(uv - lean * (mid - 0.35), thin) >= mid) {
					met = mid;
				} else {
					clear = mid;
				}
			}
			if (near_of(uv - lean * (met - 2.5 / far - 0.35), thin) - met < 0.016) {
				// (its ink goes with it: what it leaves behind there is turned over too, as below)
				for (float k = 2.0; k < INK; k += 2.0) {
					if (near_of(uv - lean * (met - k / far - 0.35), thin) - met > 0.05) {
						met += 2.0 * (INK - k) / far;
						break;
					}
				}
				return uv - lean * (met - 0.35);
			}
			behind = true;
			outside = clear;
		}
		was = level;
	}
	if (outside < 0.0) {
		return uv + lean * 0.35;
	}
	hid = true;
	// What was behind it isn't in the picture: what's beside it, farther off, goes on behind it, turned over as in a mirror
	float ink = 2.0 * (INK - 1.0) / far;
	float ground = near_of(uv - lean * (outside - 0.35 + ink), thin);
	float back = max(outside - ground, 0.0);
	vec2 at = uv;
	for (int i = 0; i < 4; i++) {             // (not into the next thing along)
		at = uv - lean * (outside - 0.35 + ink + back);
		if (abs(near_of(at, thin) - ground) < 0.08) {
			break;
		}
		back *= 0.5;
	}
	return at;
}

vec2 slid(vec2 uv, vec2 px, float most) {
	bool hid;
	return slid_by(uv, px, most, true, hid);
}
