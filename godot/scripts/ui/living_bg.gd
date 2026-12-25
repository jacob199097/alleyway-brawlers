extends Control
## Full-screen menu backdrop that never sits still: the art drifts and follows the mouse a
## little (parallax), rain streaks across it (outdoors), warm embers float up, and a vignette pulls
## the eye to the middle. Built by UI.background(). The alley in winter (scripts/holiday.gd): snow for the rain. A picture with a map of itself (assets/film/<picture>_z.png:
## tools/blender/render_rooms.py for the filmed rooms, tools/live_art/make_rooms.py for the painted ones) has
## depth: near things slide past far ones, wet floors shiver, lamps breathe (room.gdshader). And somebody goes about in it now and then, or spars all
## the time (tools/blender/clips.py: film/<picture>_p.webp, every frame of them; data/clips.json, where each goes).

const Holiday := preload("res://scripts/holiday.gd")
const PARALLAX := 22.0   # px the art shifts toward the mouse at the screen edge
const OVERSCAN := 1.07   # art is drawn slightly larger so the drift never shows an edge
const LEAN := Vector2(0.030, 0.018)   # how far the nearest things slide against the farthest, the mouse at an edge (of the picture)

var _art: TextureRect
var _room: ShaderMaterial   # (it moves by itself)
var _deep := false          # ... and has depth
var _clips: Array = []      # what people do in it: [{round, wait, frames: [x, y, wide, high in the picture, the same on the sheet]}]
var _about := {}            # ... and how fast, of how big a picture, on how big a sheet
var _sheet := ""            # (their frames' picture, loading off to one side)
var _doing := -1            # which of them is going on
var _since := 0.0           # for how long; below 0: how long until
var _shown := -1
var _rain_p: CPUParticles2D
var _embers_p: CPUParticles2D
var _t := 0.0
var _lean := Vector2.ZERO


func setup(texture: Texture2D, dim: float, rain := true) -> Control:
	size = UI.frame()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	_art = TextureRect.new()
	_art.texture = texture
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_art.size = size * OVERSCAN
	_art.position = -(_art.size - size) / 2
	_art.pivot_offset = _art.size / 2
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_art)
	var film := "film/" + texture.resource_path.get_file().get_basename() if texture and not Game.battery_saver() else ""
	var map: Texture2D = UI.tex(film + "_z.png") if film != "" else null
	var stirs: Texture2D = UI.tex(film + "_s.png") if film != "" else null   # what sways in it (tools/blender/sways.py): phones have this one only
	if map or stirs:
		_room = ShaderMaterial.new()
		_room.shader = preload("res://shaders/room.gdshader")
		_deep = map != null
		_room.set_shader_parameter("deep", _deep)
		if map:
			_room.set_shader_parameter("map", map)
		_room.set_shader_parameter("alive", 0.0 if Game.settings.get("photosensitive", false) else 1.0)
		if stirs:
			_room.set_shader_parameter("sways", stirs)
			_room.set_shader_parameter("sway_kinds", stirs)
			_room.set_shader_parameter("swaying", true)
		_art.material = _room
		if map and not Game.mobile() and not Game.settings.get("photosensitive", false):
			_people(texture.resource_path.get_file().get_basename())
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, dim)
	veil.size = size
	veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(veil)
	if rain:
		_rain_p = _snow() if texture and Holiday.falling(texture.resource_path) == "snow" else _rain()
		add_child(_rain_p)
	_embers_p = _embers()
	add_child(_embers_p)
	add_child(_vignette())
	return self


## A screen wider or taller than the frame (a phone, scripts/widescreen.gd): the backdrop reaches
## its edges, m beyond the frame on each side.
func fill_frame(m: Vector2) -> void:
	position = -m
	size = UI.frame() + m * 2
	_art.size = size * OVERSCAN
	_art.pivot_offset = _art.size / 2
	if _rain_p:
		_rain_p.position = Vector2(size.x / 2 + 100, -60)   # (rain falls across all of it, slanted)
		_rain_p.emission_rect_extents.x = size.x / 2 + 340
	_embers_p.position = Vector2(size.x / 2, size.y + 30)
	_embers_p.emission_rect_extents.x = size.x / 2 + 20
	for c in get_children():
		if c is Control and c != _art:   # (the veil and the vignette)
			c.size = size


