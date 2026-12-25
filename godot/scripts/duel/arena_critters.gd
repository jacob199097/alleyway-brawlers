extends Node
## An arena's animals: rats along its walls, a cat out for a stroll, pigeons and crows that fly up when a blow lands and come back when it's quiet,
## penguins, crabs, moths round the lamps. They live in the set itself (arena_3d.gd), so what's in front of them hides them, and keep away from where the
## cards go. data/critters.json: which live where and how each goes about; data/critter_ground.json: where there's room for them
## (tools/blender/critter_ground.py); the models tools/blender/make_critters.py, moved by critter3d.gdshader.
## Only for show. (No class_name: a patch can't add one. Use preload.)

const Totem := preload("res://scripts/duel/totem.gd")
const Loose := preload("res://scripts/duel/arena_loose.gd")
const Holiday := preload("res://scripts/holiday.gd")
const DATA := "res://data/critters.json"
const GROUND := "res://data/critter_ground.json"
const MODELS := "res://assets/models/prop_critters.glb"
const SHADER := preload("res://shaders/critter3d.gdshader")
const SHADE := preload("res://shaders/critter_shade.gdshader")
const CARDS := Rect2(0.285, 0.10, 0.545, 0.76)        # what the cards cover, of the screen: nobody goes there ...
const CARDS_FFA := Rect2(0.255, 0.04, 0.545, 0.74)    # ... and in a free-for-all
const SHOWN := [Rect2(0.235, 0.02, 0.655, 0.93)]      # where it isn't covered by the plates and buttons ...
const BESIDE := [Rect2(0.212, 0.04, 0.073, 0.73), Rect2(0.285, 0.762, 0.565, 0.072), Rect2(0.285, 0.83, 0.108, 0.13), Rect2(0.748, 0.83, 0.110, 0.15), Rect2(0.832, 0.03, 0.030, 0.90)]
const ENOUGH := 60                                    # ... and beside a 1v1's cards, round the hand: they stop there, if there's this much room (squares)
const KERB := 0.17                                    # walkers go no higher
const FLEE := 1.7                                     # a fright: this much faster

static var _all := {}
static var _lands := {}

var _arena
var _r := RandomNumberGenerator.new()
var _at := Vector2.ZERO              # the ground, in squares: where its first one starts, how many, how big
var _many := Vector2i.ZERO
var _big := 0.16
var _high := PackedFloat32Array()    # how high it is there, -1: there's nothing to stand on
var _seen := PackedByteArray()
var _plot := PackedInt32Array()      # which stretch of ground it's on (-1: too small a one to walk on)
var _roads: AStarGrid2D
var _stands: Array = []              # squares to stop at, on the ground, in sight ...
var _walls: Array = []               # ... those of them along something
var _perches: Array = []             # ... those up on something
var _hides: Array = []               # and out of sight
var _them: Array = []                # every one of them, as a dictionary
var _shades: MultiMesh
var _t := 0.0
var _wide := false                   # a free-for-all
var _quiet := 0.0                    # nothing's banged for this long


static func _read(file: String) -> Dictionary:
	var d = JSON.parse_string(FileAccess.get_file_as_string(file)) if FileAccess.file_exists(file) else null
	return d if d is Dictionary else {}


## Those of an arena, or null if none live there (or there's nothing to show them with).
static func make(arena, id: String, reel: String, wide: bool) -> Node:
	if Game.arena_level() < 0.3 or not ResourceLoader.exists(MODELS):
		return null
	if _all.is_empty():
		_all = _read(DATA)
		_lands = _read(GROUND)
	var season := reel.trim_prefix(id + "_") if reel != id else ""
	var who: Dictionary = _all.get("seasons", {}).get(season, {}).get(id, _all.get("arenas", {}).get(id, {}))
	var land: Dictionary = _lands.get(reel, _lands.get(id, {}))
	if who.is_empty() or land.is_empty():
		return null
	var c := (load("res://scripts/duel/arena_critters.gd") as GDScript).new() as Node
	c._arena = arena
	c._r.randomize()
	c._wide = wide
	c._survey(land, CARDS_FFA if wide else CARDS, _all.get("wet", {}).get(reel, _all.get("wet", {}).get(id, []) if season == "" else []))
	c._bring(who)
	return c


# ── The ground ───────────────────────────────────────────────────────────────

func _square(p: Vector3) -> Vector2i:
	return Vector2i(int((p.x - _at.x) / _big), int((p.z - _at.y) / _big))


