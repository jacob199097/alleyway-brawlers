extends Node
## Touching a match's 3D arena (arena_3d.gd): click what stands or hangs there and it answers. Bells and scrap clang,
## lanterns swing, mushrooms puff, pigeons go up, the big gun goes off, the roulette's ball runs; the three props rock,
## and break if you won't leave them alone. The ground gives a puff, a ripple or a crack where you tap it, and where
## cards land and blows fall (strike). Only for show: nothing here touches the match.
## What can be touched: Touch_<what>_<size>_<n> marks and Move_* parts in set_<arena>.glb (tools/blender/set_table.py), the props.
## (No class_name: a patch can't add one. Use preload.)

const Totem := preload("res://scripts/duel/totem.gd")
const MARK := preload("res://shaders/mark3d.gdshader")
const FRAME := Vector2(1920, 1080)
const KNOCKS := 5                 # this many knocks in a row break a prop
const MOST := 14                  # bursts at once

## A puff of something: n how many, life seconds, up how fast, wide how far it scatters, fall, size, cols, add (it glows)
const PUFFS := {
	"dust": {"n": 26, "life": 1.1, "up": 1.1, "wide": 1.3, "fall": 1.4, "size": 0.20, "cols": ["c8b090", "a08c70"], "soft": 0.35},
	"dirt": {"n": 22, "life": 0.8, "up": 2.2, "wide": 1.1, "fall": 8.0, "size": 0.05, "cols": ["6c5440", "8a7050", "4c3c30"]},
	"sand": {"n": 34, "life": 1.0, "up": 1.6, "wide": 1.4, "fall": 3.5, "size": 0.10, "cols": ["e0b080", "c89060"], "soft": 0.5},
	"snow": {"n": 40, "life": 1.3, "up": 2.0, "wide": 1.3, "fall": 3.6, "size": 0.07, "cols": ["ffffff", "c8e0ff"]},
	"water": {"n": 26, "life": 0.7, "up": 2.8, "wide": 0.8, "fall": 9.0, "size": 0.035, "cols": ["c0e8f0", "80c0d0"]},
	"sparks": {"n": 34, "life": 0.7, "up": 3.0, "wide": 2.4, "fall": 9.0, "size": 0.032, "cols": ["fff0c0", "ffb040", "ff7020"], "add": true},
	"volts": {"n": 30, "life": 0.45, "up": 2.6, "wide": 3.0, "fall": 6.0, "size": 0.03, "cols": ["ffffff", "80d0ff", "d080ff"], "add": true},
	"fire": {"n": 30, "life": 0.9, "up": 2.2, "wide": 0.45, "fall": -1.2, "size": 0.15, "cols": ["ffe080", "ff8020", "ff3010"], "add": true, "soft": 0.9},
	"steam": {"n": 26, "life": 1.9, "up": 1.7, "wide": 0.35, "fall": -0.3, "size": 0.42, "cols": ["d0d4e0", "a8b0c4"], "soft": 0.20},
	"smoke": {"n": 22, "life": 1.8, "up": 1.0, "wide": 0.8, "fall": -0.5, "size": 0.5, "cols": ["585458", "908888"], "soft": 0.35},
	"spores": {"n": 60, "life": 2.6, "up": 0.9, "wide": 1.3, "fall": 0.25, "size": 0.05, "cols": ["60f8e8", "e090ff", "ffffff"], "add": true},
	"wisps": {"n": 18, "life": 2.2, "up": 1.3, "wide": 0.5, "fall": -0.6, "size": 0.24, "cols": ["80ffd0", "c0fff0"], "add": true, "soft": 0.5},
	"stars": {"n": 46, "life": 1.6, "up": 1.5, "wide": 2.0, "fall": 0.4, "size": 0.05, "cols": ["ffffff", "c0b0ff", "ffe0a0"], "add": true},
	"coins": {"n": 34, "life": 1.2, "up": 4.2, "wide": 1.3, "fall": 9.8, "size": 0.075, "cols": ["ffe070", "e0a830", "fff0b0"]},
	"petals": {"n": 60, "life": 2.8, "up": 0.6, "wide": 1.2, "fall": 0.9, "size": 0.06, "cols": ["f0a0b8", "ffd0dc", "d04838"]},
	"leaves": {"n": 26, "life": 1.5, "up": 1.5, "wide": 1.1, "fall": 2.2, "size": 0.06, "cols": ["5c9058", "3c7050", "80a860"]},
	"goo": {"n": 26, "life": 0.9, "up": 2.6, "wide": 0.7, "fall": 7.5, "size": 0.07, "cols": ["80ff60", "40e040"], "add": true},
	"bubbles": {"n": 40, "life": 1.8, "up": 1.2, "wide": 0.5, "fall": -0.8, "size": 0.05, "cols": ["a0ffd0", "60ffb0"], "add": true},
	"shards": {"n": 30, "life": 1.1, "up": 2.6, "wide": 1.8, "fall": 6.0, "size": 0.06, "cols": ["e0b0ff", "8050ff", "ffffff"], "add": true},
	"splinters": {"n": 18, "life": 0.7, "up": 2.2, "wide": 1.2, "fall": 9.0, "size": 0.04, "cols": ["b08c64", "7c5c40"]},
}
## What a touch mark does: its puffs, the mark it leaves (kind, colour, size), sound (name, pitch, dB), how hard it shakes
## things, which movers it sets off, and a turn of its own (do)
const TOUCH := {
	"steam": {"puffs": ["steam", "steam"], "sound": ["draw", 0.6, -6]},
	"sparks": {"puffs": ["volts", "sparks"], "sound": ["neon_buzz", 1.0, -4], "lamps": true},
	"lamp": {"puffs": ["sparks"], "sound": ["click", 0.7, -6], "lamps": true},
	"sign": {"puffs": ["volts"], "sound": ["neon_buzz", 0.9, 0], "lamps": true, "blink": true},
	"fire": {"puffs": ["fire", "sparks"], "sound": ["draw", 0.5, 0], "lamps": true, "stir": 1.2},
	"engine": {"puffs": ["smoke"], "sound": ["heavy", 1.7, -10], "lamps": true, "shake": 0.15},
	"birds": {"sound": ["shuffle", 1.3, -4], "do": "birds"},
	"cannon": {"puffs": ["fire", "sparks", "smoke", "smoke"], "sound": ["boom", 1.15, -4], "shake": 0.9, "stir": 9.0, "lamps": true},
	"clang": {"puffs": ["sparks"], "sound": ["hit", 0.6, -2], "shake": 0.2, "stir": 2.5},
	"splash": {"puffs": ["water", "water"], "mark": [1, "c0f0ff", 1.8], "sound": ["draw", 0.8, -4]},
	"fish": {"puffs": ["water"], "sound": ["flip", 0.8, -2], "do": "fish"},
	"compass": {"puffs": ["stars"], "mark": [0, "80f0e0", 3.6], "sound": ["set", 0.8, -4], "stir": 5.0},
	"runes": {"puffs": ["stars"], "mark": [0, "a070ff", 3.8], "sound": ["laser_beam", 0.7, -12], "stir": 6.0, "lamps": true},
	"circuit": {"puffs": ["volts"], "mark": [0, "50e0ff", 3.8], "sound": ["neon_buzz", 1.3, -2], "stir": 6.0, "lamps": true},
	"ghost": {"puffs": ["wisps", "wisps"], "mark": [0, "80ffd0", 1.4], "sound": ["draw", 0.45, -2], "stir": 3.0},
	"gears": {"puffs": ["sparks"], "sound": ["hit", 0.8, -6], "stir": 30.0, "shake": 0.15},
	"snow": {"puffs": ["snow", "snow"], "sound": ["draw", 0.7, -4]},
	"roulette": {"mark": [0, "ffd070", 3.8], "sound": ["shuffle", 1.4, -4], "do": "roulette"},
	"coins": {"puffs": ["coins"], "sound": ["karat", 1.1, -6]},
	"cheer": {"puffs": [], "sound": ["amb_crowd", 1.05, -2], "stir": 30.0, "do": "cheer"},
	"dust": {"puffs": ["dust", "sand"], "mark": [3, "e0b890", 2.2], "sound": ["draw", 0.55, -4], "stir": 2.5},
	"petals": {"puffs": ["petals", "petals"], "sound": ["shuffle", 1.5, -10], "stir": 2.0},
	"goo": {"puffs": ["goo", "goo"], "mark": [1, "80ff60", 1.0], "sound": ["draw", 0.4, -2]},
	"bubbles": {"puffs": ["bubbles", "bubbles"], "sound": ["draw", 0.9, -6], "lamps": true},
	"stars": {"puffs": ["stars", "stars"], "mark": [0, "b0a0ff", 3.8], "sound": ["set", 1.4, -6], "stir": 30.0},
	"shard": {"puffs": ["shards"], "mark": [0, "c070ff", 2.6], "sound": ["set", 1.7, -4], "stir": 4.0, "lamps": true},
	"lava": {"puffs": ["fire", "fire", "sparks"], "mark": [0, "ff7020", 2.4], "sound": ["draw", 0.4, 0], "lamps": true},
	"spores": {"puffs": ["spores", "spores"], "mark": [0, "70f0e8", 1.6], "sound": ["draw", 1.3, -8], "stir": 2.0, "lamps": true},
}
## Each arena's ground underfoot: its puff, its mark (0 none: -1), its colour
const GROUND := {
	"alley": ["water", 1, "a0b8ff"], "crossroads": ["water", 1, "a0b8ff"], "rooftop": ["water", 1, "90a8ff"],
	"base": ["dust", 3, "a8a890"], "junkyard": ["dirt", 3, "a08468"], "docks": ["splinters", 1, "80a0b0"],
	"crypt": ["dust", 3, "a090c0"], "graveyard": ["leaves", 3, "80a090"], "clocktower": ["sparks", 0, "ffc860"],
	"frozen": ["snow", 2, "d0f0ff"], "casino": ["coins", 0, "ffd080"], "pit": ["sand", 3, "d8c8b0"],
	"koi": ["water", 1, "d8fff4"], "lab": ["volts", 0, "50ffb0"], "observatory": ["stars", 0, "a0a0ff"],
	"mirror": ["shards", 0, "b060ff"], "caldera": ["fire", 2, "ff8040"], "canyon": ["sand", 3, "e8b888"],
	"grove": ["spores", 0, "60f0e0"], "turf": ["volts", 0, "a080ff"],
}
const WHEEL := [0, 28, 9, 26, 30, 11, 7, 20, 32, 17, 5, 22, 34, 15, 3, 24, 36, 13, 1, 0, 27, 10, 25, 29, 12, 8, 19, 31, 18, 6, 21, 33, 16, 4, 23, 35, 14, 2]

