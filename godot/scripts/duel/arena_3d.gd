extends "res://scripts/ui/stage_3d.gd"
## A match's arena, live in 3D behind the board: its set (set_<arena>.glb), seen
## from over the table (tools/blender/set_table.py makes the ground the cards lie on). It leans with the mouse and with whose move it is,
## and feels the fight (react, flash). duel.gd shows the arena's picture until this is loaded, and instead of it on a
## phone, with Settings → 3D Arenas off, or without the models.
## data/stage.json: a place's "table" says how it's seen from there: eye, look, fov, light (how bright), calm (how far
## the ground under the cards is turned down), key (where the light comes from), and anything else the place has. clear: how high off the floor still counts as painted on it, and is left out under the cards.
## (No class_name: a patch can't add one. Use preload.)

const Arena := preload("res://scripts/duel/arena_3d.gd")
const Props := preload("res://scripts/duel/arena_props.gd")
const Touch := preload("res://scripts/duel/arena_touch.gd")
const EYE := [0.0, 8.0, 8.9]
const LOOK := [0.0, 0.0, 0.35]
const FOV := 42.0
const ASIDE := 0.222                  # the board's middle is right of the screen's (1080 of 1920): the place's middle goes with it
const PAINTING := "res://assets/arena_1v1_%s.jpg"
const GROUND := ["asphalt", "concrete", "roofing", "soil", "grass", "sand", "ice", "snow", "lava", "cobble", "tiles", "marble", "carpet", "planks", "Water"]
const LEAN := Vector2(0.42, 0.24)    # how far the camera goes with the mouse, metres

signal shown

var props: Node2D
var touch: Node                      # what a click does (arena_touch.gd)
var _id := ""
var _names: Array = []
var _light := {}
var _grade: ShaderMaterial
var _lean := Vector2.ZERO
var _turn := 0.0
var _turn_to := 0.0
var _heat := 0.0                     # the lamps flaring at a hit
var _up := false
var _puff_scale := 1.0               # how big what a click sets off is (a whole city's: turf_3d.gd)


## Is this arena to be had in 3D here?
static func wanted(id: String) -> bool:
	return ready_to_show() and not Game.mobile() and bool(Game.settings.get("arena_3d", true)) and has_place(id)


## Start loading an arena before its match (the roulette has landed on it).
static func warm(id: String) -> void:
	if wanted(id) and not ResourceLoader.has_cached(set_path(id)):
		ResourceLoader.load_threaded_request(set_path(id))


## names: the three objects round the board (data/arenas.json "props").
static func open(id: String, names := [], light := {}) -> TextureRect:
	if not wanted(id):
		return null
	var a := Arena.new()
	a._id = id
	a._names = names
	a._light = light
	a._build()
	a.modulate.a = 0.0
	a._want(set_path(id))
	return a


func _build() -> void:
	_fine = 1.5
	super()
	_key.directional_shadow_max_distance = 34.0
	_key.shadow_blur = 2.2
	_grade = ShaderMaterial.new()
	_grade.shader = preload("res://shaders/arena3d.gdshader")
	material = _grade
	# (a graphics chip that's part of the processor starts with the lighter picture)
	if RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU:
		for i in 3:
			_softer()


func _dress(about: Dictionary) -> void:
	super(about)
	for m in _movers:
		if m[1] == "roof":                # (we look in from above it)
			m[0].visible = false
	for mi: MeshInstance3D in _set.find_children("Set_*", "MeshInstance3D", true, false):
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # (its shade is baked in; a wall's shadow would cut the table in two)


func go(id: String) -> void:
	super(id)
	var table: Dictionary = data().places.get(id, {}).get("table", {})
	_grade.set_shader_parameter("light", float(table.get("light", 1.0)))
	_grade.set_shader_parameter("calm", float(table.get("calm", 0.45)))
	for k in ["rich", "ink", "deep"]:
		_grade.set_shader_parameter(k, float(table.get(k, 1.0)))
	_paint(table)
	_clear(float(table.get("clear", 0.045)))
	var from: Array = table.get("key", [0.28, 1.0, 0.42])
	_key.look_at_from_position(Vector3(from[0], from[1], from[2]) * 5.0, Vector3.ZERO)
	_key.light_energy = float(table.get("power", _key.light_energy))
	if not _names.is_empty():
		props = Props.stand(_names, _view, table.get("props", []))
		if props:
			add_child(props)
	touch = Touch.make(self)
	add_child(touch)


