extends Node
## The loose things of a match's arena: chips, cans, skulls ... four on each side of the board. Pick one up, fling it across
## the table: it bounces, clatters, rolls, and a moment later it's back where it lay. The other player sees it too: what's yours
## lies on the far side for them, and what you do they see from across the table. Only for show: nothing here touches the match.
## data/loose.json: which lie where, and how each one flies. Models: tools/blender/make_loose.py.
##
## Where things are is said in board places (Vector3: across from the board's middle, along it (yours +, theirs -), and how
## high, metres): turned about the middle, the same place seen from the other side. place() and spot() go to the screen and back.
## They're drawn in two pictures: lying where they belong (in the 3D arena's own world, or one of their own), and picked up or
## thrown, over the arena. Both are under the cards, always: a card is never covered by one, and a click on a card is the card's.
## (No class_name: a patch can't add one. Use preload.)

signal said(data: Dictionary)      # something for the other player to see: {do: hold | throw, i, p, v}
signal landed(at: Vector2, power: float, thing: String)      # one came down here on the screen

const Self := preload("res://scripts/duel/arena_loose.gd")
const Arena := preload("res://scripts/duel/arena_3d.gd")
const Props := preload("res://scripts/duel/arena_props.gd")
const Holiday := preload("res://scripts/holiday.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const Fx := preload("res://scripts/ui/model_fx.gd")
const DATA := "res://data/loose.json"
const MODEL := "res://assets/models/loose_%s.glb"
const FRAME := Vector2(1920, 1080)
const EACH := 4                    # this many on each side: 0-3 yours, 4-7 the other player's
const MID := Vector2(1080, 424)    # the board's middle on the screen
const DEEP := 553.0                # from there to the edge of the table, either way ...
const NEAR := 636.0                # ... which is this far down the screen on your side
const FAR := 404.0                 # ... and this far up it on theirs
const WALLS := Vector2(570, 520)   # nothing goes farther than this
const HOMES := [Vector2(1318, 862), Vector2(880, 864), Vector2(1470, 868), Vector2(728, 868)]      # where yours lie (on the screen) ...
const THEIRS := [Vector2(530, 74), Vector2(446, 150), Vector2(560, 172), Vector2(450, 392)]        # ... and theirs
const AWAY := [Vector2(1010, -90), Vector2(1190, -90), Vector2(830, -90), Vector2(1370, -90)]     # (off the edge: no room there)
const UNDER := 2                   # the layer they're drawn on lying still (stage_3d.gd PROPS) ...
const OVER := 128                  # ... and in the air, over all the arena (still under the cards)
const STEP := 1.0 / 120.0
const GRAVITY := 14.0
const HELD_AT := 1.15              # how high they're carried
const FASTEST := 2600.0
const TELL_MS := 100               # the other player hears where it's carried this often
const LET_GO := 3.0                # one they carry falls when nothing's been heard of it this long
const LIES := 2.4                  # how long one stays where it fell

var quiet := false                 # nothing of theirs moves (they're muted)
var answers := false               # the other player's a CPU: it throws one back now and then
var _arena: TextureRect            # the 3D arena, when there's one
var _world: SubViewport            # what lies still is drawn here
var _lying: Sprite2D               # (and shown here, without a 3D arena)
var _view: SubViewport             # what's in the air is drawn here
var _air: Sprite2D
var _cam: Camera3D
var _id := ""
var _names: Array = []
var _light := {}
var _things: Array = []            # {name, about, node, ink, shadow, shade, box, state: home|held|fly|lies|back, p, v, spin, still, mine, target, heard, from}
var _held := -1                    # the one in your hand
var _over := -1                    # the one under the pointer
var _trail: Array = []             # the pointer lately: [when, where]
var _told := 0
var _left := 0.0                   # of a step
var _busy := false
var _bursting := 0                 # what's gone to pieces, still in the air
var _pointing := false
var _next_answer := 0
var _see := Transform3D()          # the board's camera, as it stands when nothing leans it
var _half := 0.0


## Those of an arena, or null when it has none to show (no models, no screen, arena effects off).
static func make(id: String, light: Dictionary, arena: TextureRect) -> Node:
	if DisplayServer.get_name() == "headless" or Game.arena_level() < 0.3:
		return null
	var all: Dictionary = about()
	var names: Array = Holiday.loose(id, all.get("arenas", {}).get(id, []))   # (snowballs in winter)
	if names.size() < EACH or names.any(func(n): return not all.things.has(n) or not ResourceLoader.exists(MODEL % n)):
		return null
	var l := Self.new()
	l._id = id
	l._names = names.slice(0, EACH)
	l._light = light
	l._arena = arena
	return l


static var _about := {}
static func about() -> Dictionary:
	if _about.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_about = d if d is Dictionary else {"arenas": {}, "open": [], "things": {}}
	return _about


func _ready() -> void:
	_aim()
	for n in _names:
		if not ResourceLoader.has_cached(MODEL % n):
			ResourceLoader.load_threaded_request(MODEL % n)
	# (once they're loaded, and the arena they lie in is up)
	while _names.any(func(n): return ResourceLoader.load_threaded_get_status(MODEL % n) == ResourceLoader.THREAD_LOAD_IN_PROGRESS) \
			or (_arena and not _arena.touch):
		await get_tree().process_frame
		if not is_inside_tree():
			return
	if not _arena:
		_own_world()
	else:
		_world = _arena._view
		_arena._cam.cull_mask &= ~OVER
		_arena._rim.light_cull_mask |= OVER
		_arena._rim.layers |= OVER
	_in_the_air()
	for side in 2:
		for k in EACH:
			_put(str(_names[k]), side == 0, k)
			await get_tree().process_frame
			if not is_inside_tree():
				return
	_draw_lying()


func _exit_tree() -> void:
	_point(false)


# ── The two pictures ─────────────────────────────────────────────────────────

## Without a 3D arena: a world with only them in it, lit like the arena's picture, drawn again when one of them moves.
func _own_world() -> void:
	_world = SubViewport.new()
	_world.own_world_3d = true
	_world.transparent_bg = true
	_world.mesh_lod_threshold = 0.0
	_world.msaa_3d = Viewport.MSAA_4X
	_world.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_world)
	var cam := _camera(UNDER)
	_world.add_child(cam)
	var tint := Color(str(_light.get("color", "#9fb8ff")))
	var from: Array = _light.get("from", [-0.5, -1]) if _light.get("from") is Array else [-0.5, -1]
	for l in [[Vector3(float(from[0]) * 3.0, 3.6, float(from[1]) * 1.5), tint.lightened(0.35), 1.15], [Vector3(1.5, 3.0, 4.0), Color(1.0, 0.95, 0.9), 0.45]]:
		Fx.lamp(_world, l[0], l[1], l[2] * _snowlit(), false).layers = UNDER | OVER   # (a camera only sees by lamps on its own layers)
	var we := WorldEnvironment.new()
	we.environment = _room(tint)
	_world.add_child(we)
	_lying = _sheet(_world)
	_lying.name = "Lying"


