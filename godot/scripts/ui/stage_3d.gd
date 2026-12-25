extends TextureRect
## A place in 3D: a set (assets/models/set_<place>.glb, tools/blender/make_sets.py), lit, with its weather, its lamps, its
## props and what moves in it. data/stage.json has each place's light and weather. A match's arena (duel/arena_3d.gd) and
## the turf map (ui/turf_3d.gd) are made of this.
## (No class_name: a patch can't add one. Use preload.)

const ModelFx := preload("res://scripts/ui/model_fx.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const DATA := "res://data/stage.json"
const SURFACE := "res://assets/surfaces/%s_%s.webp"
const PROPS := 2                    # the layer props are lit on (the set, on 1, has its light baked in)
const WEATHER := {
	"rain": {"n": 900, "life": 0.55, "box": Vector3(8, 0.5, 8), "at": Vector3(0, 7.5, -1.5), "way": Vector3(0.6, -13, 0), "size": Vector2(0.008, 0.46), "col": Color(0.70, 0.80, 1.0, 0.32), "line": true},
	"snow": {"n": 1000, "life": 7.0, "box": Vector3(9, 0.5, 8), "at": Vector3(0, 6.5, -1.5), "way": Vector3(0.35, -0.95, 0.1), "size": Vector2(0.055, 0.055), "col": Color(0.95, 0.98, 1.0, 0.95), "spread": 22.0},
	"ash": {"n": 260, "life": 8.0, "box": Vector3(8, 0.5, 7), "at": Vector3(0, 5.5, -1.5), "way": Vector3(0.45, -0.6, 0), "size": Vector2(0.055, 0.034), "col": Color(0.60, 0.56, 0.53, 0.85), "spread": 26.0},
	"embers": {"n": 170, "life": 5.0, "box": Vector3(9, 0.3, 7), "at": Vector3(0, -0.2, -2), "way": Vector3(0.2, 1.1, 0), "size": Vector2(0.036, 0.036), "col": Color(1.0, 0.48, 0.12, 1.0), "sway": 0.9, "add": true},
	"dust": {"n": 90, "life": 11.0, "box": Vector3(6, 2.2, 5), "at": Vector3(0, 2.0, -1), "way": Vector3(0.05, 0.03, 0), "size": Vector2(0.026, 0.026), "col": Color(1.0, 0.92, 0.78, 0.4), "sway": 0.3, "add": true},
	"motes": {"n": 120, "life": 9.0, "box": Vector3(7, 2.5, 6), "at": Vector3(0, 1.8, -2), "way": Vector3(0.0, 0.22, 0), "size": Vector2(0.04, 0.04), "col": Color(0.78, 0.5, 1.0, 0.9), "sway": 0.5, "add": true},
	"petals": {"n": 110, "life": 8.0, "box": Vector3(9, 0.6, 7), "at": Vector3(-1, 5.0, -2), "way": Vector3(0.55, -0.62, 0.05), "size": Vector2(0.10, 0.06), "col": Color(1.0, 0.62, 0.76, 0.95), "sway": 1.0},
	"sand": {"n": 240, "life": 3.0, "box": Vector3(9, 1.4, 7), "at": Vector3(-3, 1.0, -2), "way": Vector3(3.2, 0.15, 0), "size": Vector2(0.09, 0.009), "col": Color(1.0, 0.8, 0.55, 0.34), "sway": 0.5},
	"mist": {"n": 16, "life": 14.0, "box": Vector3(9, 0.2, 5), "at": Vector3(0, 0.35, -2.5), "way": Vector3(0.22, 0.01, 0), "size": Vector2(5.0, 1.5), "col": Color(0.62, 0.75, 0.88, 0.075), "sway": 0.1, "soft": true},
}

static var _data := {}
static var _skins := {}             # a set's material by its name

var place := ""
var _view: SubViewport
var _cam: Camera3D
var _env: Environment
var _sky: ShaderMaterial
var _key: DirectionalLight3D
var _rim: DirectionalLight3D
var _lens: ShaderMaterial           # what the camera does to the picture: focus, shade in the corners (lens3d.gdshader)
var _set: Node3D
var _weather: GPUParticles3D
var _lamps: Array = []              # [light, energy]
var _wanted: Array = []             # paths being loaded
var _movers: Array = []             # what moves by itself: [node, how, how fast, where it was, a number of its own, how lately it was touched]
var _gust := 0.0                    # and faster, for a moment
var _kept := {}                     # path -> resource, for as long as this is on show
var _shot := {}
var _t := 0.0
var _tremble := 0.0
var _slow := 1.0 / 60.0             # a frame's length, evened out (arena_3d.gd _ease_off)
var _looked := 0
var _fine := 1.25                    # drawn this much finer than the screen shows it, then smoothed down
var _clock := 0                      # when the last picture was, by the computer's own clock
var _eased := 0


static func data() -> Dictionary:
	if _data.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_data = d if d is Dictionary else {"places": {}}
	return _data


static func set_path(id: String) -> String:
	return "res://assets/models/set_%s.glb" % id


## A screen, the models (a phone's build leaves them out), and a graphics chip that isn't being spared.
static func ready_to_show() -> bool:
	return DisplayServer.get_name() != "headless" and not Game.battery_saver() and ResourceLoader.exists(set_path("alley"))


static func has_place(id: String) -> bool:
	return ResourceLoader.exists(set_path(id))


func _build() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
	position = -m
	size = UI.frame() + m * 2.0
	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.mesh_lod_threshold = 0.0
	_view.size = Vector2i(size * 0.6) if Game.mobile() else Game.sharp_size(size, _fine)
	if not Game.mobile():
		Game.get_tree().root.size_changed.connect(_resized)
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	_view.positional_shadow_atlas_size = 0
	add_child(_view)
	texture = _view.get_texture()
	_env = Environment.new()
	_sky = ShaderMaterial.new()
	_sky.shader = preload("res://shaders/sky3d.gdshader")
	var sky := Sky.new()
	sky.sky_material = _sky
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	_env.sky = sky
	_env.background_mode = Environment.BG_SKY
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.fog_enabled = true
	_env.fog_sky_affect = 0.0
	_env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	_env.tonemap_white = 3.0
	_env.glow_enabled = true
	_env.glow_intensity = 0.75
	_env.glow_bloom = 0.05
	_env.glow_hdr_threshold = 0.85
	var we := WorldEnvironment.new()
	we.environment = _env
	_view.add_child(we)
	_key = DirectionalLight3D.new()
	_key.shadow_enabled = not Game.mobile()
	_key.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	_key.directional_shadow_max_distance = 13.0
	_key.shadow_bias = 0.03
	_key.shadow_normal_bias = 1.0
	_key.shadow_blur = 1.6
	_view.add_child(_key)
	_rim = DirectionalLight3D.new()
	_rim.light_cull_mask = PROPS
	_view.add_child(_rim)
	_cam = Camera3D.new()
	_cam.near = 0.05
	_cam.far = 220.0
	_view.add_child(_cam)
	if not Game.mobile():
		_lens = ShaderMaterial.new()
		_lens.shader = preload("res://shaders/lens3d.gdshader")
		_lens.render_priority = -128      # (before anything see-through: the flames and the rain go on over it)
		var sheet := MeshInstance3D.new()
		var quad := QuadMesh.new()
		quad.size = Vector2(2, 2)
		sheet.mesh = quad
		sheet.material_override = _lens
		sheet.extra_cull_margin = 16384.0
		sheet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_view.add_child(sheet)


# ── Loading ──────────────────────────────────────────────────────────────────

func _want(path: String) -> void:
	if not _wanted.has(path) and not _kept.has(path):
		ResourceLoader.load_threaded_request(path)
		_wanted.append(path)


## Is everything asked for loaded?
func loaded() -> bool:
	for p in _wanted.duplicate():
		if ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return false
		_kept[p] = ResourceLoader.load_threaded_get(p)
		_wanted.erase(p)
	return true


# ── The place ────────────────────────────────────────────────────────────────

## What's known of a place, and its set (duel/arena_3d.gd has another for a time of the year).
func _about(id: String) -> Dictionary:
	return data().places.get(id, {})


func _set_file(id: String) -> String:
	return set_path(id)


func go(id: String) -> void:
	place = id
	var about := _about(id)
	if _set:
		_set.queue_free()
	_lamps.clear()
	_set = (load(_set_file(id)) as PackedScene).instantiate()
	_view.add_child(_set)
	_dress(about)
	_key.light_color = Color(about.get("key", "ffffff"))
	_key.light_energy = float(about.get("power", 1.0))
	var f: Array = about.get("from", [0.5, 0.9, 0.6])
	_key.look_at_from_position(Vector3(f[0], f[1], f[2]) * 5.0, Vector3.ZERO)
	_rim.light_color = Color(about.get("rim", "ffffff"))
	_rim.light_energy = 1.5
	_rim.look_at_from_position(Vector3(-f[0] * 1.3, 0.75, -0.9) * 5.0, Vector3.ZERO)
	_env.fog_light_color = Color(about.get("fog", "202030"))
	_env.fog_density = float(about.get("density", 0.012))
	_env.ambient_light_color = Color(about.get("ambient", "606080"))
	_env.ambient_light_energy = float(about.get("level", 0.5))
	var tint := Color(about.get("sky", "181028"))
	var inside := str(about.get("sky", "")) == "000000"
	_sky.set_shader_parameter("tint", Vector3(tint.r, tint.g, tint.b))
	_sky.set_shader_parameter("haze", Vector3(_env.fog_light_color.r, _env.fog_light_color.g, _env.fog_light_color.b) * (0.0 if inside else 0.8))
	_sky.set_shader_parameter("stars", 0.0 if inside else float(about.get("stars", 0.6)))
	_sky.set_shader_parameter("lamp", Vector4(f[0], maxf(0.25, f[1]), f[2], 1.5 * minf(1.4, _key.light_energy)))
	_sky.set_shader_parameter("lamp_colour", Vector3(_key.light_color.r, _key.light_color.g, _key.light_color.b))
	_sky.set_shader_parameter("back", Vector4(-f[0] * 1.3, 0.55, -0.9, 1.6))
	_sky.set_shader_parameter("back_colour", Vector3(_rim.light_color.r, _rim.light_color.g, _rim.light_color.b))
	_sky.set_shader_parameter("clouds", float(about.get("clouds", 0.55)))
	var moon: Array = about.get("moon", [0.3, 0.36, -0.88, 1.0])
	_sky.set_shader_parameter("moon", Vector4(moon[0], moon[1], moon[2], 0.0 if inside else moon[3]))
	_sky.set_shader_parameter("under", float(about.has("eye")))
	var eye: Array = about.get("eye", [0.0, -0.4, -1.0, 0.0])
	_sky.set_shader_parameter("eye", Vector4(eye[0], eye[1], eye[2], eye[3]))
	_rain(str(about.get("weather", "")))
	establish()


## The set's named materials become real ones, its marks lamps and props.
func _dress(about: Dictionary) -> void:
	for mi: MeshInstance3D in _set.find_children("*", "MeshInstance3D", true, false):
		mi.layers = 1
		mi.lod_bias = 100.0
		for i in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(i)
			var n := m.resource_name if m else ""
			mi.set_surface_override_material(i, skin(n, about))
			if n.begins_with("Glow") or n.begins_with("Glass") or n.begins_with("Water"):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for n: Node3D in _set.find_children("Lamp_*", "Node3D", true, false):
		var p := str(n.name).split("_")
		var l := OmniLight3D.new()
		l.light_color = Color(p[1])
		l.omni_range = float(p[3]) / 10.0
		l.omni_attenuation = 1.1
		l.light_energy = float(p[2]) / 10.0
		l.light_specular = 1.0
		n.add_child(l)
		_lamps.append([l, l.light_energy])
	_movers.clear()
	for n: Node3D in _set.find_children("Move_*", "Node3D", true, false):
		var p := str(n.name).split("_")      # Move_<how>_<how fast, in hundredths>_<n>
		_movers.append([n, p[1], float(p[2]) / 100.0, n.transform, float(p[3]) * 1.7, 0.0])
	for n: Node3D in _set.find_children("Prop_*", "Node3D", true, false):
		var path := "res://assets/models/prop_%s.glb" % str(n.name).trim_prefix("Prop_").get_slice("_", 0)
		if not ResourceLoader.exists(path):
			continue
		var prop: Node3D = (load(path) as PackedScene).instantiate()
		ModelFx.light(prop)
		for mi: MeshInstance3D in prop.find_children("*", "MeshInstance3D", true, false):
			mi.layers = PROPS
			mi.lod_bias = 100.0
		n.add_child(prop)
		_blob(n, 0.9)


## A set's material from its name (see tools/blender/make_sets.py).
static func skin(n: String, about := {}) -> Material:
	var p := n.split("|")
	var wet := float(about.get("wet", 0.0))
	var key := n + str(wet if p[0] == "S" else 0.0) + str(about.get("water", "") if p[0] == "Water" else "")
	if _skins.has(key):
		return _skins[key]
	var out: Material
	match p[0]:
		"S":
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/set3d.gdshader")
			for k in ["color", "normal", "orm"]:
				m.set_shader_parameter(k + "_map", load(SURFACE % [p[1], k]))
			m.set_shader_parameter("tint", Color(p[2]))
			m.set_shader_parameter("grime", 0.0 if p[1] in ["snow", "ice", "lava", "grass"] else 0.45 if p[1] in ["canvas", "carpet", "marble"] else 1.0)
			m.set_shader_parameter("wet", wet if p[1] in ["asphalt", "concrete", "roofing", "cobble", "planks", "soil", "tiles", "marble", "brick", "blocks", "plates"] else 0.0)
			m.set_shader_parameter("loose", 0.9 if p[1] in ["snow", "ice", "sand", "soil", "rock", "lava", "grass", "asphalt", "concrete"] else 0.0)
			if p[1] == "lava":
				m.set_shader_parameter("hot", Color(1.0, 0.42, 0.1))
			out = m
		"City":
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/front3d.gdshader")
			m.set_shader_parameter("tint", Color(p[1]))
			out = m
		"Water":
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/water3d.gdshader")
			m.set_shader_parameter("tint", Color(str(about.get("water", p[1]))))
			m.set_shader_parameter("sky", Color(str(about.get("fog", "202030"))))
			m.set_shader_parameter("speed", 0.6)
			out = m
		"Glow":
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/glow3d.gdshader")
			m.set_shader_parameter("tint", Color(p[1]))
			m.set_shader_parameter("power", minf(float(p[2]), 2.6))
			m.set_shader_parameter("kind", maxi(0, ["lamp", "lava", "tank", "portal", "mirror"].find(p[3] if p.size() > 3 else "lamp")))
			out = m
		_:
			var m := StandardMaterial3D.new()
			var c := Color(p[1]) if p.size() > 1 else Color(0.1, 0.1, 0.1)
			m.albedo_color = Color(c, 0.42 if c.get_luminance() > 0.12 else 0.8)
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.roughness = 0.06
			m.metallic = 0.25
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			out = m
	_skins[key] = out
	return out


## The shade under something: it stands on the floor, not over it.
func _blob(at: Node3D, r: float) -> void:
	var q := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * r * 2.0
	q.mesh = plane
	q.position.y = 0.012
	q.layers = 1
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	q.material_override = _shade()
	at.add_child(q)


static var _shade_mat: StandardMaterial3D

static func _shade() -> StandardMaterial3D:
	if _shade_mat == null:
		var g := GradientTexture2D.new()
		g.gradient = Gradient.new()
		g.gradient.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
		g.gradient.colors = PackedColorArray([Color(0, 0, 0, 0.78), Color(0, 0, 0, 0.42), Color(0, 0, 0, 0)])
		g.fill = GradientTexture2D.FILL_RADIAL
		g.fill_from = Vector2(0.5, 0.5)
		g.fill_to = Vector2(1.0, 0.5)
		_shade_mat = StandardMaterial3D.new()
		_shade_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_shade_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_shade_mat.albedo_texture = g
		_shade_mat.disable_fog = true
	return _shade_mat


static var _flakes := {}

## A flake, a petal, an ember: solid, with a soft edge (a mere glow is lost against the arena). rim: a thin dark one, so snow
## shows against snow.
static func _flake(rim := false) -> GradientTexture2D:
	if not _flakes.has(rim):
		var t := GradientTexture2D.new()
		t.width = 32
		t.height = 32
		t.gradient = Gradient.new()
		var edge := Color(0.30, 0.38, 0.58) if rim else Color.WHITE
		t.gradient.offsets = PackedFloat32Array([0.0, 0.5, 0.68, 1.0])
		t.gradient.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.95), Color(edge, 0.6), Color(edge, 0.0)])
		t.fill = GradientTexture2D.FILL_RADIAL
		t.fill_from = Vector2(0.5, 0.5)
		t.fill_to = Vector2(1.0, 0.5)
		_flakes[rim] = t
	return _flakes[rim]


