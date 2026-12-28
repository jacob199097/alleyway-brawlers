extends Control
## Story Mode's city, filmed (tools/blender/render_city.py): the whole of it from over the harbour, or one clan's district from out in
## front of it (focus: the view fades from one to the other, flying in). Each district's lights go out and come back window by window
## (level). Its big wheel turns (filmed, frame by frame), flags, trees and people stir (sways.py), and everything that goes about in it, from cars to
## gulls, is city_life.gd. The districts, and where everything is in the pictures, are data/story_city.json: nothing here names a clan.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/city_view.gd")
const PLACES := "res://data/story_city.json"
const PICTURE := "res://assets/city/city_%s%s"
const PARTS := [".webp", "_d.webp", "_w.webp", "_z.png", "_s.png", "_p.webp"]   # lights on, lights off, whose light, how far (and water, and windows), what stirs, the big wheel (not in every view)
const Life := preload("res://scripts/ui/city_life.gd")
const WHEEL_FPS := 11.0
const TOWN := "town"
const FAR := "far"
const ROOM := 1.05                       # how much taller than the screen the pictures are (they're wider still: "aside")
const LEAN := Vector2(0.013, 0.008)      # how far the nearest things slide against the farthest, the mouse at an edge

var clans: Array = []                    # the districts, in order round the city
var _places := {}
var _view := ""                          # what's shown, or on its way in
var _now: TextureRect
var _next: TextureRect                   # fading in
var _coming := {}                        # {id, secs}: its pictures are loading
var _stray: Array = []                   # views asked for and then not wanted: let go of once they've loaded
var _on := {}                            # a district (and TOWN) -> how much of its light is on
var _aside := 0.0
var _slide := 0.0
var _lean := Vector2.ZERO
var _t := 0.0


static func ready_to_show() -> bool:
	return DisplayServer.get_name() != "headless" and ResourceLoader.exists(PICTURE % [FAR, ".webp"]) and FileAccess.file_exists(PLACES)


## Its first view's pictures start loading in the background: a screen that shows it is about to open.
static func prefetch() -> void:
	if not ready_to_show():
		return
	for end in PARTS:
		UI.prefetch(PICTURE % [FAR, end])
	UI.prefetch(Life.LOOKS)


## The city filling a frame (none given: the screen, a wide phone's edges too), or null when its pictures aren't there.
static func make(frame := Rect2()) -> Control:
	if not ready_to_show():
		return null
	if not frame.has_area():
		var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
		frame = Rect2(-m, UI.frame() + m * 2.0)
	var c := Self.new()
	c._build(frame)
	return c


func _build(frame: Rect2) -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	position = frame.position
	size = frame.size
	_places = JSON.parse_string(FileAccess.get_file_as_string(PLACES))
	clans = _places.districts
	for id in clans + [TOWN]:
		_on[id] = 1.0
	_now = _picture(FAR)
	add_child(_now)
	_view = FAR


