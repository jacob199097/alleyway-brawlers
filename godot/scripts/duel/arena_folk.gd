extends Node
## Who's in an arena while a match is on: a crowd that shifts about and gets on its feet at a big blow, somebody cooking, drumming or
## playing the decks, a car going by, and its lights and steam. Everybody was filmed where they are, from where the arena's own camera
## stands (tools/blender/clips.py ARENAS, by render_arena.py), and cut out: here each is a picture standing in the arena as far off as they
## were. data/clips.json says where every frame of theirs is on the sheet (assets/film/<arena>_p.webp), its kinds:
##   reel    somebody watching: the first `calm` frames back and forth, the rest from there to the top of a cheer
##   round   somebody at work: round and round
##   walk    somebody walking through, every so often (`fars`: how far off they are, frame by frame)
##   drive   something going by: `ride` is how far along each frame is; the arena's own shapes hide it
## `on` 1: it's on the second sheet (_q.webp: the nearer half of them, when one sheet isn't enough).
## _pn.webp and _qn.webp say which way every bit of them faces: a blow, a siren, a passing car lights them from its own side.
## The set's Live_* say what else there is (make_sets.py live, steam): siren, swap, blink, flick, steam.
## Only for show. (No class_name: a patch can't add one. Use preload.)

const Watchers := preload("res://scripts/ui/watchers.gd")
const ClipList := preload("res://scripts/ui/clip_list.gd")
const FOLK := preload("res://shaders/folk3d.gdshader")
const GLOW := preload("res://shaders/lamp_glow3d.gdshader")
const STEAM := preload("res://shaders/steam3d.gdshader")
const LIGHTS := 4                    # of theirs that light the place up at once (film3d.gdshader has room for these and four blows)
const CHEST := 1.15                  # where somebody's middle is, for a click

var lights: Array = []               # what they light now: [where, colour, how bright] (arena_3d.gd _burn_down)
var mood := 0.0                      # 0 to 1: how hot the match is (they get up by themselves more often)
var _arena
var _fps := 12.0
var _who: Array = []                 # the clips, as dictionaries: how far each has got
var _glows: MultiMesh
var _live: Array = []                # [kind, where, colour, how big, n, its own number]
var _film := Vector2.ONE
var _eye := Vector3.ZERO
var _view := Basis.IDENTITY
var _wide := Vector2.ONE             # half of what the film shows, a metre off
var _t := 0.0
var _next := 3.0                     # when somebody gets carried away by themselves
var _road := 0.0                     # when the road's clear again
var _r := RandomNumberGenerator.new()


## Everybody in it, or nobody (null) if there's nothing that moves there. table: how it's seen (data/stage.json), sheet: where their pictures are.
static func make(arena, table: Dictionary, sheet: String) -> Node:
	var f := (load("res://scripts/duel/arena_folk.gd") as GDScript).new() as Node
	f._arena = arena
	f._r.randomize()
	f._look(table)
	var clips := ClipList.of(arena._reel)
	if not clips.is_empty() and ResourceLoader.exists(sheet):
		f._gather(clips, [sheet, sheet.replace("_p.webp", "_q.webp")])
	f._light_up()
	if f._who.is_empty() and f._live.is_empty():
		f.free()
		return null
	return f


## Where the film was shot from (arena_3d.gd _seen: the same).
func _look(table: Dictionary) -> void:
	var e: Array = table.get("eye", _arena.EYE)
	var l: Array = table.get("look", _arena.LOOK)
	var look := Vector3(l[0], l[1], l[2])
	_eye = Vector3(e[0], e[1], e[2])
	var half := tan(deg_to_rad(float(table.get("fov", _arena.FOV))) * 0.5)
	_view = Transform3D(Basis.IDENTITY, _eye).looking_at(look).basis
	_eye -= _view.x * _eye.distance_to(look) * half * float(table.get("aside", _arena.ASIDE))
	_wide = Vector2(half * _arena.OVER * float(table.get("shape", _arena.SHAPE)), half * _arena.OVER)


