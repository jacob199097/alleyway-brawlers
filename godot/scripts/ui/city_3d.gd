extends TextureRect
## The city as a 3D model (assets/models/city.glb, made in Blender by tools/blender/make_city.py; phones have a lighter
## one, city_lite.glb): Story Mode's map and the backdrop of its cutscenes. The camera drifts round the whole of it or
## settles on one clan's district (focus), and each district's lights go out and come back window by window (light).
## The districts are read from the model (D_<clan>_<n> its meshes, At_<clan> its middle), so nothing here names a clan.
## Trains, traffic, searchlights and wheels turn by themselves (Move_...), chimneys smoke (Smoke_...), and the city
## stands upside down under the harbour's water. Metres; a unit of the camera's is M of them.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/city_3d.gd")
const Stage := preload("res://scripts/ui/stage_3d.gd")
const ModelFx := preload("res://scripts/ui/model_fx.gd")
const MODEL := "res://assets/models/city.glb"
const LITE := "res://assets/models/city_lite.glb"
const HOLE := "res://assets/models/fin_blackhole.glb"
const TOWN := "town"
const M := 12.0
const SEA := -1.6
const FAR := {"dist": 21.5, "high": 8.6, "look": Vector3(0, 1.3, 0)}
const HAZE := Color(0.15, 0.10, 0.26)   # the horizon, with the city's lights on (dark: a quarter of it)
const GLOW := Color(0.10, 0.055, 0.175)
const CELL := {"punched": Vector2(2.1, 3.1), "glass": Vector2(1.7, 3.5), "ribbon": Vector2(2.6, 3.3), "shop": Vector2(3.2, 4.2), "gothic": Vector2(2.6, 5.2)}
const SURFACE := "res://assets/surfaces/small/%s_%s.webp"

var clans: Array = []        # the districts, in order round the city
var _view: SubViewport
var _cam: Camera3D
var _sky: ShaderMaterial
var _env: Environment
var _at := {}                # clan -> its middle
var _lit := {}               # clan (and TOWN) -> {mats, lamp, on}
var _moves := []             # [node, how fast it turns]
var _skins := {}             # a district's materials, by name
var _hole: Node3D
var _angle := 0.0            # the camera: round the city, how far, how high, what it looks at
var _dist := 34.0
var _high := 20.0
var _look := Vector3.ZERO
var _drift := 0.05
var _tw: Tween
var _tremble := 0.0


static func ready_to_show() -> bool:
	return DisplayServer.get_name() != "headless" and (ResourceLoader.exists(MODEL) or ResourceLoader.exists(LITE))


static func warm() -> void:
	if ready_to_show():
		ResourceLoader.load_threaded_request(_model())


static func _model() -> String:
	return LITE if (Game.mobile() or not ResourceLoader.exists(MODEL)) and ResourceLoader.exists(LITE) else MODEL


## The city filling a 1920×1080 frame (and a wide phone's edges), or null when there's no model or no screen.
static func make() -> TextureRect:
	if not ready_to_show():
		return null
	var c := Self.new()
	c._build()
	return c


