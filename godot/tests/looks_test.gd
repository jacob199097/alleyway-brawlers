extends Control
## A card seen up close says whose it is: the zoom (UI.card_zoom) and the match's hover preview wear the veteran border its owner's copy
## has, from the first look on, whichever way it was opened, and a Striver's other levels stay that owner's. And the Card Library's
## panel keeps its card while the pointer's on its way there (ui/hover_aim.gd).
## Run:  godot --headless --fixed-fps 60 --path godot res://tests/looks_test.tscn

const HoverAim := preload("res://scripts/ui/hover_aim.gd")

var _bad := 0


func _ready() -> void:
	Game.settings_held = true
	Game.settings.coach = false
	var line: Array = []
	for id in CardDB.all():
		line = CardDB.striver_line(id)
		if line.size() == 3:
			break
	_check(line.size() == 3, "a Striver with three levels: %s" % [line])
	Game.veterans = {line[0]: {"tier": 1, "xp": 0, "plays": 9, "wins": 4, "kos": 6}, line[1]: {"tier": 2, "xp": 0, "plays": 5, "wins": 3, "kos": 2}}
	Game.covers = {line[0]: "noir", line[1]: "noir", line[2]: "noir"}
	Game.animated = {line[1]: true}

	# Your own: as the library, the deck builder (an inventory row, with a number of its own) and the catalogue have it
	var lib: Dictionary = CardDB.get_card(line[0]).duplicate()
	lib.quantity = 2
	lib.anim = false
	for way in [["the library", lib], ["an inventory row", {"id": 57.0, "art_url": line[0], "name": "x", "rarity": 1.0, "card_type": "gang_member"}], ["the catalogue", CardDB.get_card(line[0])]]:
		var z := _zoom(way[1])
		_check(_vet(z) == 1 and _says(z, "VETERAN  ·  %s" % UI.VETERAN_NAMES[1]) and _says(z, "MASTERY"), "%s: its rank and its border at the first look" % way[0])
		var z2 := _step(z)
		_check(_vet(z2) == 2 and _says(z2, UI.VETERAN_NAMES[2]), "%s: the next level has its own" % way[0])
		_check(_cover(z2) == int(UI.CoverLook.style("noir").n), "%s: in the same cover" % way[0])
		z2.queue_free()

	# A match: yours, and a rival's (never your own rank on their card)
	var duel: Node = load("res://scenes/duel.tscn").instantiate()
	add_child(duel)
	for i in 3600:
		await get_tree().process_frame
		if duel.duel != null and not duel._playing:
			break
	duel.hand.player.append(_view(duel, "player", line[0], {line[0]: 3, line[1]: 1}))
	var mine: CardView = duel.hand.player[-1]
	duel._show_detail(mine.card, mine.stats(), [])
	_check(str(duel._ui.detail_art.material.get_meta("vet", "")) == "3 " + line[0], "the match's preview wears the border")
	duel._show_detail({"name": "Face-down card", "cardType": "", "uid": -5, "back_side": "opponent"})
	_check(str(duel._ui.detail_art.material.get_meta("vet", "")) == "", "and a card back doesn't")
	duel._show_detail(mine.card, mine.stats(), [])
	for t in [["yours", "player", {line[0]: 3, line[1]: 1}, 3, 1], ["a rival's veteran", "opponent", {line[0]: 2}, 2, 0], ["a rival's, no veteran", "opponent", {}, 0, 0]]:
		var v := _view(duel, t[1], line[0], t[2])
		var zc: Dictionary = duel._zoom_card(v)
		var z := _zoom(zc)
		_check(_vet(z) == t[3], "%s: its border (%d)" % [t[0], _vet(z)])
		if t[1] == "player":
			_check(_says(z, "MASTERY"), "yours: its quests")
		else:
			_check(_says(z, "NOT A VETERAN" if t[3] == 0 else "VETERAN  ·  %s" % UI.VETERAN_NAMES[t[3]]) and not _says(z, "MASTERY"), "%s: said at the first look" % t[0])
		var z2 := _step(z)
		_check(_vet(z2) == t[4], "%s: the next level is theirs too (%d)" % [t[0], _vet(z2)])
		_check(t[1] == "player" or not _says(z2, "MASTERY"), "%s: and not said as yours" % t[0])
		z2.queue_free()
	await _covers(duel, line)
	duel.queue_free()

	# On its way to the panel, or not (the grid on the left, the panel at 1380)
	var panel := Rect2(1380, 190, 520, 790)
	for t in [[Vector2(300, 700), Vector2(390, 690), 1, "straight across"], [Vector2(300, 900), Vector2(380, 860), 1, "across and up"],
			[Vector2(300, 700), Vector2(210, 700), -1, "the other way"], [Vector2(300, 700), Vector2(305, 620), -1, "up the grid"],
			[Vector2(300, 700), Vector2(303, 701), 0, "resting"], [Vector2(1300, 500), Vector2(1400, 500), 1, "there"]]:
		_check(HoverAim.way(t[0], t[1], panel) == t[2], "the pointer: " + t[3])
	print("looks: %s" % ("ok" if _bad == 0 else "%d wrong" % _bad))
	get_tree().quit(0 if _bad == 0 else 1)


