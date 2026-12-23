extends RefCounted
## The clans' finishers: how the winner's clan destroys the loser's totem when a match ends (duel.gd
## _turf_finisher). data/finishers.json says which clan does what; the models are assets/models/fin_*.glb
## (tools/blender/make_finishers.py), moved about on the totems' own 3D stage (totem.gd duel_stage).
##   broadside  a ghost galleon sails in behind it and fires, gun by gun
##   hole       a black hole opens and swallows it, piece by piece
##   torch      a lighter flips open and sets it burning until it crumbles into embers
##   airstrike  a target locks on, and a missile comes down
##   grave      two skeletal hands come up, crush it and drag it under
##   jackpot    a slot machine rolls 7 7 7 and pays out straight through it
##   strike     the winner's totem comes down on it (a clan without one of its own)
## A clan's finisher turns gold once its Story Mode campaign is finished (gold).
## (No class_name: a patch can't add one. Use preload.)

const Data := "res://data/finishers.json"
const GOLD := Color(1.0, 0.76, 0.25)

static var _clans := {}


## A clan's finisher: {style, name}.
static func of(clan: String) -> Dictionary:
	if _clans.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(Data))
		_clans = d.get("clans", {}) if d is Dictionary else {}
	return _clans.get(clan, {"style": "strike", "name": ""})


