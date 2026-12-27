extends "res://scripts/ui/stage_3d.gd"
## A match's arena, live in 3D behind the board, seen from over the table. It's been filmed (tools/blender/render_arena.py):
## a picture of it with all its light (assets/film/<arena>*) laid on its shapes (set_<arena>.glb) by film3d.gdshader, from
## where this camera stands (EYE, LOOK, FOV, ASIDE: the same there). It leans with the mouse and with whose move it is, and
## feels the fight (react, flash, throw_light). duel.gd shows the arena's still picture until this is loaded, and instead
## of it on a phone, with Settings → 3D Arenas off, or without the models. One that hasn't been filmed is lit here.
## data/stage.json: a place's "table" can change how it's seen: eye, look, fov, bright, calm (how far the ground under the
## cards is turned down), props (where the three that break stand); not filmed: light, key (where the light comes from).
## (No class_name: a patch can't add one. Use preload.)

const Arena := preload("res://scripts/duel/arena_3d.gd")
const Props := preload("res://scripts/duel/arena_props.gd")
const Touch := preload("res://scripts/duel/arena_touch.gd")
const Folk := preload("res://scripts/duel/arena_folk.gd")
const Critters := preload("res://scripts/duel/arena_critters.gd")
const Holiday := preload("res://scripts/holiday.gd")
const EYE := [0.0, 8.0, 8.9]
const LOOK := [0.0, 0.0, 0.35]
const FOV := 42.0
const ASIDE := 0.222                  # the board's middle is right of the screen's (1080 of 1920): the place's middle goes with it
const FILM := "res://assets/film/%s%s"   # an arena's pictures (tools/blender/render_arena.py): film3d.gdshader says what each is
const REELS := {"pic": ".webp", "back": "_b.webp", "lamps": "_l.webp", "marks": "_z.png", "moves": "_m.webp", "sways": "_s.png", "faces": "_n.webp",
	"folk": "_p.webp", "folk2": "_q.webp", "folk_faces": "_pn.webp", "folk2_faces": "_qn.webp"}
const OVER := 1.10                   # how much more than the screen the picture shows (render_arena.py's)
const SHAPE := 2.2                   # and how wide it is for its height
const LEAN := Vector2(0.42, 0.24)    # how far the camera goes with the mouse, metres
const PACED := 3                     # from this step on (_ease_off) it's drawn so many times a second, whatever the rest of the game does
const PACE := [40.0, 30.0, 30.0, 20.0, 15.0]
const LIGHTS := 8                    # how many can light it up at once (film3d.gdshader's burst): blows and touches, and what it does by itself

signal shown

var props: Node2D
var touch: Node                      # what a click does (arena_touch.gd)
var folk: Node                       # who's there, and what goes on by itself (arena_folk.gd), or null
var critters: Node                   # its animals (arena_critters.gd), or null
var _id := ""
var _reel := "":                     # which film and set of it: its own for the time of the year (scripts/holiday.gd), else _id (the turf map: always)
	get: return _reel if _reel != "" else _id
var _names: Array = []
var _light := {}
var _grade: ShaderMaterial
var _lean := Vector2.ZERO
var _turn := 0.0
var _turn_to := 0.0
var _heat := 0.0                     # the lamps flaring at a hit
var _blew := false                   # what stirs was still jumping a moment ago
var _up := false
var _film: Array = []                # its materials, when it's been filmed: [what stands, what moves, and the props']
var _bursts: Array = []              # light thrown for a moment: [where, colour, how bright]
var _was_lit := false                # there was some a moment ago
var _best: Array = []                # as fine as it gets: [how fine, its edges, when it's drawn]
var _least := 0                      # the step it began at, and never goes above
var _due := 0.0                      # when it's drawn next, if it isn't every time
var _spare := 0.0                    # for how long there's been time to spare
var _rest := 20.0                    # how much of that it takes to go up a step again
var _tried := false                  # it has just gone up one, to see
var _puff_scale := 1.0               # how big what a click sets off is (a whole city's: turf_3d.gd)


## Is this arena to be had in 3D here?
static func wanted(id: String) -> bool:
	return ready_to_show() and not Game.mobile() and bool(Game.settings.get("arena_3d", true)) and has_place(id)


## Start loading an arena before its match (the roulette has landed on it).
static func warm(id: String) -> void:
	var file := set_path(Holiday.film(id))
	if wanted(id) and not ResourceLoader.has_cached(file):
		ResourceLoader.load_threaded_request(file)


