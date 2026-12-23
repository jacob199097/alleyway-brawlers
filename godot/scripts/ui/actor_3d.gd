extends Node3D
## One of the people in Story Mode's cutscenes: a model from assets/models/cast_<key>.glb (tools/blender/make_cast.py)
## that acts. Nothing is recorded: every frame they breathe, shift their weight, blink, look at whoever has the floor,
## and while they talk their mouth follows the letters as they're typed and their hands do what the line sounds like.
## Someone without a skeleton (a truck, a warship) only sways.
## (No class_name: a patch can't add one. Use preload.)

const ModelFx := preload("res://scripts/ui/model_fx.gd")
const FINGERS := ["index", "middle", "ring", "little"]
## Where an arm goes: the upper arm's way, the forearm's, the thumb's (out from the body, up, forward), and how far
## the fingers curl. "rest" is a hanging arm.
const REST := [Vector3(0.20, -1.0, -0.02), Vector3(0.10, -1.0, 0.24), Vector3(-0.15, 0.1, 1.0), 0.5]
const POSES := {
	"rest": REST,
	"open": [Vector3(0.26, -1.0, 0.18), Vector3(0.30, 0.10, 1.0), Vector3(1.0, 0.35, -0.2), 0.32],         # palm up, "well?"
	"tell": [Vector3(0.22, -1.0, 0.22), Vector3(-0.15, 0.32, 1.0), Vector3(0.35, 1.0, -0.1), 0.5],         # the hand up, saying it
	"point": [Vector3(0.18, -0.50, 0.85), Vector3(-0.05, 0.10, 1.0), Vector3(0.1, 1.0, 0.0), 1.5],         # at them
	"fist": [Vector3(0.34, -1.0, 0.20), Vector3(-0.22, 0.85, 0.75), Vector3(0.6, 0.5, -0.4), 1.55],
	"hip": [Vector3(0.80, -0.80, -0.16), Vector3(-0.66, -0.60, 0.20), Vector3(-0.2, -0.3, 1.0), 0.9],
	"chest": [Vector3(0.34, -1.0, 0.30), Vector3(-0.88, 0.42, 0.68), Vector3(0.1, 1.0, 0.0), 0.45],        # a hand on their heart
	"wide": [Vector3(0.62, -0.80, 0.16), Vector3(0.80, 0.16, 0.75), Vector3(0.6, 0.8, -0.3), 0.25],        # both arms out
	"staff": [Vector3(0.24, -1.0, 0.16), Vector3(0.12, -0.16, 1.0), Vector3(0.02, 1.0, 0.05), 1.45],       # a pole stood upright
	"reach": [Vector3(0.80, -0.80, 0.10), Vector3(0.52, -0.10, 0.62), Vector3(0.02, 1.0, 0.05), 1.45],     # and held out, clear of the face
	"blade": [Vector3(0.24, -1.0, -0.02), Vector3(0.16, -0.72, 0.62), Vector3(0.12, -0.42, 0.95), 1.45],
	"raise": [Vector3(0.40, -0.45, 0.55), Vector3(0.25, 0.75, 0.75), Vector3(0.1, 0.85, -0.55), 1.45],     # what they hold, held up
	"keep": [Vector3(0.24, -1.0, 0.04), Vector3(0.20, -0.86, 0.34), Vector3.ZERO, 1.3],                     # the hand as it was built (ZERO)
	"offer": [Vector3(0.26, -1.0, 0.14), Vector3(0.16, -0.26, 1.0), Vector3.ZERO, 0.55],
	"cards": [Vector3(0.22, -1.0, 0.16), Vector3(-0.12, 0.46, 0.95), Vector3(0.3, 1.0, -0.15), 1.1],
}

var key := ""
var side := 1.0                  # -1: stands on the left, facing right
var tall := 1.7
var width := 0.5
var info := {}
var talking := false
var mood := ""                   # "", mad, happy, ask
var look: Variant = null         # where they look (in the world), or null: ahead
var feet := Vector3.ZERO

