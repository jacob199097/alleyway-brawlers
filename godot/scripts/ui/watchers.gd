extends RefCounted
## How somebody who's watching moves, in an arena (scripts/duel/arena_folk.gd) or a menu's room (scripts/ui/living_bg.gd): their frames (tools/blender/cast.py
## reel) are `calm` ones, gone through back and forth with a rest now and then, and the rest of the way up to the top of a cheer. w is theirs, a dictionary:
## f (which frame, and how far to the next), up: 0 calm, 1 getting up, 2 at the top of it, 3 settling down again.
## (No class_name: a patch can't add one. Use preload.)

const PUMP := 3                      # a cheer goes up and down through its last few frames


## All it takes to start with. calm: how many frames of theirs are calm ones.
static func fresh(frames: Array, calm: int, r: RandomNumberGenerator) -> Dictionary:
	return {"frames": frames, "calm": calm, "f": r.randf_range(0.0, maxf(0.0, calm - 1.0)), "shown": -1, "up": 0, "wait": 0.0, "left": 0.0, "way": 1.0,
		"rest": r.randf_range(0.0, 2.0), "rate": r.randf_range(3.6, 5.6), "pump": 12.0}


## A little time goes by. mood (0 to 1): how restless they are. → the frame they're at
static func step(w: Dictionary, delta: float, mood: float, r: RandomNumberGenerator) -> int:
	var top: float = w.frames.size() - 1.0
	if w.wait > 0.0:
		w.wait -= delta
		if w.wait <= 0.0:
			w.up = 1
			w.f = maxf(w.f, float(w.calm))
	match w.up:
		0:
			if w.rest > 0.0:
				w.rest -= delta
			else:
				w.f += delta * w.rate * w.way
				if w.f >= w.calm - 1.0 or w.f <= 0.0:
					w.f = clampf(w.f, 0.0, w.calm - 1.0)
					w.way = -w.way
					w.rest = r.randf_range(0.2, 1.8) * (1.0 - 0.6 * mood)
		1:
			w.f += delta * 17.0
			if w.f >= top:
				w.f = top
				w.up = 2
				w.way = -1.0
		2:
			w.left -= delta
			w.f += delta * w.pump * w.way
			if w.f <= top - PUMP or w.f >= top:
				w.f = clampf(w.f, top - PUMP, top)
				w.way = -w.way
			if w.left <= 0.0:
				w.up = 3
		3:
			w.f -= delta * 13.0
			if w.f < w.calm:
				w.f = floorf(w.calm * 0.5)
				w.up = 0
				w.way = 1.0 if r.randf() < 0.5 else -1.0
				w.rest = r.randf_range(0.0, 0.6)
	return clampi(roundi(w.f), 0, int(top))


## Up they get, in `wait` seconds, for `secs` seconds.
static func rouse(w: Dictionary, wait: float, secs: float, r: RandomNumberGenerator) -> void:
	w.left = maxf(w.left, secs)
	if w.up == 0 and w.wait <= 0.0:
		w.wait = maxf(0.001, wait)
		w.pump = r.randf_range(10.0, 14.0)
	elif w.up == 3:
		w.up = 1