func _gather(clips: Dictionary, sheets: Array) -> void:
	_fps = float(clips.get("fps", 12))
	_film = Vector2(clips.of[0], clips.of[1])
	var pics: Array = []                            # their two sheets; null for one that isn't there, or is another version's
	for i in 2:
		var pic = load(sheets[i]) if ResourceLoader.exists(sheets[i]) else null
		pics.append(pic if ClipList.fits(pic, clips.get(["sheet", "sheet2"][i])) else null)
	var kinds := {}                                 # [which sheet, is it hidden by what's nearer] -> how many
	for c in clips.clips:
		var drives: bool = c.kind == "drive"
		var on := int(c.get("on", 0))
		if pics[on] == null:
			continue
		var kind := [on, drives]
		var n := int(kinds.get(kind, 0))
		kinds[kind] = n + 1
		var w := Watchers.fresh(c.frames, int(c.get("calm", 0)), _r)
		w.merge({"kind": str(c.kind), "far": float(c.far), "at": Vector3(c.at[0], c.at[1], c.at[2]), "n": n, "of": kind})
		if drives:
			w.ride = c.ride
			w.to = Vector3(c.to[0], c.to[1], c.to[2])
			w.secs = float(c.secs)
			w.waits = c.wait
			w.wait = _r.randf_range(1.0, float(c.wait[1]))
		elif w.kind == "walk":
			w.fars = c.fars
			w.waits = c.wait
			w.wait = _r.randf_range(2.0, float(c.wait[1]))
		elif w.kind == "round":
			w.f = _r.randf() * c.frames.size()
			w.rate = _fps * _r.randf_range(0.92, 1.06)
		_who.append(w)
	var made := {}
	for kind in kinds:
		var size: Array = clips.sheet2 if kind[0] == 1 else clips.sheet
		var sides: String = sheets[kind[0]].replace(".webp", "n.webp")      # (which way every bit of them faces)
		made[kind] = [_pictures(kinds[kind], pics[kind[0]], kind[1], kind[0], load(sides) if ResourceLoader.exists(sides) else null), Vector2(size[0], size[1])]
	for w in _who:
		w.many = made[w.of][0]
		w.sheet = made[w.of][1]
		if w.kind in ["drive", "walk"]:
			_hide(w)
		else:
			_show(w, int(w.f))


## Pictures standing in it. hides: what's nearer hides them (somebody who stands there was cut out behind it already).
func _pictures(n: int, sheet: Texture2D, hides: bool, on: int, sides: Texture2D) -> MultiMesh:
	var m := ShaderMaterial.new()
	m.shader = FOLK
	if not hides:
		var code := FOLK.code.replace("render_mode ", "render_mode depth_test_disabled, ")
		m.shader = _made(code)
	m.set_shader_parameter("sheet", sheet)
	if sides and sides.get_width() * 2 == sheet.get_width() and sides.get_height() * 2 == sheet.get_height():
		m.set_shader_parameter("faces", sides)
		m.set_shader_parameter("faced", true)
	m.render_priority = 1 if hides else 2 + on
	_arena._film.append(m)              # (blows and lamps light them too)
	var mm := _lot(m)
	mm.use_custom_data = true
	mm.instance_count = n
	return mm


static var _open: Shader


static func _made(code: String) -> Shader:
	if _open == null:
		_open = Shader.new()
		_open.code = code
	return _open


func _lot(m: Material) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = QuadMesh.new()
	var i := MultiMeshInstance3D.new()
	i.multimesh = mm
	i.material_override = m
	i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	i.custom_aabb = AABB(Vector3(-60, -10, -60), Vector3(120, 60, 120))
	_arena._view.add_child(i)
	return mm


func _hide(w: Dictionary) -> void:
	w.shown = -1
	w.many.set_instance_transform(w.n, Transform3D(Basis.from_scale(Vector3.ZERO), w.at))


## A frame of somebody's where it was filmed, or (what drives) a little on from there.
func _show(w: Dictionary, f: int, on := Vector3.ZERO) -> void:
	var q: Array = w.frames[f]
	var many: MultiMesh = w.many
	var d: float = w.fars[f] if w.has("fars") else w.far
	var mid := Vector2((q[0] + q[2] * 0.5) / _film.x * 2.0 - 1.0, 1.0 - (q[1] + q[3] * 0.5) / _film.y * 2.0) * _wide * d
	var big := Vector2(q[2] / _film.x, q[3] / _film.y) * 2.0 * _wide * d
	many.set_instance_transform(w.n, Transform3D(Basis(_view.x * big.x, _view.y * big.y, _view.z), _eye + _view.x * mid.x + _view.y * mid.y - _view.z * d + on))
	if w.shown != f:
		w.shown = f
		many.set_instance_custom_data(w.n, Color(q[4] / w.sheet.x, q[5] / w.sheet.y, q[6] / w.sheet.x, q[7] / w.sheet.y))


