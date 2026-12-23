extends TextureRect
## Where Story Mode's cutscenes are filmed, live: a 3D set (assets/models/set_<arena>.glb, tools/blender/make_sets.py)
## with the people of the scene standing in it (actor_3d.gd), lit, and a camera that finds its own shots: the place first,
## over a shoulder, close on whoever is talking, from below when they shout. cutscene.gd tells it who says what.
## People stand either side of the middle, turned to each other and a little to us; the cameras stay on our side of
## them, so a set needs no fourth wall. data/stage.json has each place's light and weather, and what people hold.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/stage_3d.gd")
const Actor := preload("res://scripts/ui/actor_3d.gd")
const ModelFx := preload("res://scripts/ui/model_fx.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const DATA := "res://data/stage.json"
const SURFACE := "res://assets/surfaces/%s_%s.webp"
const PEOPLE := 2                   # the layer people and props are lit on (the set, on 1, has its light baked in)
const WEATHER := {
	"rain": {"n": 900, "life": 0.55, "box": Vector3(8, 0.5, 8), "at": Vector3(0, 7.5, -1.5), "way": Vector3(0.6, -13, 0), "size": Vector2(0.006, 0.42), "col": Color(0.62, 0.72, 0.95, 0.24), "line": true},
	"snow": {"n": 420, "life": 7.0, "box": Vector3(9, 0.5, 8), "at": Vector3(0, 6.5, -1.5), "way": Vector3(0.35, -0.95, 0.1), "size": Vector2(0.032, 0.032), "col": Color(0.92, 0.96, 1.0, 0.85), "sway": 0.6},
	"ash": {"n": 130, "life": 8.0, "box": Vector3(8, 0.5, 7), "at": Vector3(0, 5.5, -1.5), "way": Vector3(0.45, -0.6, 0), "size": Vector2(0.028, 0.02), "col": Color(0.42, 0.38, 0.36, 0.8), "sway": 0.8},
	"embers": {"n": 170, "life": 5.0, "box": Vector3(9, 0.3, 7), "at": Vector3(0, -0.2, -2), "way": Vector3(0.2, 1.1, 0), "size": Vector2(0.018, 0.018), "col": Color(1.0, 0.48, 0.12, 1.0), "sway": 0.9, "add": true},
	"dust": {"n": 90, "life": 11.0, "box": Vector3(6, 2.2, 5), "at": Vector3(0, 2.0, -1), "way": Vector3(0.05, 0.03, 0), "size": Vector2(0.011, 0.011), "col": Color(1.0, 0.92, 0.78, 0.5), "sway": 0.3, "add": true},
	"motes": {"n": 120, "life": 9.0, "box": Vector3(7, 2.5, 6), "at": Vector3(0, 1.8, -2), "way": Vector3(0.0, 0.22, 0), "size": Vector2(0.02, 0.02), "col": Color(0.78, 0.5, 1.0, 0.9), "sway": 0.5, "add": true},
	"petals": {"n": 90, "life": 8.0, "box": Vector3(9, 0.6, 7), "at": Vector3(-1, 5.0, -2), "way": Vector3(0.55, -0.62, 0.05), "size": Vector2(0.05, 0.034), "col": Color(1.0, 0.62, 0.76, 0.95), "sway": 1.0},
	"sand": {"n": 240, "life": 3.0, "box": Vector3(9, 1.4, 7), "at": Vector3(-3, 1.0, -2), "way": Vector3(3.2, 0.15, 0), "size": Vector2(0.05, 0.006), "col": Color(1.0, 0.8, 0.55, 0.30), "sway": 0.5},
	"mist": {"n": 16, "life": 14.0, "box": Vector3(9, 0.2, 5), "at": Vector3(0, 0.35, -2.5), "way": Vector3(0.22, 0.01, 0), "size": Vector2(5.0, 1.5), "col": Color(0.62, 0.75, 0.88, 0.075), "sway": 0.1},
}

static var _data := {}
static var _skins := {}             # a set's material by its name

var actors := {}                    # key -> Actor
var place := ""
var _view: SubViewport
var _cam: Camera3D
var _env: Environment
var _sky: ShaderMaterial
var _key: DirectionalLight3D
var _rim: DirectionalLight3D
var _lens: ShaderMaterial           # what the camera does to the picture: focus, shade in the corners (lens3d.gdshader)
var _face: OmniLight3D              # follows the camera: faces are never lost in the dark
var _set: Node3D
var _weather: GPUParticles3D
var _veil: ColorRect
var _lamps: Array = []              # [light, energy]
var _wanted: Array = []             # paths being loaded
var _match := false                  # a match's arena (arena_3d.gd), not a cutscene
var _movers: Array = []             # what moves by itself: [node, how, how fast, where it was, a number of its own, how lately it was touched]
var _gust := 0.0                    # and faster, for a moment
var _kept := {}                     # path -> resource, for as long as this cutscene lasts
var _shot := {}
var _shots := 0
var _last := ""                     # who spoke last
var _before := ""                   # and before them
var _t := 0.0
var _tremble := 0.0
var _dark := 0.0
var _speaking := ""
var _slow := 1.0 / 60.0             # a frame's length, evened out (see _ease_off)
var _looked := 0
var _fine := 1.25                    # drawn this much finer than the screen shows it, then smoothed down
var _clock := 0                      # when the last picture was, by the computer's own clock
var _eased := 0


static func data() -> Dictionary:
	if _data.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_data = d if d is Dictionary else {"cast": {}, "places": {}}
	return _data


static func set_path(id: String) -> String:
	return "res://assets/models/set_%s.glb" % id


## A screen, the models (a phone's build leaves them out), and a graphics chip that isn't being spared.
static func ready_to_show() -> bool:
	return DisplayServer.get_name() != "headless" and not Game.battery_saver() and ResourceLoader.exists(set_path("alley")) and ResourceLoader.exists(Actor.path("cinder"))


static func has_actor(key: String) -> bool:
	return ResourceLoader.exists(Actor.path(key))


static func has_place(id: String) -> bool:
	return ResourceLoader.exists(set_path(id))


static func make() -> TextureRect:
	if not ready_to_show():
		return null
	var s := Self.new()
	s._build()
	return s


func _build() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
	position = -m
	size = Vector2(1920, 1080) + m * 2.0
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
	_rim.light_cull_mask = PEOPLE
	_view.add_child(_rim)
	_face = OmniLight3D.new()
	_face.light_cull_mask = PEOPLE
	_face.omni_range = 5.0
	_face.light_specular = 0.25
	_view.add_child(_face)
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
	_veil = ColorRect.new()
	_veil.color = Color.BLACK
	_veil.size = size
	_veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_veil)
	_cut({"pos": Vector3(0, 2, 7), "look": Vector3(0, 1.3, 0), "fov": 40.0})


