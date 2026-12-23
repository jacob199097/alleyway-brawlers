extends "res://scripts/duel/arena_3d.gd"
## The turf map in 3D (screens/territory.gd): the whole city, made by tools/blender/set_turf.py, every district the arena
## it is, seen from the air. Scroll to fly in, drag to look round; a wall of light stands round each district in its
## holder's colour; cars follow the streets. The painted map (data/turf_city.json) is there without it.
## (No class_name: a patch can't add one. Use preload.)

const Turf := preload("res://scripts/ui/turf_3d.gd")
const FAR := 122.0                      # the camera's distance, zoomed out
const TILT := 0.81                      # how steeply it looks down
const MIDDLE := Vector2(0, 2.5)        # the ground in the middle of the screen (x, z)
const ZOOM_MAX := 4.4
const BORDER := 8.7                     # a district's border, from its middle
const CARS := 64

var _spots := {}                        # district -> where it is
var _walls := {}                        # district -> its border's material
var _wall_nodes := {}
var _at := MIDDLE
var _at_to := MIDDLE
var _zoom := 0.72                       # (it comes in from further off)
var _zoom_to := 1.0
var _over := ""
var _ways: Array = []                   # [points, how far along each, closed]
var _exits: Array = []                  # a ring's ways off it: [point on the ring, way, from its end?]
var _cars: Array = []                   # {way, at, dir, speed}
var _bodies: MultiMesh
var _beams: MultiMesh


## The city, or null: its painting then. (Every arena has to be in it: one made since isn't until set_turf.py has it.)
static func map() -> TextureRect:
	if not wanted("turf"):
		return null
	var there: Array = data().places.get("turf", {}).get("districts", [])
	var arenas = JSON.parse_string(FileAccess.get_file_as_string("res://data/arenas.json"))
	for a in arenas if arenas is Array else arenas.get("arenas", []):
		if not str(a.get("id", "")) in there:
			return null
	var m := Turf.new()
	m._id = "turf"
	m._match = true
	m._build()
	m.modulate.a = 0.0
	m._want(set_path("turf"))
	return m


