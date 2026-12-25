extends Node3D
## What goes on over the turf map's city by itself (turf_3d.gd; its cars and people are there): boats down the river to the sea, their wakes behind them, smoke
## over the clocktower's chimneys and the funnels, the volcano throwing lava about, gulls over the water, and a police helicopter with its light on the
## district that's being fought over hardest. Where it all is: data/stage.json, places.turf.life (the river: tools/blender/turf_ways.py). The boats and the
## helicopter: assets/models/prop_turf.glb, made by tools/blender/make_turf_life.py.
## (No class_name: a patch can't add one. Use preload.)

const Totem := preload("res://scripts/duel/totem.gd")
const MODELS := "res://assets/models/prop_turf.glb"
const WATER := -0.72
const SPEED := 1.05                      # the boats', all of them: there's one way under the bridges
const FLEET := ["Boat_tug", "Boat_crates", "Boat_red", "Boat_party", "Boat_fisher", "Boat_boxes", "Boat_police", "Boat_rower", "Boat_sand", "Boat_yacht", "Boat_fisher"]
const LONG := {"Boat_crates": 3.8, "Boat_boxes": 3.8, "Boat_sand": 3.8, "Boat_party": 3.0, "Boat_tug": 2.2, "Boat_rower": 0.8}      # (the others: 2.0)
const HIGH := 13.0                       # how high the helicopter goes, over most of them
const ROUND := 7.2                       # how wide it circles
const STAYS := 17.0
const BIG := 1.35                        # and how much bigger than life it is: it has to be seen

var lights: Array = []                   # what lights the film up: [where, colour, how bright] (arena_3d.gd _burn_down)
var _t := 0.0
var _spots := {}
var _heights := {}
var _way := PackedVector2Array()
var _along := PackedFloat32Array()
var _boats: Array = []                   # {body, wake, at, long}
var _shine: MultiMesh
var _crater := Vector3.INF
var _hot: Array = []                     # the districts being fought over
var _copter: Node3D
var _cone: MeshInstance3D
var _to := ""                            # where it's circling
var _leaves := 0.0
var _turned := 0.0
var _bank := 0.0
var _speed := Vector3.ZERO
var _aim := Vector3.ZERO


## map: the city (turf_3d.gd), about: its line, spots: its districts. Null if there's nothing of it to be had.
static func make(map, about: Dictionary, spots: Dictionary) -> Node3D:
	if about.is_empty() or not ResourceLoader.exists(MODELS):
		return null
	var l := (load("res://scripts/ui/turf_life.gd") as GDScript).new() as Node3D
	l._spots = spots
	l._heights = about.get("heights", {})
	var things := (load(MODELS) as PackedScene).instantiate()
	map._view.add_child(l)
	l._sail(things, about.get("river", []))
	for s in about.get("smoke", []):
		l._smoke(Vector3(s[0], s[1], s[2]), float(s[3]), {"pale": 0.35, "thick": 0.92})
	var c: Array = about.get("crater", [])
	if c.size() == 3:
		l._erupt(Vector3(c[0], c[1], c[2]))
	for g in about.get("gulls", []):
		l._gulls(Vector3(g[0], g[1], g[2]), int(g[3]))
	l._fly(things)
	things.free()
	return l


# (arena_3d.gd asks these of whoever's in an arena; nobody here can be clicked)
func react(_power: float, _where := Vector3.INF) -> void:
	pass


func near(_where: Vector3, _power: float) -> void:
	pass


func touch(_n: int) -> bool:
	return false


func under(_ray: Array) -> Array:
	return []


## A district's being fought over, or it isn't any more.
func contest(id: String, on: bool) -> void:
	_hot.erase(id)
	if on:
		_hot.append(id)
		if not _to in _hot:
			_leaves = minf(_leaves, _t + 2.0)


func _process(delta: float) -> void:
	delta = minf(delta, 0.1)
	_t += delta
	lights.clear()
	_row(delta)
	if _crater != Vector3.INF:
		_rumble()
	if _copter:
		_circle(delta)


func _mat(shader: String, set := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % shader)
	for k in set:
		m.set_shader_parameter(k, set[k])
	return m


func _stand(mesh: Mesh, m: Material, on: Node3D = self) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.lod_bias = 128.0                  # (never the rougher one: its paint is in its corners)
	on.add_child(mi)
	return mi


func _model(things: Node, called: String) -> Mesh:
	var n := things.find_child(called, true, false) as MeshInstance3D
	return n.mesh if n else null


# ── The river ────────────────────────────────────────────────────────────────