func _place(q: Vector2i) -> Vector3:
	return Vector3(_at.x + (q.x + 0.5) * _big, maxf(0.0, _high[q.y * _many.x + q.x]), _at.y + (q.y + 0.5) * _big)


func _in(q: Vector2i) -> bool:
	return q.x >= 0 and q.y >= 0 and q.x < _many.x and q.y < _many.y


## wet: parts of the screen where the ground's water: only what stands out of it will do.
func _survey(land: Dictionary, cards: Rect2, wet: Array) -> void:
	_at = Vector2(land.at[0], land.at[1])
	_many = Vector2i(land.many[0], land.many[1])
	_big = float(land.big)
	var n := _many.x * _many.y
	var map := Marshalls.base64_to_raw(str(land.map)).decompress(n, FileAccess.COMPRESSION_DEFLATE)
	_high.resize(n)
	_seen.resize(n)
	if map.size() < n:
		_high.fill(-1.0)
		return
	for i in n:
		_high[i] = -1.0 if map[i] == 0 else float((map[i] - 1) >> 1) * 0.04
		_seen[i] = 0 if map[i] == 0 else (map[i] - 1) & 1
	# (a pebble's no wall: a square with room nearly all round it can be crossed)
	var was := _high.duplicate()
	for y in range(1, _many.y - 1):
		for x in range(1, _many.x - 1):
			var i := y * _many.x + x
			if was[i] >= 0.0:
				continue
			var about := 0
			var sum := 0.0
			for d in [-1, 1, -_many.x, _many.x, -_many.x - 1, -_many.x + 1, _many.x - 1, _many.x + 1]:
				if was[i + d] >= 0.0 and was[i + d] < KERB:
					about += 1
					sum += was[i + d]
			if about >= 5:
				_high[i] = sum / about + 0.02
	# What stands there and isn't in the set: people, the three that break, the loose things
	var table: Dictionary = _arena._about(_arena._id).get("table", {})
	var props: Array = []
	if _arena.props and is_instance_valid(_arena.props):
		for p in _arena.props._props:
			props.append([p.pivot.position, 0.5 * p.big])
	if _arena.folk:
		for w in _arena.folk._who:
			if w.kind in ["reel", "round"]:
				props.append([w.at, 0.42])
	for h in Loose.HOMES + Loose.THEIRS:
		props.append([_arena.touch.ground_at(h), 0.34])
	for p in props:
		var a := _square(p[0] - Vector3(p[1], 0, p[1]))
		var b := _square(p[0] + Vector3(p[1], 0, p[1]))
		for y in range(maxi(a.y, 0), mini(b.y, _many.y - 1) + 1):
			for x in range(maxi(a.x, 0), mini(b.x, _many.x - 1) + 1):
				if Vector2(_place(Vector2i(x, y)).x - p[0].x, _place(Vector2i(x, y)).z - p[0].z).length() < p[1]:
					_high[y * _many.x + x] = -1.0
	# (a bit of ground all by itself, between two cracks or behind a rock, is no good to walk on)
	_plot.resize(n)
	var plots := 0
	for i in n:
		if _plot[i] == 0 and _high[i] >= 0.0 and _high[i] <= KERB:
			plots += 1
			var todo := PackedInt32Array([i])
			_plot[i] = plots
			var at := 0
			while at < todo.size():
				var j := todo[at]
				at += 1
				for d in [-1, 1, -_many.x, _many.x]:
					var m: int = j + d
					if m >= 0 and m < n and _plot[m] == 0 and _high[m] >= 0.0 and _high[m] <= KERB and (absi(d) > 1 or m / _many.x == j / _many.x):
						_plot[m] = plots
						todo.append(m)
			if todo.size() < 50:
				for j in todo:
					_plot[j] = -1
	# Where can they go, and where stop?
	_roads = AStarGrid2D.new()
	_roads.region = Rect2i(Vector2i.ZERO, _many)
	_roads.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_roads.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_roads.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_roads.update()
	var sees: Projection = _arena._seen(table)
	var best := [[], [], []]                          # (the best of _stands, _walls and _perches)
	for y in _many.y:
		for x in _many.x:
			var q := Vector2i(x, y)
			var i := y * _many.x + x
			var h := _high[i]
			var p := _place(q)
			var s := sees * Vector4(p.x, p.y, p.z, 1.0)
			var on := Vector2(s.x, -s.y) / s.w * 0.5 + Vector2(0.5, 0.5)
			var clear := h >= 0.0 and not cards.has_point(on)
			if clear and h <= KERB and wet.any(func(a): return Rect2(a[0], a[1], a[2] - a[0], a[3] - a[1]).has_point(on)):
				clear = false
			var low := clear and h <= KERB and _plot[i] > 0
			_roads.set_point_solid(q, not low)
			if h < 0.0 or not clear or x < 1 or y < 1 or x >= _many.x - 1 or y >= _many.y - 1:
				continue
			var flat := 0
			for d in [-1, 1, -_many.x, _many.x, -_many.x - 1, -_many.x + 1, _many.x - 1, _many.x + 1]:
				if absf(_high[i + d] - h) < 0.09:
					flat += 1
			if low:
				_roads.set_point_weight_scale(q, 1.0 if flat < 8 else 2.2)      # (they keep to the walls)
			if _seen[i] and SHOWN.any(func(a): return a.has_point(on)):
				var kind := 0 if low and flat >= 7 else 1 if low and flat >= 4 else 2 if h > KERB and flat >= 3 else -1
				if kind >= 0:
					[_stands, _walls, _perches][kind].append(q)
					if not _wide and BESIDE.any(func(a): return a.has_point(on)):
						best[kind].append(q)
			elif low and flat >= 3:
				_hides.append(q)
	if best[0].size() + best[1].size() >= ENOUGH:
		_stands = best[0]
		_walls = best[1]
	if best[2].size() >= ENOUGH / 4:
		_perches = best[2]