var _arena                        # arena_3d.gd
var _view: SubViewport
var _cam: Camera3D
var _marks: Array = []            # [what, where, how big]
var _parts: Array = []            # [mover, where its middle is, how big]
var _ground: Array = ["dust", 3, "c0b0a0"]
var _bursts := 0
var _knocked := {}                # prop -> how often lately
var _hand := false                # the pointer's a hand
var _last := Vector2.INF
var _last_at := 0.0
var _ball: Node3D
var _k := 1.0                     # everything this many times as big
var _busy := {}                   # touch mark -> when it can go again


static func make(arena) -> Node:
	var t := (load("res://scripts/duel/arena_touch.gd") as GDScript).new() as Node
	t._arena = arena
	t._view = arena._view
	t._cam = arena._cam
	t._k = arena._puff_scale
	t._ground = GROUND.get(arena._id, t._ground)
	for n: Node3D in arena._set.find_children("Touch_*", "Node3D", true, false):
		var p := str(n.name).split("_")
		if TOUCH.has(p[1]):
			t._marks.append([p[1], n.global_position, float(p[2]) / 100.0])
	for m in arena._movers:
		if m[1] in ["table", "roof"]:
			continue
		var box := AABB()
		for mi: MeshInstance3D in m[0].find_children("*", "MeshInstance3D", true, false):
			var b: AABB = m[0].global_transform.affine_inverse() * mi.global_transform * mi.get_aabb()
			box = b if box.size == Vector3.ZERO else box.merge(b)
		t._parts.append([m, box.get_center(), clampf(box.size.length() * 0.42, 0.22, 1.5)])
	return t