var _sk: Skeleton3D
var _model: Node3D
var _face: MeshInstance3D
var _shapes := {}
var _id := {}                    # bone -> index
var _rest := {}                  # bone -> its global rest
var _glob := {}                  # bone -> its global basis this frame
var _arm := {}                   # side -> [upper, forearm, thumb, curl], as they are now
var _want := {"L": "rest", "R": "rest"}
var _t := 0.0
var _seed := 0.0
var _mouth := {"open": 0.0, "wide": 0.0, "oh": 0.0}
var _mouth_to := {"open": 0.0, "wide": 0.0, "oh": 0.0}
var _blink := 2.0
var _turn := Vector2.ZERO        # the head: yaw, pitch
var _nod := 0.0
var _next := 0.0                 # till the next gesture
var _held := {}


static func path(k: String) -> String:
	return "res://assets/models/cast_%s.glb" % k


func setup(k: String, about: Dictionary) -> void:
	key = k
	info = about
	name = "Actor_" + k
	_seed = float(absi(hash(k)) % 1000)
	_t = _seed
	_model = (load(path(k)) as PackedScene).instantiate()
	add_child(_model)
	ModelFx.light(_model)
	_model.scale = Vector3.ONE * float(info.get("scale", 1.0))
	for mi: MeshInstance3D in _model.find_children("*", "MeshInstance3D", true, false):
		mi.layers = 2
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		mi.lod_bias = 100.0
		mi.extra_cull_margin = 2.0
		if mi.mesh.get_blend_shape_count() > 0:
			_face = mi
			for i in mi.mesh.get_blend_shape_count():
				_shapes[str(mi.mesh.get_blend_shape_name(i))] = i
	var found := _model.find_children("*", "Skeleton3D", true, false)
	_held = info.get("hold", {})
	if found.is_empty():
		var box := AABB()
		for mi: MeshInstance3D in _model.find_children("*", "MeshInstance3D", true, false):
			box = box.merge(mi.get_aabb())
		tall = box.end.y * _model.scale.y
		width = maxf(box.size.x, box.size.z) * _model.scale.x * 0.5
		return
	_sk = found[0]
	for i in _sk.get_bone_count():
		var n := str(_sk.get_bone_name(i)).replace("_L", ".L").replace("_R", ".R")
		_id[n] = i
		_rest[n] = _sk.get_bone_global_rest(i)
	tall = (_rest.head.origin.y + 0.17) * _model.scale.y
	width = absf(_rest["arm.L"].origin.x) + 0.12
	for s in ["L", "R"]:
		_arm[s] = _pose(s, str(_held.get(s, "rest"))).duplicate()
		_want[s] = str(_held.get(s, "rest"))


## The middle of the whole thing (a ship).
func middle() -> Vector3:
	return global_position + Vector3(0, tall * 0.4, 0)


func head() -> Vector3:
	if _sk == null:
		return global_position + Vector3(0, float(info.get("face", tall * 0.7)), 0) * _model.scale.y
	var h: Vector3 = _sk.get_bone_global_pose(_id.head).origin
	return _sk.global_transform * (h + Vector3(0, 0.07 * tall / 1.75, 0.05))


## Which way the face will be turned, once it's on whoever they're looking at.
func facing() -> Vector3:
	var f := forward()
	if look == null:
		return f
	var d: Vector3 = (look as Vector3) - head()
	return f.rotated(Vector3.UP, clampf(Vector3(f.x, 0, f.z).signed_angle_to(Vector3(d.x, 0, d.z), Vector3.UP), -1.15, 1.15) * 0.82)


## Where a hand is ("L" or "R").
func hand(s: String) -> Vector3:
	return _sk.global_transform * _sk.get_bone_global_pose(_id["hand." + s]).origin if _sk else global_position


func forward() -> Vector3:
	return global_basis.z.normalized()


## The letter just typed: the mouth takes its shape.
func say(c: String) -> void:
	var l := c.to_lower()
	var m := {"open": 0.10, "wide": 0.0, "oh": 0.0}
	if l in "a": m = {"open": 1.0, "wide": 0.35, "oh": 0.0}
	elif l in "o": m = {"open": 0.75, "wide": 0.0, "oh": 0.9}
	elif l in "uw": m = {"open": 0.35, "wide": 0.0, "oh": 1.0}
	elif l in "ei": m = {"open": 0.50, "wide": 0.8, "oh": 0.0}
	elif l in "mbp": m = {"open": 0.0, "wide": 0.0, "oh": 0.0}
	elif l in "fvszt": m = {"open": 0.16, "wide": 0.4, "oh": 0.0}
	elif l in " .,!?-": m = {"open": 0.03, "wide": 0.0, "oh": 0.0}
	_mouth_to = m


