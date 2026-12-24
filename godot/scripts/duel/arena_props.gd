extends Node2D
## The arena's props: three real 3D objects standing in the free corners of the 1v1 board (data/arenas.json
## "props": top left, bottom left, bottom right; models assets/models/prop_*.glb, made in Blender by
## tools/blender/make_props.py). They rock and hop when a big hit lands (duel.gd _arena_react), and the heaviest
## hits break them to pieces: what's broken stays broken for the match.
## All three share one small 3D world, drawn in three cells side by side and shown as three sprites; once they've
## settled, one without anything moving on it isn't drawn again until the next hit.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/duel/arena_props.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const Fx := preload("res://scripts/ui/model_fx.gd")
const SPOTS := [Vector2(492, 296), Vector2(612, 985), Vector2(1556, 1006)]   # where each stands on the board
const CELL := Vector2(3.0, 2.7)      # a cell of the world (metres), with room to hop and fall apart
const PX := 118.0                    # board pixels to the metre
const RES := 1.5
const FLOOR := 0.5                   # how far up its cell the ground is
const BREAK_AT := 0.85               # a hit this hard counts toward breaking one
const HITS := 3                      # and this many of them break one
const PLACES := [[-3.75, -2.7, 0.5, 1.15], [-3.5, 3.55, 0.7, 1.0], [4.05, 3.45, -0.7, 1.0]]   # in a 3D arena: x, z, turn, size

var _view: SubViewport
var _props: Array = []               # {pivot, parts, tilt, vel, y, vy, broken, holder, pieces, shards, shadow}
var _time := 0.0
var _hard := 0
var _still := 0.0
var _in_place := false               # they stand in a 3D arena, which draws them itself
var _alive := false                  # something on them moves all the time (a flame, an orrery)
var _film: Array = []                # the arena's film (arena_3d.gd's: [what stands, what moves, ...]), when they've been filmed with it: their light's in it


## The props of an arena, or null when it has none to show (no models, no screen, a phone, arena effects off).
static func make(arena: Dictionary) -> Node2D:
	var names = arena.get("props")
	if not names is Array or names.is_empty() or DisplayServer.get_name() == "headless" or Game.mobile() or Game.arena_level() < 0.3:
		return null
	for n in names:
		if not ResourceLoader.exists("res://assets/models/prop_%s.glb" % str(n)):
			return null
	var p := Self.new()
	p._build(names.slice(0, SPOTS.size()), arena.get("light", {}) if arena.get("light") is Dictionary else {})
	return p


## The same three standing in a 3D arena (arena_3d.gd): in its own world, where at says ([x, z, turn, size] each).
static func stand(names: Array, view: SubViewport, at := [], film := []) -> Node2D:
	for n in names:
		if not ResourceLoader.exists("res://assets/models/prop_%s.glb" % str(n)):
			return null
	var p := Self.new()
	p._view = view
	p._in_place = true
	p._film = film
	for i in mini(names.size(), PLACES.size()):
		var a: Array = at[i] if i < at.size() and at[i] is Array else PLACES[i]
		p._stand(str(names[i]), Vector3(a[0], 0, a[1]), float(a[2]), float(a[3]), null)
	p._cut()
	return p


func _build(names: Array, light: Dictionary) -> void:
	var n := names.size()
	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.mesh_lod_threshold = 0.0   # (every model whole: simplified ones show their corners)
	_view.transparent_bg = true
	_view.size = Vector2i(int(CELL.x * n * PX * RES), int(CELL.y * PX * RES))
	_view.msaa_3d = Viewport.MSAA_4X
	add_child(_view)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = CELL.y
	cam.position = Vector3(0, CELL.y / 2.0 - FLOOR + 2.6, 6.0)   # (looking down a little, like the table)
	cam.rotation.x = -0.41
	_view.add_child(cam)
	var tint := Color(str(light.get("color", "#9fb8ff")))
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	sm.shader = Shader.new()
	sm.shader.code = Totem.ROOM
	sm.set_shader_parameter("tint", Vector3(tint.r, tint.g, tint.b))
	sky.sky_material = sm
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	env.sky = sky
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 0.2
	var we := WorldEnvironment.new()
	we.environment = env
	_view.add_child(we)
	# The arena's own light, from where it comes, and a dim one from the front
	var from: Array = light.get("from", [-0.5, -1]) if light.get("from") is Array else [-0.5, -1]
	for l in [[Vector3(float(from[0]) * 3.0, -float(from[1]) * 3.0 + 0.5, 1.5), tint.lightened(0.15), 0.95], [Vector3(1.5, 2.0, 4.0), Color(1.0, 0.95, 0.9), 0.22]]:
		Fx.lamp(_view, l[0], l[1], l[2], l[2] > 0.9)
	for i in n:
		var shadow := Sprite2D.new()
		shadow.texture = Totem.glow()
		shadow.modulate = Color(0, 0, 0, 0.95)
		shadow.position = SPOTS[i] + Vector2(8, 4)
		shadow.scale = Vector2(1.05, 0.42)
		add_child(shadow)
		var s := Sprite2D.new()
		s.texture = _view.get_texture()
		s.region_enabled = true
		s.region_rect = Rect2(i * CELL.x * PX * RES, 0, CELL.x * PX * RES, CELL.y * PX * RES)
		s.scale = Vector2.ONE / RES
		s.position = SPOTS[i] - Vector2(0, (CELL.y / 2.0 - FLOOR) * PX)
		add_child(s)
		_stand(str(names[i]), Vector3((i - (n - 1) / 2.0) * CELL.x, 0, 0), [0.35, 0.25, -0.35][i], 1.0, shadow)
	# Cut up ready to break, one a frame, while the match is still opening
	_cut()


