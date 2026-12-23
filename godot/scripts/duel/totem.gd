extends Node2D
## A clan's emblem as a real 3D sculpture on the 2D board (assets/models/<clan>.glb, made in Blender by
## tools/blender/make_totems.py): behind the leaders in the opening, when a leader awakens or a Legendary
## arrives, and in the finisher (finisher(): the winner's totem comes down on the loser's and smashes it).
## The model lives in a small 3D world of its own (a see-through SubViewport), drawn as a sprite, so the rest
## of the duel stays 2D. Without the models (not synced, or no screen) it draws nothing and does no harm.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/duel/totem.gd")
const CLANS := ["arsonists", "militia", "nebula", "pirates", "underworld", "wildcard", "neutral"]
const PIECES := 26          # how many pieces a smashed totem breaks into
const CAM_Z := 4.4
const CAM_FOV := 38.0

## The light the metal reflects: a dark room with a bright strip above, one at each side, in the clan's colour
const ROOM := "shader_type sky;
uniform vec3 tint = vec3(1.0);
void sky() {
	vec3 d = EYEDIR;
	float top = smoothstep(0.35, 0.95, d.y);
	float side = smoothstep(0.72, 0.9, abs(d.x)) * smoothstep(-0.5, 0.1, d.y);
	float front = smoothstep(0.55, 0.95, d.z) * smoothstep(-0.2, 0.5, d.y);
	COLOR = vec3(0.10, 0.10, 0.14) + vec3(1.15, 1.1, 1.05) * top + mix(vec3(1.0), tint, 0.75) * side * 1.5 + vec3(0.75) * front + tint * 0.3 * smoothstep(0.1, -0.8, d.y);
}"

var color := Color.WHITE
var spin := 0.5             # turns the totem (radians a second); 0 lets it sway instead
var sway := 0.35
var _view: SubViewport
var _shown: Sprite2D
var _halo: Sprite2D
var _camera: Camera3D
var _models := {}           # name -> {pivot, moving parts}
var _shards: Array = []
var _time := 0.0
var _px := 0.0
var _wide := 1.0


static func path_of(clan: String) -> String:
	return "res://assets/models/%s.glb" % (clan if clan in CLANS else "neutral")


static func ready_for(clan: String) -> bool:
	return DisplayServer.get_name() != "headless" and ResourceLoader.exists(path_of(clan))


## Read a clan's model in the background, so its first appearance doesn't hitch.
static func warm(clan: String) -> void:
	if ready_for(clan):
		ResourceLoader.load_threaded_request(path_of(clan))


## A totem size pixels across, not yet shown (rise() brings it in). Null when there's nothing to show.
## wide: how much wider than tall its picture is (the finisher's pieces fly right across the screen).
static func make(clan: String, tint: Color, size: float, wide := 1.0) -> Node2D:
	if not ready_for(clan):
		return null
	var t := Self.new()
	t.color = tint
	t._px = size
	t._wide = wide
	t._build()
	t.put("main", clan)
	return t


## A smooth round glow, 256 pixels across (big soft lights: a small one shows its pixels when it's blown up).
static func glow() -> Texture2D:
	if _glow_tex == null:
		var g := Gradient.new()
		g.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
		g.colors = PackedColorArray([Color(1, 1, 1, 0.55), Color(1, 1, 1, 0.17), Color(1, 1, 1, 0)])
		_glow_tex = GradientTexture2D.new()
		_glow_tex.gradient = g
		_glow_tex.fill = GradientTexture2D.FILL_RADIAL
		_glow_tex.fill_from = Vector2(0.5, 0.5)
		_glow_tex.fill_to = Vector2(0.5, 0.0)
		_glow_tex.width = 256
		_glow_tex.height = 256
	return _glow_tex

static var _glow_tex: GradientTexture2D = null


func _build() -> void:
	_halo = Sprite2D.new()
	_halo.texture = glow()
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_halo.material = add
	_halo.modulate = Color(color, 0.8)
	_halo.scale = Vector2.ONE * _px * 1.25 / 256.0
	add_child(_halo)

	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.transparent_bg = true
	var res := minf(_px, 512.0) if Game.mobile() else minf(_px * 1.25, 1280.0)
	_view.size = Vector2i(int(res * _wide), int(res))
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
	add_child(_view)

	_camera = Camera3D.new()
	_camera.fov = CAM_FOV
	_camera.position = Vector3(0, 0.1, CAM_Z)
	_view.add_child(_camera)
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	sm.shader = Shader.new()
	sm.shader.code = ROOM
	sm.set_shader_parameter("tint", Vector3(color.r, color.g, color.b))
	sky.sky_material = sm
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	_view.add_child(we)
	_lamp(Vector3(-2.5, 3.0, 3.5), Color(1.0, 0.95, 0.88), 1.0)
	_lamp(Vector3(3.0, 0.6, -2.0), color.lightened(0.25), 1.7)    # (rim lights in the clan's colour)
	_lamp(Vector3(-3.0, -0.8, -1.5), color, 1.2)

	_shown = Sprite2D.new()
	_shown.texture = _view.get_texture()
	_shown.scale = Vector2.ONE * _px / res
	add_child(_shown)