func go(id: String, keys: Array, ours: Array) -> void:
	_puff_scale = 4.5
	super(id, keys, ours)
	_key.directional_shadow_max_distance = 220.0
	_cam.far = 400.0
	for n: Node3D in _set.find_children("District_*", "Node3D", true, false):
		_spots[str(n.name).trim_prefix("District_")] = n.global_position
	for d in _spots:
		_wall(d)
	for mi: MeshInstance3D in _set.find_children("Set_Water*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			mi.get_surface_override_material(i).set_shader_parameter("town", 1.0)
	_streets()


func establish() -> void:
	_shot = {"fov": 38.0, "look": Vector3.ZERO, "pos": Vector3.ZERO}
	_frame(0.0)


func _frame(delta: float) -> void:
	if _shot.is_empty():
		return
	var w := 1.0 - exp(-6.0 * delta)
	_zoom = lerpf(_zoom, _zoom_to, w * (0.5 if _t < 2.5 else 1.0))
	_at = _at.lerp(_at_to, w)
	var mouse := (get_global_mouse_position() / Vector2(1920, 1080) * 2.0 - Vector2.ONE).clamp(-Vector2.ONE, Vector2.ONE)
	_lean = _lean.lerp(mouse * Game.flash_level(), w * 0.5)
	var d := FAR / _zoom
	var tilt := TILT - 0.10 * (_zoom - 1.0) / (ZOOM_MAX - 1.0)      # (nearer the ground, more across it)
	var look := Vector3(_at.x, 0, _at.y)
	var pos := look + Vector3(_lean.x * 1.6 / _zoom, sin(tilt), cos(tilt)) * Vector3(1, d, d)
	if _tremble > 0.0:
		pos += Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 1.2 * _tremble
	_cam.fov = _shot.fov
	_cam.h_offset = 0.0
	_cam.look_at_from_position(pos, look)
	if _lens:
		_lens.set_shader_parameter("focus", d)
		_lens.set_shader_parameter("open", 0.0)
	_face.visible = false
	for id in _walls:
		var m: ShaderMaterial = _walls[id]
		var hot: float = m.get_shader_parameter("hot")
		hot = lerpf(hot, 1.0 if id == _over else 0.0, 1.0 - exp(-9.0 * delta))
		m.set_shader_parameter("hot", hot)
		m.set_shader_parameter("far", clampf(2.0 - _zoom, 0.0, 1.0))
		_wall_nodes[id].scale.y = 1.0 + 0.9 * hot


func _process(delta: float) -> void:
	super(delta)
	if _up:
		_drive(minf(delta, 0.1))


# ── Looking round ────────────────────────────────────────────────────────────

## Where on the ground this spot of the screen is, once the camera's got where it's going.
func _ground(at: Vector2) -> Vector2:
	var p := at * Vector2(_view.size) / Vector2(1920, 1080)
	var from := _cam.project_ray_origin(p)
	var way := _cam.project_ray_normal(p)
	var g := from + way * (-from.y / minf(way.y, -0.05))
	return Vector2(g.x, g.z)


func _keep(p: Vector2, zoom: float) -> Vector2:
	var room := 1.0 - 1.0 / zoom
	return Vector2(clampf(p.x, MIDDLE.x - 58.0 * room, MIDDLE.x + 58.0 * room), clampf(p.y, MIDDLE.y - 46.0 * room, MIDDLE.y + 46.0 * room))


## Fly in or out, towards what's under the pointer.
func zoom_at(at: Vector2, by: float) -> void:
	var z := clampf(_zoom_to * by, 1.0, ZOOM_MAX)
	_at_to = _keep(_at_to + (_ground(at) - _at) * (1.0 - _zoom_to / z), z)
	_zoom_to = z


## Take the ground along with the pointer.
func drag(from: Vector2, to: Vector2) -> void:
	_at_to = _keep(_at_to + _ground(from) - _ground(to), _zoom_to)
	_at = _at_to


func fly_to(id: String, zoom := 2.8) -> void:
	if _spots.has(id):
		_zoom_to = zoom
		_at_to = _keep(Vector2(_spots[id].x, _spots[id].z - 1.0), zoom)


func fly_back() -> void:
	_zoom_to = 1.0
	_at_to = MIDDLE


## Where a district's marker goes on the screen: at its near edge, its landmark clear behind.
func spot(id: String) -> Vector2:
	if not _spots.has(id):
		return Vector2(-900, -900)
	return _cam.unproject_position((_spots[id] as Vector3) + Vector3(0, 0.4, 5.4)) * Vector2(1920, 1080) / Vector2(_view.size)


func zoomed() -> float:
	return _zoom


## Which district is under the pointer ("": none).
func district_at(at: Vector2) -> String:
	var g := _ground(at)
	for id in _spots:
		if g.distance_to(Vector2(_spots[id].x, _spots[id].z)) < BORDER:
			return id
	# (what stands tall, pointed at above its own ground)
	for id in _spots:
		var s: Vector3 = _spots[id]
		var top := _cam.unproject_position(s + Vector3(0, 7, 0)) * Vector2(1920, 1080) / Vector2(_view.size)
		if top.distance_to(at) < 46.0 * _zoom:
			return id
	return ""


func point(id: String) -> void:
	_over = id


## A district's own thing happens (its bell, its gun, its mushrooms), as a click on it does.
func play(id: String) -> void:
	if not touch or not _spots.has(id):
		return
	for i in touch._marks.size():
		var p: Vector3 = touch._marks[i][1]
		if Vector2(p.x, p.z).distance_to(Vector2(_spots[id].x, _spots[id].z)) < BORDER:
			touch._touch(i, spot(id))
			return


# ── Whose it is ──────────────────────────────────────────────────────────────

func _wall(id: String) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 72
	for i in n:
		for v in [[i, 0], [i + 1, 0], [i + 1, 1], [i, 0], [i + 1, 1], [i, 1]]:
			var a: float = TAU * v[0] / n
			st.set_uv(Vector2(float(v[0]) / n, 1.0 - v[1]))
			st.add_vertex(Vector3(cos(a) * BORDER, 0.05 + 2.4 * v[1], sin(a) * BORDER))
	for i in n:                           # (and its light on the road round it)
		for v in [[i, 0], [i + 1, 0], [i + 1, 1], [i, 0], [i + 1, 1], [i, 1]]:
			var a: float = TAU * v[0] / n
			st.set_uv(Vector2(float(v[0]) / n, 1.0 - v[1]))
			st.add_vertex(Vector3(cos(a) * (BORDER + 2.1 * v[1]), 0.17, sin(a) * (BORDER + 2.1 * v[1])))
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/turf3d.gdshader")
	m.set_shader_parameter("tint", Color(0.55, 0.55, 0.65))
	m.set_shader_parameter("held", 0.0)
	m.set_shader_parameter("hot", 0.0)
	m.set_shader_parameter("calm", 1.0 if Game.photosafe() else 0.0)
	mi.material_override = m
	mi.position = _spots[id]
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_view.add_child(mi)
	_walls[id] = m
	_wall_nodes[id] = mi


func hold(id: String, col: Color, held: bool, contested: bool) -> void:
	if _walls.has(id):
		_walls[id].set_shader_parameter("tint", col)
		_walls[id].set_shader_parameter("held", 1.0 if held else 0.0)
		_walls[id].set_shader_parameter("fight", 1.0 if contested else 0.0)


# ── The streets ──────────────────────────────────────────────────────────────

func _streets() -> void:
	var marks := {}
	for n: Node3D in _set.find_children("Road_*", "Node3D", true, false):
		var p := str(n.name).split("_")
		if not marks.has(int(p[1])):
			marks[int(p[1])] = []
		marks[int(p[1])].append([int(p[2]), n.global_position])
	var ids: Array = marks.keys()
	ids.sort()
	for id in ids:
		var l: Array = marks[id]
		l.sort_custom(func(a, b): return a[0] < b[0])
		var pts := PackedVector3Array(l.map(func(e): return e[1]))
		var along := PackedFloat32Array([0.0])
		for i in range(1, pts.size()):
			along.append(along[i - 1] + pts[i].distance_to(pts[i - 1]))
		_ways.append([pts, along, pts[0].distance_to(pts[-1]) < 3.0 and along[-1] > 30.0])
		_exits.append([])
	for w in _ways.size():
		if _ways[w][2]:
			continue
		for end in 2:                     # (which ring this end's on)
			var p: Vector3 = _ways[w][0][0 if end == 0 else -1]
			for r in _ways.size():
				if not _ways[r][2]:
					continue
				for i in _ways[r][0].size():
					if p.distance_to(_ways[r][0][i]) < 1.6:
						_exits[r].append([_ways[r][1][i], w, end])
						_exits[w].append([end, r, _ways[r][1][i]])
						break
	if _ways.is_empty():
		return
	for i in CARS:
		var w := randi() % _ways.size()
		_cars.append({"way": w, "at": randf() * _ways[w][1][-1], "dir": 1 if randf() < 0.5 else -1, "speed": randf_range(2.6, 4.6)})
	var body := BoxMesh.new()
	body.size = Vector3(0.42, 0.26, 0.92)
	var bm := StandardMaterial3D.new()
	bm.vertex_color_use_as_albedo = true
	bm.metallic = 0.5
	bm.roughness = 0.3
	body.material = bm
	_bodies = _many(body, CARS)
	for i in CARS:
		_bodies.set_instance_color(i, Color(["1c1c24", "7a2028", "24406c", "b0b0b8", "c89028", "2c2c30"][i % 6]))
	var quad := PlaneMesh.new()
	quad.size = Vector2(1, 1)
	var qm := StandardMaterial3D.new()
	qm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	qm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	qm.vertex_color_use_as_albedo = true
	qm.albedo_texture = Totem.glow()
	quad.material = qm
	_beams = _many(quad, CARS * 2)
	for i in CARS:
		_beams.set_instance_color(i * 2, Color(1.0, 0.92, 0.72, 0.85))
		_beams.set_instance_color(i * 2 + 1, Color(1.0, 0.12, 0.10, 0.8))


func _many(mesh: Mesh, n: int) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = mesh
	mm.instance_count = n
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-90, -5, -100), Vector3(180, 30, 160))
	_view.add_child(mi)
	return mm