## Start or stop talking. words: the line, for how it's said.
func talk(on: bool, words := "") -> void:
	talking = on
	_mouth_to = {"open": 0.0, "wide": 0.0, "oh": 0.0}
	if not on:
		mood = ""
		_next = 1e9
		_settle()
		return
	mood = "mad" if "!" in words else "ask" if words.strip_edges().ends_with("?") else str(info.get("mood", ""))
	_nod = 1.0
	_next = 0.15
	_gesture()


func _settle() -> void:
	for s in ["L", "R"]:
		_want[s] = str(_held.get(s, "rest"))


## Something to do with their hands. What's in one stays upright; the free one does the talking.
func _gesture() -> void:
	_settle()
	if _sk == null or info.get("stiff", false):
		return
	var pick: Array = {"mad": ["fist", "point", "wide", "tell"], "ask": ["open", "wide", "open", "chest"], "happy": ["open", "wide", "hip", "tell"]}.get(mood, ["tell", "open", "hip", "chest", "rest", "tell"])
	var g: String = pick[randi() % pick.size()]
	if g == "hip" and info.get("skirt", false):      # (the hand would go through it)
		g = "tell"
	var free: Array = ["R", "L"].filter(func(s): return not _held.has(s))
	if free.is_empty():
		if mood == "mad" and str(_held.get("R", "")) in ["blade", "staff", "reach"]:
			_want.R = "raise"
		return
	if g == "wide":
		for s in free:
			_want[s] = g
	else:
		var s: String = free[randi() % free.size()] if randf() < 0.4 else free[0]
		_want[s] = g
	_next = randf_range(1.8, 3.4)


func _pose(s: String, n: String) -> Array:
	return POSES.get(n, REST)


func _process(delta: float) -> void:
	_t += delta
	if _sk == null:
		var k := float(info.get("bob", 0.0))
		_model.position = Vector3(0, k * sin(_t * 0.7), 0)
		_model.rotation = Vector3(sin(_t * 0.5) * 0.02, 0, sin(_t * 0.37) * 0.03) * (1.0 if k > 0.0 else 0.0)
		if k == 0.0 and talking:   # (an engine turning over)
			_model.position.y = 0.006 * sin(_t * 34.0) + 0.004 * sin(_t * 51.0)
		return
	if talking:
		_next -= delta
		if _next <= 0.0:
			_gesture()
	_nod = maxf(0.0, _nod - delta * 1.4)
	var ease := 1.0 - exp(-delta * 5.5)
	for s in _arm:
		var p := _pose(s, _want[s])
		var now: Array = _arm[s]
		for i in 3:
			now[i] = (p[i] as Vector3) if (p[i] as Vector3) == Vector3.ZERO or (now[i] as Vector3) == Vector3.ZERO else (now[i] as Vector3).lerp((p[i] as Vector3).normalized(), ease)
		now[3] = lerpf(now[3], p[3], ease)
	_body(delta)
	_head(delta)


func _wave(speed: float, shift := 0.0) -> float:
	return sin(_t * speed + _seed + shift) * 0.6 + sin(_t * speed * 0.53 + _seed * 2.0 + shift) * 0.4


func _set_bone(n: String, parent: Basis, global: Basis) -> void:
	_sk.set_bone_pose_rotation(_id[n], (parent.inverse() * global).get_rotation_quaternion())
	_glob[n] = global


