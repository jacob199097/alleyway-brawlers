extends Node
## Takes pictures of how cards land, fall and arrive, for checking them by eye (not part of the test suite):
##   godot --path godot res://tests/juice_preview.tscn -- <folder> ko <clan>...      each clan's knockout, frame by frame
##   godot --path godot res://tests/juice_preview.tscn -- <folder> land <arena>...   a light and a heavy card landing
##   godot --path godot res://tests/juice_preview.tscn -- <folder> enter <clan>...   a Legendary's entrance (or a card's: card_...)
##   godot --path godot res://tests/juice_preview.tscn -- <folder> rescue <clan>   a character stood back up: RESCUED, and the leader counting
##   godot --path godot res://tests/juice_preview.tscn -- <folder> drag              a card carried about
##   godot --path godot res://tests/juice_preview.tscn -- <folder> climb <card>...   a Striver up its whole line, from this card, and each level seen close
##   ... evolve <card>...   the same without the levels seen close
##   ... zoom <card>...   only the levels, each seen close
##   godot --path godot res://tests/juice_preview.tscn -- <folder> tag               veterans' KO tags on the table, one ticking over to a round number

const COLORS := {"nebula": "#8b4dff", "militia": "#7a9a3a", "wildcard": "#ffcf4a", "underworld": "#9a4dff", "arsonists": "#ff6a2a", "pirates": "#2ac8c0", "neutral": "#c0c0c8"}
var _out := ""


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0]
	DirAccess.make_dir_recursive_absolute(_out)
	if "--calm" in args:   # (Photosensitive mode)
		Game.settings["photosensitive"] = true
	for what in args.slice(2):
		if str(what).begins_with("--"):
			continue
		await call("_" + args[1], str(what))
	if args.size() < 3:
		await call("_" + args[1], "")
	get_tree().quit()


func _duel(arena := "alley") -> Node:
	Game.duel_setup = {"arena": arena}
	var d: Node = load("res://scenes/duel.tscn").instantiate()
	add_child(d)
	d._intro_skip = true
	await get_tree().create_timer(2.0).timeout
	d._act("player", {"kind": "choose", "option": "keep"})
	for c in d.overlay.get_children():   # (the opening hand's question: out of the way)
		c.visible = false
	await get_tree().create_timer(4.6 if arena == "alley" else 5.0).timeout   # (the first turn's banners, too)
	return d


## A character of this clan: the lightest or the heaviest there is (legend: a Legendary).
func _card(clan: String, heavy := false, legend := false) -> Dictionary:
	var best := {}
	for id in CardDB.all():
		var c: Dictionary = CardDB.all()[id]
		if str(c.get("clanTag", "")) != clan or c.get("cardType") != "gang_member" or c.get("token", false) or (int(c.get("rarity", 1)) >= 5) != legend:
			continue
		if best.is_empty() or (int(c.get("authority", 0)) > int(best.get("authority", 0))) == heavy:
			best = c
	return best.duplicate(true)


func _tag(_what: String) -> void:
	var d := await _duel()
	var had := {"player": {}, "opponent": {}}
	var ranks := {"player": {}, "opponent": {}}
	var clans := ["arsonists", "militia", "wildcard", "pirates", "underworld", "nebula"]
	var put: Array = []
	for side in ["player", "opponent"]:
		for i in 5:
			var clan: String = clans[(i + (0 if side == "player" else 2)) % 6]
			var id := str(_card(clan, i % 2 == 1).id)
			ranks[side][id] = 1 + (i + 2) % 3
			had[side][id] = [9, 24, 3, 131, 1046][i]
	d._vets = ranks
	d._vet_kos = had
	for side in ["player", "opponent"]:
		for i in 5:
			var v: CardView = _put(d, clans[(i + (0 if side == "player" else 2)) % 6], side, i, i % 2 == 1)
			if i in [1, 4]:   # (in DEF)
				v.home_rot = PI / 2.0
				v.rotation = PI / 2.0
			put.append(v)
	await get_tree().create_timer(1.0).timeout
	await _sheet("tag_table", 1, 0.1, Rect2(0, 0, 1920, 1080), 1, 1.0)
	d._count_ko({"type": "attack", "side": "player", "card": put[0].card})
	d._count_ko({"type": "ko", "side": "opponent", "slot": 0, "card": put[5].card})
	assert(int(had.player[str(put[0].card.id)]) == 10)
	await _sheet("tag_tick", 12, 0.1, Rect2(put[0].position - Vector2(150, 200), Vector2(300, 320)), 6, 1.1)
	d._count_ko({"type": "phase"})
	d._count_ko({"type": "ko", "side": "opponent", "slot": 1, "card": put[6].card})
	print("tag: ", "ok" if int(had.player[str(put[0].card.id)]) == 10 else "FAIL: a KO after the attack was counted")


func _put(d: Node, clan: String, side: String, slot: int, heavy := false) -> Node2D:
	var v = d._new_view(_card(clan, heavy), side, true)
	v.card.clanTag = clan
	v.position = d.slot_pos(side, slot)
	v.home = v.position
	v.scale = Vector2.ONE * v.board_scale
	d.field[side][slot] = v
	v.show_badge = true
	return v