# ── People going about in it ─────────────────────────────────────────────────

static var _all := {}   # data/clips.json


func _people(picture: String) -> void:
	if _all.is_empty():
		var got = JSON.parse_string(FileAccess.get_file_as_string("res://data/clips.json")) if FileAccess.file_exists("res://data/clips.json") else null
		_all = got if got is Dictionary else {"": {}}
	var path := "res://assets/film/%s_p.webp" % picture
	if not _all.has(picture) or not ResourceLoader.exists(path):
		return
	_about = _all[picture]
	_clips = _about.clips
	_sheet = path
	ResourceLoader.load_threaded_request(path)


func _exit_tree() -> void:
	if _sheet != "":   # (asked for, and not taken yet)
		ResourceLoader.load_threaded_get(_sheet)
		_sheet = ""


func _go_about(delta: float) -> void:
	if _sheet != "":
		if ResourceLoader.load_threaded_get_status(_sheet) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
		var sheet = ResourceLoader.load_threaded_get(_sheet)
		_sheet = ""
		if not sheet is Texture2D:
			_clips = []
			return
		_room.set_shader_parameter("clip", sheet)
		_next(true)
	_since += delta
	if _since < 0.0:
		return
	var c: Dictionary = _clips[_doing]
	var i := int(_since * float(_about.fps))
	if i >= c.frames.size() and not c.round:
		_next(false)
		return
	var last: float = c.frames.size() / float(_about.fps)
	_room.set_shader_parameter("clip_much", clampf(minf(_since, 9.0 if c.round else last - _since) / 0.35, 0.0, 1.0))
	i %= c.frames.size()
	if i != _shown:
		_shown = i
		var f: Array = c.frames[i]
		var of := Vector4(_about.of[0], _about.of[1], _about.of[0], _about.of[1])
		var on := Vector4(_about.sheet[0], _about.sheet[1], _about.sheet[0], _about.sheet[1])
		_room.set_shader_parameter("clip_at", Vector4(f[0], f[1], f[2], f[3]) / of)
		_room.set_shader_parameter("clip_from", Vector4(f[4], f[5], f[6], f[7]) / on)


## The next of them, after a while: never two at once.
func _next(first: bool) -> void:
	_doing = randi() % _clips.size() if first else (_doing + 1) % _clips.size()
	_shown = -1
	_room.set_shader_parameter("clip_much", 0.0)
	var wait: Array = _clips[_doing].wait
	_since = 0.0 if _clips[_doing].round else -(randf_range(1.0, 4.0) if first else randf_range(wait[0], wait[1]))


func _process(delta: float) -> void:
	_t += delta
	if not _clips.is_empty():
		_go_about(delta)
	var m := (Game.pad.pointer(self) / size - Vector2(0.5, 0.5)).clamp(Vector2(-0.5, -0.5), Vector2(0.5, 0.5))
	var sway := Vector2(sin(_t * 0.11), cos(_t * 0.07))
	if _deep:   # (the picture's own depth does most of the moving)
		var lean := (m * 2.0 + sway * 0.35) * LEAN
		_lean = _lean.lerp(lean, 1.0 - exp(-3.0 * delta))
		_room.set_shader_parameter("lean", -_lean)
	var target := -(_art.size - size) / 2 - m * PARALLAX * (1.0 if _deep else 2.0) + sway * 6.0
	_art.position = _art.position.lerp(target, 1.0 - exp(-3.0 * delta))
	_art.scale = Vector2.ONE * (1.0 + 0.012 * sin(_t * 0.17))