func _exit_tree() -> void:
	_point(false)


# ── Finding what's there ─────────────────────────────────────────────────────

func _ray(at: Vector2) -> Array:
	var p := at * Vector2(_view.size) / FRAME
	return [_cam.project_ray_origin(p), _cam.project_ray_normal(p)]


## How far a point is from the ray, against how big the thing there is: under 1 is on it.
func _off(ray: Array, where: Vector3, big: float) -> float:
	var to: Vector3 = where - ray[0]
	return (to - ray[1] * to.dot(ray[1])).length() / big


## Where on the ground that is.
func ground_at(at: Vector2) -> Vector3:
	var ray := _ray(at)
	return ray[0] + ray[1] * (-(ray[0] as Vector3).y / minf((ray[1] as Vector3).y, -0.05))


## What's under the pointer: ["prop", which], ["mark", which], ["part", which], ["folk", which] or [].
func under(at: Vector2) -> Array:
	var ray := _ray(at)
	var best := 1.0
	var out := []
	if _arena.props and is_instance_valid(_arena.props):
		for p in _arena.props._props:
			if not p.broken:
				var o := _off(ray, p.pivot.position + Vector3(0, 0.5 * p.big, 0), 0.62 * p.big)
				if o < best:
					best = o * 0.6
					out = ["prop", p]
	for i in _marks.size():
		var o := _off(ray, _marks[i][1], _marks[i][2])
		if o < best:
			best = o
			out = ["mark", i]
	for q in _parts:
		var n: Node3D = q[0][0]
		if n.is_visible_in_tree():
			var o := _off(ray, n.global_transform * (q[1] as Vector3), q[2])
			if o < best:
				best = o
				out = ["part", q]
	if _arena.folk and (out.is_empty() or out[0] != "prop"):
		var who: Array = _arena.folk.under(ray)
		if who and (who[0] < best or out[0] == "mark"):       # (somebody's in front of what they stand at)
			out = ["folk", who[1]]
	return out


