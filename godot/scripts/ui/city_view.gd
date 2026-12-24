extends Control
## Story Mode's city, filmed (tools/blender/render_city.py): the whole of it from over the harbour, or one clan's district from out in
## front of it (focus: the view fades from one to the other, flying in). Each district's lights go out and come back window by window
## (level). Cars go round its roads and its chimneys smoke. The districts, and where everything is in the pictures, are
## data/story_city.json: nothing here names a clan.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/city_view.gd")
const PLACES := "res://data/story_city.json"
const PICTURE := "res://assets/city/city_%s%s"
const PARTS := [".webp", "_d.webp", "_w.webp", "_z.png"]   # lights on, lights off, whose light, how far (and water, and windows)
const TOWN := "town"
const FAR := "far"
const ROOM := 1.05                       # how much taller than the screen the pictures are (they're wider still: "aside")
const LEAN := Vector2(0.016, 0.010)      # how far the nearest things slide against the farthest, the mouse at an edge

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


## The city filling a frame (none given: the screen, a wide phone's edges too), or null when its pictures aren't there.
static func make(frame := Rect2()) -> Control:
	if not ready_to_show():
		return null
	if not frame.has_area():
		var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
		frame = Rect2(-m, Vector2(1920, 1080) + m * 2.0)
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
	r.texture = load(PICTURE % [id, ".webp"])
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
	m.set_shader_parameter("dark", load(PICTURE % [id, "_d.webp"]))
	m.set_shader_parameter("whose", load(PICTURE % [id, "_w.webp"]))
	m.set_shader_parameter("map", load(PICTURE % [id, "_z.png"]))
	m.set_shader_parameter("alive", 0.0 if Game.settings.get("photosensitive", false) else 1.0)
	r.material = m
	_power(m)
	if not Game.settings.get("photosensitive", false):
		var about: Dictionary = _places.views.get(id, {})
		for add in [false, true]:
			var life := Control.new()   # (over the picture, and moving with it)
			life.mouse_filter = Control.MOUSE_FILTER_IGNORE
			if add:
				var glow := CanvasItemMaterial.new()
				glow.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
				life.material = glow
			life.draw.connect((_draw_cars if add else _draw_smoke).bind(life, about))
			r.add_child(life)
	return r


## A place in a picture (across, down, how near) on the screen, near things having slid past far ones.
func _place(p: Array, on: Vector2) -> Vector2:
	return (Vector2(p[0], p[1]) - _lean * (float(p[2]) - 0.35)) * on


## Head lamps one way round, tail lamps the other.
func _draw_cars(life: Control, about: Dictionary) -> void:
	var on: Vector2 = (life.get_parent() as Control).size
	var power := 0.25 + 0.75 * float(_on[TOWN])
	var roads: Array = about.get("roads", [])
	for i in roads.size():
		var road: Array = roads[i]
		var lamps := i % 2 == 0
		var n := maxi(1, road.size() / 7)
		for j in n:
			var at := fposmod((j + 0.6 * fmod(sin(j * 12.9 + i * 4.7) * 437.5, 1.0)) / n + (_t if lamps else -_t) * 0.45 / road.size(), 1.0) * (road.size() - 1)
			var k := mini(int(at), road.size() - 2)
			var p := _place(road[k], on).lerp(_place(road[k + 1], on), at - k)
			var near := float(road[k][2])
			var ends := clampf(minf(at, road.size() - 1 - at), 0.0, 1.0)
			var r := lerpf(3.0, 13.0, near * near)
			var col := Color(1.0, 0.86, 0.62) if lamps else Color(1.0, 0.16, 0.10)
			life.draw_texture_rect(_puff(), Rect2(p - Vector2(r, r), Vector2(r, r) * 2.0), false, Color(col, 0.85 * ends * power))
			life.draw_texture_rect(_puff(), Rect2(p - Vector2(r, r) * 2.6, Vector2(r, r) * 5.2), false, Color(col, 0.16 * ends * power))


func _draw_smoke(life: Control, about: Dictionary) -> void:
	var on: Vector2 = (life.get_parent() as Control).size
	for s in about.get("smoke", []):
		var p := _place(s, on)
		var wide := float(s[3]) * on.y
		var warm := float(_on.get(str(s[4]), 1.0))
		for i in 9:
			var age := fposmod(_t * 0.075 + i / 9.0, 1.0)
			var r := wide * (0.55 + 2.0 * age)
			var at := p + Vector2(age * age * 3.4 + 0.22 * sin(i * 2.4 + age * 5.0), -age * 6.2) * wide
			var col := Color(0.55, 0.26, 0.16).lerp(Color(0.13, 0.10, 0.17), clampf(age * 2.6 + 1.0 - warm, 0.0, 1.0))
			life.draw_texture_rect(_puff(), Rect2(at - Vector2(r, r), Vector2(r, r) * 2.0), false, Color(col, 0.40 * sin(PI * sqrt(age))))


static var _soft: GradientTexture2D


static func _puff() -> Texture2D:
	if _soft == null:
		_soft = GradientTexture2D.new()
		_soft.gradient = Gradient.new()
		_soft.gradient.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
		_soft.gradient.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.45), Color(1, 1, 1, 0)])
		_soft.fill = GradientTexture2D.FILL_RADIAL
		_soft.fill_from = Vector2(0.5, 0.5)
		_soft.fill_to = Vector2(1.0, 0.5)
		_soft.width = 64
		_soft.height = 64
	return _soft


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
	for end in PARTS:   # (big pictures: off to one side, so nothing stops for them)
		ResourceLoader.load_threaded_request(PICTURE % [id, end])
	_coming = {"id": id, "secs": secs}


func _loaded(id: String) -> bool:
	return PARTS.all(func(end): return ResourceLoader.load_threaded_get_status(PICTURE % [id, end]) != ResourceLoader.THREAD_LOAD_IN_PROGRESS)


func _take(id: String) -> Array:
	return PARTS.map(func(end): return ResourceLoader.load_threaded_get(PICTURE % [id, end]))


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
		(r.material as ShaderMaterial).set_shader_parameter("lean", -_lean)
		for life in r.get_children():
			life.queue_redraw()