func _sail(things: Node, river: Array) -> void:
	if river.size() < 3:
		return
	for p in river:
		_way.append(Vector2(p[0], p[1]))
		_along.append(0.0 if _along.is_empty() else _along[-1] + _way[-1].distance_to(_way[-2]))
	var glow := PlaneMesh.new()
	glow.size = Vector2.ONE
	var gm := StandardMaterial3D.new()
	gm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	gm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	gm.vertex_color_use_as_albedo = true
	gm.albedo_texture = Totem.glow()
	glow.material = gm
	_shine = MultiMesh.new()
	_shine.transform_format = MultiMesh.TRANSFORM_3D
	_shine.use_colors = true
	_shine.mesh = glow
	_shine.instance_count = FLEET.size()
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _shine
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-90, -5, -100), Vector3(180, 30, 160))
	add_child(mi)
	var gap: float = _along[-1] / FLEET.size()
	var off := randf() * gap
	for i in FLEET.size():
		var mesh := _model(things, FLEET[i])
		if mesh == null:
			continue
		var long: float = LONG.get(FLEET[i], 2.0)
		var body := _stand(mesh, _mat("turf_boat", {"bob": 1.0 if long < 3.0 else 0.45, "own": i * 2.4, "still": 1.0 if Game.photosafe() else 0.0}))
		var flat := PlaneMesh.new()
		flat.size = Vector2(0.9 + 0.62 * long, 1.5 + 2.1 * long)
		flat.center_offset = Vector3(0, 0, flat.size.y * 0.5 - long * 0.5)
		var wake := _stand(flat, _mat("turf_wake", {"strong": 0.6 if long < 1.0 else 1.0}))
		if FLEET[i] == "Boat_tug":
			_smoke(Vector3(0, 0.98, 0.30), 0.13, {"pale": 0.3, "thick": 0.9, "lean": 0.55, "rate": 1.3}, body)
		_boats.append({"body": body, "wake": wake, "at": off + gap * i + randf_range(-1.5, 1.5), "long": long})
		_shine.set_instance_color(i, Color(1.0, 0.52, 0.42, 0.8) if FLEET[i] == "Boat_party" else Color(1.0, 0.72, 0.40, 0.42))
	_row(0.0)


func _on(at: float) -> Vector2:
	at = clampf(at, 0.0, _along[-1])
	var k := clampi(_along.bsearch(at), 1, _way.size() - 1)
	return _way[k - 1].lerp(_way[k], inverse_lerp(_along[k - 1], _along[k], at))


func _row(delta: float) -> void:
	for i in _boats.size():
		var b: Dictionary = _boats[i]
		b.at = fposmod(b.at + SPEED * delta, _along[-1])
		var half: float = maxf(0.7, b.long * 0.42)
		var a := _on(b.at - half)
		var c := _on(b.at + half)
		var p := (a + c) * 0.5
		var ahead := Vector3(c.x - a.x, 0, c.y - a.y)
		if ahead.length() < 0.05:
			continue
		var basis := Basis.looking_at(ahead.normalized(), Vector3.UP)
		b.body.transform = Transform3D(basis, Vector3(p.x, WATER, p.y))
		b.wake.transform = Transform3D(basis, Vector3(p.x, WATER + 0.012 + 0.001 * i, p.y))
		_shine.set_instance_transform(i, Transform3D(basis.scaled_local(Vector3(1.6 + b.long * 0.35, 1, 1.2 + b.long * 1.25)), Vector3(p.x, WATER + 0.03, p.y)))


# ── Smoke, and the volcano ───────────────────────────────────────────────────

func _smoke(at: Vector3, mouth: float, how := {}, on: Node3D = self) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = Vector2(9, 11)
	q.center_offset = Vector3(0, 3.5, 0)
	var m := _mat("turf_smoke", how)
	m.set_shader_parameter("own", randf() * 40.0)
	var mi := _stand(q, m, on)
	mi.position = at
	mi.scale = Vector3.ONE * mouth
	mi.extra_cull_margin = 12.0 * mouth
	return mi


func _erupt(at: Vector3) -> void:
	_crater = at
	_smoke(at + Vector3(0, 0.1, 0), 0.62, {"power": 1.0, "thick": 0.92, "rate": 0.8, "pale": 0.15})
	var q := QuadMesh.new()
	q.size = Vector2(2, 2)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = q
	mm.instance_count = 20 if Game.photosafe() else 48
	for i in mm.instance_count:
		mm.set_instance_transform(i, Transform3D())
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _mat("turf_lava", {"still": 1.0 if Game.photosafe() else 0.0})
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-8, -6, -8), Vector3(16, 20, 16))
	add_child(mi)
	mi.position = at


func _rumble() -> void:
	var t := Time.get_ticks_msec() / 1000.0
	var calm := Game.flash_level()
	var up := 0.75 + 0.18 * sin(t * 2.1) + 0.12 * sin(t * 5.3)
	lights.append([_crater + Vector3(0, 0.9, 0), Color(1.0, 0.36, 0.08), lerpf(0.7, up, calm) * 1.6])


# ── Gulls ────────────────────────────────────────────────────────────────────