func _stand(which: String, at: Vector3, turn: float, big: float, shadow: Sprite2D) -> void:
	var pivot := Node3D.new()
	pivot.position = at
	pivot.rotation.y = turn
	pivot.scale = Vector3.ONE * big
	var model: Node3D = load("res://assets/models/prop_%s.glb" % which).instantiate()
	pivot.add_child(model)
	Fx.light(model)
	_view.add_child(pivot)
	var shade: MeshInstance3D = null
	if not _film.is_empty():               # (its shadow: the film has none for it, as it may go)
		shade = MeshInstance3D.new()
		var q := QuadMesh.new()
		q.orientation = PlaneMesh.FACE_Y
		q.size = Vector2(2.1, 1.8) * big
		shade.mesh = q
		var dark := StandardMaterial3D.new()
		dark.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		dark.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		dark.albedo_texture = _dark()
		dark.albedo_color = Color(0, 0, 0, 0.75)
		dark.disable_fog = true
		shade.material_override = dark
		shade.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		shade.position = at + Vector3(0.06, 0.025, 0.05)
		_view.add_child(shade)
	var parts := {}
	for m in model.find_children("*", "MeshInstance3D", true, false):
		if _in_place:
			m.lod_bias = 100.0
		for part in ["Flame", "Wheel", "Swing", "Fan", "Lid"]:
			if str(m.name).begins_with(part):
				parts[part] = m
				_alive = _alive or part in ["Flame", "Wheel", "Fan"]
	_props.append({"pivot": pivot, "stood": pivot.transform, "home": _homes(pivot, pivot.transform), "model": model, "parts": parts, "tilt": Vector2.ZERO, "vel": Vector2.ZERO, "y": 0.0, "vy": 0.0,
		"swing": 0.0, "swing_vel": 0.0, "turn": turn, "broken": false, "shards": [], "shadow": shadow, "shade": shade, "big": big})


static func _dark() -> Texture2D:
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.4, 0.7, 1.0])
	g.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.8), Color(1, 1, 1, 0.25), Color(1, 1, 1, 0)])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(0.5, 0.0)
	t.width = 128
	t.height = 128
	return t


func _cut() -> void:
	if not is_inside_tree():
		await tree_entered
	for p in _props:
		await get_tree().process_frame
		if not is_inside_tree():
			return
		var cut := Fx.Cut.new(p.pivot, 14, 0.5, 0.65)
		_filmed(p.home)
		while not cut.ready():
			await get_tree().process_frame
			if not is_inside_tree():
				return
		cut.finish()
		p.cut = cut
		_filmed(_homes(cut.holder, p.stood))


## Where each mesh in a thing is, when the thing itself is at.
func _homes(of: Node3D, at: Transform3D) -> Dictionary:
	var out := {}
	for mi: MeshInstance3D in of.find_children("*", "MeshInstance3D", true, false):
		var t := Transform3D.IDENTITY
		var n: Node3D = mi
		while n != of:
			t = n.transform * t
			n = n.get_parent()
		out[mi] = at * t
	return out


## Each of its meshes shows the film from where it stood when it was filmed, wherever it goes.
func _filmed(where: Dictionary) -> void:
	if _film.size() < 2:
		return
	for mi: MeshInstance3D in where:
		if str(mi.name).begins_with("Flame"):
			continue
		var m: ShaderMaterial = _film[1].duplicate()
		m.set_shader_parameter("thing", true)
		m.set_shader_parameter("home", Projection(where[mi]))
		mi.material_override = m
		_film.append(m)


