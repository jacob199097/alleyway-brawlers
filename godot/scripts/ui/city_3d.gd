extends TextureRect
## The city as a 3D model (assets/models/city.glb, made in Blender by tools/blender/make_city.py): Story Mode's map
## and the backdrop of its cutscenes. The camera drifts round the whole of it or settles on one clan's district
## (focus), and each district's lights go out and come back window by window (light). The districts are read from the
## model (D_<clan>, its lights L_<clan>), so nothing here names a clan.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/city_3d.gd")
const MODEL := "res://assets/models/city.glb"
const HOLE := "res://assets/models/fin_blackhole.glb"
const TOWN := "town"
const FAR := {"dist": 21.5, "high": 8.6, "look": Vector3(0, 1.3, 0)}
const HAZE := Color(0.10, 0.055, 0.19)   # the horizon, with the city's lights on (dark: a quarter of it)

const SKY := "shader_type sky;
uniform vec3 tint = vec3(0.075, 0.041, 0.142);
uniform float glow = 1.0;
uniform float stars = 1.0;
float h(vec3 p) { return fract(sin(dot(p, vec3(12.99, 78.23, 37.72))) * 43758.55); }
void sky() {
	vec3 d = normalize(EYEDIR);
	float up = clamp(d.y, 0.0, 1.0);
	vec3 c = mix(vec3(0.025, 0.014, 0.048), vec3(0.004, 0.005, 0.016), smoothstep(0.0, 0.5, up));
	c += tint * glow * exp(-up * 7.0);
	vec3 q = floor(d * 130.0);
	float s = step(0.9972, h(q)) * smoothstep(0.03, 0.3, up);
	c += vec3(0.8, 0.85, 1.0) * s * step(h(q + 3.0), stars) * (0.35 + 0.65 * abs(sin(TIME * (0.4 + h(q + 7.0)) + h(q) * 50.0)));
	COLOR = c;
}"
## A district's lights: each window comes on at its own moment as `on` goes from 0 to 1, some of them warm white, and a
## few flicker
const LIT := "shader_type spatial;
render_mode unshaded, cull_disabled;
uniform vec3 tint = vec3(1.0);
uniform float on = 1.0;
varying flat vec3 cell;
float h(vec3 p) { return fract(sin(dot(p, vec3(12.99, 78.23, 37.72))) * 43758.55); }
void vertex() { cell = floor(VERTEX * 5.0); }
void fragment() {
	float r = h(cell);
	float lit = smoothstep(r * 0.92, r * 0.92 + 0.08, on);
	float flick = r > 0.94 ? 0.55 + 0.45 * step(0.35, fract(sin(floor(TIME * 7.0) + r * 90.0) * 43.7)) : 1.0;
	vec3 c = mix(tint, vec3(1.0, 0.78, 0.5), step(0.62, h(cell + 5.0)) * 0.65);
	ALBEDO = mix(vec3(0.012, 0.012, 0.02), c * (0.75 + 0.9 * h(cell + 9.0)) * flick, lit);
}"

var clans: Array = []        # the districts, in order round the city
var _view: SubViewport
var _cam: Camera3D
var _sky: ShaderMaterial
var _env: Environment
var _at := {}                # clan -> its middle
var _lit := {}               # clan (and TOWN) -> {mat, lamp, on}
var _hole: Node3D
var _angle := 0.0            # the camera: round the city, how far, how high, what it looks at
var _dist := 34.0
var _high := 20.0
var _look := Vector3.ZERO
var _drift := 0.05
var _tw: Tween
var _tremble := 0.0


static func ready_to_show() -> bool:
	return DisplayServer.get_name() != "headless" and ResourceLoader.exists(MODEL)