# ── What they do ─────────────────────────────────────────────────────────────

func _process(delta: float) -> void:
	if not _arena._up:
		return
	_t += delta
	lights.clear()
	for w in _who:
		match w.kind:
			"round":
				w.f = fmod(w.f + delta * w.rate, w.frames.size())
				if int(w.f) != w.shown:
					_show(w, int(w.f))
			"walk":
				_walk(w, delta)
			"drive":
				_drive(w, delta)
			_:
				var f := Watchers.step(w, delta, mood, _r)
				if f != w.shown:
					_show(w, f)
	_next -= delta * (1.0 + 4.0 * mood)
	if _next <= 0.0:
		_next = _r.randf_range(2.5, 7.0)
		var free := _who.filter(func(w): return w.kind == "reel" and w.up == 0 and w.wait <= 0.0)
		if free:
			_rouse(free[_r.randi() % free.size()], 0.0, _r.randf_range(0.5, 1.4))
	_shine()


func _rouse(w: Dictionary, wait: float, secs: float) -> void:
	Watchers.rouse(w, wait, secs, _r)


## A big moment: up they get, more of them the bigger it is, those nearest it first.
func react(power: float, where := Vector3.INF) -> void:
	for w in _who:
		if w.kind == "reel" and _r.randf() < 0.25 + 0.9 * power:
			var off: float = 0.0 if where == Vector3.INF else clampf(w.at.distance_to(where) * 0.035, 0.0, 0.5)
			_rouse(w, off + _r.randf_range(0.0, 0.22), _r.randf_range(0.5, 0.9) + 1.5 * power)


## It's over: up they get, that many of them (of 1), and it's a while before they've had enough.
func celebrate(many: float) -> void:
	mood = 1.0
	for w in _who:
		if w.kind == "reel" and _r.randf() < many:
			_rouse(w, _r.randf_range(0.0, 0.7), _r.randf_range(4.0, 9.0))


## A blow or a card there: whoever's near it.
func near(where: Vector3, power: float) -> void:
	for w in _who:
		if w.kind == "reel" and w.at.distance_to(where) < 1.2 + 3.0 * power and _r.randf() < 0.6 * power:
			_rouse(w, _r.randf_range(0.03, 0.18), 0.35 + 0.8 * power)


## Somebody was clicked: they're up, and those beside them too. False: there's nobody.
func touch(n: int) -> bool:
	if n < 0 or n >= _who.size() or _who[n].kind in ["drive", "walk"]:
		return false
	var w: Dictionary = _who[n]
	if w.kind == "reel":
		_rouse(w, 0.0, 1.6)
	for v in _who:
		if v != w and v.kind == "reel" and v.at.distance_to(w.at) < 1.0:
			_rouse(v, _r.randf_range(0.12, 0.3), 0.9)
	return true


## Who's under a ray (arena_touch.gd): [how far off them it goes, which], or [].
func under(ray: Array) -> Array:
	var best := 1.0
	var out := []
	for i in _who.size():
		var w: Dictionary = _who[i]
		if w.kind in ["drive", "walk"]:
			continue
		var to: Vector3 = w.at + Vector3(0, CHEST, 0) - ray[0]
		var miss: Vector3 = to - ray[1] * to.dot(ray[1])
		var o := Vector2(miss.dot(_view.x) / 0.32, miss.dot(_view.y) / 0.72).length()
		if o < best:
			best = o
			out = [o, i]
	return out


func middle(n: int) -> Vector3:
	return _who[n].at + Vector3(0, CHEST, 0)


func _walk(w: Dictionary, delta: float) -> void:
	if w.wait > 0.0:
		w.wait -= delta
		w.f = 0.0
		return
	w.f += delta * _fps
	if int(w.f) >= w.frames.size():
		w.wait = _r.randf_range(float(w.waits[0]), float(w.waits[1]))
		_hide(w)
	elif int(w.f) != w.shown:
		_show(w, int(w.f))