func _build() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
	position = -m
	size = Vector2(1920, 1080) + m * 2.0
	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.mesh_lod_threshold = 0.0   # (every model whole: simplified ones show their corners)
	_view.size = Vector2i(size * 0.6) if Game.mobile() else Game.sharp_size(size)
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	add_child(_view)
	texture = _view.get_texture()
	var env := Environment.new()
	_sky = ShaderMaterial.new()
	_sky.shader = preload("res://shaders/sky3d.gdshader")
	_sky.set_shader_parameter("moon", Vector4(-0.62, 0.30, -0.72, 1.0))
	_sky.set_shader_parameter("clouds", 0.55)
	_sky.set_shader_parameter("stars", 1.0)
	var sky := Sky.new()
	sky.sky_material = _sky
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.36, 0.40, 0.68)
	env.ambient_light_energy = 0.36
	env.fog_enabled = true
	env.fog_light_color = HAZE
	env.fog_density = 0.0009
	env.fog_sky_affect = 0.0
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 3.0
	env.glow_enabled = not Game.battery_saver()
	env.glow_intensity = 0.8
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 0.85
	_env = env
	var we := WorldEnvironment.new()
	we.environment = env
	_view.add_child(we)
	var moon := DirectionalLight3D.new()
	moon.rotation_degrees = Vector3(-34, -139, 0)   # (from where the sky's moon is)
	moon.light_color = Color(0.62, 0.72, 1.0)
	moon.light_energy = 0.65
	if not Game.mobile() and not Game.battery_saver():
		moon.shadow_enabled = true
		moon.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
		moon.directional_shadow_max_distance = 420.0
		moon.shadow_bias = 0.6
		moon.shadow_normal_bias = 4.0
	_view.add_child(moon)
	_cam = Camera3D.new()
	_cam.fov = 42.0
	_cam.near = 1.0
	_cam.far = 1600.0
	_view.add_child(_cam)
	var mirrored := not Game.mobile() and not Game.battery_saver()
	var root: Node3D = (load(_model()) as PackedScene).instantiate()
	_view.add_child(root)
	for n: Node3D in root.find_children("At_*", "Node3D", true, false):
		_district(str(n.name).trim_prefix("At_"), n.position)
	_dress(root)
	if mirrored:
		var under: Node3D = (load(_model()) as PackedScene).instantiate()
		under.scale.y = -1.0
		under.position.y = SEA * 2.0
		_view.add_child(under)
		_dress(under, true)
	for n: Node3D in root.find_children("Smoke_*", "Node3D", true, false):
		_smoke(n, float(str(n.name).get_slice("_", 2)) / 10.0)
	_sea(mirrored)
	for id in _lit:
		_set_on(1.0, id)
	clans.sort_custom(func(a, b): return _angle_of(a) < _angle_of(b))
	_place()


## A district (or the town): its middle, its colour, a light of that colour over it.
func _district(id: String, mid: Vector3) -> void:
	if id == "far":   # (the mainland: nobody puts its lights out)
		return
	var col := Color(1.0, 0.35, 0.7)
	if id != TOWN:
		col = CardDB.clan(id).get("color", Color("b388ff"))
		if col.get_luminance() < 0.25:   # (a dark clan colour wouldn't light anything)
			col = Color.from_hsv(col.h, minf(col.s, 0.8), 1.0)
		clans.append(id)
		_at[id] = Vector3(mid.x, 0.0, mid.z)
	var lamp := OmniLight3D.new()
	lamp.light_color = col
	lamp.omni_range = 80.0
	lamp.omni_attenuation = 0.8
	lamp.position = Vector3(mid.x, 38.0, mid.z)
	_view.add_child(lamp)
	_lit[id] = {"mats": [], "lamp": lamp, "on": 1.0, "color": col}


## The model's named materials become real ones, each district with its own (its lights go out by themselves).
func _dress(root: Node3D, under := false) -> void:
	for mi: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		var p := str(mi.name).split("_")
		var id: String = p[1] if p.size() > 1 else ""
		mi.lod_bias = 100.0
		if p[0] == "Move":
			_moves.append([mi, float(p[2]) / 1000.0])
		for i in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(i)
			var n: String = m.resource_name if m else ""
			mi.set_surface_override_material(i, _skin(n, id))
			if under or id == "far" or not (n.begins_with("S|") or n.begins_with("Front")):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if under and (n.begins_with("Beam") or id == "far"):
				mi.visible = false


func _skin(n: String, id: String) -> Material:
	var key := id + ":" + n
	if _skins.has(key):
		return _skins[key]
	var p := n.split("|")
	var out: Material
	match p[0]:
		"S", "Front":
			var m := ShaderMaterial.new()
			var surface := p[1] if p[0] == "S" else p[2]
			for k in ["color", "normal", "orm"]:
				m.set_shader_parameter(k + "_map", load(SURFACE % [surface, k]))
			m.set_shader_parameter("tint", Color(p[-1]))
			if p[0] == "S":
				m.shader = preload("res://shaders/set3d.gdshader")
				m.set_shader_parameter("size", 5.0 if surface in ["lava", "rock", "soil"] else 3.0)
				m.set_shader_parameter("wet", 0.85 if surface in ["asphalt", "cobble"] else 0.35 if surface in ["concrete", "roofing", "marble"] else 0.0)
				if surface == "lava":
					m.set_shader_parameter("hot", Color(1.0, 0.42, 0.1))
			else:
				m.shader = preload("res://shaders/cityfront.gdshader")
				m.set_shader_parameter("style", CELL.keys().find(p[1]))
				m.set_shader_parameter("cell", CELL[p[1]])
				m.set_shader_parameter("sky", HAZE)
				if _lit.has(id):
					m.set_shader_parameter("clan", _lit[id].color)
			out = m
		"Beam":
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/beam3d.gdshader")
			m.set_shader_parameter("tint", Color(p[1]))
			m.set_shader_parameter("power", 0.30 * Game.flash_level())
			out = m
		"Glow":
			var m := Stage.skin(n).duplicate() as ShaderMaterial
			if p.size() > 3 and p[3] == "lava":
				m.set_shader_parameter("power", minf(float(p[2]), 1.5))
			out = m
		_:
			out = Stage.skin(n)
	if _lit.has(id) and out is ShaderMaterial:
		_lit[id].mats.append(out)
	_skins[key] = out
	return out