func _drive(delta: float) -> void:
	for i in _cars.size():
		var c: Dictionary = _cars[i]
		var was: float = c.at
		c.at += c.speed * c.dir * delta
		var way: Array = _ways[c.way]
		var l: float = way[1][-1]
		if way[2]:
			for e in _exits[c.way]:       # (a turning: now and then it's taken)
				if (e[0] - was) * (e[0] - c.at) <= 0.0 and randf() < 0.3:
					c.dir = 1 if e[2] == 0 else -1
					c.at = 0.0 if e[2] == 0 else _ways[e[1]][1][-1]
					c.way = e[1]
					way = _ways[c.way]
					l = way[1][-1]
					break
			if way[2]:
				c.at = fposmod(c.at, l)
		elif c.at < 0.0 or c.at > l:
			var end := 0 if c.at < 0.0 else 1
			var on: Array = _exits[c.way].filter(func(e): return e[0] == end)
			if on.is_empty():
				c.dir = -c.dir
				c.at = clampf(c.at, 0.0, l)
			else:
				c.way = on[0][1]
				c.at = on[0][2]
				c.dir = 1 if randf() < 0.5 else -1
				way = _ways[c.way]
		var k: int = clampi((way[1] as PackedFloat32Array).bsearch(c.at), 1, way[0].size() - 1)
		var a: Vector3 = way[0][k - 1]
		var b: Vector3 = way[0][k]
		var on_way := (b - a).normalized() * float(c.dir)
		if on_way.length() < 0.5:
			continue
		var p := a.lerp(b, inverse_lerp(way[1][k - 1], way[1][k], c.at))
		var side := on_way.cross(Vector3.UP).normalized()
		c.face = (c.get("face", on_way) as Vector3).lerp(on_way, 1.0 - exp(-8.0 * delta)).normalized()
		c.pos = (c.get("pos", p) as Vector3).lerp(p + side * 0.42, 1.0 - exp(-10.0 * delta))
		var basis := Basis.looking_at(c.face, Vector3.UP)
		_bodies.set_instance_transform(i, Transform3D(basis, c.pos + Vector3(0, 0.18, 0)))
		_beams.set_instance_transform(i * 2, Transform3D(basis.scaled_local(Vector3(1.5, 1, 3.4)), c.pos + c.face * 1.7 + Vector3(0, 0.10, 0)))
		_beams.set_instance_transform(i * 2 + 1, Transform3D(basis.scaled_local(Vector3(1.0, 1, 1.0)), c.pos - c.face * 0.55 + Vector3(0, 0.34, 0)))