func _picture(id: String) -> TextureRect:
	var r := TextureRect.new()
	r.texture = UI.fetch(PICTURE % [id, ".webp"])
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_SCALE
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var px := r.texture.get_size()
	var tall := maxf(size.y * ROOM, size.x * ROOM * px.y / px.x)
	r.size = Vector2(tall * px.x / px.y, tall)
	r.pivot_offset = r.size * 0.5
	r.position = (size - r.size) * 0.5
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/city.gdshader")
	m.set_shader_parameter("dark", UI.fetch(PICTURE % [id, "_d.webp"]))
	m.set_shader_parameter("whose", UI.fetch(PICTURE % [id, "_w.webp"]))
	var map: Texture2D = UI.fetch(PICTURE % [id, "_z.png"])
	m.set_shader_parameter("map", map)
	var still: bool = Game.settings.get("photosensitive", false)
	m.set_shader_parameter("alive", 0.0 if still else 1.0)
	r.material = m
	_power(m)
	if still:
		return r
	var about: Dictionary = _places.views.get(id, {})
	if ResourceLoader.exists(PICTURE % [id, "_s.png"]):
		var stir: Texture2D = UI.fetch(PICTURE % [id, "_s.png"])
		m.set_shader_parameter("stir", stir)
		m.set_shader_parameter("stir_kind", stir)
		m.set_shader_parameter("stirs", 1.0)
	if about.has("wheel") and ResourceLoader.exists(PICTURE % [id, "_p.webp"]):
		var w: Dictionary = about.wheel
		m.set_shader_parameter("wheel", UI.fetch(PICTURE % [id, "_p.webp"]))
		m.set_shader_parameter("wheel_box", Vector4(w.box[0], w.box[1], w.box[2], w.box[3]))
		m.set_shader_parameter("wheel_cell", Vector4(w.cell[0], w.cell[1], w.cells[0], w.cells[1]))
		r.set_meta("wheel", float(w.cells[1]))
	if about.get("disc", false):
		_disc(m, about.cam)
		r.set_meta("disc", true)
	var life := Life.new()   # (over the picture, and moving with it)
	life.level = func(who: String) -> float: return float(_on.get(who, 1.0))
	life.setup(_places, about, r.size, map, 0.4 if Game.mobile() or Game.battery_saver() else 1.0)
	r.add_child(life)
	return r


## The roulette wheel over a door: the shader turns it, so it's told where it lies in the picture and how it's seen.
func _disc(m: ShaderMaterial, cam: Dictionary) -> void:
	var d: Dictionary = _places.disc
	var at := func(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])
	var x: Vector3 = at.call(cam.x)
	var y: Vector3 = at.call(cam.y)
	var z := x.cross(y)
	var col := func(p: Vector3) -> Vector3:   # (across, down, how far: all three before dividing by the last)
		var deep := -p.dot(z)
		return Vector3(0.5 * deep + p.dot(x) * 0.5 / (float(cam.tan) * Life.SHAPE), 0.5 * deep - p.dot(y) * 0.5 / float(cam.tan), deep)
	var way := Basis(col.call(at.call(d.x) * float(d.r)), col.call(at.call(d.y) * float(d.r)), col.call(at.call(d.at) - at.call(cam.eye)))
	m.set_shader_parameter("disc_out", way)
	m.set_shader_parameter("disc_in", way.inverse())