# ── The pointer ──────────────────────────────────────────────────────────────

func _point(on: bool) -> void:
	if on != _hand:
		_hand = on
		Input.set_default_cursor_shape(Input.CURSOR_POINTING_HAND if on else Input.CURSOR_ARROW)


## The pointer's over the arena at this spot (free: no card or panel there). What hangs or grows there stirs as it passes; water ripples.
func over(at: Vector2, free: bool) -> void:
	if not free:
		_point(false)
		return
	var now := Time.get_ticks_msec() / 1000.0
	if now - _last_at < 0.06:
		return
	var moved := at.distance_to(_last) if _last != Vector2.INF else 0.0
	_last_at = now
	var what := under(at)
	_point(not what.is_empty())
	if what and what[0] == "part" and moved > 6.0:
		var m: Array = what[1][0]
		m[5] = maxf(m[5], 0.22)
	if int(_ground[1]) == 1 and moved > 34.0 and what.is_empty():
		_mark(ground_at(at), 1, Color(_ground[2]), 0.45, 0.9, 0.35)
	if moved > 6.0 or _last == Vector2.INF:
		_last = at


## A click. What answered it: [mark | part | prop, which one], or [] (the ground).
func poke(at: Vector2) -> Array:
	var what := under(at)
	if _arena.critters:
		_arena.critters.near(ground_at(at), 0.5)
	if what.is_empty():
		var g := ground_at(at)
		_puff(_ground[0], g, 0.55)
		if int(_ground[1]) >= 0:
			_mark(g, int(_ground[1]), Color(_ground[2]), 0.9 if int(_ground[1]) != 2 else 0.6, 3.5 if int(_ground[1]) == 2 else 0.9)
		_stir(g, 1.6, 0.5)
		Sfx.play_at("click", at, self, -10.0, 0.6)
		return []
	match what[0]:
		"prop":
			_knock(what[1], at)
			return ["prop", _arena.props._props.find(what[1])]
		"mark":
			_touch(what[1], at)
			return what
		"folk":
			_greet(what[1], at)
			return what
	_play(what[1], at)
	return ["part", _parts.find(what[1])]