func _body(_delta: float) -> void:
	var breath := sin(_t * 1.55)
	var live := 1.6 if talking else 1.0
	var spine := Basis.from_euler(Vector3(0.010 * _wave(0.6) * live, 0.03 * _wave(0.45, 1.0) * live, 0.012 * _wave(0.5, 2.0)))
	var turn := clampf(_turn.x * 0.22, -0.2, 0.2)
	var chest := spine * Basis.from_euler(Vector3(-0.014 * breath + 0.05 * _nod * float(mood == "mad"), turn, 0.0))
	var hips: Basis = _rest.hips.basis
	_set_bone("spine", hips, spine * (_rest.spine.basis as Basis))
	_set_bone("chest", _glob.spine, chest * (_rest.chest.basis as Basis))
	for s in ["L", "R"]:
		var m := 1.0 if s == "L" else -1.0
		var now: Array = _arm[s]
		var up_ := chest * Basis(Vector3(0, 0, 1), m * (0.02 * breath + 0.05 * float(_want[s] in ["wide", "raise"])))
		_set_bone("shoulder." + s, _glob.chest, up_ * (_rest["shoulder." + s].basis as Basis))
		var flip := Vector3(m, 1, 1)
		var sway := Vector3(0.012 * _wave(0.7, m), 0.0, 0.02 * _wave(0.8, m * 2.0)) * live
		var ra: Vector3 = _rest["arm." + s].origin
		var re: Vector3 = _rest["forearm." + s].origin
		var rh: Vector3 = _rest["hand." + s].origin
		var stiff: bool = info.get("stiff", false)
		var d0 := (re - ra).normalized()
		var d1 := (rh - re).normalized()
		var a := chest * ((d0 + sway) if stiff else ((now[0] as Vector3) * flip + sway)).normalized()
		var f := chest * ((d1 + sway * 2.0) if stiff else ((now[1] as Vector3) * flip + sway * 1.5)).normalized()
		var thumb: Vector3 = now[2]
		var knuckle: Vector3 = _rest["index1." + s].origin - _rest["little1." + s].origin
		var upper := Basis(Quaternion(chest * d0, a)) * chest
		_set_bone("arm." + s, _glob["shoulder." + s], upper * (_rest["arm." + s].basis as Basis))
		var plain := Basis(Quaternion(upper * d1, f)) * upper
		var hand := plain
		if thumb == Vector3.ZERO or stiff:
			hand = chest if not stiff else plain
		else:
			var from := _frame(d1, knuckle)
			hand = _frame(f, chest * (thumb * flip)) * from.inverse()
		# (the wrist's twist is shared with the forearm)
		var fore := Basis(plain.get_rotation_quaternion().slerp(hand.get_rotation_quaternion(), 0.45)) if thumb != Vector3.ZERO else plain
		fore = Basis(Quaternion(fore * d1, f)) * fore
		_set_bone("forearm." + s, _glob["arm." + s], fore * (_rest["forearm." + s].basis as Basis))
		_set_bone("hand." + s, _glob["forearm." + s], hand * (_rest["hand." + s].basis as Basis))
		var palm := Vector3(-m, 0, 0)
		palm = (palm - d1 * palm.dot(d1)).normalized()
		var axis := d1.cross(palm).normalized()
		var i := 0
		for n in FINGERS:
			var c: float = now[3]
			if _want[s] == "point" and n == "index":
				c = 0.08
			elif c < 0.9:
				c += 0.13 * i - 0.12
			var one := hand * Basis(axis, c * 0.78)
			_set_bone(n + "1." + s, _glob["hand." + s], one * (_rest[n + "1." + s].basis as Basis))
			_set_bone(n + "2." + s, _glob[n + "1." + s], one * Basis(axis, c * 0.95) * (_rest[n + "2." + s].basis as Basis))
			i += 1
		var tc: float = clampf((now[3] as float) - 0.5, 0.0, 1.0)
		var ta := hand * Basis(knuckle.normalized(), -m * 0.35 * tc) * Basis(axis, 0.35 * tc)
		_set_bone("thumb1." + s, _glob["hand." + s], ta * (_rest["thumb1." + s].basis as Basis))
		_set_bone("thumb2." + s, _glob["thumb1." + s], ta * Basis(axis, 0.4 * tc) * (_rest["thumb2." + s].basis as Basis))