## names: the three objects round the board (data/arenas.json "props").
static func open(id: String, names := [], light := {}) -> TextureRect:
	if not wanted(id):
		return null
	var a := Arena.new()
	a._id = id
	a._reel = Holiday.film(id)
	a._names = names
	a._light = light
	a._build()
	a.modulate.a = 0.0
	a._want(set_path(a._reel))
	a._want_film()
	return a


func _want_film() -> void:
	if _filmed():
		for k in REELS:
			if ResourceLoader.exists(FILM % [_reel, REELS[k]]):
				_want(FILM % [_reel, REELS[k]])


func _about(id: String) -> Dictionary:
	return Holiday.place(id, super(id)) if _reel != id else super(id)


func _set_file(id: String) -> String:
	return set_path(_reel if id == _id else id)


## Has it been filmed (its light all in a picture), or is it lit here?
func _filmed() -> bool:
	return ResourceLoader.exists(FILM % [_reel, ".webp"])


func _build() -> void:
	_fine = 1.0 if _filmed() else 1.5          # (the film's as fine as it is: nothing to gain by drawing it finer)
	super()
	_key.directional_shadow_max_distance = 34.0
	_key.shadow_blur = 2.2
	_grade = ShaderMaterial.new()
	_grade.shader = preload("res://shaders/arena3d.gdshader")
	material = _grade
	_best = [_fine, _view.msaa_3d, _view.render_target_update_mode]
	# (a graphics chip that's part of the processor starts with the lighter picture)
	if RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU:
		_ease_to(3)


func _dress(about: Dictionary) -> void:
	super(about)
	if _filmed():
		_roll(about)
	for m in _movers:
		if m[1] == "roof":                # (we look in from above it)
			m[0].visible = false
	for mi: MeshInstance3D in _set.find_children("Set_*", "MeshInstance3D", true, false):
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # (its shade is baked in; a wall's shadow would cut the table in two)


## The pond's fish: the set's plain ones make way for pictures of koi (tools/blender/render_koi.py) that bend as they swim.
func _koi(seen: Projection) -> void:
	var n := 0
	for m in _movers:
		if m[1] != "swim":
			continue
		var was: Array = m[0].find_children("*", "MeshInstance3D", true, false)
		if m[0] is MeshInstance3D:
			was.append(m[0])
		if was.is_empty():
			continue
		var box: AABB = was[0].get_aabb()
		var long: float = clampf(maxf(box.size.x, box.size.z), 0.3, 2.0) * 1.12
		var q := PlaneMesh.new()
		q.size = Vector2(0.75, 1.3)                # (room for its shadow beside it)
		q.subdivide_depth = 18
		var f := MeshInstance3D.new()
		f.mesh = q
		f.scale = Vector3.ONE * long
		f.position.y = box.end.y
		f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		f.extra_cull_margin = 0.5
		var w := ShaderMaterial.new()
		w.shader = preload("res://shaders/koi3d.gdshader")
		var k: int = [0, 3, 1, 5, 2, 4][n % 6]
		w.set_shader_parameter("koi", preload("res://assets/icons/koi.png"))
		w.set_shader_parameter("which", Vector2(k % 2, k / 2))
		w.set_shader_parameter("phase", n * 1.7)
		w.set_shader_parameter("pace", 4.0 + 8.0 * absf(m[2]))
		w.set_shader_parameter("pic", load(FILM % [_reel, REELS.pic]))
		w.set_shader_parameter("seen", seen)
		f.material_override = w
		for o in was:
			for i in o.mesh.get_surface_count():
				o.set_surface_override_material(i, null)
			o.mesh = null
		m[0].add_child(f)
		n += 1