## The other player clicked it (the same set stands on their screen).
func answer(on: String, n: int) -> void:
	match on:
		"prop":
			if _arena.props and n < _arena.props._props.size() and not _arena.props._props[n].broken:
				var p: Dictionary = _arena.props._props[n]
				_knock(p, _on_screen(p.pivot.position))
		"mark":
			if n < _marks.size():
				_touch(n, _on_screen(_marks[n][1]))
		"folk":
			if _arena.folk:
				_greet(n, Vector2.INF)
		"part":
			if n < _parts.size():
				_play(_parts[n], _on_screen(_parts[n][0][0].global_transform * (_parts[n][1] as Vector3)))


## Somebody there was clicked: they're up and shouting (arena_folk.gd).
func _greet(n: int, at: Vector2) -> void:
	if not _arena.folk.touch(n):
		return
	Sfx.play_at("amb_crowd", at if at != Vector2.INF else _on_screen(_arena.folk.middle(n)), self, -12.0, randf_range(1.1, 1.3))


func _play(part: Array, at: Vector2) -> void:
	var m: Array = part[0]
	m[5] = 1.4
	var where: Vector3 = m[0].global_transform * (part[1] as Vector3)
	_near_lamp(where, 1.6)
	match m[1]:
		"flame", "wisp":
			_puff("fire", where, 0.8)
			Sfx.play_at("draw", at, self, -4.0, 0.5)
		"swim":
			_puff("water", where, 0.7)
			_mark(where, 1, Color("d8fff4"), 1.2, 1.1)
			Sfx.play_at("draw", at, self, -6.0, 0.9)
		"sway", "float":
			_puff(_ground[0], where, 0.6)
			Sfx.play_at("draw", at, self, -8.0, 1.2)
		"cheer":
			Sfx.play_at("hit", at, self, -8.0, 1.3)
		_:
			_puff("sparks", where, 0.5)
			Sfx.play_at("hit", at, self, -8.0, 1.4)


func _knock(p: Dictionary, at: Vector2) -> void:
	var key := str(p.pivot.get_instance_id())
	_knocked[key] = int(_knocked.get(key, 0)) + 1
	get_tree().create_timer(6.0).timeout.connect(func(): _knocked[key] = maxi(0, int(_knocked.get(key, 0)) - 1))
	var props = _arena.props
	var where: Vector3 = p.pivot.position + Vector3(0, 0.4 * p.big, 0)
	if _knocked[key] >= KNOCKS and p.has("cut"):
		props._wake()
		props.smash(p)
		_puff("dust", where, 1.2)
		_puff("sparks", where, 0.8)
		_mark(p.pivot.position, 3, Color("d0c0b0"), 1.8, 1.0)
		_arena.shake(0.35)
		return
	props._wake()
	var side := 1.0 if at.x < _on_screen(where).x else -1.0      # (it goes away from where it's hit)
	p.vel += Vector2(-side * randf_range(2.6, 3.6), randf_range(-1.2, 0.4))
	p.vy = maxf(p.vy, 1.7)
	p.swing_vel += 7.0 * side
	_puff("dust", p.pivot.position, 0.5)
	_near_lamp(where, 1.2)
	Sfx.play_at("hit", at, self, -6.0, randf_range(0.9, 1.2) + 0.08 * _knocked[key])


func _on_screen(where: Vector3) -> Vector2:
	return _cam.unproject_position(where) * FRAME / Vector2(_view.size)


func _touch(i: int, at: Vector2) -> void:
	var now := Time.get_ticks_msec()
	if now < int(_busy.get(i, 0)):
		return
	var what: String = _marks[i][0]
	var where: Vector3 = _marks[i][1]
	var t: Dictionary = TOUCH[what]
	_busy[i] = now + (3500 if t.has("do") else 450)
	for p in t.get("puffs", []):
		_puff(p, where, 0.6 + 0.5 * float(_marks[i][2]))
	if t.has("mark"):
		_mark(Vector3(where.x, 0, where.z), t.mark[0], Color(t.mark[1]), t.mark[2], 1.3)
	var s: Array = t.get("sound", ["click", 1.0, 0])
	Sfx.play_at(s[0], at, self, s[2] - 4.0, float(s[1]) * randf_range(0.95, 1.05))
	if t.has("shake"):
		_arena.shake(t.shake)
	if t.has("stir"):
		_stir(where, t.stir, 1.3)
	if t.has("lamps"):
		_near_lamp(where, 2.4, t.has("blink"))
	match t.get("do", ""):
		"birds":
			_birds(where)
		"fish":
			_fish(where)
		"roulette":
			_roulette()
		"cheer":
			_arena._gust = maxf(_arena._gust, 1.0)