# ── Who's there ──────────────────────────────────────────────────────────────

func _bring(who: Dictionary) -> void:
	var from: Node3D = (load(MODELS) as PackedScene).instantiate()
	var total := 0
	for kind in who:
		var mi := from.find_child(kind, true, false) as MeshInstance3D
		var about: Dictionary = _all.kinds.get(kind, {})
		if not mi or about.is_empty():
			continue
		var m := ShaderMaterial.new()
		m.shader = SHADER
		var pivots := PackedVector3Array()
		pivots.resize(13)
		for e: Node3D in from.find_children("P_%s_*" % kind, "Node3D", true, false):
			pivots[int(str(e.name).get_slice("_", 2))] = e.position
		m.set_shader_parameter("pivot", pivots)
		for k in ["stride", "bob", "waddle", "wriggle", "hop", "crawl", "beat"]:
			if about.has(k):
				m.set_shader_parameter(k, float(about[k]))
		if not _arena._film.is_empty():
			m.set_shader_parameter("pic", _arena._film[0].get_shader_parameter("pic"))
			m.set_shader_parameter("seen", _arena._film[0].get_shader_parameter("seen"))
		_arena._film.append(m)                      # (blows and lamps light them too)
		var many := _lot(mi.mesh, m, int(who[kind]))
		var home := Vector3.INF
		for n in int(who[kind]):
			var w := {"kind": kind, "about": about, "way": str(about.way), "many": many, "n": n, "i": total, "p": Vector3.ZERO, "yaw": _r.randf() * TAU, "step": _r.randf(), "going": 0.0,
				"fly": 0.0, "head": 0.0, "nod": 0.0, "path": PackedVector3Array(), "wait": 0.0, "fast": 1.0, "out": true, "up": 0.0, "size": _r.randf_range(0.92, 1.08) * float(about.get("big", 1.0)), "state": "rest"}
			_settle(w, home)
			if w.way in ["flock", "roam", "leap"] and home == Vector3.INF:
				home = w.p
			_them.append(w)
			total += 1
	from.free()
	if total == 0:
		return
	var quad := QuadMesh.new()
	quad.orientation = PlaneMesh.FACE_Y
	var m := ShaderMaterial.new()
	m.shader = SHADE
	_shades = _lot(quad, m, total)
	for w in _them:
		_draw_one(w)


func _lot(mesh: Mesh, m: Material, n: int) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.use_colors = true                             # (without: the mesh's own colours come out black)
	mm.mesh = mesh
	mm.instance_count = n
	for k in n:
		mm.set_instance_color(k, Color.WHITE)
	var i := MultiMeshInstance3D.new()
	i.multimesh = mm
	i.material_override = m
	i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	i.custom_aabb = AABB(Vector3(-60, -10, -60), Vector3(120, 60, 120))
	_arena._view.add_child(i)
	return mm


func _any(from: Array) -> Vector2i:
	return from[_r.randi() % from.size()]


## Is somebody there, or on the way there?
func _taken(q: Vector2i, w: Dictionary) -> bool:
	var p := _place(q)
	for v in _them:
		if v != w and v.state != "none" and v.has("goal"):
			if Vector2(v.goal.x - p.x, v.goal.z - p.z).length() < 1.35 * (float(v.about.get("room", 0.14)) + float(w.about.get("room", 0.14))) + 0.08:
				return true
	return false