func _sea(mirrored: bool) -> void:
	var sea := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * 2600.0
	sea.mesh = plane
	sea.position.y = SEA
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/citywater.gdshader") if mirrored else preload("res://shaders/water3d.gdshader")
	m.set_shader_parameter("tint", Color(0.16, 0.30, 0.40))
	m.set_shader_parameter("sky", HAZE)
	sea.material_override = m
	sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_view.add_child(sea)


## Smoke going up, size metres across where it leaves.
func _smoke(at: Node3D, wide: float) -> void:
	var s := CPUParticles3D.new()
	s.amount = 10 if Game.mobile() else 26
	s.lifetime = 9.0
	s.preprocess = 9.0
	s.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	s.emission_sphere_radius = wide * 0.4
	s.direction = Vector3(0.35, 1.0, 0.1)
	s.spread = 9.0
	s.gravity = Vector3(0.25, 0.1, 0.0)
	s.initial_velocity_min = 1.1 + wide * 0.25
	s.initial_velocity_max = 1.8 + wide * 0.4
	s.angle_max = 360.0
	s.angular_velocity_min = -9.0
	s.angular_velocity_max = 9.0
	s.scale_amount_min = wide * 1.3
	s.scale_amount_max = wide * 2.1
	var grow := Curve.new()
	grow.max_value = 3.0
	grow.add_point(Vector2(0, 0.6))
	grow.add_point(Vector2(1, 2.6))
	s.scale_amount_curve = grow
	var fade := Gradient.new()
	fade.offsets = PackedFloat32Array([0.0, 0.12, 0.45, 1.0])
	fade.colors = PackedColorArray([Color(1.0, 0.42, 0.14, 0.0), Color(0.55, 0.24, 0.13, 0.30), Color(0.16, 0.12, 0.17, 0.26), Color(0.10, 0.09, 0.15, 0.0)])
	s.color_ramp = fade
	var quad := QuadMesh.new()
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	var puff := GradientTexture2D.new()
	puff.gradient = Gradient.new()
	puff.gradient.offsets = PackedFloat32Array([0.0, 0.5, 1.0])
	puff.gradient.colors = PackedColorArray([Color(1, 1, 1, 0.9), Color(1, 1, 1, 0.35), Color(1, 1, 1, 0)])
	puff.fill = GradientTexture2D.FILL_RADIAL
	puff.fill_from = Vector2(0.5, 0.5)
	puff.fill_to = Vector2(1.0, 0.5)
	m.albedo_texture = puff
	quad.material = m
	s.mesh = quad
	at.add_child(s)


func _set_on(v: float, id: String) -> void:
	_lit[id].on = v
	for m: ShaderMaterial in _lit[id].mats:
		m.set_shader_parameter("on", v)
		m.set_shader_parameter("lamps", v)
	_lit[id].lamp.light_energy = v * (1.5 if id == TOWN else 2.6)
	var sum := 0.0
	for k in _lit:
		sum += _lit[k].on
	var share := sum / maxf(1.0, _lit.size())
	_sky.set_shader_parameter("tint", GLOW * (0.12 + 0.88 * share))
	_env.fog_light_color = HAZE * (0.25 + 0.75 * share)
	_sky.set_shader_parameter("haze", _env.fog_light_color)


func _angle_of(id: String) -> float:
	var p: Vector3 = _at.get(id, Vector3.FORWARD)
	return fposmod(atan2(p.x, p.z), TAU)


