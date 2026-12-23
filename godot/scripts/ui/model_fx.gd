extends RefCounted
## What every 3D model in the game shares (the totems, finishers, arena props, the city; made by tools/blender):
## its fire, its light and the pieces it breaks into.
## (No class_name: a patch can't add one. Use preload.)

const FLAME := preload("res://shaders/flame3d.gdshader")
const DISC := preload("res://shaders/disc3d.gdshader")

static var _fires := {}


## Set a model's fire burning: its materials named Fire... become the flame shader, in their own colour.
static func light(model: Node) -> void:
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i) as BaseMaterial3D
			if was and was.resource_name.begins_with("Fire"):
				mi.set_surface_override_material(i, fire(was.albedo_color, was.resource_name))
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif was and was.ao_enabled:
				was.ao_light_affect = 0.55   # (its corners stay dark in the lamplight too)
			if was and was.resource_name.ends_with("_Hair"):
				mi.set_surface_override_material(i, hair(was))
			elif was and was.resource_name.begins_with("cast_") and was.albedo_texture and mi.mesh.surface_get_format(i) & Mesh.ARRAY_FORMAT_COLOR:
				mi.set_surface_override_material(i, person(was))
			if was and was.resource_name.begins_with("Void"):   # (a black hole: nothing lights it)
				was.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED


## The close-up surfaces, in the order make_cast.py numbers them (MICRO).
const MICRO := ["skin", "twill", "knit", "leather", "metal", "velvet", "canvas", "satin"]
static var _micro: Texture2DArray


static func micro() -> Texture2DArray:
	if _micro == null:
		var all: Array[Image] = []
		for n in MICRO:
			var im := (load("res://assets/surfaces/micro_%s.webp" % n) as Texture2D).get_image()
			if im.is_compressed():
				im.decompress()
			im.convert(Image.FORMAT_RGB8)
			im.generate_mipmaps()
			all.append(im)
		_micro = Texture2DArray.new()
		_micro.create_from_images(all)
	return _micro


## Someone's skin and clothes, with what they're like up close (person3d.gdshader).
static func person(was: BaseMaterial3D) -> Material:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/person3d.gdshader")
	m.set_shader_parameter("color_map", was.albedo_texture)
	m.set_shader_parameter("normal_map", was.normal_texture)
	m.set_shader_parameter("orm_map", was.roughness_texture)
	m.set_shader_parameter("micro", micro())
	if was.emission_enabled and was.emission_texture:
		m.set_shader_parameter("glow_map", was.emission_texture)
		m.set_shader_parameter("power", was.emission_energy_multiplier)
	return m


## A lock's hairs, drawn one by one (hair3d.gdshader); its own picture gives their colour.
static func hair(was: BaseMaterial3D) -> Material:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/hair3d.gdshader")
	m.set_shader_parameter("color_map", was.albedo_texture)
	return m


## name: Fire (a flame), or a black hole's FireDisc (the gas round it), FireHalo and FireRim (the light bent round it).
static func fire(col: Color, name := "Fire") -> Material:
	var key := name + col.to_html(false)
	if not _fires.has(key):
		if name.begins_with("FireRim"):
			var rim := StandardMaterial3D.new()
			rim.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			rim.albedo_color = Color(1.0, 0.95, 1.0)
			_fires[key] = rim
		else:
			var m := ShaderMaterial.new()
			m.shader = DISC if name.begins_with("FireDisc") or name.begins_with("FireHalo") else FLAME
			m.set_shader_parameter("colour", col)
			if name.begins_with("FireHalo"):
				m.set_shader_parameter("halo", 1.0)
			_fires[key] = m
	if _fires[key] is ShaderMaterial:
		_fires[key].set_shader_parameter("speed", 0.35 if Game.photosafe() else 1.0)
	return _fires[key]


## A model turned to gold (a finished campaign's finisher): its dents, scratches and shadows stay, its glow turns gold too.
static func gild(model: Node, gold: Color) -> void:
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i) as BaseMaterial3D
			if was == null or was.resource_name.begins_with("Void"):
				continue
			if was.resource_name.begins_with("Fire"):
				mi.set_surface_override_material(i, fire(gold, was.resource_name))
				continue
			var m := was.duplicate() as BaseMaterial3D
			m.albedo_texture = null
			m.albedo_color = gold
			m.metallic_texture = null
			m.metallic = 1.0
			m.roughness = 0.62   # (times what its roughness map says)
			if m.emission_enabled:
				m.emission = gold
				m.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
			mi.set_surface_override_material(i, m)