# ── The fight ────────────────────────────────────────────────────────────────

## A card lands or a blow falls here: the ground gives, what's near rocks.
func strike(at: Vector2, power: float, col := Color.WHITE) -> void:
	var g := ground_at(at)
	_puff(_ground[0], g, 0.5 + 0.8 * power)
	var kind := int(_ground[1])
	_mark(g, 3 if kind == 2 and power < 0.7 else kind, Color(_ground[2]).lerp(col, 0.4), 0.8 + 1.7 * power, 5.0 if kind == 2 and power >= 0.7 else 0.9, 0.5 + 0.5 * power)
	_stir(g, 1.5 + 4.0 * power, power)


## Everything loose within reach of here moves.
func _stir(where: Vector3, reach: float, power: float) -> void:
	for q in _parts:
		var n: Node3D = q[0][0]
		var d := Vector2(n.global_position.x - where.x, n.global_position.z - where.z).length()
		if d < reach:
			q[0][5] = maxf(q[0][5], power * (1.0 - 0.6 * d / reach))


# ── What it looks like ───────────────────────────────────────────────────────

func _puff(kind: String, where: Vector3, k := 1.0) -> void:
	if _bursts >= MOST or _arena._eased >= 5 or Game.arena_level() < 0.3:
		return
	var f: Dictionary = PUFFS[kind]
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.92 if f.life < 1.5 else 0.7
	p.amount = maxi(4, int(f.n * clampf(k, 0.4, 1.5) * (0.5 if _arena._eased >= 3 else 1.0)))
	p.lifetime = f.life
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = (0.16 * k + (0.25 if f.life > 1.5 else 0.0)) * _k
	p.direction = Vector3.UP
	p.spread = rad_to_deg(atan2(f.wide, maxf(0.1, f.up))) + 12.0
	p.initial_velocity_min = Vector2(f.up, f.wide).length() * 0.35 * sqrt(k) * sqrt(_k) * (1.6 if _k > 1.0 else 1.0)
	p.initial_velocity_max = Vector2(f.up, f.wide).length() * 1.1 * sqrt(k) * sqrt(_k) * (1.6 if _k > 1.0 else 1.0)
	p.gravity = Vector3(0, -f.fall * (2.0 if _k > 1.0 else 1.0), 0)
	p.damping_min = 0.4
	p.damping_max = 1.2
	p.angle_max = 360.0
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.2
	var grow := Curve.new()
	grow.add_point(Vector2(0, 0.6 if f.has("soft") else 1.0))
	grow.add_point(Vector2(0.3, 1.0))
	grow.add_point(Vector2(1, 1.5 if f.has("soft") and not f.has("add") else 0.0))
	p.scale_amount_curve = grow
	var own := Gradient.new()
	own.offsets = PackedFloat32Array(range(f.cols.size()).map(func(i): return float(i) / maxf(1.0, f.cols.size() - 1)))
	own.colors = PackedColorArray(f.cols.map(func(c): return Color(c)))
	p.color_initial_ramp = own
	var fade := Gradient.new()
	var a: float = f.get("soft", 1.0)
	fade.offsets = PackedFloat32Array([0.0, 0.12, 0.6, 1.0])
	fade.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, a), Color(1, 1, 1, a * 0.7), Color(1, 1, 1, 0)])
	p.color_ramp = fade
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * float(f.size) * _k * (1.0 if f.has("soft") else 1.5 if f.has("add") else 1.0)
	quad.material = _dust_mat(f.has("add"), f.has("add") or f.has("soft"))
	p.mesh = quad
	p.position = where + Vector3(0, 0.05, 0)
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_view.add_child(p)
	p.emitting = true
	_bursts += 1
	get_tree().create_timer(f.life + 0.3).timeout.connect(func():
		_bursts -= 1
		if is_instance_valid(p):
			p.queue_free())