func _lamp(from: Vector3, col: Color, energy: float) -> void:
	var l := DirectionalLight3D.new()
	l.light_color = col
	l.light_energy = energy
	l.look_at_from_position(from, Vector3.ZERO)
	_view.add_child(l)


## Another totem on the same stage (the finisher has two).
func put(key: String, clan: String) -> Node3D:
	var scene: PackedScene = load(path_of(clan))
	if scene == null:
		return null
	var turner := Node3D.new()
	var model: Node3D = scene.instantiate()
	turner.add_child(model)
	_view.add_child(turner)
	var moving := {}
	for m in model.find_children("*", "MeshInstance3D", true, false):
		for part in ["Flame", "Orbit_A", "Orbit_B", "Wheel"]:
			if str(m.name).begins_with(part):
				moving[part] = m
	_models[key] = {"pivot": turner, "moving": moving, "turn": 0.0}
	return turner


func pivot(key := "main") -> Node3D:
	return _models[key].pivot if _models.has(key) else null


func _process(delta: float) -> void:
	_time += delta
	for key in _models:
		var m: Dictionary = _models[key]
		if not is_instance_valid(m.pivot):
			continue
		m.turn += spin * delta
		m.pivot.rotation.y = m.turn + sin(_time * 1.3) * sway
		if m.moving.has("Wheel"):
			m.moving.Wheel.rotation.z = -_time * 0.45
		if m.moving.has("Orbit_A"):
			m.moving.Orbit_A.rotation = Vector3(sin(_time * 0.7) * 0.5, _time * 0.9, _time * 0.5)
		if m.moving.has("Orbit_B"):
			m.moving.Orbit_B.rotation = Vector3(_time * 0.6, sin(_time * 0.5) * 0.6, -_time * 0.8)
		if m.moving.has("Flame"):
			var calm: bool = Game.photosafe()   # (Photosensitive mode: the fire breathes, it doesn't flicker)
			var f := sin(_time * 2.0) * 0.04 if calm else sin(_time * 17.0) * 0.06 + sin(_time * 29.0 + 1.0) * 0.05
			m.moving.Flame.scale = Vector3(1.0 - f * 0.6, 1.0 + f, 1.0 - f * 0.6)
			m.moving.Flame.rotation.z = sin(_time * 5.0) * (0.02 if calm else 0.06)
	for s in _shards:
		s.vel.y -= 7.0 * delta
		s.node.position += s.vel * delta
		s.node.rotate(s.axis, s.turn * delta)


## It comes up out of the dark, turning to face you.
func rise(secs := 0.6) -> void:
	modulate.a = 0.0
	var p := pivot()
	p.position.y = -1.6
	p.scale = Vector3.ONE * 0.55
	_models.main.turn = -2.6
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(self, "modulate:a", 1.0, secs * 0.5)
	t.tween_property(p, "position:y", 0.0, secs)
	t.tween_property(p, "scale", Vector3.ONE, secs)
	t.tween_method(func(v: float): _models.main.turn = v, -2.6, 0.0, secs * 1.3)


## The glow behind it changes colour (the winner's, once it has landed).
func recolor(col: Color) -> void:
	_halo.create_tween().tween_property(_halo, "modulate", Color(col, 0.9), 0.4)


## A knock (the VS landing): it rocks back.
func knock(power := 0.35) -> void:
	var t := create_tween()
	t.tween_property(pivot(), "rotation:x", -power, 0.06)
	t.tween_property(pivot(), "rotation:x", 0.0, 0.7).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func leave(secs := 0.35) -> void:
	var t := create_tween().set_parallel()
	t.tween_property(self, "modulate:a", 0.0, secs)
	t.tween_property(self, "scale", scale * 1.15, secs)
	t.chain().tween_callback(queue_free)


func _exit_tree() -> void:
	_shards.clear()