## The film on its shapes.
func _roll(about: Dictionary) -> void:
	var table: Dictionary = about.get("table", {})
	_film.clear()
	for moving in [false, true]:
		var m := ShaderMaterial.new()
		m.shader = preload("res://shaders/film3d.gdshader")
		for k in ["pic", "back", "lamps", "marks"]:
			var f: String = FILM % [_reel, REELS["moves" if moving and k == "pic" else k]]
			if ResourceLoader.exists(f):
				m.set_shader_parameter(k, load(f))
		if ResourceLoader.exists(FILM % [_reel, REELS.faces]):     # which way everything faces: a blow lights it from its own side
			m.set_shader_parameter("faces", load(FILM % [_reel, REELS.faces]))
			m.set_shader_parameter("faced", true)
		var stirs: String = FILM % [_reel, REELS.sways]            # what sways in it (tools/blender/sways.py)
		if not moving and ResourceLoader.exists(stirs):
			m.set_shader_parameter("sways", load(stirs))
			m.set_shader_parameter("sway_kinds", load(stirs))
			m.set_shader_parameter("swaying", true)
			m.set_shader_parameter("shape", float(table.get("shape", SHAPE)))
		m.set_shader_parameter("moves", moving)
		m.set_shader_parameter("behind", 1.0 if ResourceLoader.exists(FILM % [_reel, REELS.back]) else 0.0)
		m.set_shader_parameter("seen", _seen(table, OVER, float(table.get("shape", SHAPE))))
		m.set_shader_parameter("still", 1.0 if Game.photosafe() else 0.0)
		m.set_shader_parameter("rain", 1.0 if str(about.get("weather", "")) == "rain" else 0.0)
		_film.append(m)
	for mi: MeshInstance3D in _set.find_children("*", "MeshInstance3D", true, false):
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i in mi.mesh.get_surface_count():
			var from := mi.mesh.surface_get_material(i)
			if from and from.resource_name.begins_with("Film"):
				mi.set_surface_override_material(i, _film[1 if from.resource_name == "FilmMoves" else 0])
	for m in _movers:
		if m[1] in ["flame", "wisp"]:
			var p := str(m[0].name).split("_")       # Move_flame_<how fast>_<n>_<colour>_<how tall, cm>
			if p.size() > 5:
				m[0].add_child(_fire(Color(p[4]), float(p[5]) / 100.0, m[4]))
	_koi(_seen(table, OVER, float(table.get("shape", SHAPE))))
	if _lens:                                          # (its focus and its shade are in the picture)
		_view.find_children("*", "MeshInstance3D", false, false).filter(func(q): return q.material_override == _lens).map(func(q): q.queue_free())
		_lens = null
	_env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	_env.glow_enabled = false
	_env.fog_enabled = false
	_env.background_mode = Environment.BG_COLOR
	_env.background_color = Color.BLACK


## A flame that burns: Blender's fire (the living cards' sheet), inked, facing us.
func _fire(col: Color, tall: float, n: float) -> MeshInstance3D:
	var q := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(0.8, 1.0) * maxf(0.3, tall) * 1.5
	quad.center_offset = Vector3(0, quad.size.y * 0.46, 0)
	q.mesh = quad
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/fire3d.gdshader")
	m.set_shader_parameter("sheet", load("res://assets/live/fx.webp"))
	m.set_shader_parameter("tint", col)
	m.set_shader_parameter("start", n)
	m.set_shader_parameter("rate", 8.0 if Game.photosafe() else 20.0)
	q.material_override = m
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return q


## Light thrown on the arena for a moment: a blow, a lamp that's been touched.
func throw_light(where: Vector3, col: Color, power: float) -> void:
	if _film.is_empty() or power <= 0.0:
		return
	if _bursts.size() >= 4:
		_bursts.pop_front()
	_bursts.append([where, col, power * Game.flash_level()])


func _burn_down(delta: float) -> void:
	var on: Array = _bursts + (folk.lights if folk else [])
	if on.is_empty() and not _was_lit:
		return
	_was_lit = not on.is_empty()
	for b in _bursts:
		b[2] = maxf(0.0, b[2] - delta * (0.6 + 2.2 * b[2]))
	var at := PackedVector4Array()
	var cols := PackedVector3Array()
	for i in LIGHTS:
		var b: Array = on[i] if i < on.size() else [Vector3.ZERO, Color.BLACK, 0.0]
		at.append(Vector4(b[0].x, b[0].y, b[0].z, b[2]))
		cols.append(Vector3(b[1].r, b[1].g, b[1].b))
	for m in _film:
		m.set_shader_parameter("burst", at)
		m.set_shader_parameter("burst_col", cols)
	_bursts = _bursts.filter(func(b): return b[2] > 0.0)