# ── Loading ──────────────────────────────────────────────────────────────────

## Start loading what a cutscene needs, on other threads.
func prepare(places: Array, keys: Array) -> void:
	for p in places:
		if has_place(p):
			_want(set_path(p))
	for k in keys:
		if has_actor(k):
			_want(Actor.path(k))


func _want(path: String) -> void:
	if not _wanted.has(path) and not _kept.has(path):
		ResourceLoader.load_threaded_request(path)
		_wanted.append(path)


## Has a place loaded, and the people in it? (No place: everything asked for.)
func loaded(id := "", keys: Array = []) -> bool:
	var need: Array = _wanted.duplicate() if id == "" else ([set_path(id)] + keys.map(func(k): return Actor.path(k))).filter(func(p): return _wanted.has(p))
	for p in need:
		if ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return false
		_kept[p] = ResourceLoader.load_threaded_get(p)
		_wanted.erase(p)
	return true


# ── The place ────────────────────────────────────────────────────────────────

func has_all(id: String, keys: Array) -> bool:
	return has_place(id) and keys.all(func(k): return has_actor(k))


## Change to a place, with these people in it. ours: the keys who stand on the left.
func go(id: String, keys: Array, ours: Array) -> void:
	if place != "":
		_veil.color.a = 1.0
	place = id
	var about: Dictionary = data().places.get(id, {})
	if _set:
		_set.queue_free()
	for k in actors:
		actors[k].queue_free()
	actors.clear()
	_lamps.clear()
	_set = (load(set_path(id)) as PackedScene).instantiate()
	_view.add_child(_set)
	_dress(about)
	_key.light_color = Color(about.get("key", "ffffff"))
	_key.light_energy = float(about.get("power", 1.0))
	var f: Array = about.get("from", [0.5, 0.9, 0.6])
	_key.look_at_from_position(Vector3(f[0], f[1], f[2]) * 5.0, Vector3.ZERO)
	_rim.light_color = Color(about.get("rim", "ffffff"))
	_rim.light_energy = 1.5
	_rim.look_at_from_position(Vector3(-f[0] * 1.3, 0.75, -0.9) * 5.0, Vector3.ZERO)
	_face.light_color = Color(about.get("key", "ffffff")).lerp(Color(1.0, 0.93, 0.85), 0.65)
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
	_people(keys, ours)
	_dim(_dark)
	_shots = 0
	_last = ""
	_before = ""
	_speaking = ""
	establish()
	create_tween().tween_property(_veil, "color:a", 0.0, 0.5)