## A big moment: everything rocks and hops, the lamps swing, and enough heavy hits break something.
func react(power: float) -> void:
	_wake()
	for p in _props:
		if p.broken:
			continue
		p.vel += Vector2(randf_range(-1.0, 1.0), randf_range(-0.7, 0.7)).normalized() * 3.4 * power
		p.vy = maxf(p.vy, 2.6 * power * randf_range(0.6, 1.0))
		p.swing_vel += randf_range(4.0, 7.0) * power * (1.0 if randf() < 0.5 else -1.0)
	if power >= BREAK_AT:
		_hard += 1
		if _hard % HITS == 0:
			var whole := _props.filter(func(p): return not p.broken and p.has("cut"))
			if not whole.is_empty():
				smash(whole.pick_random())


func smash(p: Dictionary) -> void:
	p.broken = true
	p.model.visible = false
	p.cut.holder.visible = true
	Sfx.play_at("glass_smash", SPOTS[mini(_props.find(p), SPOTS.size() - 1)], self, -4.0, 0.9)
	for n: Node3D in p.cut.pieces:
		var out := Vector3(n.position.x, 0, n.position.z).normalized()
		p.shards.append({"node": n, "vel": out * randf_range(0.4, 1.5) + Vector3(0, randf_range(1.2, 3.4), randf_range(0.0, 0.8)),
			"axis": Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)).normalized(), "turn": randf_range(4.0, 12.0)})
	var t := create_tween()   # (the bits lie there a while, then they're swept away)
	t.tween_interval(6.0)
	t.tween_callback(_wake)
	t.tween_property(p.cut.holder, "scale", Vector3.ONE * 0.001, 0.8).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	if p.shade:
		t.parallel().tween_property(p.shade.material_override, "albedo_color:a", 0.0, 0.8)
	if p.shadow:
		t.parallel().tween_property(p.shadow, "modulate:a", 0.0, 0.8)


func _wake() -> void:
	_still = 0.0
	if not _in_place:
		_view.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
	set_process(true)


func _process(delta: float) -> void:
	delta = minf(delta, 0.05)
	_time += delta
	var moving := false
	for p in _props:
		if p.broken:
			for s in p.shards:
				if s.turn > 0.0:
					moving = true
					s.vel.y -= 9.0 * delta
					s.node.position += s.vel * delta
					s.node.rotate(s.axis, s.turn * delta)
					if s.node.position.y < 0.08 and s.vel.y < 0.0:   # (a bounce or two, and it lies still)
						s.node.position.y = 0.08
						s.vel = Vector3(s.vel.x * 0.5, -s.vel.y * 0.35, s.vel.z * 0.5)
						s.turn = s.turn * 0.45 if absf(s.vel.y) > 0.35 else 0.0
			continue
		# A spring back to upright, a hop under gravity
		p.vel += (-p.tilt * 130.0 - p.vel * 5.5) * delta
		p.tilt += p.vel * delta
		p.vy -= 11.0 * delta
		p.y += p.vy * delta
		if p.y <= 0.0:
			p.y = 0.0
			p.vy = -p.vy * 0.3 if p.vy < -0.6 else 0.0
		p.pivot.position.y = p.y
		p.pivot.rotation = Vector3(p.tilt.y, p.turn, p.tilt.x)
		p.swing_vel += (-p.swing * 40.0 - p.swing_vel * 1.6) * delta
		p.swing += p.swing_vel * delta
		moving = moving or p.y > 0.0 or p.vel.length() > 0.02 or absf(p.swing_vel) > 0.05
		var parts: Dictionary = p.parts
		if parts.has("Swing"):
			parts.Swing.rotation.z = p.swing * 0.5 + sin(_time * 1.4) * 0.03
		if parts.has("Lid"):
			parts.Lid.rotation.z = -absf(p.swing) * 0.4
		if parts.has("Wheel"):
			var up: bool = parts.Wheel.get_aabb().size.y > 0.5   # (gears stand up; an orrery lies flat)
			parts.Wheel.rotation = Vector3(0, 0, _time * 0.5 + p.swing) if up else Vector3(0, _time * 0.4 + p.swing, 0)
		if parts.has("Fan"):
			parts.Fan.rotation.y = 0.0
			if parts.Fan.get_aabb().size.y > 0.3:
				parts.Fan.rotation.z = -_time * 0.9 - p.swing
			else:
				parts.Fan.rotation.y = _time * 7.0
		if parts.has("Flame"):
			var calm: bool = Game.photosafe()
			var f := sin(_time * 2.0) * 0.04 if calm else sin(_time * 15.0 + p.turn * 9.0) * 0.08 + sin(_time * 26.0) * 0.05
			parts.Flame.scale = Vector3(1.0 - f * 0.5, 1.0 + f + absf(p.tilt.x) * 1.5, 1.0 - f * 0.5)
			parts.Flame.rotation.z = -p.tilt.x * 2.0 + sin(_time * 4.0) * 0.05
	if moving or _alive:
		_still = 0.0
	else:
		_still += delta
		if _still > 0.5:   # (settled: the last picture stays up, and nothing's drawn until the next hit)
			if not _in_place:
				_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
			set_process(false)
