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
	duel.queue_free()

	# On its way to the panel, or not (the grid on the left, the panel at 1380)
	var panel := Rect2(1380, 190, 520, 790)
	for t in [[Vector2(300, 700), Vector2(390, 690), 1, "straight across"], [Vector2(300, 900), Vector2(380, 860), 1, "across and up"],
			[Vector2(300, 700), Vector2(210, 700), -1, "the other way"], [Vector2(300, 700), Vector2(305, 620), -1, "up the grid"],
			[Vector2(300, 700), Vector2(303, 701), 0, "resting"], [Vector2(1300, 500), Vector2(1400, 500), 1, "there"]]:
		_check(HoverAim.way(t[0], t[1], panel) == t[2], "the pointer: " + t[3])
	print("looks: %s" % ("ok" if _bad == 0 else "%d wrong" % _bad))
	get_tree().quit(0 if _bad == 0 else 1)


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