## Nothing written or painted on the floor under the cards: rings, emblems and words pull the eye off them. up: how high
## off the ground still counts as painted on it.
func _clear(up: float) -> void:
	if up <= 0.0:
		return
	for mi: MeshInstance3D in _set.find_children("Set_*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var from := mi.mesh.surface_get_material(i)
			var n := from.resource_name if from else ""
			if not (n.begins_with("S|") or n.begins_with("Glow")) or n.get_slice("|", 1) in GROUND:
				continue
			var mat: ShaderMaterial = mi.get_surface_override_material(i).duplicate()
			mat.set_shader_parameter("clear", up)
			mi.set_surface_override_material(i, mat)


## The ground the cards lie on is the arena's painting (what of it is ground), so it's as fine as that is; what stands on
## it is real. "paint": how much of it (0 none), "around": how bright the ground past it is, "ground": the surfaces it's laid on, "far": how far from its middle.
func _paint(table: Dictionary) -> void:
	var how := float(table.get("paint", 0.9))
	var pic := ResourceLoader.load(PAINTING % _id) if ResourceLoader.exists(PAINTING % _id) else null
	if _id == "alley":
		pic = load("res://assets/arena_1v1.jpg")
	elif _id == "crossroads":
		pic = load("res://assets/arena_ffa.jpg")
	if how <= 0.0 or not pic:
		return
	var e: Array = table.get("eye", EYE)
	var l: Array = table.get("look", LOOK)
	var look := Vector3(l[0], l[1], l[2])
	var eye := Vector3(e[0], e[1], e[2])
	var half := tan(deg_to_rad(float(table.get("fov", FOV))) * 0.5)
	var aside := eye.distance_to(look) * half * ASIDE
	var view := Transform3D(Basis.IDENTITY, eye).looking_at(look)
	view.origin -= view.basis.x * aside
	# (by hand: a shader's mat4 from rows: across, up, 0, how far)
	var inv := view.affine_inverse()
	var x := inv.basis.x
	var y := inv.basis.y
	var z := inv.basis.z
	var kx := 1.0 / (half * 16.0 / 9.0)
	var ky := 1.0 / half
	var m := Projection(Vector4(x.x * kx, x.y * ky, 0, -x.z), Vector4(y.x * kx, y.y * ky, 0, -y.z),
		Vector4(z.x * kx, z.y * ky, 0, -z.z), Vector4(inv.origin.x * kx, inv.origin.y * ky, 0, -inv.origin.z))
	var far: Array = table.get("far", [0.36, 0.44])
	var on: Array = table.get("ground", GROUND)
	for mi: MeshInstance3D in _set.find_children("Set_*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var from := mi.mesh.surface_get_material(i)
			if not from or not (from.resource_name.get_slice("|", 1) if from.resource_name.begins_with("S|") else from.resource_name.get_slice("|", 0)) in on:
				continue
			var mat: ShaderMaterial = mi.get_surface_override_material(i).duplicate()
			mat.set_shader_parameter("paint", pic)
			mat.set_shader_parameter("painted", how)
			mat.set_shader_parameter("around", float(table.get("around", 0.6)))
			mat.set_shader_parameter("seen", m)
			mat.set_shader_parameter("paint_far", Vector2(far[0], far[1]))
			mi.set_surface_override_material(i, mat)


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
	_frame(delta)
	_move(delta)


## A computer that can't keep up: a softer picture, no shadows, and at last a still one.
func _ease_off(_delta: float) -> void:
	var took := _took()
	if _t < 3.0 or _eased >= 5 or Engine.max_fps in range(1, 40):
		return
	_slow = lerpf(_slow, took, 0.02)
	_looked += 1
	if _looked >= 120 and _slow > 1.0 / 50.0:
		_softer()


func _softer() -> void:
	_eased += 1
	_looked = 0
	_slow = 1.0 / 60.0
	match _eased:
		1:
			_fine = 1.0
			_resized()
		2:
			_view.msaa_3d = Viewport.MSAA_2X
			if _lens:
				_lens.set_shader_parameter("taps", 8)
				_lens.set_shader_parameter("shade", 0.0)
		3:
			_fine = 0.66
			_resized()
		4:
			_key.shadow_enabled = false
			_view.msaa_3d = Viewport.MSAA_DISABLED
		5:
			_view.render_target_update_mode = SubViewport.UPDATE_ONCE


# ── The fight ────────────────────────────────────────────────────────────────

## A big moment: the ground shakes, the lamps flare, the crowd's on its feet, and what stands round the board hops.
func react(power: float) -> void:
	shake(power * 0.7)
	_heat = maxf(_heat, power * Game.flash_level())
	_gust = maxf(_gust, power)
	if props:
		props.react(power)


## A card lands or a blow falls at this spot on the screen.
func strike(at: Vector2, power: float, col := Color.WHITE) -> void:
	if touch:
		touch.strike(at, power, col)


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