## The models a finisher needs, read in the background so it starts without a hitch.
static func warm(clan: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	for m in {"broadside": ["ship", "shot"], "hole": ["blackhole"], "torch": ["lighter"], "airstrike": ["missile"], "grave": ["hand"], "jackpot": ["slots", "coin"]}.get(str(of(clan).style), []):
		var p := "res://assets/models/fin_%s.glb" % m
		if ResourceLoader.exists(p):
			ResourceLoader.load_threaded_request(p)


## Plays it out on the stage (d: the duel; the loser's totem is "main" and already cracked, the winner's waits as
## "winner"). hit(at: Vector2, power: float) is called at each blow, power 1 when the totem goes.
static func run(d: Node, stage: Node2D, style: String, gold: bool, hit: Callable) -> void:
	var f := new()
	f.d = d
	f.s = stage
	f.gold = gold
	f.hit = hit
	if not await f._play(style):
		await stage.strike(hit.bind(Vector2.ZERO, 1.0))


var d: Node
var s: Node2D
var gold := false
var hit: Callable


func _play(style: String) -> bool:
	match style:
		"broadside": return await _broadside()
		"hole": return await _hole()
		"torch": return await _torch()
		"airstrike": return await _airstrike()
		"grave": return await _grave()
		"jackpot": return await _jackpot()
	return false


func _model(name: String) -> Node3D:
	return s.prop("res://assets/models/fin_%s.glb" % name, GOLD if gold else Color(0, 0, 0, 0))


func _t(ease := Tween.EASE_OUT, trans := Tween.TRANS_EXPO) -> Tween:
	return s.create_tween().set_parallel().set_ease(ease).set_trans(trans)


func _wait(secs: float) -> void:
	await d._intro_wait(secs)


## The loser's totem goes, and the winner's takes its place.
func _done(at := Vector3.ZERO) -> void:
	hit.call(s.to_screen(at), 1.0)


func _broadside() -> bool:
	var ship := _model("ship")
	if ship == null:
		return false
	ship.position = Vector3(-7.5, -0.75, -2.4)
	ship.scale = Vector3.ONE * 1.45
	Sfx.play("creak", 0.6)
	var t := _t(Tween.EASE_OUT, Tween.TRANS_CUBIC)
	t.tween_property(ship, "position:x", -0.1, 1.15)
	t.tween_method(func(a: float): ship.rotation = Vector3(sin(a * 3.0) * 0.03, 0, sin(a * 4.0) * 0.045), 0.0, TAU, 3.2).set_trans(Tween.TRANS_LINEAR)
	await _wait(1.05)
	var guns := [2, 4, 1, 5, 3]
	for i in guns.size():
		var last := i == guns.size() - 1
		var port := ship.position + Vector3(-1.05 + guns[i] * 0.3, -0.02, 0.62) * 1.45
		var to := Vector3(randf_range(-0.55, 0.55), randf_range(-0.5, 0.6), 0.1) if not last else Vector3(0, 0, 0.1)
		var shot := _model("shot")
		if shot:
			shot.position = port
			shot.scale = Vector3.ONE * (1.0 if not last else 1.5)
			_t(Tween.EASE_IN, Tween.TRANS_SINE).tween_property(shot, "position", to, 0.14)
		var muzzle: Vector2 = s.to_screen(port)
		Sfx.play("cannon", 1.0 + 0.08 * i, -2.0)
		d._light_burst(muzzle, Color(1.0, 0.75, 0.35), 0.5)
		d._burst(muzzle, Color(0.75, 0.8, 0.8), 12, 260, 0.7, -60.0)
		await _wait(0.14)
		if shot:
			shot.queue_free()
		if last:
			s.smash("main", "toward")
			_done()
		else:
			s.knock(0.25)
			hit.call(s.to_screen(to), 0.35)
			await _wait(0.1)
	var away := _t(Tween.EASE_IN, Tween.TRANS_CUBIC)
	away.tween_property(ship, "position:x", 8.0, 1.9)
	return true


func _hole() -> bool:
	var hole := _model("blackhole")
	if hole == null:
		return false
	hole.position = Vector3(0, 0, -1.3)
	hole.rotation = Vector3(0.38, 0, -0.22)
	hole.scale = Vector3.ONE * 0.01
	var disc := hole.find_child("Orbit_A*", true, false) as Node3D
	Sfx.play("riser", 0.5)
	var t := _t()
	t.tween_property(hole, "scale", Vector3.ONE * 1.35, 0.9)
	if disc:
		t.tween_property(disc, "rotation:y", 26.0, 2.6).set_trans(Tween.TRANS_LINEAR)
	d._post_pulse("aberration", 12.0, 2.2)
	s.tremble(1.0, 0.07)
	await _wait(0.95)
	Sfx.play("whoosh", 0.5)
	d.shake(10)
	s.smash("main", "hole")
	await _wait(1.0)
	var shut := _t(Tween.EASE_IN, Tween.TRANS_BACK)
	shut.tween_property(hole, "scale", Vector3.ONE * 0.001, 0.3)
	await _wait(0.3)
	hole.visible = false
	_done()
	return true


func _torch() -> bool:
	var lighter := _model("lighter")
	if lighter == null:
		return false
	var lid := lighter.find_child("Lid*", true, false) as Node3D
	var flame := lighter.find_child("Flame*", true, false) as Node3D
	lighter.position = Vector3(-1.5, -3.2, 0.7)
	lighter.rotation = Vector3(0.08, 0.35, 0.0)
	if flame:
		flame.scale = Vector3.ONE * 0.001
	_t(Tween.EASE_OUT, Tween.TRANS_BACK).tween_property(lighter, "position:y", -0.45, 0.45)
	Sfx.play("whoosh", 0.9)
	await _wait(0.45)
	if lid:
		_t(Tween.EASE_OUT, Tween.TRANS_BACK).tween_property(lid, "rotation:z", 2.0, 0.16)
	Sfx.play("click", 0.5)
	Sfx.play("set", 1.6)
	await _wait(0.22)
	if flame == null:
		return true
	Sfx.play("ignite", 1.0)
	d._light_burst(s.to_screen(lighter.position + Vector3(0, 0.5, 0)), Color(1.0, 0.55, 0.15), 0.8)
	var f := _t(Tween.EASE_OUT, Tween.TRANS_BACK)
	f.tween_property(flame, "scale", Vector3.ONE, 0.25)
	await _wait(0.4)
	# The flame leaps across, and it burns: glowing hotter, then black
	var g := _t(Tween.EASE_IN_OUT, Tween.TRANS_CUBIC)
	g.tween_property(flame, "scale", Vector3(2.4, 2.7, 2.4), 0.8)
	g.tween_property(flame, "rotation:z", -0.75, 0.6)
	g.tween_method(func(v: float): s.heat("main", v), 0.0, 1.0, 0.9)
	Sfx.play("fire_roar", 1.0)
	s.tremble(0.95, 0.05)
	for i in 4:
		d._burst(s.to_screen(Vector3(randf_range(-0.6, 0.6), randf_range(-0.6, 0.6), 0)), Color(1.0, 0.5, 0.12), 14, 320, 0.9, -260.0)
		await _wait(0.22)
	s.smash("main", "ash")
	_done()
	_t(Tween.EASE_IN, Tween.TRANS_BACK).tween_property(lighter, "position:y", -3.6, 0.5)
	return true


func _airstrike() -> bool:
	var missile := _model("missile")
	if missile == null:
		return false
	missile.visible = false
	# A target closes in on it (drawn flat, over the stage)
	var aim := Node2D.new()
	aim.position = s.to_screen(Vector3.ZERO) - s.position
	var col := GOLD if gold else Color(0.66, 1.0, 0.3)
	aim.draw.connect(func():
		aim.draw_arc(Vector2.ZERO, 210.0, 0.0, TAU, 72, Color(col, 0.9), 5.0, true)
		aim.draw_arc(Vector2.ZERO, 150.0, 0.3, PI - 0.3, 40, Color(col, 0.6), 3.0, true)
		aim.draw_arc(Vector2.ZERO, 150.0, PI + 0.3, TAU - 0.3, 40, Color(col, 0.6), 3.0, true)
		for k in 4:
			var v := Vector2.from_angle(k * PI / 2.0)
			aim.draw_line(v * 180.0, v * 265.0, col, 6.0, true))
	s.add_child(aim)
	aim.scale = Vector2.ONE * 3.2
	aim.modulate.a = 0.0
	var t := aim.create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(aim, "scale", Vector2.ONE, 0.7)
	t.tween_property(aim, "rotation", PI, 0.7).from(-1.0)
	t.tween_property(aim, "modulate:a", 1.0, 0.3)
	for i in 3:
		Sfx.play("phase", 1.2 + 0.25 * i, -3.0)
		await _wait(0.24)
	Sfx.play("phase", 2.0, -2.0)
	aim.modulate = Color(1.0, 0.35, 0.3) if not gold else GOLD
	Sfx.play("riser", 1.5, -4.0)
	await _wait(0.3)
	var from := Vector3(4.6, 3.4, -4.0)
	missile.visible = true
	missile.position = from
	missile.look_at_from_position(from, Vector3.ZERO)
	missile.rotate_object_local(Vector3.UP, PI)   # (the model flies nose first along +Z)
	var fly := _t(Tween.EASE_IN, Tween.TRANS_QUAD)
	fly.tween_property(missile, "position", Vector3(0.1, 0.08, 0.0), 0.42)
	await _wait(0.42)
	missile.queue_free()
	aim.queue_free()
	s.smash("main", "blast")
	_done()
	var c: Vector2 = s.to_screen(Vector3.ZERO)
	d._burst(c, Color(1.0, 0.55, 0.15), 70, 1100, 1.0, 260.0)
	d._burst(c, Color(0.25, 0.25, 0.25), 40, 420, 1.6, -120.0)
	return true


func _grave() -> bool:
	var hands: Array[Node3D] = []
	for k in 2:
		var h := _model("hand")
		if h == null:
			return false
		h.position = Vector3(-1.45 if k == 0 else 1.45, -4.4, 0.0)
		h.rotation.y = 0.0 if k == 0 else PI
		h.scale = Vector3.ONE * 1.25
		hands.append(h)
	Sfx.play("creak", 0.45)
	d.shake(8)
	d._burst(s.to_screen(Vector3(-1.4, -1.5, 0)), Color(0.45, 0.35, 0.5), 26, 420, 0.9, 900.0)
	d._burst(s.to_screen(Vector3(1.4, -1.5, 0)), Color(0.45, 0.35, 0.5), 26, 420, 0.9, 900.0)
	var up := _t(Tween.EASE_OUT, Tween.TRANS_CUBIC)
	for h in hands:
		up.tween_property(h, "position:y", -0.45, 0.75)
	await _wait(0.85)
	# They close on it
	var grip := _t(Tween.EASE_IN, Tween.TRANS_BACK)
	for k in 2:
		grip.tween_property(hands[k], "position:x", -0.92 if k == 0 else 0.92, 0.35)
		for i in 5:
			var finger := hands[k].find_child("Finger_%d*" % (i + 1), true, false) as Node3D
			if finger:
				grip.tween_property(finger, "rotation:z", -0.75, 0.35).set_delay(0.04 * i)
	await _wait(0.42)
	hit.call(s.to_screen(Vector3.ZERO), 0.4)
	s.tremble(0.7, 0.06)
	var squeeze := _t(Tween.EASE_IN, Tween.TRANS_CUBIC)
	squeeze.tween_property(s.pivot("main"), "scale", Vector3(0.72, 1.05, 0.9), 0.65)
	for k in 2:
		squeeze.tween_property(hands[k], "position:x", -0.72 if k == 0 else 0.72, 0.65)
	Sfx.play("creak", 0.8)
	await _wait(0.65)
	s.smash("main", "under")
	_done()
	var down := _t(Tween.EASE_IN, Tween.TRANS_CUBIC)
	for h in hands:
		down.tween_property(h, "position:y", -5.2, 0.7)
	return true


func _jackpot() -> bool:
	var m := _model("slots")
	if m == null:
		return false
	m.position = Vector3(-1.75, 3.6, 0.1)
	m.rotation.y = 0.42
	m.scale = Vector3.ONE * 0.95
	_t(Tween.EASE_IN, Tween.TRANS_CUBIC).tween_property(m, "position:y", -0.1, 0.32)
	await _wait(0.32)
	d.shake(9)
	Sfx.play("slam", 1.1)
	var lever := m.find_child("Lever*", true, false) as Node3D
	if lever:
		var pull := s.create_tween()
		pull.tween_property(lever, "rotation:x", 1.1, 0.14)
		pull.tween_property(lever, "rotation:x", 0.0, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.play("creak", 1.6)
	var reels := ["Reel_A*", "Reel_B*", "Reel_C*"]
	var stops := [0.65, 0.95, 1.3]
	for i in 3:
		var r := m.find_child(reels[i], true, false) as Node3D
		if r:
			_t(Tween.EASE_OUT, Tween.TRANS_CUBIC).tween_property(r, "rotation:x", 0.0, stops[i]).from(-TAU * (3.0 + i) - PI / 4.0)
	var was := 0.0
	for i in 3:
		await _wait(stops[i] - was)
		was = stops[i]
		Sfx.play("combo", 0.9 + 0.2 * i)
		d._light_burst(s.to_screen(m.position), GOLD, 0.25 + 0.15 * i)
	Sfx.play("karat")
	Sfx.play("achievement", 1.1)
	await _wait(0.12)
	# It pays out: a jet of coins, straight through the loser's totem
	var mouth := m.to_global(Vector3(0, -0.86, 0.35))
	for i in 46:
		var c := _model("coin")
		if c == null:
			break
		c.position = mouth + Vector3(randf_range(-0.2, 0.2), randf_range(-0.05, 0.05), 0)
		c.rotation = Vector3(randf() * TAU, randf() * TAU, 0)
		s.throw(c, Vector3(randf_range(3.6, 6.8), randf_range(2.4, 5.2), randf_range(-1.0, 1.0)), randf_range(8.0, 18.0), i * 0.012)
	await _wait(0.36)
	s.smash("main", "out")
	_done()
	await _wait(0.5)
	_t(Tween.EASE_IN, Tween.TRANS_BACK).tween_property(m, "position:y", 4.0, 0.45)
	return true