func _in_the_air() -> void:
	_view = SubViewport.new()
	_view.world_3d = _world.find_world_3d()
	_view.transparent_bg = true
	_view.mesh_lod_threshold = 0.0
	_view.msaa_3d = Viewport.MSAA_2X if Game.mobile() else Viewport.MSAA_4X
	_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_view)
	_cam = _camera(OVER)
	_cam.environment = _room(Color(str(_light.get("color", "#9fb8ff"))))
	_view.add_child(_cam)
	_air = _sheet(_view)
	_air.name = "InTheAir"
	_air.visible = false


## The picture of what lies still, and of what's in the air over it: duel.gd puts them there, under the cards.
func sheets() -> Array:
	while not _air:
		await get_tree().process_frame
		if not is_inside_tree():
			return [null, null]
	return [_lying, _air]


func _sheet(view: SubViewport) -> Sprite2D:
	var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
	var size := FRAME + m * 2.0
	view.size = Vector2i(size * 0.7) if Game.mobile() else Vector2i(size * minf(1.4, Game.sharp_size(size, 1.0).y / size.y))
	var r := Sprite2D.new()
	r.centered = false
	r.position = -m
	r.scale = size / Vector2(view.size)
	r.texture = view.get_texture()
	return r


func _camera(layer: int) -> Camera3D:
	var c := Camera3D.new()
	var m: Vector2 = Game.wide.margin if Game.wide else Vector2.ZERO
	c.fov = rad_to_deg(atan(_half * (FRAME.y + m.y * 2.0) / FRAME.y)) * 2.0
	c.transform = _see
	c.cull_mask = layer
	c.near = 0.05
	c.far = 60.0
	return c