# ── Smashing one ─────────────────────────────────────────────────────────────

## Cut a totem into pieces, ready but hidden (done early, while nothing is moving, so the hit itself is smooth):
## every triangle goes to the nearest of PIECES random points.
func crack(key: String) -> void:
	var m: Dictionary = _models[key]
	var seeds: Array[Vector3] = []
	for i in PIECES:
		var a := i * 2.399963   # (the golden angle: evenly scattered)
		var r := 0.95 * sqrt((i + 0.5) / PIECES)
		seeds.append(Vector3(cos(a) * r, sin(a) * r, randf_range(-0.15, 0.25)))
	var holder := Node3D.new()
	holder.visible = false
	m.pivot.add_child(holder)
	m.holder = holder
	m.pieces = []
	var built: Array = []
	for i in PIECES:
		built.append({})
	for mi: MeshInstance3D in m.pivot.find_children("*", "MeshInstance3D", true, false):
		var xf: Transform3D = m.pivot.global_transform.affine_inverse() * mi.global_transform
		for s in mi.mesh.get_surface_count():
			var arrays := mi.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var material: Material = mi.get_active_material(s)
			for i in range(0, index.size(), 3):
				var a := xf * verts[index[i]]
				var b := xf * verts[index[i + 1]]
				var c := xf * verts[index[i + 2]]
				var mid := (a + b + c) / 3.0
				var best := 0
				var near := INF
				for k in PIECES:
					var d := mid.distance_squared_to(seeds[k])
					if d < near:
						near = d
						best = k
				if not built[best].has(material):
					built[best][material] = [PackedVector3Array(), PackedVector3Array()]
				var into: Array = built[best][material]
				into[0].append_array([a - seeds[best], b - seeds[best], c - seeds[best]])
				into[1].append_array([xf.basis * normals[index[i]], xf.basis * normals[index[i + 1]], xf.basis * normals[index[i + 2]]])
	for k in PIECES:
		if built[k].is_empty():
			continue
		var mesh := ArrayMesh.new()
		for material in built[k]:
			var arrays := []
			arrays.resize(Mesh.ARRAY_MAX)
			arrays[Mesh.ARRAY_VERTEX] = built[k][material][0]
			arrays[Mesh.ARRAY_NORMAL] = built[k][material][1]
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
			var both: Material = material.duplicate() if material else StandardMaterial3D.new()
			both.cull_mode = BaseMaterial3D.CULL_DISABLED   # (a piece is hollow: its inside shows)
			mesh.surface_set_material(mesh.get_surface_count() - 1, both)
		var n := MeshInstance3D.new()
		n.mesh = mesh
		n.position = seeds[k]
		holder.add_child(n)
		m.pieces.append(n)


func smash(key: String) -> void:
	var m: Dictionary = _models[key]
	if not m.has("holder"):
		crack(key)
	for c in m.pivot.get_children():
		c.visible = c == m.holder
	for n: MeshInstance3D in m.pieces:
		var out := Vector3(n.position.x, n.position.y, 0.0).normalized()
		_shards.append({"node": n, "vel": out * randf_range(1.5, 4.2) + Vector3(0, randf_range(0.6, 2.4), randf_range(-0.5, 3.0)),
			"axis": Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)).normalized(), "turn": randf_range(3.0, 11.0)})


## Both totems of the finisher on one stage: the loser's in the middle, the winner's waiting out of sight.
static func duel_stage(winner: String, loser: String, tint: Color, size: float) -> Node2D:
	var t: Node2D = make(loser, tint, size, 1.85)
	if t == null:
		return null
	var w: Node3D = t.put("winner", winner)
	w.position = Vector3(0, 0, 9.0)   # (behind the camera)
	w.visible = false
	return t


## The winner's totem swings in from over the camera and lands on the loser's: hit is called as they meet.
func strike(hit: Callable) -> void:
	var w := pivot("winner")
	w.visible = true
	w.position = Vector3(0, 3.6, 2.2)
	w.scale = Vector3.ONE * 1.25
	_models.winner.turn = -PI
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_IN)
	t.tween_property(w, "position", Vector3(0, 0, 0.35), 0.34)
	t.tween_method(func(v: float): _models.winner.turn = v, -PI, 0.0, 0.34)
	await t.finished
	smash("main")
	hit.call()
	var back := create_tween().set_parallel()
	back.tween_property(w, "position", Vector3.ZERO, 0.8).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	back.tween_property(w, "scale", Vector3.ONE, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
