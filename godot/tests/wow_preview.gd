extends Node
## Pictures of the 3D totems, the opening, a Legendary's entrance, Crowd Hype and the finisher, for checking them
## by eye (not part of the test suite; needs a screen):
##   godot --path godot res://tests/wow_preview.tscn -- <folder> [totems|intro|legendary|finisher]

const Totem := preload("res://scripts/duel/totem.gd")
const COLORS := {"arsonists": "ff6a1a", "militia": "7ddc1f", "nebula": "8a5cff", "pirates": "18c9a5", "underworld": "b14cff", "wildcard": "ffc14d", "neutral": "ff4da0"}
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "."
	match args[1] if args.size() > 1 else "totems":
		"totems": await _totems()
		"intro": await _intro()
		"legendary": await _legendary()
		"finisher": await _finisher()
	get_tree().quit()


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [_out, name])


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


func _finisher() -> void:
	var d := _duel("wildcard", "arsonists")
	d._intro_skip = true
	await get_tree().create_timer(2.0).timeout
	d._act("player", {"kind": "choose", "option": "keep"})
	for c in d.overlay.get_children():   # (the opening hand's question: out of the way)
		c.visible = false
	var t0 := Time.get_ticks_msec()
	d._turf_finisher(true)
	print("cut into pieces in %d ms" % (Time.get_ticks_msec() - t0))
	for t in [0.8, 0.35, 0.12, 0.12, 0.25, 0.5]:
		await get_tree().create_timer(t).timeout
		await _shot("finisher_%d" % (Time.get_ticks_msec() - t0))
