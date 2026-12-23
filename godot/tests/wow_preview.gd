extends Node
## Pictures of the 3D totems, the opening, a Legendary's entrance, Crowd Hype and the finisher, for checking them
## by eye (not part of the test suite; needs a screen):
##   godot --path godot res://tests/wow_preview.tscn -- <folder> [totems|intro|legendary|finisher|pack]

const Totem := preload("res://scripts/duel/totem.gd")
const COLORS := {"arsonists": "ff6a1a", "militia": "7ddc1f", "nebula": "8a5cff", "pirates": "18c9a5", "underworld": "b14cff", "wildcard": "ffc14d", "neutral": "ff4da0"}
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "."
	match args[1] if args.size() > 1 else "totems":
		"totems": await _totems()
		"sheet": await _sheet(args[2], args.slice(3))
		"close": await _close(args[2] if args.size() > 2 else "pirates")
		"intro": await _intro()
		"rivalry": await _rivalry()
		"legendary": await _legendary()
		"finisher": await _finisher(args[2] if args.size() > 2 else "wildcard", args.size() > 3)
		"props": await _props(args.slice(2))
		"pack": await _pack(args[2] if args.size() > 2 else "pirates")
	get_tree().quit()


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [_out, name])


## n pictures, one every step frames after the first skip (run with --fixed-fps 30, so saving them doesn't slow the
## animation down), in one sheet, four across.
func _strip_of(name: String, skip: int, n: int, step: int) -> void:
	for i in skip:
		await get_tree().process_frame
	var sheet := Image.create(4 * 560, ceili(n / 4.0) * 315, false, Image.FORMAT_RGB8)
	for i in n:
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image()
		im.convert(Image.FORMAT_RGB8)
		im.resize(560, 315, Image.INTERPOLATE_BILINEAR)
		sheet.blit_rect(im, Rect2i(0, 0, 560, 315), Vector2i(i % 4 * 560, i / 4 * 315))
		for k in step:
			await get_tree().process_frame
	sheet.save_png("%s/%s.png" % [_out, name])


func _totems() -> void:
	var i := 0
	for clan in COLORS:
		var t: Node2D = Totem.make(clan, Color(COLORS[clan]), 540.0)
		t.position = Vector2(270 + 460 * (i % 4), 280 + 520 * (i / 4))
		t.spin = 0.0
		add_child(t)
		t.rise(0.4)
		i += 1
	await get_tree().create_timer(2.0).timeout
	await _shot("totems")


## Up to 24 models side by side (prop_lamp, fin_ship...), in one picture.
func _sheet(name: String, models: Array) -> void:
	for i in models.size():
		var t: Node2D = Totem.make("neutral", Color("9fb8ff"), 330.0)
		t.position = Vector2(165 + 318 * (i % 6), 140 + 268 * (i / 6))
		t.spin = 0.0
		t.sway = 0.0
		add_child(t)
		t.pivot().visible = false
		_fit(t.prop("res://assets/models/%s.glb" % models[i]), 2.3)
	await get_tree().create_timer(1.2).timeout
	await _shot(name)


func _fit(p: Node3D, size: float) -> void:
	var box := AABB()
	for m: MeshInstance3D in p.find_children("*", "MeshInstance3D", true, false):
		var b := m.transform * m.get_aabb()
		box = box.merge(b) if box.size.length() > 0.0 else b
	p.scale = Vector3.ONE * size / maxf(box.size.x, box.size.y)
	p.position = -box.get_center() * p.scale.x
	p.rotation.y = 0.35


## One totem (or any model: fin_ship, prop_lamp) filling the screen, from the front and from one side.
func _close(which: String) -> void:
	for i in 2:
		var t: Node2D = Totem.make(which if COLORS.has(which) else "neutral", Color(COLORS.get(which, "9fb8ff")), 1000.0)
		t.position = Vector2(480 + 960 * i, 540)
		t.spin = 0.0
		t.sway = 0.0
		add_child(t)
		if not COLORS.has(which):
			t.pivot().visible = false
			var p: Node3D = t.prop("res://assets/models/%s.glb" % which)
			_fit(p, 2.2)
			p.rotation.y = 0.75 * i
		else:
			t.spin = 0.0
			t._models.main.turn = 0.75 * i
	await get_tree().create_timer(1.2).timeout
	await _shot("close_" + which)


func _duel(a: String, b: String) -> Node:
	var ids := {}
	for id in CardDB.all():
		var c: Dictionary = CardDB.all()[id]
		if str(c.get("cardType", c.get("type", ""))) == "leader":
			ids[str(c.get("clanTag", "")) if str(c.get("clanTag", "")) != "" else str(c.get("clan", ""))] = id
	print("leaders: ", ids)
	Game.duel_setup = {"arena": "alley"}
	var d: Node = load("res://scenes/duel.tscn").instantiate()
	add_child(d)
	for pair in [["player", a], ["opponent", b]]:
		if ids.has(pair[1]):
			var c := CardDB.get_card(str(ids[pair[1]])).duplicate(true)
			d.leaders[pair[0]].set_card(c)
			d._leader_seen[pair[0]] = c
	return d