## The set's named materials become real ones, its marks lamps and props.
func _dress(about: Dictionary) -> void:
	for n: Node3D in _set.find_children("*_t", "Node3D", true, false) if not _match else []:   # (only there in a match)
		n.get_parent().remove_child(n)
		n.free()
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
			mi.layers = PEOPLE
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
	_weather.layers = PEOPLE
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = w.box
	m.direction = (w.way as Vector3).normalized()
	m.spread = 3.0 if w.get("line", false) else 14.0
	var v: float = (w.way as Vector3).length()
	m.initial_velocity_min = v * 0.8
	m.initial_velocity_max = v * 1.2
	m.gravity = Vector3.ZERO
	m.scale_min = 0.6
	m.scale_max = 1.4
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
		s.albedo_texture = Totem.glow()
	q.material = s
	_weather.draw_pass_1 = q
	_view.add_child(_weather)


# ── The people ───────────────────────────────────────────────────────────────

func _people(keys: Array, ours: Array) -> void:
	var left: Array = keys.filter(func(k): return k in ours)
	var right: Array = keys.filter(func(k): return not (k in ours))
	if left.is_empty() or right.is_empty():       # (all of one side: they face each other anyway, turn about)
		left = []
		right = []
		for i in keys.size():
			(left if i % 2 == 0 else right).append(keys[i])
	var giant := func(k) -> bool: return float(data().cast.get(k, {}).get("back", 0.0)) > 0.8
	for g in [[left, -1.0], [right, 1.0]]:
		g[0] = g[0].filter(func(k): return not giant.call(k)) + g[0].filter(giant)      # (giants stand behind their own)
		var x := 0.92
		var last = null
		for i in (g[0] as Array).size():
			_enter(g[0][i], g[1], i, x)
			var a = actors.get(g[0][i])
			if a:
				# (nobody stands inside somebody: a giant's neighbour keeps clear of the giant)
				var room: float = (a.width + last.width) * 0.62 if last else 0.0
				if last and absf(a.position.x - last.position.x) < room and absf(a.position.z - last.position.z) < room:
					a.position.x = last.position.x + g[1] * room
				x = absf(a.position.x) + clampf(a.width * 0.8, 0.62, 1.7) if a.width > 0.9 else x + clampf(a.width * 1.25, 0.62, 1.7)
				last = a


func _enter(k: String, side: float, i: int, x: float) -> void:
	if not has_actor(k) or actors.has(k):
		return
	var about: Dictionary = data().cast.get(k, {})
	var a := Actor.new()
	_view.add_child(a)
	a.setup(k, about)
	a.side = side
	var back := float(about.get("back", 0.0))
	a.position = Vector3(side * (x + maxf(0.0, a.width - 0.5) * 0.7 + back * 0.35), float(about.get("lift", 0.0)), [0.0, -0.75, 0.1, -0.95, -0.4][i % 5] - back)
	a.rotation.y = -side * (float(about.get("turn", 0.88)) + 0.10 * (i % 2)) + randf_range(-0.05, 0.05)
	actors[k] = a
	if float(about.get("lift", 0.0)) == 0.0:
		_blob(a, clampf(a.width * 1.3, 0.5, 2.4))


# ── The camera ───────────────────────────────────────────────────────────────

func _cut(s: Dictionary) -> void:
	_shot = s
	_t = 0.0
	_aim()


## Where the camera looks so that something at p, dist away, sits a little above the frame's middle (the words are below).
func _framed(p: Vector3, dist: float, fov: float, lift := 0.24) -> Vector3:
	return p - Vector3(0, lift * tan(deg_to_rad(fov) * 0.5) * dist, 0)


## Move aside whoever stands between the camera and what it's looking at.
func _clear(pos: Vector3, to: Vector3, but: Array) -> void:
	for k in actors:
		var a = actors[k]
		var seen := true
		if not (k in but):
			var p := Vector2(a.position.x, a.position.z)
			var eye := Vector2(pos.x, pos.z)
			var on := Vector2(to.x, to.z)
			var near := Geometry2D.get_closest_point_to_segment(p, eye, on)
			var r: float = maxf(0.42, a.width * 1.15)
			# (right beside them counts too, if it's the nearer to us)
			if near.distance_to(p) < r and (near.distance_to(on) > 0.35 or p.distance_to(eye) < on.distance_to(eye) - 0.1):
				seen = false
		a.visible = seen