## n pictures step seconds apart (of the game's own time), round a point, on one sheet.
func _sheet(name: String, n: int, step: float, about := Rect2(0, 0, 1920, 1080), across := 6, k := 0.34) -> void:
	var shots: Array = []
	for i in n:
		var from: float = _now
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var s := Vector2(img.get_size()) / Vector2(1920, 1080)
		img = img.get_region(Rect2i(Rect2(about.position * s, about.size * s)))
		img.resize(int(about.size.x * k), int(about.size.y * k), Image.INTERPOLATE_LANCZOS)
		img.convert(Image.FORMAT_RGB8)
		shots.append(img)
		while _now - from < step:
			await get_tree().process_frame
	var w: int = shots[0].get_width()
	var h: int = shots[0].get_height()
	var sheet := Image.create(w * mini(across, n), h * ceili(float(n) / across), false, Image.FORMAT_RGB8)
	for i in n:
		sheet.blit_rect(shots[i], Rect2i(0, 0, w, h), Vector2i(i % across * w, i / across * h))
	sheet.save_png("%s/%s.png" % [_out, name])
	print("saved ", name)


var _now := 0.0

func _process(delta: float) -> void:
	_now += delta


func _ko(clan: String) -> void:
	var d := await _duel()
	for slot in [1, 2, 3]:
		_put(d, clan, "opponent", slot, slot != 1)
	_put(d, clan, "player", 2)
	d._ev_ko({"side": "opponent", "slot": 2, "card": d.field.opponent[2].card})
	await _sheet("ko_" + clan, 20, 0.09, Rect2(840, 110, 480, 380), 5, 0.8)
	await get_tree().create_timer(0.4).timeout
	await _sheet("mark_" + clan, 1, 0.1, Rect2(780, 120, 600, 400), 1, 1.6)
	d.queue_free()
	await get_tree().process_frame


func _rescue(clan: String) -> void:
	var d := await _duel()
	for slot in [1, 2, 3]:
		_put(d, clan, "player", slot, slot != 2)
	var v = d.field.player[2]
	v.downed = true
	v.rotation = PI / 2
	v.card["position"] = "atk"
	d.leaders.player.card["awakenCondition"] = {"rescues": 5}
	d._queue.append({"type": "rescue", "side": "player", "slot": 2, "card": v.card, "n": 3})
	d._ev_stand({"side": "player", "slot": 2, "card": v.card})
	get_tree().create_timer(0.35).timeout.connect(func(): d._ev_rescue(d._queue.pop_front()))
	await _sheet("rescue_" + clan, 12, 0.075, Rect2(740, 330, 660, 420), 4, 0.95)
	d.queue_free()
	await get_tree().process_frame


func _land(arena: String) -> void:
	var d := await _duel(arena)
	for slot in [0, 1, 3, 4]:
		_put(d, "neutral", "player", slot)
	for heavy in [false, true]:
		var v = d._new_view(_card("nebula", heavy), "player", true)
		v.position = d.slot_pos("player", 2)
		v.home = v.position
		v.scale = Vector2.ONE * v.board_scale
		d._impact(v.position, heavy, v)
		await _sheet("land_%s_%s" % [arena, "heavy" if heavy else "light"], 6, 0.07, Rect2(640, 480, 880, 400), 3, 0.6)
		v.queue_free()
	d.queue_free()
	await get_tree().process_frame


func _enter(clan: String) -> void:
	var d := await _duel()
	var v = d.hand.player[0]
	d.hand.player.erase(v)
	v.set_card(CardDB.all()[clan].duplicate(true) if CardDB.all().has(clan) else _card(clan, true, true))
	v.busy = true
	v.z_index = 440
	v.home = d.slot_pos("player", 2)
	d._legendary_entrance(v, v.card)
	await _sheet("enter_" + clan, 24, 0.13, Rect2(0, 0, 1920, 1080), 6, 0.33)
	d.queue_free()
	await get_tree().process_frame



func _zoom(id: String) -> void:
	var line := CardDB.striver_line(id)
	var room := Control.new()
	add_child(room)
	for i in line.size():
		UI.card_zoom(room, CardDB.get_card(line[i]), true)
		var z := room.get_child(room.get_child_count() - 1)
		await get_tree().create_timer(0.9).timeout
		await _sheet("zoom_%s_%d" % [id, i + 1], 1, 0.1, Rect2(0, 0, 1920, 1080), 1, 0.7)
		z.queue_free()
	room.queue_free()


func _climb(id: String) -> void:
	await _zoom(id)
	await _evolve(id)