func has_district(id: String) -> bool:
	return _at.has(id)


## Turn a district's lights (or everyone's: "all") on or off over secs.
func light(id: String, on: bool, secs := 1.4) -> void:
	for k in (_lit.keys() if id == "all" else [id]):
		if not _lit.has(k):
			continue
		if secs <= 0.0:
			_set_on(1.0 if on else 0.0, k)
			continue
		var t := create_tween()
		t.tween_interval(randf() * secs * 0.5 if id == "all" else 0.0)
		t.tween_method(_set_on.bind(k), _lit[k].on, 1.0 if on else 0.0, secs)


## How many of a district's windows are lit (0 to 1).
func level(id: String, share: float) -> void:
	if _lit.has(id):
		_set_on(clampf(share, 0.0, 1.0), id)


## The stars overhead: 1 all of them, 0 none.
func stars(share: float, secs := 2.0) -> void:
	var from = _sky.get_shader_parameter("stars")
	create_tween().tween_method(func(v: float): _sky.set_shader_parameter("stars", v), 1.0 if from == null else float(from), share, secs)


## Settle over a clan's district, or (anything else) drift round the whole city. aside: slide the view across, so the
## district sits left (below 0) or right of the middle.
func focus(id: String, secs := 1.6, aside := 0.0) -> void:
	var near := _at.has(id)
	var a := _angle_of(id) if near else _angle + 0.5
	var to := {"dist": 15.6, "high": 5.4, "look": (_at[id] as Vector3) / M * 0.82 + Vector3(0, 0.9, 0)} if near else FAR
	a = _angle + wrapf(a + (0.22 if near else 0.0) - _angle, -PI, PI)
	if near and aside != 0.0:
		to.look += Vector3(cos(a), 0, -sin(a)) * aside
	_drift = 0.018 if near else 0.05
	if _tw and _tw.is_valid():
		_tw.kill()
	if secs <= 0.0:
		_angle = a
		_dist = to.dist
		_high = to.high
		_look = to.look
		return
	_tw = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	_tw.tween_property(self, "_angle", a, secs)
	_tw.tween_property(self, "_dist", to.dist, secs)
	_tw.tween_property(self, "_high", to.high, secs)
	_tw.tween_property(self, "_look", to.look, secs)


## What eats the lights: a hole in the sky over the city (the Nebula finisher's model), or gone.
func hole(here: bool, secs := 2.5) -> void:
	if here and _hole == null and ResourceLoader.exists(HOLE):
		_hole = (load(HOLE) as PackedScene).instantiate()
		ModelFx.light(_hole)
		_hole.position = Vector3(0, 7.4, 0) * M
		_hole.scale = Vector3.ONE * 0.01
		_view.add_child(_hole)
		create_tween().tween_property(_hole, "scale", Vector3.ONE * 2.6 * M, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	elif not here and _hole:
		var h := _hole
		_hole = null
		var t := h.create_tween()
		t.tween_property(h, "scale", Vector3.ONE * 0.01, secs).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
		t.tween_callback(h.queue_free)


func shake(power := 1.0) -> void:
	_tremble = maxf(_tremble, power * Game.flash_level())


## Where a district is on the 1920×1080 frame (its label's place).
func spot(id: String, high := 2.6) -> Vector2:
	var p: Vector3 = _at.get(id, Vector3.ZERO) + Vector3(0, high * M, 0)
	if _cam.is_position_behind(p):
		return Vector2(-999, -999)
	return _cam.unproject_position(p) / Vector2(_view.size) * size + position


func _process(delta: float) -> void:
	_angle += _drift * delta
	_tremble = maxf(0.0, _tremble - delta * 1.6)
	for t in _moves:
		(t[0] as Node3D).rotate_object_local(Vector3.UP, t[1] * delta)
	if _hole:
		_hole.rotate_y(delta * 0.7)
		_hole.rotation.x = 0.35 + 0.05 * sin(Time.get_ticks_msec() / 900.0)
	_place()


func _place() -> void:
	_cam.position = Vector3(sin(_angle) * _dist, _high, cos(_angle) * _dist) * M
	if _tremble > 0.0:
		_cam.position += Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 0.5 * M * _tremble
	_cam.look_at_from_position(_cam.position, _look * M)