static func warm() -> void:
	if ready_to_show():
		ResourceLoader.load_threaded_request(MODEL)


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
	_view.size = Vector2i(size * (0.6 if Game.mobile() else 1.0))
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	add_child(_view)
	texture = _view.get_texture()
	var env := Environment.new()
	_sky = ShaderMaterial.new()
	_sky.shader = Shader.new()
	_sky.shader.code = SKY
	var sky := Sky.new()
	sky.sky_material = _sky
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.35, 0.38, 0.62)
	env.ambient_light_energy = 0.75
	env.fog_enabled = true
	env.fog_light_color = HAZE
	env.fog_density = 0.012
	env.fog_sky_affect = 0.0
	env.glow_enabled = not Game.battery_saver()
	env.glow_intensity = 0.9
	env.glow_bloom = 0.12
	env.glow_hdr_threshold = 0.75
	_env = env
	var we := WorldEnvironment.new()
	we.environment = env
	_view.add_child(we)
	var moon := DirectionalLight3D.new()
	moon.rotation_degrees = Vector3(-38, 35, 0)
	moon.light_color = Color(0.6, 0.7, 1.0)
	moon.light_energy = 0.55
	_view.add_child(moon)
	_cam = Camera3D.new()
	_cam.fov = 42.0
	_view.add_child(_cam)
	var root: Node3D = (load(MODEL) as PackedScene).instantiate()
	_view.add_child(root)
	for n in root.find_children("L_*", "MeshInstance3D", true, false):
		_lamp(n as MeshInstance3D)
	clans.sort_custom(func(a, b): return _angle_of(a) < _angle_of(b))
	_place()


## One district's glowing mesh gets the window shader, and a light of its colour over it.
func _lamp(mesh: MeshInstance3D) -> void:
	var id := mesh.name.trim_prefix("L_")
	var mid := mesh.get_aabb().get_center()
	var col := Color(1.0, 0.35, 0.7)
	if id == TOWN:
		mid = Vector3.ZERO
	else:
		col = CardDB.clan(id).get("color", Color("b388ff"))
		if col.get_luminance() < 0.25:   # (a dark clan colour wouldn't light anything)
			col = Color.from_hsv(col.h, minf(col.s, 0.8), 1.0)
		clans.append(id)
		_at[id] = Vector3(mid.x, 0.0, mid.z)
	var mat := ShaderMaterial.new()
	mat.shader = _lit_shader()
	mat.set_shader_parameter("tint", Vector3(col.r, col.g, col.b))
	mesh.material_override = mat
	var lamp := OmniLight3D.new()
	lamp.light_color = col
	lamp.omni_range = 6.5
	lamp.omni_attenuation = 0.8
	lamp.position = Vector3(mid.x, 3.0, mid.z)
	_view.add_child(lamp)
	_lit[id] = {"mat": mat, "lamp": lamp, "on": 1.0}
	_set_on(1.0, id)

static var _shader: Shader = null

static func _lit_shader() -> Shader:
	if _shader == null:
		_shader = Shader.new()
		_shader.code = LIT
	return _shader


func _set_on(v: float, id: String) -> void:
	_lit[id].on = v
	_lit[id].mat.set_shader_parameter("on", v)
	_lit[id].lamp.light_energy = v * (1.5 if id == TOWN else 2.6)
	var sum := 0.0
	for k in _lit:
		sum += _lit[k].on
	var share := sum / maxf(1.0, _lit.size())
	_sky.set_shader_parameter("glow", share)
	_env.fog_light_color = HAZE * (0.25 + 0.75 * share)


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
	var to := {"dist": 15.6, "high": 5.4, "look": (_at[id] as Vector3) * 0.82 + Vector3(0, 0.9, 0)} if near else FAR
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
		_hole.position = Vector3(0, 7.4, 0)
		_hole.scale = Vector3.ONE * 0.01
		_view.add_child(_hole)
		create_tween().tween_property(_hole, "scale", Vector3.ONE * 2.6, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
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
	var p: Vector3 = _at.get(id, Vector3.ZERO) + Vector3(0, high, 0)
	if _cam.is_position_behind(p):
		return Vector2(-999, -999)
	return _cam.unproject_position(p) / Vector2(_view.size) * size + position


func _process(delta: float) -> void:
	_angle += _drift * delta
	_tremble = maxf(0.0, _tremble - delta * 1.6)
	if _hole:
		_hole.rotate_y(delta * 0.7)
		_hole.rotation.x = 0.35 + 0.05 * sin(Time.get_ticks_msec() / 900.0)
	_place()


func _place() -> void:
	_cam.position = Vector3(sin(_angle) * _dist, _high, cos(_angle) * _dist)
	if _tremble > 0.0:
		_cam.position += Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 0.5 * _tremble
	_cam.look_at_from_position(_cam.position, _look)