func _intro() -> void:
	var d := _duel("pirates", "underworld")
	d.queue_free()
	await get_tree().process_frame
	d = _duel("pirates", "underworld")
	for t in [0.35, 0.3, 0.5, 1.2]:
		await get_tree().create_timer(t).timeout
		await _shot("intro_%d" % roundi(Time.get_ticks_msec()))


## The opening against someone you've met before.
func _rivalry() -> void:
	var d := _duel("arsonists", "militia")
	d.queue_free()
	await get_tree().process_frame
	d = _duel("arsonists", "militia")
	d._rivalry = {"games": 11, "wins": 4, "losses": 7, "draws": 0, "streak": -3, "tier": "NEMESIS", "grudge": true, "stake": 50}
	await get_tree().create_timer(3.2).timeout
	await _shot("rivalry")


func _legendary() -> void:
	var d := _duel("nebula", "militia")
	d._intro_skip = true
	await get_tree().create_timer(2.0).timeout
	d._act("player", {"kind": "choose", "option": "keep"})
	for c in d.overlay.get_children():   # (the opening hand's question: out of the way)
		c.visible = false
	var v = d.hand.player[0]
	for ev in [{"type": "summon", "side": "player", "card": {"rarity": 4}}, {"type": "ko", "side": "opponent"}, {"type": "ko", "side": "opponent"},
			{"type": "combo", "side": "player", "n": 3}, {"type": "damage", "side": "opponent", "amount": 1500}, {"type": "ambush", "side": "player"}]:
		d._hype.feed(ev)
	await get_tree().create_timer(0.45).timeout
	await _shot("hype_1")
	await get_tree().create_timer(1.6).timeout
	await _shot("hype_2")
	v.busy = true
	v.z_index = 440
	v.set_card(CardDB.get_card("card_unde_034").duplicate(true))
	d._legendary_entrance(v, v.card)
	await get_tree().create_timer(1.35).timeout
	await _shot("legendary")


## A clan's finisher (gold: as a Story Mode champion), a picture every step seconds: <folder> finisher <clan> [gold]
func _finisher(clan: String, gold: bool) -> void:
	var d := _duel(clan, "arsonists" if clan != "arsonists" else "pirates")
	d._intro_skip = true
	await get_tree().create_timer(2.0).timeout
	d._act("player", {"kind": "choose", "option": "keep"})
	for c in d.overlay.get_children():   # (the opening hand's question: out of the way)
		c.visible = false
	if gold:
		d._profiles.player = {"champion": [clan]}
	d._turf_finisher(true)
	await _strip_of("fin_" + clan, 24, 16, 8)


## The foil pack: waiting, half torn, open, its Legendary's totem, and the Legendary turning over.
func _pack(clan: String) -> void:
	var cards: Array = []
	for id in CardDB.all():
		var c: Dictionary = CardDB.all()[id]
		if str(c.get("clanTag", "")) == clan and int(c.get("level", 1)) <= 1 and not c.get("token", false) and (int(c.get("rarity", 1)) >= 5) == cards.is_empty():
			var got := c.duplicate(true)
			got.art_url = str(id)
			got.isNew = true
			cards.append(got)
			if cards.size() == 4:
				break
	var host := Control.new()
	host.size = Vector2(1920, 1080)
	add_child(host)
	var o = load("res://scripts/ui/pack_opening.gd").open(host, {"id": clan, "label": clan, "image": "%s_booster.png" % clan, "color": Color(COLORS[clan])}, {"cardsReceived": cards}, "karat")
	await get_tree().create_timer(0.45).timeout
	await _shot("pack_0")
	await get_tree().create_timer(1.6).timeout
	await _shot("pack_1")
	o._begin_tear(1.0)
	o._tear_to(0.45)
	await get_tree().create_timer(0.1).timeout
	await _shot("pack_2")
	o._tear_to(0.85)
	await get_tree().create_timer(0.1).timeout
	await _shot("pack_3")
	o._tear_to(1.0)
	await get_tree().create_timer(1.0).timeout
	await _shot("pack_4")
	for i in 3:
		await get_tree().create_timer(0.25).timeout
		await _shot("pack_%d" % (5 + i))
	await get_tree().create_timer(1.6).timeout
	o._enqueue(o._cards[0])
	await get_tree().create_timer(4.6).timeout
	await _shot("pack_9")


## The boards of some arenas with their props, and one breaking.
func _props(arenas: PackedStringArray) -> void:
	for a in arenas:
		Game.duel_setup = {"arena": a}
		var d: Node = load("res://scenes/duel.tscn").instantiate()
		add_child(d)
		d._intro_skip = true
		for i in 60:
			await get_tree().process_frame
		for c in d.overlay.get_children():
			c.visible = false
		if d._props == null:
			print("no props: ", a)
		await _shot("props_" + a)
		if a == arenas[-1]:
			for k in 3:
				d._props.react(1.0)
				for i in 14:
					await get_tree().process_frame
				await _shot("props_%s_hit%d" % [a, k])
		d.queue_free()
		await get_tree().process_frame
