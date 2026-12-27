extends Node2D
## The booster pack as real foil (assets/models/pack.glb, made in Blender by tools/blender/make_pack.py), for the
## pack opening (scripts/ui/pack_opening.gd): it turns, mirrors the room, and its top strip curls off as it's torn
## (shaders/pack_foil.gdshader). A small 3D world of its own drawn as a sprite, like the totems (duel/totem.gd).
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/pack_3d.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const MODEL := "res://assets/models/pack.glb"
const CRINKLE := "res://assets/surfaces/small/foil_crinkle.webp"
const FOIL := preload("res://shaders/pack_foil.gdshader")
const ROOM_K := 1.9                  # the picture is this many packs across (space for the strip to fly)
const CAM_Z := 6.0
const STRIP := 0.105                 # (pack_opening.gd STRIP)

var turn := Vector2.ZERO             # degrees, on top of the leaning (the entrance's spin; y: laid back on a table)
var spin := 0.0                      # degrees, about its own middle (lying there, it turns like a coin)
var _view: SubViewport
var _pivot: Node3D
var _strip: MeshInstance3D
var _mats: Array[ShaderMaterial] = []
var _lamp: OmniLight3D


static func ready_for() -> bool:
	return DisplayServer.get_name() != "headless" and ResourceLoader.exists(MODEL)


## The pack, height pixels tall, wrapped in tex (3:4, with see-through sides). half_span: half the foil's width as
## a part of the picture's. Null when there's nothing to show it with (the 2D pack is used).
static func make(tex: Texture2D, tint: Color, inside: Color, height: float, half_span: float) -> Node2D:
	if not ready_for() or tex == null:
		return null
	var scene: PackedScene = load(MODEL)
	if scene == null:
		return null
	var p := Self.new()
	p._build(scene, tex, tint, inside, height, half_span)
	return p


func _build(scene: PackedScene, tex: Texture2D, tint: Color, inside: Color, height: float, half_span: float) -> void:
	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.mesh_lod_threshold = 0.0   # (every model whole: simplified ones show their corners)
	_view.transparent_bg = true
	var px := height * ROOM_K
	var res := px * (0.8 if Game.mobile() else 1.35)
	_view.size = Vector2i(int(res), int(res))
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
	add_child(_view)
	var cam := Camera3D.new()
	cam.position = Vector3(0, 0, CAM_Z)
	cam.fov = rad_to_deg(2.0 * atan(ROOM_K / CAM_Z))   # (the pack is 2 tall, its picture 2 x ROOM_K)
	_view.add_child(cam)
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	sm.shader = Shader.new()
	sm.shader.code = Totem.ROOM
	sm.set_shader_parameter("tint", Vector3(tint.r, tint.g, tint.b))
	sky.sky_material = sm
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 0.8
	var we := WorldEnvironment.new()
	we.environment = env
	_view.add_child(we)
	for l in [[Vector3(-2.0, 3.0, 4.0), Color(1.0, 0.97, 0.92), 0.9], [Vector3(3.0, 0.5, 2.0), tint.lightened(0.4), 0.7],
			[Vector3(0.4, 4.0, 0.6), Color(1.0, 0.86, 0.68), 0.45]]:   # (the last from right over the table: it shows on what lies there)
		var d := DirectionalLight3D.new()
		d.light_color = l[1]
		d.light_energy = l[2]
		d.look_at_from_position(l[0], Vector3.ZERO)
		_view.add_child(d)
	_pivot = Node3D.new()
	_view.add_child(_pivot)
	var model: Node3D = scene.instantiate()
	_pivot.add_child(model)
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		var top := str(mi.name).begins_with("Strip")
		var m := ShaderMaterial.new()
		m.shader = FOIL
		m.set_shader_parameter("art", tex)
		m.set_shader_parameter("strip", top)
		if ResourceLoader.exists(CRINKLE):
			m.set_shader_parameter("crinkle", load(CRINKLE))
			m.set_shader_parameter("creased", true)
		m.set_shader_parameter("half_span", 1.5 * half_span)
		m.set_shader_parameter("mouth_y", 1.0 - 2.0 * STRIP)
		m.set_shader_parameter("inside", Vector3(inside.r, inside.g, inside.b))
		mi.material_override = m
		_mats.append(m)
		if top:
			_strip = mi
	_lamp = OmniLight3D.new()   # (what's inside, lighting the strip as it lifts)
	_lamp.light_color = inside
	_lamp.light_energy = 0.0
	_lamp.omni_range = 1.6
	_lamp.position = Vector3(0, 1.0 - 2.0 * STRIP, 0.25)
	_pivot.add_child(_lamp)
	var s := Sprite2D.new()
	s.texture = _view.get_texture()
	s.scale = Vector2.ONE * px / res
	add_child(s)


func _set_all(key: String, v: Variant) -> void:
	for m in _mats:
		m.set_shader_parameter(key, v)


## Leaning toward the mouse: degrees, the way pack_opening.gd gives them to its cards.
func lean(deg: Vector2) -> void:
	_pivot.rotation_degrees = Vector3(-deg.y * 1.3 + turn.y, -deg.x * 1.8 + turn.x, spin)


## It comes in spinning, and settles facing you.
func spin_in(secs: float) -> void:
	var t := create_tween()
	t.tween_method(func(d: float):
		turn.x = d
		lean(Vector2.ZERO), -400.0, 0.0, secs).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)


func tear(v: float, dir: float) -> void:
	_set_all("dir", dir)
	_set_all("tear", v)
	_set_all("light", 0.2 + 1.3 * v)
	_lamp.light_energy = 2.5 * v
	_lamp.position.x = dir * 0.54 * (v * 2.0 - 1.0)
	_pivot.rotation_degrees = Vector3(-7.0 * v + turn.y, dir * 9.0 * (0.5 - v), spin)


## Torn right off: the strip tumbles away.
func fling(dir: float) -> void:
	var t := create_tween().set_parallel()
	t.tween_property(_strip, "position", Vector3(dir * 1.5, 1.1, 1.2), 0.8).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_property(_strip, "rotation", Vector3(1.6, dir * 1.1, dir * -1.4), 0.8)
	t.chain().tween_property(_strip, "visible", false, 0.0)


## The light inside swells (0 to 1) before it bursts.
func swell(v: float) -> void:
	_set_all("light", 1.5 + 2.0 * v)
	_lamp.light_energy = 2.5 + 3.0 * v
	_pivot.rotation = Vector3(randf_range(-0.05, 0.05), randf_range(-0.09, 0.09), randf_range(-0.03, 0.03)) * v


## Empty: it crumples and drops.
func drop(dir: float) -> void:
	var t := create_tween().set_parallel()
	t.tween_method(func(v: float): _set_all("crush", v), 0.0, 1.0, 0.45)
	t.tween_property(_pivot, "position", Vector3(0, -1.3, -0.6), 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_property(_pivot, "rotation", Vector3(-1.1, 0.5 * dir, 0.4 * dir), 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