func _gulls(at: Vector3, many: int) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# each wing in two, the tip swept back and dark; a body, a tail (ahead is +Z here)
	for e in [-1.0, 1.0]:
		var root_a := Vector3(e * 0.03, 0, 0.075)
		var root_b := Vector3(e * 0.03, 0, -0.055)
		var mid_a := Vector3(e * 0.17, 0.02, 0.095)
		var mid_b := Vector3(e * 0.17, 0.02, -0.02)
		var tip := Vector3(e * 0.36, 0.0, -0.045)
		for q in [[root_a, mid_a, mid_b, 1.25, [0.0, 0.5, 0.5]], [root_a, mid_b, root_b, 1.05, [0.0, 0.5, 0.0]], [mid_a, tip, mid_b, 0.80, [0.5, 1.0, 0.5]]]:
			for i in 3:
				st.set_uv(Vector2(q[3], q[4][i]))
				st.add_vertex(q[i])
	for q in [[Vector3(-0.035, 0.012, 0.05), Vector3(0.035, 0.012, 0.05), Vector3(0, 0.012, 0.16)], [Vector3(-0.035, 0.012, 0.05), Vector3(0.035, 0.012, 0.05), Vector3(0, 0.012, -0.10)],
			[Vector3(0, 0.012, -0.06), Vector3(-0.04, 0.012, -0.15), Vector3(0.04, 0.012, -0.15)]]:
		for v in q:
			st.set_uv(Vector2(1.45, 0.0))
			st.add_vertex(v)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = st.commit()
	mm.instance_count = many
	for i in many:
		mm.set_instance_transform(i, Transform3D())
		mm.set_instance_custom_data(i, Color(randf_range(1.4, 4.2), randf_range(-0.8, 1.6), randf_range(0.42, 0.72), randf()))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _mat("turf_gull")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-9, -4, -8), Vector3(18, 9, 16))
	add_child(mi)
	mi.position = at


# ── The helicopter ───────────────────────────────────────────────────────────

func _fly(things: Node) -> void:
	var mesh := _model(things, "Copter")
	if mesh == null or _spots.is_empty():
		return
	_copter = Node3D.new()
	add_child(_copter)
	_copter.scale = Vector3.ONE * BIG
	_stand(mesh, _mat("turf_boat", {"still": 1.0 if Game.photosafe() else 0.0}), _copter)
	var flat := PlaneMesh.new()
	flat.size = Vector2(2.3, 2.3)
	_stand(flat, _mat("turf_beam", {"turning": true}), _copter).position = Vector3(0, 0.65, 0)
	var c := CylinderMesh.new()
	c.top_radius = 0.02
	c.bottom_radius = 1.0
	c.height = 1.0
	c.radial_segments = 40
	c.rings = 1
	c.cap_top = false
	c.cap_bottom = false
	_cone = _stand(c, _mat("turf_beam", {"strong": 0.85}))
	_next_place()
	var s: Vector3 = _spots[_to]
	_copter.position = s + Vector3(-34, HIGH + 3.0, 22)
	_aim = s


func _next_place() -> void:
	var on: Array = _hot.filter(func(id): return _spots.has(id))
	if on.is_empty():
		on = _spots.keys()
	if on.size() > 1:
		on = on.filter(func(id): return id != _to)
	_to = on.pick_random()
	_leaves = _t + STAYS * randf_range(0.8, 1.3) + 6.0


func _circle(delta: float) -> void:
	if _t > _leaves:
		_next_place()
	var mid: Vector3 = _spots[_to]
	var high := float(_heights.get(_to, HIGH))
	var from := _copter.position - mid
	var ang := atan2(from.z, from.x) + 0.55
	var want := mid + Vector3(cos(ang) * ROUND, high, sin(ang) * ROUND)
	var pull := (want - _copter.position)
	var far := pull.length()
	_speed = _speed.lerp(pull.normalized() * minf(5.2, 1.4 + far * 0.55), 1.0 - exp(-1.1 * delta))
	_copter.position += _speed * delta
	# its nose the way it goes, down a little at speed, over into a turn
	var flat := Vector3(_speed.x, 0, _speed.z)
	if flat.length() > 0.2:
		var was := _turned
		_turned = lerp_angle(_turned, atan2(-flat.x, -flat.z), 1.0 - exp(-1.8 * delta))
		var bank := clampf(angle_difference(was, _turned) / maxf(delta, 0.001) * 0.35, -0.35, 0.35)
		_bank = lerpf(_bank, bank, 1.0 - exp(-2.0 * delta))
		_copter.basis = Basis.from_euler(Vector3(-0.045 * flat.length() + 0.02 * sin(_t * 1.7), _turned, _bank)).scaled_local(Vector3.ONE * BIG)
	# its light, looking about on the ground there (while it's on its way: just ahead)
	var here := Vector2(from.x, from.z).length() < ROUND * 1.8
	var look := mid + Vector3(3.4 * sin(_t * 0.52), 0.1, 3.0 * sin(_t * 0.37 + 1.0)) if here else Vector3(_copter.position.x, 0.1, _copter.position.z) + flat * 0.8
	_aim = _aim.lerp(look, 1.0 - exp(-1.4 * delta))
	var lamp: Vector3 = _copter.position + _copter.basis * Vector3(0, 0.08, -0.42)
	var down := lamp - _aim
	var up := down.normalized()
	var side := up.cross(Vector3.FORWARD).normalized()
	_cone.transform = Transform3D(Basis(side * 1.55, up * down.length(), side.cross(up) * 1.55), (lamp + _aim) * 0.5)
	lights.append([_aim + Vector3(0, 0.6, 0), Color(0.62, 0.78, 1.0), 2.6])