func _evolve(id: String) -> void:
	var line := CardDB.striver_line(id)
	var d := await _duel()
	await get_tree().create_timer(3.0).timeout
	var foe := "--foe" in OS.get_cmdline_user_args()   # (the other side's, lying in DEF)
	var side := "opponent" if foe else "player"
	var v = d._new_view(CardDB.get_card(line[0]).duplicate(true), side, true)
	v.position = d.slot_pos(side, 2)
	v.home_rot = PI / 2.0 if foe else 0.0
	v.rotation = v.home_rot
	v.home = v.position
	v.scale = Vector2.ONE * v.board_scale
	v.show_badge = true
	d.field[side][2] = v
	for i in range(1, line.size()):
		var c := CardDB.get_card(line[i]).duplicate(true)
		c.merge({"position": "def" if foe else "atk", "id": line[i]}, true)
		d._ev_promote({"side": side, "slot": 2, "card": c, "from": CardDB.get_card(line[i - 1]).duplicate(true)})
		await _sheet("climb_%s_%d" % [id, i + 1], 20, 0.17, Rect2(420, 0, 1230, 1080), 5, 0.45)
		await get_tree().create_timer(1.2).timeout
	d.queue_free()
	await get_tree().process_frame


func _drag(_what: String) -> void:
	var d := await _duel()
	var v = d.hand.player[0]
	v.hold()
	v.z_index = 500
	v.scale = Vector2.ONE * 1.16
	var path := {"t": 0.0}
	var mover := func():
		while path.t < 1.6 and is_instance_valid(v):
			var x := 960.0 + 520.0 * signf(sin(path.t * 4.0))
			v.carry(Vector2(x, 520), get_process_delta_time())
			path.t += get_process_delta_time()
			await get_tree().process_frame
	mover.call()
	await _sheet("drag", 18, 0.08, Rect2(300, 300, 1320, 440), 3, 0.45)


## The Play of the Match page, played on made-up turns: "ko", "direct" (a direct attack) or "last" (one that ends it).
func _play(what: String) -> void:
	var PlayOfMatch: GDScript = load("res://scripts/ui/play_of_match.gd")
	var foe := _card("underworld", true)
	var log := {}
	var a := _card("arsonists", true, true)
	PlayOfMatch.note(log, {"type": "turn", "side": "player", "turn": 7}, {})
	PlayOfMatch.note(log, {"type": "clash", "side": "player"}, {"foe": "opponent", "from": _card("arsonists"), "target": _card("underworld")})
	PlayOfMatch.note(log, {"type": "ko", "side": "opponent", "card": _card("underworld")}, {})
	PlayOfMatch.note(log, {"type": "clash", "side": "player"}, {"foe": "opponent", "from": a, "target": foe if what == "ko" else {}})
	PlayOfMatch.note(log, {"type": "damage", "side": "opponent", "amount": 1800, "morale": 0 if what == "last" else 900}, {})
	if what == "ko":
		PlayOfMatch.note(log, {"type": "ko", "side": "opponent", "card": foe}, {})
	var play: Dictionary = PlayOfMatch.best(log)
	play.who = {"player": {"name": "ALLEYCAT", "pic": UI.avatar("level:5"), "color": UI.BLUE, "full": 6000.0},
		"opponent": {"name": "NIGHTSHADE_77", "pic": UI.avatar("clan:underworld"), "color": UI.RED, "full": 6000.0}}
	print("play: ", play.damage, " ", play.kos, " ", play.worth)
	PlayOfMatch.open(self, play, "caldera", true)
	await _sheet("play_" + what, 24, 0.25, Rect2(0, 0, 1920, 1080), 6, 0.33)
	await _sheet("play_end_" + what, 1, 0.1, Rect2(0, 0, 1920, 1080), 1, 0.8)


## How Play of the Match frames each gang member (40 to a picture), to look through: is it them, or only their arm?
func _who(_what: String) -> void:
	var Panels: GDScript = load("res://scripts/ui/comic_panel.gd")
	var Entrance: GDScript = load("res://scripts/duel/clan_entrance.gd")
	var ids := CardDB.all().keys().filter(func(id): return CardDB.all()[id].get("cardType") in ["gang_member", "leader"])
	ids.sort()
	var page := 0
	while page * 40 < ids.size():
		var sheet := ColorRect.new()
		sheet.color = Color("17151f")
		sheet.size = Vector2(1920, 1080)
		add_child(sheet)
		for n in mini(40, ids.size() - page * 40):
			var pic: Dictionary = Entrance.picture(CardDB.all()[ids[page * 40 + n]])
			if pic.is_empty():
				continue
			var who: Node2D = Panels.make(PackedVector2Array([Vector2(172, 206), Vector2(642, 190), Vector2(626, 730), Vector2(172, 746)]), pic, 0.5, 0.35)
			var at := Node2D.new()
			at.scale = Vector2.ONE * 0.38
			at.position = Vector2((n % 10) * 191 + 6 - 172 * 0.38, (n / 10) * 266 + 26 - 190 * 0.38)
			sheet.add_child(at)
			at.add_child(who)
			who.enter(true)
			var words := UI.label(str(ids[page * 40 + n]).trim_prefix("card_"), 16, Color.WHITE)
			words.position = Vector2((n % 10) * 191 + 6, (n / 10) * 266 + 2)
			sheet.add_child(words)
		await get_tree().create_timer(0.6).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/who_%d.jpg" % [_out, page], 0.9)
		sheet.queue_free()
		page += 1
	print("who: ", ids.size(), " in ", page)