## A place of this list, near there if there's one (within far), with nobody on it.
func _near_to(from: Array, where: Vector3, far: float, w: Dictionary) -> Vector2i:
	var best := _any(from)
	var d := INF
	for k in 24:
		var q := _any(from)
		var off := absf(_place(q).distance_to(where) - far * 0.5)
		if off < d and _taken(q, w):
			continue
		if off < d:
			d = off
			best = q
	return best


## Where it starts.
func _settle(w: Dictionary, home: Vector3) -> void:
	match w.way:
		"scurry", "stroll":
			var from: Array = _hides if _hides else _walls + _stands
			if from.is_empty():
				w.state = "none"
				return
			w.p = _place(_any(from))
			w.out = false
			w.wait = _r.randf_range(0.5, 9.0) if w.way == "scurry" else _r.randf_range(0.0, 5.0)
		"roam":
			var from: Array = _stands if _stands else _walls
			if from.is_empty():
				w.state = "none"
				return
			w.p = _place(_any(from) if home == Vector3.INF else _near_to(from, home, 2.4, w))
			w.home = w.p
			w.goal = w.p
			w.wait = _r.randf_range(0.2, 4.0)
		"flock", "leap":
			w.home = home
			var from := _landings(w)
			if from.is_empty():
				w.state = "none"
				return
			w.p = _place(_any(from) if home == Vector3.INF else _near_to(from, home, 2.0, w))
			w.home = w.p
			w.goal = w.p
			w.wait = _r.randf_range(0.2, 3.0)
		"flutter":
			var from: Array = _stands + _walls + _perches
			if from.is_empty():
				w.state = "none"
				return
			w.home = _place(_any(from)) + Vector3(0, _r.randf_range(0.5, 1.3), 0)
			w.p = w.home
			w.wait = _r.randf_range(4.0, 10.0)
		"pass":
			w.state = "away"
			w.wait = _r.randf_range(6.0, 16.0) + w.n * 0.18


## Where a bird comes down: on the ground with the others, or up on something.
func _landings(w: Dictionary) -> Array:
	if _perches and (_r.randf() < 0.45 or _stands.is_empty()):
		return _perches
	return _stands if _stands else _walls


# ── What they do ─────────────────────────────────────────────────────────────

func _process(delta: float) -> void:
	if _arena._eased >= 5 or not _arena._up or _them.is_empty():
		return
	delta = minf(delta, 0.1)
	_t += delta
	_quiet += delta
	for w in _them:
		if w.state == "none":
			continue
		match w.way:
			"scurry", "stroll":
				_hide_and_seek(w, delta)
			"roam":
				_potter(w, delta)
			"flock":
				_bird(w, delta)
			"leap":
				_leap(w, delta)
			"flutter":
				_flutter(w, delta)
			"pass":
				_pass_by(w, delta)
		_draw_one(w)


func _draw_one(w: Dictionary) -> void:
	var there: bool = w.state != "none" and w.state != "away"
	if not there:
		w.many.set_instance_transform(w.n, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), Vector3(0, -50, 0)))
		_shades.set_instance_custom_data(w.i, Color(0, 0, 0, 0))
		return
	var turn := Basis(Vector3.UP, w.yaw)
	if w.up != 0.0:
		turn = turn * Basis(Vector3.RIGHT, w.up)
	w.many.set_instance_transform(w.n, Transform3D(turn.scaled(Vector3.ONE * w.size), w.p))
	w.many.set_instance_custom_data(w.n, Color(w.step, w.going, w.fly, w.head))
	var room := float(w.about.get("room", 0.14))
	var q := _square(w.p)
	var floor_ := maxf(0.0, _high[q.y * _many.x + q.x]) if _in(q) else 0.0
	var off: float = maxf(0.0, w.p.y - floor_)
	_shades.set_instance_transform(w.i, Transform3D(Basis(Vector3.UP, w.yaw).scaled(Vector3(room * 1.5, 1.0, room * 2.2) * (1.0 + off * 0.5)), Vector3(w.p.x, floor_ + 0.022, w.p.z)))
	_shades.set_instance_custom_data(w.i, Color(0.62 / (1.0 + off * 2.2) if off < 3.0 else 0.0, 0, 0, 0))