func _rain(kind: String) -> void:
	if _weather:
		_weather.queue_free()
		_weather = null
	var w: Dictionary = WEATHER.get(kind, {})
	var level: float = Game.arena_level()
	if w.is_empty() or level <= 0.05:
		return
	_weather = GPUParticles3D.new()
	_weather.amount = maxi(8, int(w.n * minf(1.0, level)))
	_weather.lifetime = w.life
	_weather.preprocess = w.life
	_weather.visibility_aabb = AABB(Vector3(-20, -5, -20), Vector3(40, 20, 40))
	_weather.position = w.at
	_weather.layers = PROPS
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = w.box
	m.direction = (w.way as Vector3).normalized()
	m.spread = 3.0 if w.get("line", false) else float(w.get("spread", 14.0))     # (snow and ash: a gust would carry nearly all of it off)
	var v: float = (w.way as Vector3).length()
	m.initial_velocity_min = v * 0.8
	m.initial_velocity_max = v * 1.2
	m.gravity = Vector3.ZERO
	m.scale_min = 0.5
	m.scale_max = 1.5
	if w.has("sway"):
		m.turbulence_enabled = true
		m.turbulence_noise_strength = float(w.sway) * 0.6
		m.turbulence_noise_scale = 3.0
		m.turbulence_influence_min = 0.03
		m.turbulence_influence_max = 0.10
	var fade := GradientTexture1D.new()
	fade.gradient = Gradient.new()
	fade.gradient.offsets = PackedFloat32Array([0.0, 0.15, 0.8, 1.0])
	fade.gradient.colors = PackedColorArray([Color(1, 1, 1, 0), Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	m.color_ramp = fade
	_weather.process_material = m
	var q := QuadMesh.new()
	q.size = w.size
	var s := StandardMaterial3D.new()
	s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	s.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	s.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if w.get("add", false) else BaseMaterial3D.BLEND_MODE_MIX
	s.vertex_color_use_as_albedo = true
	s.albedo_color = w.col
	s.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y if w.get("line", false) else BaseMaterial3D.BILLBOARD_PARTICLES
	s.cull_mode = BaseMaterial3D.CULL_DISABLED
	if not w.get("line", false):
		s.albedo_texture = Totem.glow() if w.get("soft", false) else _flake(kind == "snow")
	if kind in ["petals", "ash", "snow"]:          # (they turn as they come down)
		m.angle_min = -180.0
		m.angle_max = 180.0
		m.angular_velocity_min = -70.0
		m.angular_velocity_max = 70.0
	q.material = s
	_weather.draw_pass_1 = q
	_view.add_child(_weather)


# ── What moves ───────────────────────────────────────────────────────────────

## Where the camera stands (whoever's place this is says).
func establish() -> void:
	pass


## What moves by itself: gears and wheels turning, fish swimming, a crowd on its feet, lamps and flags swinging.
func _move(delta: float) -> void:
	_gust = maxf(0.0, _gust - delta * 0.6)
	for m in _movers:
		m[5] = maxf(0.0, m[5] - delta * 0.55)
		var gust := maxf(_gust, m[5])                # (all of it, or it's been touched)
		var knock: float = m[5] * sin((1.4 - m[5]) * 13.0) * 0.6 if m[5] > 0.0 else 0.0
		if m[1] == "swim":
			m[4] += delta * 3.0 * m[5]               # (it darts off)
		var n: Node3D = m[0]
		var home: Transform3D = m[3]
		var t: float = _t * m[2] + m[4]
		match m[1]:
			"spin":      # about the upright
				n.rotate_object_local(Vector3.UP, m[2] * delta * (1.0 + 3.0 * gust))
			"roll":      # facing us (not "wheel": the importer takes a name with that in it for a car's)
				n.rotate_object_local(Vector3.BACK, m[2] * delta * (1.0 + 3.0 * gust))
			"swing":     # hanging
				n.transform = home * Transform3D(Basis(Vector3.BACK, sin(t) * (0.05 + 0.25 * _gust) + knock * 0.6), Vector3.ZERO)
			"sway":      # rooted
				n.transform = home * Transform3D(Basis(Vector3(0.6, 0, 1).normalized(), sin(t) * (0.02 + 0.06 * _gust) + knock * 0.12), Vector3.ZERO)
			"flame":
				var f := sin(t * 13.0) * 0.10 + sin(t * 23.0) * 0.06 if not Game.photosafe() else sin(t * 2.0) * 0.05
				n.transform = home * Transform3D(Basis.from_scale(Vector3(1.0 - f * 0.5, 1.0 + f + 1.3 * gust, 1.0 - f * 0.5)), Vector3.ZERO)
			"wisp":      # a flame with nobody holding it
				var f := sin(t * 5.0) * 0.08
				n.transform = home * Transform3D(Basis.from_scale(Vector3(1.0 - f * 0.5, 1.0 + f + 0.8 * gust, 1.0 - f * 0.5)), Vector3(sin(t * 0.43) * 0.5, sin(t) * 0.16 + 0.3 * _gust, cos(t * 0.31) * 0.35))
			"float":
				n.transform = home * Transform3D(Basis(Vector3.UP, sin(t * 0.37) * 0.25), Vector3(0, sin(t) * 0.14 + 0.3 * _gust + absf(knock) * 0.5, 0))
			"cheer":     # up and down on its feet, higher when it's just seen something
				n.transform = home.translated(Vector3(0, absf(sin(t * 3.0)) * (0.02 + 0.22 * gust), 0))
			"swim":      # round and about, nose first
				var c := Vector3(sin(t) * 1.0 + sin(t * 2.3) * 0.25, 0, cos(t * 0.8) * 0.7)
				var c2 := Vector3(sin(t + 0.05) + sin((t + 0.05) * 2.3) * 0.25, 0, cos((t + 0.05) * 0.8) * 0.7)
				var way := c2 - c
				n.transform = Transform3D(Basis(Vector3.UP, atan2(way.x, way.z) + sin(t * 14.0) * 0.12), home.origin + c * home.basis.get_scale().x)
				n.scale = home.basis.get_scale()


## The window's another size (or the picture's to be drawn with fewer pixels).
func _resized() -> void:
	_view.size = Game.sharp_size(size, _fine)


## How long the last picture really took (not the game's time: that's slowed, sped up or fixed). A hitch counts little.
func _took() -> float:
	var now := Time.get_ticks_usec()
	var secs := (now - _clock) / 1000000.0
	_clock = now
	return minf(secs, 0.05)


func shake(power := 1.0) -> void:
	_tremble = maxf(_tremble, power * Game.flash_level())