static var _mats := {}
static func _dust_mat(add: bool, soft: bool) -> StandardMaterial3D:
	var key := [add, soft]
	if not _mats.has(key):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.vertex_color_use_as_albedo = true
		m.vertex_color_is_srgb = true
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.billboard_keep_scale = true
		if add:
			m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		if soft:
			m.albedo_texture = Totem.glow()
		_mats[key] = m
	return _mats[key]


## Something left on the ground (mark3d.gdshader), r metres across.
func _mark(where: Vector3, kind: int, col: Color, r: float, secs: float, strong := 1.0) -> void:
	if kind < 0 or _bursts >= MOST:
		return
	var mi := MeshInstance3D.new()
	var q := PlaneMesh.new()
	q.size = Vector2.ONE * r * 2.0 * (_k * 0.6 if _k > 1.0 else 1.0)
	mi.mesh = q
	var m := ShaderMaterial.new()
	m.shader = MARK
	m.set_shader_parameter("tint", col)
	m.set_shader_parameter("kind", kind)
	m.set_shader_parameter("strong", strong * (1.0 if kind > 0 else lerpf(0.35, 1.0, Game.flash_level())))
	m.set_shader_parameter("seed", randf() * 40.0)
	mi.material_override = m
	mi.position = Vector3(where.x, 0.055 if _k == 1.0 else 0.3, where.z)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_view.add_child(mi)
	_bursts += 1
	var t := mi.create_tween()
	t.tween_method(func(v: float): m.set_shader_parameter("gone", v), 0.0, 1.0, secs)
	t.tween_callback(func():
		_bursts -= 1
		mi.queue_free())


## The lamp nearest here flares, or stutters.
func _near_lamp(where: Vector3, reach: float, blink := false) -> void:
	var best: Array = []
	var near := reach
	for l in _arena._lamps:
		var d: float = l[0].global_position.distance_to(where)
		if d < near:
			near = d
			best = l
	if best.is_empty():
		return
	_arena.throw_light(best[0].global_position, best[0].light_color, 1.6)
	var up := 1.0 + 1.8 * Game.flash_level()
	var t: Tween = best[0].create_tween()
	if blink and not Game.photosafe():
		for v in [0.1, 1.4, 0.0, 0.8, 0.2]:
			t.tween_property(best[0], "light_energy", best[1] * v, 0.06)
	t.tween_property(best[0], "light_energy", best[1] * up, 0.08)
	t.tween_property(best[0], "light_energy", best[1], 0.8).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


# ── Turns of their own ───────────────────────────────────────────────────────

func _birds(where: Vector3) -> void:
	for i in 7:
		var b := Node3D.new()
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(["7c7e8c", "50525e", "a8a8b0"][i % 3])
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var wings := []
		for s in [-1.0, 1.0]:
			var st := SurfaceTool.new()
			st.begin(Mesh.PRIMITIVE_TRIANGLES)
			for v in [Vector3(0, 0, -0.10), Vector3(0.30 * s, 0, 0.02), Vector3(0, 0, 0.12)]:
				st.set_normal(Vector3.UP)
				st.add_vertex(v)
			var w := MeshInstance3D.new()
			w.mesh = st.commit()
			w.material_override = m
			b.add_child(w)
			wings.append(w)
		var body := MeshInstance3D.new()
		var ball := SphereMesh.new()
		ball.radius = 0.055
		ball.height = 0.11
		ball.radial_segments = 8
		ball.rings = 4
		body.mesh = ball
		body.scale = Vector3(0.8, 0.8, 2.2)
		body.material_override = m
		b.add_child(body)
		b.position = where + Vector3(randf_range(-0.6, 0.6), 0, randf_range(-0.4, 0.4)) * _k
		b.scale = Vector3.ONE * _k * 0.7
		_view.add_child(b)
		var away := Vector3(randf_range(-1, 1) - signf(where.x) * 0.9, randf_range(0.9, 1.5), randf_range(-1.4, -0.2)).normalized() * 9.0 * _k
		var from := b.position
		var beat := randf_range(15.0, 19.0)
		var t := b.create_tween()
		t.tween_method(func(v: float):
			var p := from + away * v * v + Vector3(sin(v * 6.0 + i) * 0.25, 0, 0)
			if p.distance_to(b.position) > 0.001:
				b.look_at_from_position(p, p + (p - b.position), Vector3.UP)
				b.scale = Vector3.ONE * (1.0 if _k == 1.0 else _k * 0.7)
			for j in 2:
				wings[j].rotation.z = sin(v * beat * 5.0 + i) * 0.9 * (1.0 if j else -1.0), 0.0, 1.0, 2.0 + 0.1 * i).set_delay(0.04 * i)
		t.tween_callback(b.queue_free)