## A card keeps its owner's cover (and veteran border) wherever a match shows it: on top of a Gutter, looking through it, among cards to
## choose from, in the card panel, an ability's call-out, Play of the Match. A leader's went when it was knocked out.
func _covers(duel: Node, line: Array) -> void:
	var noir := int(UI.CoverLook.style("noir").n)
	var pop := int(UI.CoverLook.style("pop").n)
	var others: Array = CardDB.all().keys().filter(func(id): return not id in line and CardDB.get_card(id).get("cardType") == "leader")
	var boss := str(others[0])
	duel._covers.player = {boss: "noir"}
	duel._covers.opponent = {boss: "pop"}
	duel._vets.player = {boss: 2}
	duel._vets.opponent = {}
	for t in [["yours", "player", noir, 2], ["a rival's", "opponent", pop, 0]]:
		var c := CardDB.get_card(boss).duplicate(true)
		c.uid = 9900 + int(t[2])   # (never seen on the table: known by whose Gutter it's in)
		duel.duel.sides[t[1]].gutter.append(c)
		duel.counts = duel.duel._counts()
		duel._update_gutter_tops()
		var top: TextureRect = duel._pile_backs[t[1] + ":gutter"].rect
		_check(top.visible and top.texture == CardDB.art(boss) and _worn(top) == [t[2], t[3]], "%s, on top of the Gutter: %s" % [t[0], _worn(top)])
		duel._detail_key = ""
		duel._show_pile(t[1], "gutter")
		var seen: Array = duel._menu.find_children("*", "TextureRect", true, false).filter(func(r): return r.texture == CardDB.art(boss))
		_check(seen.size() == 1 and _worn(seen[0]) == [t[2], t[3]], "%s, looking through the Gutter: %s" % [t[0], seen.map(_worn)])
		seen[0].mouse_entered.emit()
		_check(_worn(duel._ui.detail_art) == [t[2], t[3]], "%s, in the card panel from there: %s" % [t[0], _worn(duel._ui.detail_art)])
		duel._cancel_interaction()
	# One that has been on the table stays its owner's, in whoever's Gutter it lies
	var v: CardView = duel._new_view(CardDB.get_card(boss).merged({"uid": 9990}, true), "opponent", true)
	duel.duel.sides.player.gutter.append(v.card)
	duel.counts = duel.duel._counts()
	duel._update_gutter_tops()
	_check(_worn(duel._pile_backs["player:gutter"].rect) == [pop, 0], "a rival's card in your Gutter: theirs")
	# ...and a card nobody has seen yet says nothing (a hidden card of a rival's hand, then knocked into the Gutter)
	duel._new_view({"uid": 9991}, "opponent", false)
	_check(int(duel._look_of(CardDB.get_card(boss).merged({"uid": 9991}, true), "opponent").cover == "pop") == 1, "a hidden card, once it's known")
	duel._show_card_choice({"side": "player", "prompt": "Choose", "options": [{"id": "a", "label": "A", "card": CardDB.get_card(boss).merged({"uid": 9992}, true)}, {"id": "skip", "label": "SKIP"}]})
	var b: TextureButton = duel._menu.find_children("*", "TextureButton", true, false)[0]
	_check(_worn(b) == [noir, 2], "among cards to choose from: %s" % [_worn(b)])
	duel._cancel_interaction()
	duel._callout(CardDB.get_card(boss), "Words", "player")
	var cut: Array = duel._ui.callout.find_children("*", "Polygon2D", true, false).filter(func(p): return p.material is ShaderMaterial)
	_check(cut.size() == 1 and _worn(cut[0])[0] == noir, "in an ability's call-out")
	var play: Object = load("res://scripts/ui/play_of_match.gd").new()
	var shown: CardView = play._card(v.card, "player")
	_check(shown.cover == "pop" and str(CardView.cover_uids[9990]) == "pop", "in Play of the Match, and known after it")
	shown.free()
	if play is Node:
		play.free()
	await get_tree().process_frame


## What a picture of a card wears: [its cover, its veteran's rank]
func _worn(on: CanvasItem) -> Array:
	var m := on.material as ShaderMaterial
	return [int(m.get_shader_parameter("cover")), int(str(m.get_meta("vet", "0")).get_slice(" ", 0))] if m else []


func _view(duel: Node, side: String, id: String, vets: Dictionary) -> CardView:
	duel._vets[side] = vets
	var c := CardDB.get_card(id).duplicate(true)
	c.uid = 9000 + randi() % 900
	return duel._new_view(c, side, true)


func _zoom(c: Dictionary) -> Control:
	UI.card_zoom(self, c)
	return get_child(get_child_count() - 1)


## Steps to the next level: the new zoom.
func _step(z: Control) -> Control:
	var e := InputEventKey.new()
	e.keycode = KEY_RIGHT
	e.pressed = true
	z.gui_input.emit(e)
	return get_child(get_child_count() - 1)


func _mat(z: Control) -> ShaderMaterial:
	return z.get_child(0).material


func _vet(z: Control) -> int:
	return int(str(_mat(z).get_meta("vet", "0")).get_slice(" ", 0))


func _cover(z: Control) -> int:
	return int(_mat(z).get_shader_parameter("cover"))


func _says(z: Node, words: String) -> bool:
	if z is Label and words in z.text:
		return true
	return z.get_children().any(func(k): return _says(k, words))


func _check(ok: bool, what: String) -> void:
	print(("  ok  " if ok else "  WRONG  ") + what)
	_bad += int(not ok)