func _drive(w: Dictionary, delta: float) -> void:
	if w.wait > 0.0:
		w.wait -= delta
		if w.wait <= 0.0:
			if _t < _road:                              # (one at a time)
				w.wait = _r.randf_range(1.0, 4.0)
				return
			w.f = 0.0
			_road = _t + w.secs + 0.8
		return
	w.f += delta / w.secs
	var ride: Array = w.ride
	if w.f >= 1.0:
		w.wait = _r.randf_range(float(w.waits[0]), float(w.waits[1]))
		_hide(w)
		return
	var j := 0
	for i in ride.size():
		if absf(ride[i] - w.f) < absf(ride[j] - w.f):
			j = i
	_show(w, j, (w.to - w.at) * (w.f - float(ride[j])))
	if lights.size() < LIGHTS:                          # (its lamps, on what it passes)
		var at: Vector3 = w.at.lerp(w.to, w.f)
		lights.append([at + (w.to - w.at).normalized() * 1.6 + Vector3(0, 0.6, 0), Color(1.0, 0.86, 0.6), 0.55])


# ── Lights and steam ─────────────────────────────────────────────────────────

func _light_up() -> void:
	var glows := 0
	for n: Node3D in _arena._set.find_children("Live_*", "Node3D", true, false):
		var p := str(n.name).split("_")                # Live_<kind>_<colour>_<how big, cm>_<n>_<which>
		if p.size() < 6:
			continue
		if p[1] == "steam":
			_steam(n.global_position, Color(p[2]), float(p[4]) / 100.0, float(p[3]) / 100.0, float(p[5]))
			continue
		_live.append([p[1], n.global_position, Color(p[2]), float(p[3]) / 100.0, int(p[4]), float(p[5])])
		glows += 1
	if glows == 0:
		return
	var m := ShaderMaterial.new()
	m.shader = GLOW
	m.render_priority = 4
	_glows = _lot(m)
	_glows.use_colors = true
	_glows.instance_count = glows
	for i in glows:
		_glows.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * _live[i][3]), _live[i][1]))
		_glows.set_instance_color(i, Color.BLACK)


func _steam(at: Vector3, col: Color, wide: float, tall: float, n: float) -> void:
	var q := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(wide * 2.6, tall)
	quad.center_offset = Vector3(0, tall * 0.5, 0)
	q.mesh = quad
	var m := ShaderMaterial.new()
	m.shader = STEAM
	m.set_shader_parameter("tint", col)
	m.set_shader_parameter("start", n * 7.3)
	m.set_shader_parameter("still", 1.0 if Game.photosafe() else 0.0)
	m.render_priority = 5
	q.material_override = m
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_arena._view.add_child(q)
	q.position = at


## How bright each is now.
func _shine() -> void:
	var safe := Game.photosafe()
	for i in _live.size():
		var l: Array = _live[i]
		var k := 1.0
		match l[0]:
			"siren":                                    # (two quick ones, then the other's turn)
				if safe:
					k = 0.35
				else:
					var at := fposmod(_t * 0.95 + 0.5 * l[4], 1.0)
					k = maxf(exp(-pow((at - 0.10) * 16.0, 2.0)), exp(-pow((at - 0.27) * 16.0, 2.0)))
			"swap":                                     # (one a while, then the other; the second blinks before it goes)
				var at := fposmod(_t, 17.0)
				var go := at > 9.0
				k = 1.0 if go == (l[4] == 1) else 0.0
				if l[4] == 1 and at > 14.0 and not safe:
					k *= 1.0 if fmod(at, 0.8) < 0.45 else 0.12
			"blink":
				k = 0.6 if safe else smoothstep(-0.2, 0.3, sin(_t * 3.4 + l[4] * 1.9))
			"flick":
				if not safe:
					var s := sin(_t * 31.0 + l[5]) * sin(_t * 13.7 + l[5] * 2.0) + sin(_t * 1.3 + l[5] * 5.0)
					k = 0.15 if s > 1.25 else 1.0
		_glows.set_instance_color(i, Color(l[2].r * k, l[2].g * k, l[2].b * k))
		if k > 0.02 and l[0] in ["siren", "flick"] and lights.size() < LIGHTS:
			lights.append([l[1] + Vector3(0, 0.1, 0.25), l[2], (0.8 if l[0] == "siren" else 0.25) * k * (0.35 + 0.65 * Game.flash_level())])