## The lamps a model stands under: one key light with shadows, and rims in color from behind.
static func lamp(parent: Node, from: Vector3, col: Color, energy: float, shadow := false) -> DirectionalLight3D:
	var l := DirectionalLight3D.new()
	l.light_color = col
	l.light_energy = energy
	l.look_at_from_position(from, Vector3.ZERO)
	if shadow and not Game.mobile() and not Game.battery_saver():
		l.shadow_enabled = true
		l.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
		l.directional_shadow_max_distance = 12.0
		l.shadow_bias = 0.05
		l.shadow_normal_bias = 1.6
		l.shadow_blur = 1.4
	parent.add_child(l)
	return l


## A model cut into n pieces round its middle (radius r, y up), under a hidden holder: every triangle goes to the
## nearest of n scattered points. Sharing the triangles out runs on another thread; once ready(), finish() makes the
## pieces (called too soon, it waits). Fire isn't cut: it just goes out.
class Cut:
	extends RefCounted
	var holder: Node3D
	var pieces: Array = []
	var _seeds: Array[Vector3] = []
	var _todo: Array = []      # [arrays, transform, material] for each surface
	var _built: Array = []     # for each piece: material -> [vertices, normals, tangents, uvs]
	var _task := -1

	func _init(root: Node3D, n: int, r: float, y: float) -> void:
		for i in n:
			var a := i * 2.399963   # (the golden angle: evenly scattered)
			var out := r * sqrt((i + 0.5) / n)
			_seeds.append(Vector3(cos(a) * out, y + sin(a) * out, randf_range(-0.15, 0.25)))
			_built.append({})
		var home := root.global_transform.affine_inverse()
		for mi: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
			for s in mi.mesh.get_surface_count():
				var m := mi.get_active_material(s)
				if not (m is ShaderMaterial):
					_todo.append([mi.mesh.surface_get_arrays(s), home * mi.global_transform, m])
		holder = Node3D.new()
		holder.visible = false
		root.add_child(holder)
		_task = WorkerThreadPool.add_task(_share_out)

	func _share_out() -> void:
		for job in _todo:
			var arrays: Array = job[0]
			var xf: Transform3D = job[1]
			var verts: PackedVector3Array = xf * (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array)
			var normals: PackedVector3Array = Transform3D(xf.basis, Vector3.ZERO) * (arrays[Mesh.ARRAY_NORMAL] as PackedVector3Array)
			var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT] if arrays[Mesh.ARRAY_TANGENT] != null else PackedFloat32Array()
			var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var into: Array = []
			for k in _seeds.size():
				into.append([PackedVector3Array(), PackedVector3Array(), PackedFloat32Array(), PackedVector2Array()])
			for i in range(0, index.size(), 3):
				var mid := (verts[index[i]] + verts[index[i + 1]] + verts[index[i + 2]]) / 3.0
				var best := 0
				var near := INF
				for k in _seeds.size():
					var d := mid.distance_squared_to(_seeds[k])
					if d < near:
						near = d
						best = k
				var part: Array = into[best]
				for c in 3:
					var v := index[i + c]
					part[0].append(verts[v] - _seeds[best])
					part[1].append(normals[v])
					if not tangents.is_empty():
						var t := xf.basis * Vector3(tangents[v * 4], tangents[v * 4 + 1], tangents[v * 4 + 2])
						part[2].append_array([t.x, t.y, t.z, tangents[v * 4 + 3]])
					if not uvs.is_empty():
						part[3].append(uvs[v])
			for k in _seeds.size():
				if not into[k][0].is_empty():
					_built[k][_built[k].size()] = [job[2], into[k]]
		_todo.clear()

	func ready() -> bool:
		return _task >= 0 and WorkerThreadPool.is_task_completed(_task)

	func finish() -> void:
		if _task < 0:
			return
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		var hollow := {}
		for k in _seeds.size():
			if _built[k].is_empty():
				continue
			var mesh := ArrayMesh.new()
			for part in _built[k].values():
				var arrays := []
				arrays.resize(Mesh.ARRAY_MAX)
				arrays[Mesh.ARRAY_VERTEX] = part[1][0]
				arrays[Mesh.ARRAY_NORMAL] = part[1][1]
				if not part[1][2].is_empty():
					arrays[Mesh.ARRAY_TANGENT] = part[1][2]
				if not part[1][3].is_empty():
					arrays[Mesh.ARRAY_TEX_UV] = part[1][3]
				mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
				if not hollow.has(part[0]):
					var both: Material = part[0].duplicate() if part[0] else StandardMaterial3D.new()
					both.cull_mode = BaseMaterial3D.CULL_DISABLED   # (a piece is hollow: its inside shows)
					hollow[part[0]] = both
				mesh.surface_set_material(mesh.get_surface_count() - 1, hollow[part[0]])
			var bit := MeshInstance3D.new()
			bit.mesh = mesh
			bit.position = _seeds[k]
			holder.add_child(bit)
			pieces.append(bit)
		_built.clear()

	func _notification(what: int) -> void:
		if what == NOTIFICATION_PREDELETE and _task >= 0:   # (the match closed first)
			WorkerThreadPool.wait_for_task_completion(_task)