func establish() -> void:
	var s := -1.0 if _shots % 2 else 1.0
	_shots += 1
	var high := 1.0
	for k in actors:
		high = maxf(high, actors[k].tall / 1.8 + actors[k].position.y * 0.6)
	var wide := 0.0
	for k in actors:
		wide = maxf(wide, absf(actors[k].position.x))
	var z := 5.6 + wide * 0.7 + (high - 1.0) * 1.6
	var pos := Vector3(1.7 * s, 1.75 + 0.35 * high, z)
	var to := Vector3(0.0, 1.15 * lerpf(1.0, high, 0.6), -0.8)
	_clear(pos, to, actors.keys())
	_cut({"pos": pos, "look": to, "fov": 40.0, "push": Vector3(-0.75 * s, -0.22, -0.85), "slow": 9.0})


## Somewhere in the place with nobody talking.
func _wander() -> void:
	match _shots % 3:
		0: establish()
		1:
			_shots += 1
			var s := -1.0 if _shots % 2 else 1.0
			_clear(Vector3(3.4 * s, 0.6, 3.6), Vector3(-0.8 * s, 1.5, -2), actors.keys())
			_cut({"pos": Vector3(3.4 * s, 0.55, 3.6), "look": Vector3(-0.8 * s, 1.6, -2.0), "fov": 42.0, "push": Vector3(-0.8 * s, 0.25, -0.1), "slow": 9.0})
		2:
			_shots += 1
			_clear(Vector3(0, 3.4, 5.5), Vector3(0, 1, -1), actors.keys())
			_cut({"pos": Vector3(-0.6, 3.5, 5.8), "look": Vector3(0, 1.0, -1.2), "fov": 42.0, "push": Vector3(1.2, -0.7, -0.5), "slow": 10.0})


func _look_dir(a: Node3D, share: float) -> Vector3:
	var f: Vector3 = a.forward()
	var yaw := lerpf(atan2(f.x, f.z), 0.0, share)
	return Vector3(sin(yaw), 0, cos(yaw))


## Step round until nothing's in the way of a's face: a staff they (or b, whose shoulder this is over) hold, the side
## of their own hood.
func _round(a: Node3D, b: Node3D, h: Vector3, pos: Vector3) -> Vector3:
	var best := pos
	var least := INF
	var out := pos - h
	var face: Vector3 = a.facing()
	for i in range(-9, 10):
		var off := i * 0.12 * (0.4 if b else 1.0)
		var way := out.rotated(Vector3.UP, off)
		var flat := Vector2(way.x, way.z)
		var far := flat.length()
		var cost := absf(off) * 0.6 + maxf(0.0, 0.1 * far - way.z) * 1.5
		for who in [a, b]:
			if who == null:
				continue
			var poles: Dictionary = who.info.get("pole", {})
			for s in poles:
				var g: Vector3 = who.hand(s) - h
				var on := flat / far
				var along := Vector2(g.x, g.z).dot(on)
				if along < 0.0 or along > far - 0.1:
					continue
				var aside := absf(Vector2(g.x, g.z).cross(on)) * far / (far - along)
				cost += 4.0 * maxf(0.0, 1.0 - aside / float(poles[s]))
		if a.info.has("hood"):
			cost += 2.5 * maxf(0.0, absf(flat.angle_to(Vector2(face.x, face.z))) - float(a.info.hood))
		if cost < least:
			least = cost
			best = h + way
	return best