## The way from here to there, over the ground. False: there's none.
func _set_off(w: Dictionary, to: Vector2i, most := INF) -> bool:
	var from := _square(w.p)
	if not _in(from) or not _in(to):
		return false
	if _roads.is_point_solid(from):                  # (it's been put somewhere tight: the nearest way out)
		var best := INF
		var out := from
		for y in range(maxi(from.y - 4, 0), mini(from.y + 5, _many.y)):
			for x in range(maxi(from.x - 4, 0), mini(from.x + 5, _many.x)):
				var d := Vector2(from).distance_to(Vector2(x, y))
				if d < best and not _roads.is_point_solid(Vector2i(x, y)):
					best = d
					out = Vector2i(x, y)
		from = out
	if _plot[from.y * _many.x + from.x] != _plot[to.y * _many.x + to.x]:
		return false
	var ids := _roads.get_id_path(from, to)
	if ids.size() < 2 or ids.size() * _big > most:
		return false
	var path := PackedVector3Array()
	for k in range(1, ids.size()):
		if k % 2 == 0 or k == ids.size() - 1:        # (every other square: no zigzags)
			path.append(_place(ids[k]))
	w.path = path
	w.goal = path[path.size() - 1]
	return true


## A little farther along its way. True: it's there.
func _walk(w: Dictionary, delta: float, speed: float) -> bool:
	if w.path.is_empty():
		w.going = move_toward(w.going, 0.0, delta * 6.0)
		return true
	var to: Vector3 = w.path[0] - w.p
	var far := Vector2(to.x, to.z).length()
	var go := speed * delta
	var want: float = atan2(-to.x, -to.z) + (PI * 0.5 * float(w.get("side", 1.0)) if w.about.has("crawl") else 0.0)
	w.yaw = lerp_angle(w.yaw, want, 1.0 - exp(-delta * (6.0 + 5.0 * speed)))
	w.going = move_toward(w.going, 1.0, delta * 8.0)
	w.step = fposmod(w.step + go / float(w.about.get("step", 0.2)), 1.0)
	if far <= go or far < 0.02:
		w.p = w.path[0]
		w.path.remove_at(0)
		return w.path.is_empty()
	w.p += to * (go / maxf(far, 0.001))
	return false


## Rats, lizards, cats: out of one hiding place, along the walls, a stop here and there to look about, and in at another.
func _hide_and_seek(w: Dictionary, delta: float) -> void:
	var slow: bool = w.way == "stroll"
	var speed: float = float(w.about.speed) if w.fast <= 1.0 else float(w.about.get("run", w.about.speed * FLEE))
	if w.wait > 0.0:
		w.wait -= delta
		w.going = move_toward(w.going, 0.0, delta * 8.0)
		w.nod -= delta
		if w.nod <= 0.0:
			w.nod = _r.randf_range(0.25, 0.7) if not slow else _r.randf_range(0.9, 2.4)
			w.look = _r.randf_range(-0.6, 0.35)
		w.head = lerpf(w.head, w.get("look", 0.0), 1.0 - exp(-delta * (12.0 if not slow else 4.0)))
		return
	w.head = lerpf(w.head, 0.0, 1.0 - exp(-delta * 8.0))
	if w.path.is_empty():
		if w.fast > 1.0 and w.out:                    # (safe again)
			w.fast = 1.0
		w.out = not w.out
		var to: Array = (_walls + _stands if slow or _walls.is_empty() else _walls) if w.out else _hides
		if to.is_empty():
			to = _walls + _stands
		var got := false
		for k in 24:
			var q := _any(to)
			if _place(q).distance_to(w.p) < 5.5 and _set_off(w, q, 9.0):
				got = true
				break
		if not got:
			w.wait = _r.randf_range(1.0, 3.0)
			w.out = not w.out
			return
		w.stop = _r.randf_range(0.8, 2.6) if not slow else _r.randf_range(2.0, 4.5)
	if _walk(w, delta, speed):
		w.fast = 1.0
		w.wait = (_r.randf_range(1.0, 3.0) if not slow else _r.randf_range(4.0, 11.0)) if w.out else (_r.randf_range(2.5, 11.0) if not slow else _r.randf_range(3.0, 10.0))
	elif w.fast <= 1.0:
		w.stop -= speed * delta
		if w.stop <= 0.0:
			w.stop = _r.randf_range(0.8, 2.6) if not slow else _r.randf_range(2.0, 4.5)
			w.wait = _r.randf_range(0.35, 1.3) if not slow else _r.randf_range(1.5, 5.0)