func _power(m: ShaderMaterial) -> void:
	var v := [1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
	for i in mini(6, clans.size()):
		v[i] = float(_on[clans[i]])
	m.set_shader_parameter("on_a", Vector3(v[0], v[1], v[2]))
	m.set_shader_parameter("on_b", Vector3(v[3], v[4], v[5]))
	m.set_shader_parameter("town", float(_on[TOWN]))


func has_district(id: String) -> bool:
	return id in clans


## How much of a district's (or the town's) light is on, 0 to 1.
func level(id: String, share: float) -> void:
	if not _on.has(id):
		return
	_on[id] = clampf(share, 0.0, 1.0)
	for r in [_now, _next]:
		if r:
			_power(r.material)


## Settle over a clan's district, or (anything else) the whole city. aside: slide the view across, so the district sits left (above
## 0) or right of the middle.
func focus(id: String, secs := 1.6, aside := 0.0) -> void:
	if not has_district(id) or not ResourceLoader.exists(PICTURE % [id, ".webp"]):
		id = FAR
	_aside = clampf(aside, -1.0, 1.0)
	if id == _view:
		return
	_view = id
	if not _coming.is_empty():
		_stray.append(_coming.id)
	for end in _parts(id):   # (big pictures: off to one side, so nothing stops for them)
		ResourceLoader.load_threaded_request(PICTURE % [id, end])
	_coming = {"id": id, "secs": secs}


func _parts(id: String) -> Array:
	return PARTS.filter(func(end): return ResourceLoader.exists(PICTURE % [id, end]))


func _loaded(id: String) -> bool:
	return _parts(id).all(func(end): return ResourceLoader.load_threaded_get_status(PICTURE % [id, end]) != ResourceLoader.THREAD_LOAD_IN_PROGRESS)


func _take(id: String) -> Array:
	return _parts(id).map(func(end): return ResourceLoader.load_threaded_get(PICTURE % [id, end]))


func _exit_tree() -> void:
	for id in _stray + ([] if _coming.is_empty() else [_coming.id]):
		_take(id)
	_stray.clear()
	_coming = {}


func _arrive() -> void:
	if not _loaded(_coming.id):
		return
	var id: String = _coming.id
	var secs: float = _coming.secs
	var kept := _take(id)   # (held here, so _picture finds them ready)
	_coming = {}
	if _next:   # (still fading in: it's what's there now)
		_now.queue_free()
		_now = _next
		_now.modulate.a = 1.0
	_next = _picture(id)
	kept.clear()
	add_child(_next)
	if secs <= 0.0:
		_now.queue_free()
		_now = _next
		_next = null
		return
	# Flying in: the old picture grows toward where the district is in it as the new one comes through (and back out the same way)
	var came := _now
	var here := _next
	var into := id != FAR
	var spots: Dictionary = _places.views.get(FAR, {}).get("spots", {})
	var towards: Array = spots.get(id, [0.5, 0.5]) if into else [0.5, 0.5]
	came.pivot_offset = came.size * Vector2(towards[0], towards[1])
	here.modulate.a = 0.0
	here.scale = Vector2.ONE * (0.90 if into else 1.10)
	if into:   # (never smaller than the screen: it starts a little big and settles)
		here.scale = Vector2.ONE * 1.12
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	t.tween_property(here, "modulate:a", 1.0, secs * 0.6).set_delay(secs * 0.12)
	t.tween_property(here, "scale", Vector2.ONE, secs).set_ease(Tween.EASE_OUT)
	t.tween_property(came, "scale", came.scale * (1.35 if into else 1.0), secs)
	t.chain().tween_callback(func():
		if here == _next:
			_now.queue_free()
			_now = _next
			_next = null)


func _process(delta: float) -> void:
	_t += delta
	if not _coming.is_empty():
		_arrive()
	if not _stray.is_empty() and _loaded(_stray[0]):
		_take(_stray.pop_front())
	_slide = lerpf(_slide, _aside, 1.0 - exp(-3.0 * delta))
	var sway := Vector2(sin(_t * 0.13), cos(_t * 0.09))
	var mouse := Vector2.ZERO if Game.mobile() else (Game.pad.pointer(self) / size - Vector2(0.5, 0.5)).clamp(Vector2(-0.5, -0.5), Vector2(0.5, 0.5))
	if not Game.battery_saver():
		_lean = _lean.lerp((mouse * 2.0 + sway * 0.6) * LEAN, 1.0 - exp(-3.0 * delta))
	for r: TextureRect in [_now, _next]:
		if r == null:
			continue
		var room := (r.size - size) * 0.5
		r.position = -room + Vector2(-_slide * maxf(0.0, room.x - 30.0), 0.0) - Vector2(sway.x, sway.y) * minf(8.0, room.y * 0.4)
		var m := r.material as ShaderMaterial
		m.set_shader_parameter("lean", -_lean)
		# (a wheel with its power off stands still)
		var runs := smoothstep(0.35, 0.6, float(_on.get(str(_places.get("disc", {}).get("clan", "")), 0.0)))
		if r.has_meta("wheel"):
			m.set_shader_parameter("wheel_at", fposmod(_t * WHEEL_FPS, float(r.get_meta("wheel"))) if runs > 0.5 else 0.0)
		if r.has_meta("disc"):
			m.set_shader_parameter("disc_turn", _t * 0.5 + 2.2 * sin(_t * 0.23) if runs > 0.5 else 0.0)
		for life in r.get_children():
			life.go(_t, _lean, -r.position.x, size.x - r.position.x)