func _film(kind: String, a: Node3D, b: Node3D) -> void:
	if a._sk == null:
		_film_craft(a, kind == "close")
		return
	_shots += 1
	var h: Vector3 = a.head()
	var k: float = clampf(a.tall / 1.75, 0.8, 2.4)
	var s: float = a.side
	var fov := 30.0
	var pos: Vector3
	var to: Vector3
	var push := Vector3.ZERO
	var but := [a.key]
	match kind:
		"close":
			var d := _look_dir(a, 0.42 if _shots % 2 else 0.12)
			pos = h + d * 1.22 * k + Vector3(0, 0.02 * k, 0)
			fov = 28.0
		"medium":
			var d := _look_dir(a, 0.62)
			pos = h + d * 2.15 * k + Vector3(0, -0.06, 0)
			fov = 31.0
		"low":
			var d := _look_dir(a, 0.38)
			pos = h + d * 1.55 * k + Vector3(0, -0.72 * k, 0)
			fov = 34.0
		"over":
			var u: Vector3 = (b.head() - h)
			u.y = 0.0
			u = u.normalized()
			var kb: float = clampf(b.tall / 1.75, 0.8, 1.6)
			pos = b.head() + u * 0.78 * kb + Vector3(0, 0.06, 0.52 * kb)
			fov = 29.0
			but.append(b.key)
		"two":
			var mid: Vector3 = (h + b.head()) * 0.5
			var apart: float = maxf(1.9, (h - b.head()).length())
			pos = Vector3(mid.x + 0.35 * s, mid.y - 0.12, maxf(h.z, b.head().z) + apart * 1.35 + 0.5)
			to = _framed(mid, pos.distance_to(mid), 34.0, 0.30)
			fov = 34.0
			but.append(b.key)
	if kind != "two":
		pos = _round(a, b if kind == "over" else null, h, pos)
	var dist := pos.distance_to(h)
	if kind != "two":
		var way := (h - pos).normalized()
		var right := way.cross(Vector3.UP).normalized()
		# (room in front of a face: they stand to one side of the frame, looking across it)
		to = _framed(h, dist, fov) + right * -s * (0.15 if kind != "over" else 0.05) * dist * tan(deg_to_rad(fov) * 0.5) * 1.6
		push = way * dist * 0.10 + right * 0.03 * s
	pos.y = maxf(pos.y, 0.28)
	_clear(pos, h, but)
	_cut({"pos": pos, "look": to, "fov": fov, "push": push, "slow": 8.0, "on": h, "open": {"close": 0.013, "medium": 0.013, "low": 0.011, "over": 0.015, "two": 0.007}[kind]})


## A ship has no face to film: all of it, from off its bow and a little below, one side then the other.
func _film_craft(a: Node3D, near: bool) -> void:
	_shots += 1
	var f: Vector3 = a.forward()
	var mid: Vector3 = a.middle() + f * a.width * 0.28
	var s := -1.0 if _shots % 2 else 1.0
	var way := (f.rotated(Vector3.UP, 0.62 * s) + Vector3(0, -0.16, 0)).normalized()
	var pos := mid + way * float(a.info.get("reach_out", 5.0)) * (0.8 if near else 1.0)
	pos.y = maxf(pos.y, 0.3)
	_clear(pos, mid, [a.key])
	_cut({"pos": pos, "look": _framed(mid, pos.distance_to(mid), 40.0), "fov": 40.0, "push": way * -0.7, "slow": 8.0, "on": mid})


func _aim() -> void:
	if _shot.is_empty():
		return
	var p := 1.0 - exp(-_t / float(_shot.get("slow", 8.0)) * 1.8)
	var pos: Vector3 = _shot.pos + (_shot.get("push", Vector3.ZERO) as Vector3) * p + (_shot.get("rise", Vector3.ZERO) as Vector3) * smoothstep(0.0, 1.0, _t / float(_shot.get("rise_in", 2.4)))
	var to: Vector3 = _shot.look + (_shot.get("tilt", Vector3.ZERO) as Vector3) * smoothstep(0.0, 1.0, _t / float(_shot.get("rise_in", 2.4)))
	# (a hand's unsteadiness: hardly there, but a locked camera looks dead)
	var k := 0.0025 * pos.distance_to(to)
	to += Vector3(sin(_t * 0.9) + 0.5 * sin(_t * 2.3), sin(_t * 1.13 + 1.0) + 0.5 * sin(_t * 1.9), 0) * k
	if _tremble > 0.0:
		pos += Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 0.16 * _tremble
	_cam.fov = _shot.fov
	_cam.look_at_from_position(pos, to)
	var on: Vector3 = _shot.get("on", to)
	var way := (pos - on).normalized()
	if _lens:
		_lens.set_shader_parameter("focus", maxf(0.3, (on - pos).dot((to - pos).normalized())))
		_lens.set_shader_parameter("open", float(_shot.get("open", 0.004)))
	_face.position = on + way * minf(1.7, pos.distance_to(on)) + Vector3(0, 0.55, 0) + way.cross(Vector3.UP) * 0.7


func _process(delta: float) -> void:
	_t += delta
	_ease_off(delta)
	_tremble = maxf(0.0, _tremble - delta * 1.6)
	_move(delta)
	_aim()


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