## Penguins, hares, frogs, crabs: a few steps about their own spot, and a look round.
func _potter(w: Dictionary, delta: float) -> void:
	if w.wait > 0.0:
		w.wait -= delta
		w.going = move_toward(w.going, 0.0, delta * 6.0)
		w.nod -= delta
		if w.nod <= 0.0:
			w.nod = _r.randf_range(0.5, 1.8)
			w.look = _r.randf_range(-0.5, 0.5)
			if _r.randf() < 0.4:
				w.turn = w.yaw + _r.randf_range(-0.8, 0.8)
		w.yaw = lerp_angle(w.yaw, w.get("turn", w.yaw), 1.0 - exp(-delta * 3.0))
		w.head = lerpf(w.head, w.get("look", 0.0), 1.0 - exp(-delta * 5.0))
		return
	if w.path.is_empty():
		var from: Array = _stands if _stands else _walls
		if not _set_off(w, _near_to(from, w.home, float(w.about.get("far", 1.2)), w), 4.0):
			w.wait = _r.randf_range(0.5, 2.0)
			return
		w.side = 1.0 if _r.randf() < 0.5 else -1.0
	w.head = lerpf(w.head, 0.0, 1.0 - exp(-delta * 6.0))
	if _walk(w, delta, float(w.about.speed) if w.fast <= 1.0 else float(w.about.get("run", 1.0))):
		w.fast = 1.0
		w.turn = w.yaw
		w.wait = _r.randf_range(1.2, 6.0)


## Pigeons, crows, gulls: they peck about, now and then one flies over to somewhere else, and at a bang they're all gone for a while.
func _bird(w: Dictionary, delta: float) -> void:
	match w.state:
		"away":
			w.wait -= delta
			if w.wait <= 0.0 and _quiet > 1.2:
				var from := _landings(w)
				w.to = _place(_near_to(from, w.home, 2.0, w))
				var side := 1.0 if w.to.x > 0.0 else -1.0
				_take_off(w, w.to + Vector3(side * _r.randf_range(5.0, 7.0), _r.randf_range(3.5, 5.0), _r.randf_range(-4.0, 1.0)), w.to, 0.4)
		"fly":
			_fly(w, delta)
		_:
			w.fly = move_toward(w.fly, 0.0, delta * 5.0)
			w.up = move_toward(w.up, 0.0, delta * 4.0)
			if w.wait > 0.0:
				w.wait -= delta
				w.going = move_toward(w.going, 0.0, delta * 8.0)
				w.nod -= delta
				if w.nod <= 0.0:                      # (a peck or two, a look round)
					w.pecks = _r.randi() % 4 if w.get("pecks", 0) == 0 else w.pecks - 1
					w.nod = 0.26 if w.pecks > 0 else _r.randf_range(0.5, 1.6)
					w.look = 1.0 if w.pecks % 2 == 1 else _r.randf_range(-0.35, 0.1)
					if w.pecks == 0 and _r.randf() < 0.35:
						w.turn = w.yaw + _r.randf_range(-1.1, 1.1)
				w.yaw = lerp_angle(w.yaw, w.get("turn", w.yaw), 1.0 - exp(-delta * 7.0))
				w.head = lerpf(w.head, w.get("look", 0.0), 1.0 - exp(-delta * 16.0))
				return
			if w.path.is_empty():
				if _r.randf() < 0.16:
					var q := _near_to(_landings(w), w.home, 3.0, w)
					if _over_nothing(w.p, _place(q)):
						_take_off(w, w.p, _place(q), 0.0)
						return
				var on := _square(w.p)
				if not _in(on) or _roads.is_point_solid(on) or not _set_off(w, _near_to(_stands if _stands else _walls, w.p, float(w.about.get("far", 1.2)) * 0.5, w), 1.6):
					w.wait = _r.randf_range(1.0, 3.5)       # (up on something: it stays where it is)
					return
			w.head = lerpf(w.head, 0.25 * sin(w.step * TAU * 2.0), 1.0 - exp(-delta * 20.0))      # (their heads go as they walk)
			if _walk(w, delta, float(w.about.speed)):
				w.turn = w.yaw
				w.wait = _r.randf_range(0.8, 4.5)