## An upright cross: along a, its second arm as near to b as it can be.
func _frame(a: Vector3, b: Vector3) -> Basis:
	var x := a.normalized()
	var y := (b - x * b.dot(x))
	y = y.normalized() if y.length() > 0.001 else x.cross(Vector3(0.3, 0.9, 0.1)).normalized()
	return Basis(x, y, x.cross(y))


func _head(delta: float) -> void:
	var to := Vector2(0.05 * _wave(0.37), 0.02 * _wave(0.5))
	var eyes := Vector2.ZERO
	var h: Vector3 = _sk.get_bone_global_pose(_id.head).origin
	if look != null:
		var d: Vector3 = (_sk.global_transform.affine_inverse() * (look as Vector3)) - (h + Vector3(0, 0.05, 0))
		var full := Vector2(atan2(d.x, d.z), -atan2(d.y, Vector2(d.x, d.z).length()))
		to += Vector2(clampf(full.x, -1.15, 1.15) * 0.82, clampf(full.y, -0.5, 0.5) * 0.8)
		eyes = full
	var ease := 1.0 - exp(-delta * 4.2)
	_turn = _turn.lerp(to, ease)
	var chest: Basis = _glob.chest * (_rest.chest.basis as Basis).inverse()
	var left := _turn.x - clampf(_turn.x * 0.22, -0.2, 0.2)
	var bob := (0.035 * _wave(3.1) * float(talking) + 0.09 * sin(_nod * PI)) * (1.0 if mood != "ask" else 0.4)
	var tilt := (0.07 if mood == "ask" else 0.0) + 0.02 * _wave(0.6, 4.0)
	var nk := chest * Basis.from_euler(Vector3(_turn.y * 0.4 + bob * 0.4, left * 0.42, 0.0))
	var hd := chest * Basis.from_euler(Vector3(_turn.y + bob, left, tilt))
	_set_bone("neck", _glob.chest, nk * (_rest.neck.basis as Basis))
	_set_bone("head", _glob.neck, hd * (_rest.head.basis as Basis))
	# The eyes go all the way there, darting a little
	var dart := Vector2(0.05 * signf(_wave(1.9)) * float(sin(_t * 0.9 + _seed) > 0.55), 0.0)
	var e := (eyes - _turn + dart) if look != null else dart
	e = Vector2(clampf(e.x, -0.42, 0.42), clampf(e.y, -0.25, 0.25))
	for s in ["L", "R"]:
		if _id.has("eye." + s):
			_set_bone("eye." + s, _glob.head, hd * Basis.from_euler(Vector3(e.y, e.x, 0)) * (_rest["eye." + s].basis as Basis))
	# The mouth, the lids, the brows
	var quick := 1.0 - exp(-delta * 21.0)
	for k in _mouth:
		_mouth[k] = lerpf(_mouth[k], _mouth_to[k] if talking else 0.0, quick)
	if _id.has("jaw"):
		_set_bone("jaw", _glob.head, hd * Basis(Vector3.RIGHT, float(_mouth.open) * float(info.get("jaw", 0.12))) * (_rest.jaw.basis as Basis))
	_blink -= delta
	if _blink < -0.13:
		_blink = randf_range(1.4, 4.8)
	if _face:
		# (a lid rests partly down: all the way open is a fright)
		_shape("blink", maxf(0.32 if mood != "ask" else 0.14, 1.0 - absf(_blink + 0.065) / 0.065 if _blink < 0.0 else 0.0))
		_shape("wide", float(_mouth.wide) * 0.6)
		_shape("oh", float(_mouth.oh) * 0.55)
		_ease("mad", 0.9 if mood == "mad" else 0.28 if mood == "" else 0.0, delta)
		_ease("brow", 0.8 if mood == "ask" else 0.0, delta)
		_ease("smile", 0.48 if mood == "happy" else 0.0, delta)


func _shape(n: String, v: float) -> void:
	if _shapes.has(n):
		_face.set_blend_shape_value(_shapes[n], clampf(v, 0.0, 1.0))


func _ease(n: String, v: float, delta: float) -> void:
	if _shapes.has(n):
		var i: int = _shapes[n]
		_face.set_blend_shape_value(i, lerpf(_face.get_blend_shape_value(i), v, 1.0 - exp(-delta * 6.0)))