## A picture with snow lying in it is light from below too: a snowball there isn't a grey stone.
func _snowlit() -> float:
	return 1.6 if not _arena and "snowball" in _names else 1.0


func _room(tint: Color) -> Environment:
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
	env.ambient_light_energy = 0.55 * _snowlit()
	return env


## What lies still has changed: its picture's drawn again (the 3D arena does so by itself, unless it's had to stop).
func _draw_lying() -> void:
	if _lying or _arena._eased >= 5:
		_world.render_target_update_mode = SubViewport.UPDATE_ONCE


# ── The things ───────────────────────────────────────────────────────────────

func _put(what: String, mine: bool, k: int) -> void:
	var a: Dictionary = about().things[what]
	var node := Node3D.new()
	var model: Node3D = (load(MODEL % what) as PackedScene).instantiate()
	model.scale = Vector3.ONE * float(a.size)
	node.add_child(model)
	Fx.light(model)
	var ink := StandardMaterial3D.new()        # (a line round it, like the cards' drawings)
	ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ink.albedo_color = Color(0.02, 0.015, 0.03)
	ink.cull_mode = BaseMaterial3D.CULL_FRONT
	ink.grow = true
	ink.grow_amount = 0.016 / float(a.size)
	ink.disable_fog = true
	var box := AABB()
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		mi.lod_bias = 100.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var b := _inside(model, mi) * mi.get_aabb()
		box = b if box.size == Vector3.ZERO else box.merge(b)
		for s in mi.mesh.get_surface_count():
			var was := mi.get_active_material(s)
			if was:
				var m := was.duplicate() as Material
				m.next_pass = ink
				mi.set_surface_override_material(s, m)
	var shadow := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.orientation = PlaneMesh.FACE_Y
	q.size = Vector2(1.5, 1.3) * maxf(box.size.x, box.size.z) * float(a.size)
	shadow.mesh = q
	var shade := StandardMaterial3D.new()
	shade.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shade.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	shade.albedo_texture = _dark()
	shade.disable_fog = true
	shadow.material_override = shade
	shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_world.add_child(shadow)
	_world.add_child(node)
	var t := {"name": what, "about": a, "node": node, "ink": ink, "shadow": shadow, "shade": shade, "mine": mine,
		"box": AABB(box.position * float(a.size), box.size * float(a.size)), "state": "home", "p": Vector3.ZERO, "v": Vector3.ZERO,
		"spin": Vector3.ZERO, "still": 0.0, "target": Vector3.ZERO, "heard": 0.0, "from": Vector3.ZERO, "hop": 0.0}
	t.home = _flat_place(_home(mine, k))
	_things.append(t)
	node.basis = _lay(t, Basis(Vector3.UP, 0.6 + 1.7 * k + (2.0 if not mine else 0.0)))
	t.p = t.home
	_show(t, UNDER)
	_set_down(t)


static var _soft: Texture2D
static func _dark() -> Texture2D:
	if not _soft:
		_soft = Props._dark()
	return _soft


## Where they lie on the screen.
func _home(mine: bool, k: int) -> Vector2:
	return HOMES[k] if mine else THEIRS[k] if about().open.has(_id) else AWAY[k]