## Frogs: they sit, and now and then they're somewhere else: a stone, a root, a bit of ground near there.
func _leap(w: Dictionary, delta: float) -> void:
	if w.state == "fly":
		if w.wait > 0.0:
			w.wait -= delta
			return
		w.flown = minf(1.0, w.flown + delta / w.secs)
		w.p = w.from.lerp(w.to, w.flown) + Vector3(0, w.arch * 4.0 * w.flown * (1.0 - w.flown), 0)
		w.going = sin(w.flown * PI)
		w.step = 0.25                                 # (both legs right out behind)
		w.up = 0.5 * (0.5 - w.flown)
		if w.flown >= 1.0:
			w.state = "rest"
			w.up = 0.0
			w.wait = _r.randf_range(1.5, 7.0) if _r.randf() < 0.7 else 0.25
		return
	w.wait -= delta
	w.going = 0.0
	w.head = 0.10 * sin(_t * 7.0 + w.i) * float(fposmod(_t * 0.4 + w.i * 0.37, 1.0) < 0.6)      # (it croaks)
	w.yaw = lerp_angle(w.yaw, w.get("turn", w.yaw), 1.0 - exp(-delta * 9.0))
	if w.wait > 0.0:
		return
	var from: Array = _perches + _stands + _walls
	var best := Vector3.INF
	for k in 30:
		var p := _place(_any(from))
		var d := p.distance_to(w.p)
		if d > 0.3 and d < 1.5 and absf(p.y - w.p.y) < 0.7 and not _taken(_square(p), w) and (best == Vector3.INF or p.distance_to(w.home) < best.distance_to(w.home) or _r.randf() < 0.3):
			best = p
	if best == Vector3.INF:
		w.wait = _r.randf_range(1.0, 3.0)
		return
	_take_off(w, w.p, best, 0.22)
	w.turn = atan2(w.p.x - best.x, w.p.z - best.z)
	w.yaw = lerp_angle(w.yaw, w.turn, 0.8)
	var far: float = w.p.distance_to(best)
	w.secs = 0.28 + 0.16 * far
	w.arch = 0.10 + 0.16 * far


## Both on the same side of the cards: a bird doesn't cross them.
func _over_nothing(a: Vector3, b: Vector3) -> bool:
	return a.x * b.x > 0.0 or (absf(a.x) < 0.5 and absf(b.x) < 0.5)


func _take_off(w: Dictionary, from: Vector3, to: Vector3, late: float) -> void:
	w.state = "fly"
	w.path = PackedVector3Array()
	w.from = from
	w.to = to
	w.goal = to
	w.wait = late
	w.p = from
	w.flown = 0.0
	w.secs = maxf(0.7, from.distance_to(to) / 3.6)
	w.arch = clampf(Vector2(to.x - from.x, to.z - from.z).length() * 0.22, 0.25, 1.0)


func _fly(w: Dictionary, delta: float) -> void:
	if w.wait > 0.0:
		w.wait -= delta
		return
	w.flown = minf(1.0, w.flown + delta / w.secs)
	var k: float = w.flown
	var e := k * k * (3.0 - 2.0 * k) if w.get("leaves", false) == false else k * k * (2.0 - k)
	var was: Vector3 = w.p
	w.p = w.from.lerp(w.to, e) + Vector3(0, w.arch * 4.0 * e * (1.0 - e), 0)
	var go: Vector3 = w.p - was
	if Vector2(go.x, go.z).length() > 0.0004:
		w.yaw = lerp_angle(w.yaw, atan2(-go.x, -go.z), 1.0 - exp(-delta * 9.0))
		w.up = lerpf(w.up, clampf(atan2(go.y, Vector2(go.x, go.z).length()), -0.6, 0.7), 1.0 - exp(-delta * 7.0))
	w.fly = move_toward(w.fly, 1.0 if k < 0.93 or w.get("leaves", false) else 0.0, delta * 7.0)
	w.going = 0.0
	w.head = lerpf(w.head, 0.0, 1.0 - exp(-delta * 8.0))
	var glides: bool = str(w.kind) == "Gull" and k > 0.35 and k < 0.8
	w.step = fposmod(w.step + delta * float(w.about.get("beats", 5.0)) * (0.12 if glides else 1.0), 1.0)
	if k >= 1.0:
		if w.get("leaves", false):
			w.leaves = false
			w.state = "away"
			w.wait = _r.randf_range(2.5, 8.0)
		else:
			w.state = "rest"
			w.turn = w.yaw
			w.wait = _r.randf_range(0.6, 3.0)


## A bang: up and off, out over the side it's on.
func _scatter(w: Dictionary, late: float) -> void:
	if w.state != "rest":
		return
	var side := 1.0 if w.p.x > 0.0 else -1.0
	w.leaves = true
	_take_off(w, w.p, w.p + Vector3(side * _r.randf_range(5.0, 8.0), _r.randf_range(3.0, 5.0), _r.randf_range(-4.5, 0.5)), late)
	w.secs = _r.randf_range(1.5, 2.1)
	w.arch = 0.3