func _rain() -> CPUParticles2D:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(1, 1, 1, 0), Color(0.8, 0.88, 1.0, 1), Color(1, 1, 1, 0)])
	g.offsets = PackedFloat32Array([0.0, 0.6, 1.0])
	var streak := GradientTexture2D.new()
	streak.gradient = g
	streak.fill_from = Vector2(0.5, 0.0)
	streak.fill_to = Vector2(0.5, 1.0)
	streak.width = 2
	streak.height = 46
	var p := CPUParticles2D.new()
	p.texture = streak
	p.amount = 70 if Game.mobile() else 140   # (a phone: half the rain, for the battery)
	p.lifetime = 0.8
	p.preprocess = 1.0
	p.position = Vector2(1060, -60)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(1300, 10)
	p.direction = Vector2(-0.22, 1.0)
	p.spread = 2.0
	p.gravity = Vector2.ZERO
	p.initial_velocity_min = 1300.0
	p.initial_velocity_max = 1800.0
	p.particle_flag_align_y = true
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.2
	p.color = Color(1, 1, 1, 0.13)
	return p


func _snow() -> CPUParticles2D:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.9), Color(1, 1, 1, 0)])
	g.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
	var flake := GradientTexture2D.new()
	flake.gradient = g
	flake.fill = GradientTexture2D.FILL_RADIAL
	flake.fill_from = Vector2(0.5, 0.5)
	flake.fill_to = Vector2(1.0, 0.5)
	flake.width = 24
	flake.height = 24
	var p := CPUParticles2D.new()
	p.texture = flake
	p.amount = 90 if Game.mobile() else 220
	p.lifetime = 14.0
	p.preprocess = 14.0
	p.position = Vector2(1060, -60)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(1300, 10)
	p.direction = Vector2(-0.16, 1.0)
	p.spread = 12.0
	p.gravity = Vector2.ZERO
	p.initial_velocity_min = 85.0
	p.initial_velocity_max = 210.0
	p.scale_amount_min = 0.16
	p.scale_amount_max = 0.62
	p.color = Color(0.94, 0.97, 1.0, 0.75)
	return p


func _embers() -> CPUParticles2D:
	var dot_g := Gradient.new()
	dot_g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	var dot := GradientTexture2D.new()
	dot.gradient = dot_g
	dot.fill = GradientTexture2D.FILL_RADIAL
	dot.fill_from = Vector2(0.5, 0.5)
	dot.fill_to = Vector2(1.0, 0.5)
	dot.width = 16
	dot.height = 16
	var p := CPUParticles2D.new()
	p.texture = dot
	p.amount = 13 if Game.mobile() else 26
	p.lifetime = 9.0
	p.preprocess = 9.0
	p.position = Vector2(960, 1110)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(980, 10)
	p.direction = Vector2(0.15, -1.0)
	p.spread = 25.0
	p.gravity = Vector2.ZERO
	p.initial_velocity_min = 50.0
	p.initial_velocity_max = 130.0
	p.angular_velocity_min = -40.0
	p.angular_velocity_max = 40.0
	p.scale_amount_min = 0.3
	p.scale_amount_max = 0.9
	var ramp := Gradient.new()
	ramp.colors = PackedColorArray([Color(1, 0.6, 0.25, 0.0), Color(1, 0.65, 0.3, 0.55), Color(1, 0.4, 0.6, 0.0)])
	ramp.offsets = PackedFloat32Array([0.0, 0.3, 1.0])
	p.color_ramp = ramp
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	p.material = m
	return p


func _vignette() -> TextureRect:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(0, 0, 0, 0), Color(0, 0, 0, 0), Color(0, 0, 0, 0.62)])
	g.offsets = PackedFloat32Array([0.0, 0.5, 1.0])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.05, 0.5)
	t.width = 256
	t.height = 144
	var r := TextureRect.new()
	r.texture = t
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_SCALE
	r.size = size
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r