func go(id: String) -> void:
	super(id)
	var table: Dictionary = data().places.get(id, {}).get("table", {})
	_grade.set_shader_parameter("light", float(table.get("light", 1.0)))
	_grade.set_shader_parameter("calm", float(table.get("calm", 0.45)))
	for k in ["rich", "ink", "deep"]:
		_grade.set_shader_parameter(k, float(table.get(k, 1.0)))
	if _filmed():
		_grade.set_shader_parameter("film", 1.0)
		_grade.set_shader_parameter("light", float(table.get("bright", 1.0)))
	var from: Array = table.get("key", [0.28, 1.0, 0.42])
	_key.look_at_from_position(Vector3(from[0], from[1], from[2]) * 5.0, Vector3.ZERO)
	_key.light_energy = float(table.get("power", _key.light_energy))
	if not _names.is_empty():
		props = Props.stand(_names, _view, table.get("props", []), _film)
		if props:
			add_child(props)
	touch = Touch.make(self)
	add_child(touch)
	if _filmed():
		folk = Folk.make(self, _about(id).get("table", {}), FILM % [_reel, REELS.folk])
		if folk:
			add_child(folk)
		critters = Critters.make(self, _id, _reel, _names.is_empty())
		if critters:
			add_child(critters)


## The world -> what the table's own camera sees (over: how much more than the screen, shape: how wide for its height).
func _seen(table: Dictionary, over := 1.0, shape := 16.0 / 9.0) -> Projection:
	var e: Array = table.get("eye", EYE)
	var l: Array = table.get("look", LOOK)
	var look := Vector3(l[0], l[1], l[2])
	var eye := Vector3(e[0], e[1], e[2])
	var half := tan(deg_to_rad(float(table.get("fov", FOV))) * 0.5)
	var aside := eye.distance_to(look) * half * float(table.get("aside", ASIDE))
	var view := Transform3D(Basis.IDENTITY, eye).looking_at(look)
	view.origin -= view.basis.x * aside
	# (by hand: a shader's mat4 from rows: across, up, 0, how far)
	var inv := view.affine_inverse()
	var x := inv.basis.x
	var y := inv.basis.y
	var z := inv.basis.z
	var kx := 1.0 / (half * over * shape)
	var ky := 1.0 / (half * over)
	return Projection(Vector4(x.x * kx, x.y * ky, 0, -x.z), Vector4(y.x * kx, y.y * ky, 0, -y.z),
		Vector4(z.x * kx, z.y * ky, 0, -z.z), Vector4(inv.origin.x * kx, inv.origin.y * ky, 0, -inv.origin.z))


func establish() -> void:
	var table: Dictionary = data().places.get(place, {}).get("table", {})
	var e: Array = table.get("eye", EYE)
	var l: Array = table.get("look", LOOK)
	_shot = {"pos": Vector3(e[0], e[1], e[2]), "look": Vector3(l[0], l[1], l[2]), "fov": float(table.get("fov", FOV))}
	_frame(0.0)


func _frame(delta: float) -> void:
	if _shot.is_empty():
		return
	var ease_in := 1.0 - exp(-3.0 * delta)
	var at := (get_global_mouse_position() / Vector2(1920, 1080) * 2.0 - Vector2.ONE).clamp(-Vector2.ONE, Vector2.ONE)
	_lean = _lean.lerp(at * Game.flash_level(), ease_in)
	_turn = lerpf(_turn, _turn_to * Game.flash_level(), ease_in * 0.5)
	var pos: Vector3 = _shot.pos + Vector3(_lean.x * LEAN.x + 0.10 * sin(_t * 0.21), -_lean.y * LEAN.y + 0.05 * sin(_t * 0.33), _turn * 0.22)
	if _tremble > 0.0:
		pos += Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 0.22 * _tremble
	_cam.fov = _shot.fov
	_cam.h_offset = -pos.distance_to(_shot.look) * tan(deg_to_rad(_shot.fov) * 0.5) * ASIDE
	_cam.look_at_from_position(pos, _shot.look + Vector3(_lean.x * LEAN.x * 0.25, 0, 0))
	if _lens:
		_lens.set_shader_parameter("focus", pos.distance_to(_shot.look))
		_lens.set_shader_parameter("open", 0.0)      # (all of it sharp, like the paintings)


func _process(delta: float) -> void:
	if not _up:
		if not loaded():
			return
		_up = true
		go(_id)
		create_tween().tween_property(self, "modulate:a", 1.0, 0.7)
		shown.emit()
	_t += delta
	_ease_off(delta)
	_tremble = maxf(0.0, _tremble - delta * 2.2)
	if _heat > 0.0:
		_heat = maxf(0.0, _heat - delta * 1.5)
		for l in _lamps:
			l[0].light_energy = l[1] * (1.0 + 2.2 * _heat)
		_grade.set_shader_parameter("flare", _heat)
		for m in _film:
			m.set_shader_parameter("flare", _heat)
	_burn_down(delta)
	_frame(delta)
	_move(delta)
	if _gust > 0.0 or _blew:                            # (the crowd in the picture jumps too)
		_blew = _gust > 0.0
		for m in _film:
			m.set_shader_parameter("gust", _gust * Game.flash_level())