## Butterflies and moths: about one place for a while, then on to the next.
func _flutter(w: Dictionary, delta: float) -> void:
	w.fly = 1.0
	w.wait -= delta * (3.0 if w.fast > 1.0 else 1.0)
	if w.wait <= 0.0:
		w.wait = _r.randf_range(5.0, 12.0)
		var from: Array = _stands + _walls + _perches
		for k in 6:
			var p := _place(_any(from))
			if _over_nothing(p, w.home):
				w.home = p + Vector3(0, _r.randf_range(0.45, 1.25), 0)
				break
	w.fast = move_toward(w.fast, 1.0, delta * 0.5)
	var s: float = _t * float(w.about.speed) * w.fast * 1.6 + w.i * 7.31
	var to: Vector3 = w.home + Vector3(sin(s * 1.9) * 0.45 + sin(s * 4.3) * 0.16, sin(s * 3.1) * 0.20 + sin(s * 7.7) * 0.07, cos(s * 1.5) * 0.38 + sin(s * 5.1) * 0.14)
	var was: Vector3 = w.p
	w.p = w.p.lerp(to, 1.0 - exp(-delta * 1.6 * w.fast))
	var go: Vector3 = w.p - was
	if Vector2(go.x, go.z).length() > 0.0005:
		w.yaw = lerp_angle(w.yaw, atan2(-go.x, -go.z), 1.0 - exp(-delta * 4.0))
	w.up = 0.35
	w.step = fposmod(w.step + delta * float(w.about.beats) * (0.7 + 0.3 * sin(s * 2.0)) * w.fast, 1.0)


## Bats: a flock of them goes over now and then, down one side of the table.
func _pass_by(w: Dictionary, delta: float) -> void:
	if w.state == "away":
		w.wait -= delta
		if w.wait > 0.0:
			return
		if w.n == 0 or not _them[w.i - 1].has("side_"):
			w.side_ = 1.0 if _r.randf() < 0.5 else -1.0
			w.lane = _r.randf_range(4.2, 5.4)
		else:                                         # (after the one before it)
			w.side_ = _them[w.i - 1].side_
			w.lane = _them[w.i - 1].lane + _r.randf_range(-0.35, 0.35)
		w.state = "over"
		w.flown = 0.0
		w.high = _r.randf_range(1.5, 2.4)
		w.p = Vector3(w.side_ * w.lane, w.high, -10.0)
	w.flown += delta
	w.fly = 1.0
	var was: Vector3 = w.p
	var z: float = -10.0 + float(w.about.speed) * w.flown
	var s: float = w.flown * 3.1 + w.n * 1.9
	w.p = Vector3(w.side_ * (w.lane + 0.55 * sin(s * 0.9)), w.high + 0.22 * sin(s * 2.3), z)
	var go: Vector3 = w.p - was
	w.yaw = atan2(-go.x, -go.z)
	w.up = 0.2
	w.step = fposmod(w.step + delta * float(w.about.beats), 1.0)
	if z > 8.5:
		w.state = "away"
		w.wait = _r.randf_range(16.0, 34.0) if w.n == 0 else _them[w.i - w.n].wait + w.n * 0.18


# ── The match ────────────────────────────────────────────────────────────────

## A big moment: the birds are off, and the rest run for it.
func react(power: float) -> void:
	if power < 0.22:
		return
	_quiet = 0.0
	for w in _them:
		_startle(w, _r.randf_range(0.0, 0.30), power)


## A blow, a card or a click there: whoever's near it.
func near(where: Vector3, power: float) -> void:
	for w in _them:
		var d := Vector2(w.p.x - where.x, w.p.z - where.z).length()
		if d < 1.3 + 2.6 * power:
			_startle(w, d * 0.05, maxf(power, 0.5))


func _startle(w: Dictionary, late: float, power: float) -> void:
	match w.way:
		"flock":
			if _r.randf() < power * 1.3 - 0.1:
				_scatter(w, late)
		"scurry", "stroll":
			if w.out and w.state != "none" and _hides and w.fast <= 1.0 and (w.way == "scurry" or power > 0.45):
				var best := Vector2i(-1, -1)
				var d := INF
				for k in 20:
					var q := _any(_hides)
					var off := _place(q).distance_to(w.p)
					if off < d:
						d = off
						best = q
				if best.x >= 0 and _set_off(w, best, 8.0):
					w.out = false
					w.fast = FLEE
					w.wait = late
		"roam":
			if power > 0.4 and w.fast <= 1.0:
				w.fast = FLEE
				w.wait = minf(w.wait, late)
		"leap":
			if w.state == "rest":
				w.wait = minf(w.wait, late)
		"flutter":
			w.fast = 2.6