func _fish(where: Vector3) -> void:
	var f := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.09
	s.height = 0.18
	f.mesh = s
	f.scale = Vector3(2.4, 0.9, 0.45)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color("9cb0bc")
	m.metallic = 0.6
	m.roughness = 0.25
	f.material_override = m
	_view.add_child(f)
	var t := f.create_tween()
	t.tween_method(func(v: float):
		f.position = where + Vector3(v * 0.9 - 0.45, 1.5 * 4.0 * v * (1.0 - v), 0)
		f.rotation.z = lerpf(1.0, -1.2, v) + sin(v * 40.0) * 0.12, 0.0, 1.0, 0.75)
	t.tween_callback(func():
		_puff("water", where + Vector3(0.45, 0, 0), 0.7)
		f.queue_free())


## The ball goes round the big wheel in the floor, slows, drops into a number.
func _roulette() -> void:
	if _ball and is_instance_valid(_ball):
		return
	var b := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.085
	s.height = 0.17
	b.mesh = s
	var m := StandardMaterial3D.new()
	m.albedo_color = Color("f4f0e8")
	m.roughness = 0.15
	b.material_override = m
	_view.add_child(b)
	_ball = b
	var slot := randi() % WHEEL.size()
	var end := PI / 2.0 - TAU * (slot + 0.5) / WHEEL.size()
	var from := end + TAU * 5.0 + randf() * 0.4
	var t := b.create_tween()
	t.tween_method(func(v: float):
		var e := 1.0 - pow(1.0 - v, 2.6)
		var a := lerpf(from, end, e)
		var r := lerpf(3.78, 3.02, smoothstep(0.72, 1.0, v))
		var hop := absf(sin(v * 60.0)) * 0.16 * smoothstep(0.72, 0.80, v) * (1.0 - smoothstep(0.82, 1.0, v))
		b.position = Vector3(r * cos(a), 0.11 + hop, -1.2 - r * sin(a)), 0.0, 1.0, 4.2)
	t.tween_callback(func():
		_puff("coins", b.position, 0.8)
		_mark(b.position, 0, Color("ffd070"), 1.0, 1.0)
		Sfx.play_at("karat", _on_screen(b.position), self, -8.0)
		var say := Label.new()
		var n: int = WHEEL[slot]
		say.text = str(n)
		say.add_theme_font_size_override("font_size", 54)
		say.add_theme_color_override("font_color", Color("40d080") if n == 0 else Color("ff5060") if slot % 2 else Color("f4ecd8"))
		say.add_theme_color_override("font_outline_color", Color.BLACK)
		say.add_theme_constant_override("outline_size", 10)
		say.mouse_filter = Control.MOUSE_FILTER_IGNORE
		say.position = _on_screen(b.position) - Vector2(24, 80)
		_arena.add_child(say)
		var u := say.create_tween()
		u.tween_property(say, "position:y", say.position.y - 34.0, 1.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		u.parallel().tween_property(say, "modulate:a", 0.0, 0.5).set_delay(1.1)
		u.tween_callback(say.queue_free))
	t.tween_interval(2.4)
	t.tween_property(b, "scale", Vector3.ONE * 0.01, 0.3)
	t.tween_callback(b.queue_free)