## A computer that can't keep up gets a softer picture, then no shadows, rather than a slow one.
func _ease_off(_delta: float) -> void:
	var took := _took()
	if _t < 0.7 or place == "" or _eased >= 3 or Engine.max_fps in range(1, 40):      # (a new shot, or slow because it's told to be)
		return
	_slow = lerpf(_slow, took, 0.02)
	_looked += 1
	if _looked < 90 or _slow < 1.0 / 38.0:
		return
	_eased += 1
	_looked = 0
	_slow = 1.0 / 60.0
	match _eased:
		1:
			_view.msaa_3d = Viewport.MSAA_2X
			if _lens:
				_lens.set_shader_parameter("taps", 10)
				_lens.set_shader_parameter("shade", 0.0)
		2:
			_fine = 0.66
			_resized()
		3: _key.shadow_enabled = false


# ── What the script asks for ─────────────────────────────────────────────────

## Someone has a line: everyone looks at them, they look at whoever they're answering, and the camera finds them.
func speak(k: String, words: String) -> void:
	hush()
	var a = actors.get(k)
	if a == null:
		return
	var b = actors.get(_last if _last != k else _before)
	if b == null or b == a:
		b = null
		var best := INF
		for o in actors:                          # (nobody yet: whoever stands opposite)
			var x = actors[o]
			if x != a and x.side != a.side and absf(x.position.x) < best:
				best = absf(x.position.x)
				b = x
	for o in actors:
		if actors[o] != a:
			actors[o].look = a.head()
	a.look = b.head() if b else a.global_position + a.forward() * 3.0 + Vector3(0, a.tall * 0.9, 0)
	a.talk(true, words)
	_speaking = k
	var again := _last == k
	var loud := "!" in words
	var kind: String
	if _last == "" and b and absf(a.tall - b.tall) < 0.7 and a._sk and b._sk:
		kind = "two"
	elif again:
		kind = "close"
	elif loud:
		kind = "low"
	else:
		kind = ["over", "medium", "close"][_shots % 3]
	if kind == "over" and (b == null or b.info.has("crown") or a._sk == null or b._sk == null or a.side == b.side or b.tall > 2.2):
		kind = "medium"
	if not again:
		_before = _last
	_last = k
	_film(kind, a, b)


func narrate() -> void:
	hush()
	for o in actors:
		actors[o].look = null
	_wander()


func letter(c: String) -> void:
	var a = actors.get(_speaking)
	if a:
		a.say(c)


func hush() -> void:
	var a = actors.get(_speaking)
	if a:
		a.talk(false)
	_speaking = ""


## Someone's entrance: from their boots up, alone in the frame.
func reveal(k: String) -> bool:
	hush()
	if not actors.has(k):
		if not has_actor(k) or place == "":
			return false
		_enter(k, 1.0, 0, 0.95)
	var a = actors[k]
	for o in actors:
		actors[o].visible = o == k
	a.look = null
	var kk: float = clampf(a.tall / 1.75, 0.8, 3.0)
	var d := _look_dir(a, 0.25)
	var feet: Vector3 = a.global_position
	var top: Vector3 = a.head()
	_shots += 1
	if a._sk == null:
		_cut({"pos": feet + d * 5.2 * kk + Vector3(0, 0.3, 0), "look": top, "fov": 42.0, "push": d * -1.2, "slow": 3.0, "on": top})
		return true
	_cut({"pos": feet + d * 1.9 * kk + Vector3(0, 0.22, 0), "look": feet + Vector3(0, 0.35, 0), "fov": 38.0, "rise": Vector3(0, top.y * 0.62, 0) + d * 0.35 * kk,
		"tilt": Vector3(0, top.y - feet.y - 0.5 * kk, 0), "rise_in": 1.9, "on": top, "slow": 5.0})
	return true


func dark(on: bool, secs := 1.4) -> void:
	create_tween().tween_method(_dim, _dark, 1.0 if on else 0.0, secs)


## The power going: the windows and lamps out, the moon left.
func _dim(v: float) -> void:
	_dark = v
	for l in _lamps:
		l[0].light_energy = l[1] * lerpf(1.0, 0.3, v)
	_face.light_energy = lerpf(0.7, 0.8, v)
	for k in _skins:
		var m = _skins[k]
		if m is ShaderMaterial:
			m.set_shader_parameter("lamps", lerpf(1.0, 0.32, v))
			if (k as String).begins_with("City"):
				m.set_shader_parameter("on", 1.0 - v)


func shake(power := 1.0) -> void:
	_tremble = maxf(_tremble, power * Game.flash_level())