## A computer that can't keep up: a lighter picture, a step at a time, and one drawn less often (who's there was filmed twelve times a second as it
## is). It never stops: nothing in it may freeze, whatever the computer. When there's time to spare again it goes back up a step to see; if that was
## too much, it's longer before it tries the next time.
func _ease_off(_delta: float) -> void:
	var took := _took()
	if _eased >= PACED:
		_due -= took
		if _due <= 0.0:
			_due = maxf(0.0, _due + 1.0 / PACE[_eased - PACED])
			_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	if _t < 3.0:
		return
	_slow = lerpf(_slow, took, 0.02)
	_looked += 1
	if _looked < 120:
		return
	var enough := _enough()
	if _slow > enough and _eased < PACED + PACE.size() - 1:
		_rest = minf(_rest * 3.0, 600.0) if _tried else _rest       # (up here was too much, then)
		_tried = false
		_ease_to(_eased + 1)
	elif _slow > enough * 0.92:
		_spare = 0.0
	else:
		_spare += took
		if _tried and _spare > 10.0:
			_tried = false
		if _spare > _rest and _eased > _least:
			_tried = true
			_ease_to(_eased - 1)


## How long a picture may take: a fiftieth of a second, or what the screen, or the game's own limit, makes of it.
func _enough() -> float:
	var hz := DisplayServer.screen_get_refresh_rate()
	var most := 1.0 / 50.0
	if hz > 20.0:
		most = maxf(most, 1.2 / hz)
	return maxf(most, 1.2 / Engine.max_fps) if Engine.max_fps > 0 else most


func _ease_to(level: int) -> void:
	if _eased == 0:
		_least = level if _t < 3.0 else 0          # (where it began: it needn't try for more)
	_eased = level
	_looked = 0
	_spare = 0.0
	_slow = _enough() * 0.84
	var fine := float(_best[0]) if level < 1 else 1.0 if level < 5 else 0.66 if level < 7 else 0.5
	if fine != _fine:
		_fine = fine
		_resized()
	_view.msaa_3d = _best[1] if level < 2 else Viewport.MSAA_2X if level < 4 else Viewport.MSAA_DISABLED
	_key.shadow_enabled = level < 4
	if _lens:
		_lens.set_shader_parameter("taps", 8 if level >= 2 else 22)
		_lens.set_shader_parameter("shade", 0.0 if level >= 2 else 1.0)
	_view.render_target_update_mode = _best[2] if level < PACED else SubViewport.UPDATE_ONCE
	_due = 0.0


# ── The fight ────────────────────────────────────────────────────────────────

## A big moment: the ground shakes, the lamps flare, the crowd's on its feet, and what stands round the board hops.
func react(power: float) -> void:
	shake(power * 0.7)
	_heat = maxf(_heat, power * Game.flash_level())
	_gust = maxf(_gust, power)
	if folk:
		folk.react(power)
	if critters:
		critters.react(power)
	if props:
		props.react(power)


## A card lands or a blow falls at this spot on the screen.
func strike(at: Vector2, power: float, col := Color.WHITE) -> void:
	if touch and not _film.is_empty():
		throw_light(touch.ground_at(at) + Vector3(0, 0.5, 0), col, 0.5 + 1.6 * power)
	if touch:
		touch.strike(at, power, col)
		if folk:
			folk.near(touch.ground_at(at), power)
		if critters:
			critters.near(touch.ground_at(at), power)


## Lightning: the whole place lit for an instant.
func flash(strength: float) -> void:
	var k := strength * Game.flash_level()
	if k <= 0.0:
		return
	var t := create_tween()
	for v in [1.0, 0.2, 0.7, 0.0]:
		t.tween_method(func(x: float): _grade.set_shader_parameter("sky", x), 0.0 if v == 1.0 else v, v * minf(1.0, k * 2.5), 0.07 if v > 0.0 else 0.5)


## Whose move it is: the camera goes a little their way (1 yours, -1 the rival's).
func turn_to(side: float) -> void:
	_turn_to = side


## The weather's look (duel.gd _weather_look): 1 as it is, lower darker.
func dim_to(dark: float, secs: float) -> void:
	var from = _grade.get_shader_parameter("dark")
	create_tween().tween_method(func(v: float): _grade.set_shader_parameter("dark", v), 1.0 if from == null else float(from), dark, secs)