func _inside(of: Node3D, n: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	while n != of:
		t = n.transform * t
		n = n.get_parent()
	return t


func _show(t: Dictionary, layer: int) -> void:
	for mi: MeshInstance3D in t.node.find_children("*", "MeshInstance3D", true, false):
		mi.layers = layer
	t.shadow.layers = layer


## How far its middle is off the ground, turned as it is.
func _tall(t: Dictionary) -> float:
	var h: Vector3 = t.box.size / 2.0
	var b: Basis = t.node.basis
	if t.about.shape == "ball":
		return minf(h.x, minf(h.y, h.z))
	if t.about.shape == "long":                # (round, about its length)
		return absf(b.x.y) * h.x + sqrt(maxf(0.0, 1.0 - b.x.y * b.x.y)) * minf(h.y, h.z)
	return absf(b.x.y) * h.x + absf(b.y.y) * h.y + absf(b.z.y) * h.z


## The way it comes to rest, nearest to how it's turned now.
func _lay(t: Dictionary, b: Basis) -> Basis:
	b = b.orthonormalized()
	var axis := b.y
	var to := Vector3.UP
	match t.about.shape:
		"ball":
			return b
		"flat":
			to = Vector3.UP if b.y.y >= 0.0 else Vector3.DOWN
		"long":
			axis = b.x
			to = Vector3(b.x.x, 0, b.x.z)
			to = to.normalized() if to.length() > 0.05 else Vector3.RIGHT
		"cube":
			for a in [b.x, b.y, b.z]:
				if absf(a.y) > absf(axis.y):
					axis = a
			to = Vector3.UP * signf(axis.y)
	var way := axis.cross(to)
	if way.length() < 0.0001:
		return b if axis.dot(to) > 0.0 else (Basis(b.x, PI) * b).orthonormalized()
	return (Basis(way.normalized(), axis.angle_to(to)) * b).orthonormalized()


## Its model and shadow where it is.
func _set_down(t: Dictionary) -> void:
	var g := _ground(_to_screen(t.p))
	var up: float = t.p.z
	t.node.position = g + Vector3(0, up + _tall(t), 0)
	t.shadow.position = g + Vector3(0.05 + 0.10 * up, 0.03, 0.04 + 0.05 * up)
	t.shadow.scale = Vector3.ONE * (1.0 + 0.35 * up)
	t.shade.albedo_color = Color(0, 0, 0, 0.72 / (1.0 + 1.1 * up))


# ── Places ───────────────────────────────────────────────────────────────────

## The board's camera (arena_3d.gd's, the flat pictures are taken from there too).
func _aim() -> void:
	var look := Vector3(Arena.LOOK[0], Arena.LOOK[1], Arena.LOOK[2])
	var eye := Vector3(Arena.EYE[0], Arena.EYE[1], Arena.EYE[2])
	_half = tan(deg_to_rad(Arena.FOV) * 0.5)
	_see = Transform3D(Basis.IDENTITY, eye).looking_at(look)
	_see.origin -= _see.basis.x * eye.distance_to(look) * _half * Arena.ASIDE


## The ground at a spot of the screen, h metres up.
func _ground(at: Vector2, h := 0.0) -> Vector3:
	var d := _see.basis * Vector3((at.x - FRAME.x / 2.0) / (FRAME.y / 2.0) * _half, (FRAME.y / 2.0 - at.y) / (FRAME.y / 2.0) * _half, -1.0)
	return _see.origin + d * ((h - _see.origin.y) / minf(d.y, -0.05))


func _spot(where: Vector3) -> Vector2:
	var q := _see.affine_inverse() * where
	return FRAME / 2.0 + Vector2(q.x, -q.y) / (maxf(0.1, -q.z) * _half) * FRAME.y / 2.0


## A board place (its ground) on the screen, and a spot of the screen's place on the board.
func _to_screen(p: Vector3) -> Vector2:
	return MID + Vector2(p.x, p.y / DEEP * (NEAR if p.y > 0.0 else FAR))


func _flat_place(at: Vector2) -> Vector3:
	var d := at - MID
	return Vector3(d.x, d.y * DEEP / (NEAR if d.y > 0.0 else FAR), 0.0)


## Where on the board something carried h up is, that's seen at this spot of the screen.
func _carried(at: Vector2, h: float) -> Vector3:
	var g := _ground(at, h)
	var p := _flat_place(_spot(Vector3(g.x, 0.0, g.z)))
	return Vector3(clampf(p.x, -WALLS.x - 60.0, WALLS.x + 60.0), clampf(p.y, -WALLS.y, WALLS.y + 30.0), h)


# ── Your hand ────────────────────────────────────────────────────────────────

## The one you could pick up here, or -1.
func _find(at: Vector2) -> int:
	var best := 1.0
	var out := -1
	for i in _things.size():
		var t: Dictionary = _things[i]
		if t.state in ["held", "back"] or not t.node.visible:
			continue
		var r := maxf(t.box.size.x, t.box.size.z) * 0.5 * 135.0
		var d := at.distance_to(_spot(t.node.position)) / maxf(r * 1.15, 62.0 if Game.mobile() else 34.0)
		if d < best:
			best = d
			out = i
	return out


## The pointer's here (free: no card or panel there). True when it's on one of them.
func over(at: Vector2, free: bool) -> bool:
	if _held >= 0:
		return true
	var i := _find(at) if free else -1
	if i != _over:
		for k in [_over, i]:
			if k >= 0:
				_things[k].ink.albedo_color = Color(1.0, 0.86, 0.45) if k == i else Color(0.02, 0.015, 0.03)
				_things[k].ink.grow_amount = (0.030 if k == i else 0.016) / float(_things[k].about.size)
		_over = i
		_draw_lying()
	if i < 0:
		_point(false)
	return i >= 0


## The pointer's a hand while it's on one (after arena_touch.gd's had its say).
func point() -> void:
	_pointing = false
	_point(true)


func _point(on: bool) -> void:
	if on != _pointing:
		_pointing = on
		Input.set_default_cursor_shape(Input.CURSOR_POINTING_HAND if on else Input.CURSOR_ARROW)


## Pick up what's here. True when there was something.
func grab(at: Vector2) -> bool:
	var i := _find(at)
	if i < 0 or _held >= 0:
		return false
	_held = i
	_trail = [[Time.get_ticks_msec(), at]]
	var t: Dictionary = _things[i]
	_lift(t)
	t.target = _carried(at, HELD_AT)
	Sfx.play_at("draw", at, self, -10.0, 1.5)
	Game.buzz(18, 0.3)
	_tell(true)
	return true


func holding() -> bool:
	return _held >= 0


func _input(e: InputEvent) -> void:
	if _held < 0:
		return
	if e is InputEventMouseMotion:
		var at := Game.pad.pointer(_air)
		if not e.button_mask & MOUSE_BUTTON_MASK_LEFT:      # (let go of where the game couldn't see it)
			_let_go(at)
			return
		_trail.append([Time.get_ticks_msec(), at])
		if _trail.size() > 24:
			_trail.pop_front()
		_things[_held].target = _carried(at, HELD_AT)
		get_viewport().set_input_as_handled()
	elif e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and not e.pressed:
		_let_go(Game.pad.pointer(_air))
		get_viewport().set_input_as_handled()


## Out of your hand, as fast as it was going.
func _let_go(at: Vector2) -> void:
	var t: Dictionary = _things[_held]
	var now := Time.get_ticks_msec()
	_trail.append([now, at])
	var first: Array = _trail[0]
	var from: Array = _trail[-1]
	for s in _trail:
		if now - int(s[0]) <= 90:
			from = s
			break
	var secs := maxf(0.016, (now - int(from[0])) / 1000.0)
	var a := _flat_place(from[1])
	var b := _flat_place(at)
	var v := Vector2(b.x - a.x, b.y - a.y) / secs if secs > 0.02 else Vector2.ZERO
	v = v.limit_length(FASTEST)
	if at.distance_to(first[1]) < 14.0 and now - int(first[0]) < 260:      # (only a click: it's flipped in the air)
		t.v = Vector3(randf_range(-60, 60), randf_range(-60, 60), 4.6)
	else:
		t.v = Vector3(v.x, v.y, clampf(0.4 + v.length() * 0.0021, 0.0, 4.6) if v.length() > 90.0 else 0.0)
	t.p = Vector3(clampf(t.p.x, -WALLS.x, WALLS.x), clampf(t.p.y, -WALLS.y, WALLS.y), t.p.z)
	var i := _held
	_held = -1
	_point(false)
	# (rounded: both players work the rest of its way out from the same numbers)
	t.p = _rounded(t.p)
	t.v = _rounded(t.v)
	_fling(t)
	said.emit({"do": "throw", "i": i, "p": [t.p.x, t.p.y, t.p.z], "v": [t.v.x, t.v.y, t.v.z]})
	if t.v.length() > 300.0:
		Sfx.play_at("draw", at, self, -6.0, 0.8)
		if answers and now > _next_answer and randf() < 0.35:
			_next_answer = now + 20000
			_answer()


func _rounded(v: Vector3) -> Vector3:
	return Vector3(roundf(v.x), roundf(v.y), snappedf(v.z, 0.01))


func _tell(first := false) -> void:
	var now := Time.get_ticks_msec()
	if not first and now - _told < TELL_MS:
		return
	_told = now
	var p := _rounded(_things[_held].target)
	said.emit({"do": "hold", "i": _held, "p": [p.x, p.y, p.z]})


# ── The other player's ───────────────────────────────────────────────────────

## What they did ({do, i, p, v}, as their game says it): seen from this side.
func seen(d: Dictionary) -> void:
	var i := int(d.get("i", -1))
	if quiet or i < 0 or i >= _things.size() or _things.size() < EACH * 2:
		return
	i = (i + EACH) % (EACH * 2)
	var t: Dictionary = _things[i]
	var p = _vec(d.get("p"))
	if i == _held or p == null:            # (you've got it: it stays in your hand)
		return
	p = Vector3(clampf(-p.x, -WALLS.x - 60.0, WALLS.x + 60.0), clampf(-p.y, -WALLS.y - 30.0, WALLS.y + 30.0), clampf(p.z, 0.0, 3.0))
	match str(d.get("do", "")):
		"hold":
			if t.state != "held":
				_lift(t)
			t.target = p
			t.heard = 0.0
		"throw":
			var v = _vec(d.get("v"))
			if v == null:
				return
			if t.state != "held":
				_lift(t)
			t.p = p
			var flat := Vector2(-v.x, -v.y).limit_length(FASTEST)
			t.v = Vector3(flat.x, flat.y, clampf(v.z, -5.0, 5.0))
			_fling(t)


static func _vec(a) -> Variant:
	if not a is Array or a.size() != 3:
		return null
	for x in a:
		if not (x is float or x is int) or not is_finite(x):
			return null
	return Vector3(a[0], a[1], a[2])


## They're gone, or muted: what they hold falls.
func dropped() -> void:
	for i in _things.size():
		if i != _held and _things[i].state == "held":
			_things[i].v = Vector3.ZERO
			_fling(_things[i])


## A CPU that's had something thrown at it, and throws something back.
func _answer() -> void:
	await get_tree().create_timer(randf_range(1.0, 2.2)).timeout
	var i := EACH + randi() % EACH
	if not is_inside_tree() or quiet or _things.size() < EACH * 2 or _things[i].state != "home":
		return
	var t: Dictionary = _things[i]
	_lift(t)
	for s in 9:
		var k := s / 8.0
		t.target = Vector3(lerpf(t.home.x, randf_range(-160, 160), k * 0.5), lerpf(t.home.y, -420.0, k), HELD_AT)
		t.heard = 0.0
		await get_tree().create_timer(0.07).timeout
		if not is_inside_tree() or t.state != "held" or i == _held:
			return
	var to := Vector2(randf_range(-420, 420), randf_range(60, 380))
	var way := to - Vector2(t.p.x, t.p.y)
	t.v = Vector3(way.x, way.y, 3.2) * Vector3(1.5, 1.5, 1.0)
	_fling(t)


# ── Flying ───────────────────────────────────────────────────────────────────

func _lift(t: Dictionary) -> void:
	t.state = "held"
	t.v = Vector3.ZERO
	t.target = t.p + Vector3(0, 0, HELD_AT)
	t.heard = 0.0
	t.spin = Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * 1.5
	_show(t, OVER)
	_draw_lying()
	_wake()


func _fling(t: Dictionary) -> void:
	t.state = "fly"
	t.still = 0.0
	t.hop = 0.0
	var way := Vector3(t.v.x, 0, t.v.y)
	var fast := way.length()
	# (it turns over the way it's going, and a little any way)
	t.spin = (Vector3.UP.cross(way.normalized()) if fast > 1.0 else Vector3.RIGHT) * (4.0 + fast * 0.008) + Vector3(randf_range(-2, 2), randf_range(-3, 3), randf_range(-2, 2))
	if t.about.shape == "flat" and fast > 700.0:      # (a flat thing thrown hard spins like a disc)
		t.spin = Vector3(randf_range(-1, 1), 16.0, randf_range(-1, 1))
	_wake()


func _wake() -> void:
	_busy = true
	_air.visible = true
	_view.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE


func _process(delta: float) -> void:
	if not _busy:
		return
	delta = minf(delta, 0.05)
	if _arena:                               # (the arena's camera leans with the mouse: this one goes with it)
		_cam.global_transform = _arena._cam.global_transform
		_cam.fov = _arena._cam.fov
		_cam.h_offset = _arena._cam.h_offset
	if _held >= 0:
		_tell()
	_left += delta
	var steps := 0
	while _left >= STEP and steps < 8:
		_left -= STEP
		steps += 1
		for t in _things:
			if t.state == "fly":
				_step(t)
	var idle := true
	for i in _things.size():
		var t: Dictionary = _things[i]
		if t.state == "home":
			continue
		idle = false
		match t.state:
			"held":
				if i != _held:
					t.heard += delta
					if t.heard > LET_GO:
						t.v = Vector3.ZERO
						_fling(t)
						continue
				var was: Vector3 = t.p
				t.p = t.p.lerp(t.target, 1.0 - exp(-(26.0 if i == _held else 12.0) * delta))
				var go: Vector3 = (t.p - was) / maxf(delta, 0.001)
				var lean := Vector3(go.y, 0, -go.x) * 0.012          # (it swings behind the hand)
				t.spin = t.spin.lerp(lean + Vector3(0, 0.8, 0), 1.0 - exp(-6.0 * delta))
				_turn(t, delta)
			"fly":
				_turn(t, delta)
				if t.p.z <= 0.02:
					var way := Vector3(t.v.x, 0, t.v.y) / 125.0
					if t.about.shape in ["ball", "long"] and way.length() > 0.05:      # (it rolls the way it goes)
						var axis := Vector3.UP.cross(way.normalized())
						if t.about.shape == "long":
							axis = t.node.basis.x * signf(t.node.basis.x.dot(axis) + 0.001)
						t.spin = axis * way.length() / maxf(0.08, _tall(t))
					else:
						t.spin = t.spin * exp(-5.0 * delta)
					t.node.basis = t.node.basis.orthonormalized().slerp(_lay(t, t.node.basis), 1.0 - exp(-13.0 * delta)).orthonormalized()
			"lies":
				t.node.basis = t.node.basis.orthonormalized().slerp(_lay(t, t.node.basis), 1.0 - exp(-16.0 * delta)).orthonormalized()
				t.still += delta
				if t.still > LIES:
					_go_home(t)
			"back":
				t.hop = minf(1.0, t.hop + delta / 0.55)
				var k: float = t.hop * t.hop * (3.0 - 2.0 * t.hop)
				t.p = (t.from as Vector3).lerp(t.home, k) + Vector3(0, 0, sin(PI * k) * 0.8)
				if t.hop >= 1.0:
					t.p = t.home
					t.state = "home"
					_show(t, UNDER)
					_set_down(t)
					_draw_lying()
					continue
		_set_down(t)
	if idle and _bursting <= 0:                                  # (all back: the picture of the air goes, and nothing's drawn)
		_busy = false
		_air.visible = false
		_view.render_target_update_mode = SubViewport.UPDATE_DISABLED


func _turn(t: Dictionary, delta: float) -> void:
	var fast: float = t.spin.length()
	if fast > 0.01:
		t.node.basis = (Basis(t.spin / fast, fast * delta) * t.node.basis).orthonormalized()


## A hundred-and-twentieth of a second of its way: the same numbers on both players' screens.
func _step(t: Dictionary) -> void:
	var a: Dictionary = t.about
	t.v.z -= GRAVITY * STEP
	t.p += t.v * STEP
	for k in 2:                              # (the edge of the table)
		var wall: float = WALLS[k]
		if absf(t.p[k]) > wall:
			t.p[k] = wall * signf(t.p[k])
			t.v[k] *= -0.45
	if t.p.z > 0.0:
		t.v.x *= 0.9985
		t.v.y *= 0.9985
		return
	t.p.z = 0.0
	if t.v.z < -1.0:                         # it lands
		var hard: float = -t.v.z
		_thud(t, hard)
		if t.state != "fly":
			return
		t.v = Vector3(t.v.x * 0.72, t.v.y * 0.72, hard * float(a.bounce))
		if t.v.z < 0.7:
			t.v.z = 0.0
		return
	t.v.z = 0.0
	var fast := Vector2(t.v.x, t.v.y).length()
	var slow: float = (lerpf(1500.0, 260.0, a.slide) + fast * lerpf(5.0, 0.7, a.slide)) * STEP
	if fast <= slow:
		t.v = Vector3.ZERO
		t.state = "lies"
		t.still = 0.0
		return
	t.v *= (fast - slow) / fast


func _thud(t: Dictionary, hard: float) -> void:
	var at := _to_screen(t.p)
	var a: Dictionary = t.about
	var power := clampf(hard / 7.0, 0.1, 1.0)
	if a.has("bursts") and hard > 4.6:
		_burst(t, a.bursts)
		Sfx.play_at(a.bursts.sound[0], at, self, float(a.bursts.sound[2]), float(a.bursts.sound[1]) * randf_range(0.93, 1.07))
	else:
		Sfx.play_at(a.sound[0], at, self, float(a.sound[2]) - 14.0 * (1.0 - power), float(a.sound[1]) * randf_range(0.93, 1.07))
		if a.shape in ["flat", "cube"]:      # (it lands on an edge and turns over)
			t.spin = Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * (3.0 + 2.2 * hard)
	landed.emit(at, power * (0.35 + float(a.heavy)), t.name)


## To pieces; there's another where it lay.
func _burst(t: Dictionary, b: Dictionary) -> void:
	_bits(t.node.position, b.cols, float(b.size), int(b.n), 1.0)
	t.state = "home"
	t.p = t.home
	t.v = Vector3.ZERO
	t.node.basis = _lay(t, t.node.basis)
	_show(t, UNDER)
	_set_down(t)
	_draw_lying()
	t.node.visible = false                   # (it's there again after a moment)
	t.shadow.visible = false
	get_tree().create_timer(1.6).timeout.connect(func():
		if is_instance_valid(t.node):
			t.node.visible = true
			t.shadow.visible = true
			_draw_lying())


func _bits(where: Vector3, cols: Array, big: float, n: int, k: float) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 1.0
	p.amount = maxi(4, n / (2 if Game.battery_saver() else 1))
	p.lifetime = 0.9
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.15
	p.direction = Vector3.UP
	p.spread = 75.0
	p.initial_velocity_min = 1.2 * k
	p.initial_velocity_max = 4.2 * k
	p.gravity = Vector3(0, -11, 0)
	p.angle_max = 360.0
	p.scale_amount_min = 0.4
	p.scale_amount_max = 1.2
	var small := Curve.new()
	small.add_point(Vector2(0, 1))
	small.add_point(Vector2(0.6, 0.9))
	small.add_point(Vector2(1, 0))
	p.scale_amount_curve = small
	var own := Gradient.new()
	own.offsets = PackedFloat32Array(range(cols.size()).map(func(i): return float(i) / maxf(1.0, cols.size() - 1)))
	own.colors = PackedColorArray(cols.map(func(c): return Color(c)))
	p.color_initial_ramp = own
	var bit := PrismMesh.new()
	bit.size = Vector3(1.0, 0.8, 0.35) * big
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	bit.material = m
	p.mesh = bit
	p.particle_flag_rotate_y = true
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.layers = OVER
	p.position = where
	_world.add_child(p)
	p.emitting = true
	_bursting += 1
	_wake()
	get_tree().create_timer(1.1).timeout.connect(func():
		_bursting -= 1
		if is_instance_valid(p):
			p.queue_free())


func _go_home(t: Dictionary) -> void:
	t.state = "back"
	t.from = t.p
	t.hop = 0.0
