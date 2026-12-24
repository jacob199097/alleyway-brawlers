extends Node
## Living card art (scripts/ui/live_art.gd): every line in data/live_art.json can be read, has its layers and is of a
## card that exists; a card comes alive, and goes still with Animated Card Art off, in Photosensitive mode or for a
## player who doesn't own its animated version.
##   godot --headless --path godot res://tests/live_test.tscn

const Live := preload("res://scripts/ui/live_art.gd")
var _bad := 0


func _check(ok: bool, what: String) -> void:
	if not ok:
		_bad += 1
		printerr("FAIL  ", what)


func _ready() -> void:
	var lines: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/live_art.json")).cards
	var art := FileAccess.file_exists("res://assets/live/fx.webp.import")   # (GitHub has no art: only the words are checked there)
	for id in lines:
		var card := CardDB.get_card(id)
		_check(not card.is_empty(), "%s: no such card" % id)
		if art:
			_check(Live.has(id), "%s has no layers in assets/live" % id)
		var want := {"s": 0, "z": 0}
		for item in str(lines[id]).split(";"):
			var w := item.strip_edges().split(" ", false)
			if w.is_empty():
				_check(false, "%s: an empty item" % id)
				continue
			if Live.SPRITES.has(w[0]):
				want.s += 1
			elif Live.ZONES.has(w[0]):
				want.z += 1
			else:
				_check(Live.AIR.has(w[0]) or w[0] in ["drop", "deep", "still", "clean"], "%s: %s?" % [id, w[0]])
			if w[0] == "drop":
				for p in w[1].split(","):
					_check(Live.PROPS.has(p), "%s: drop %s?" % [id, p])
		var got := Live.read(lines[id])
		_check(got.live_n == want.s and got.live_zn == want.z, "%s: %d of %d effects, %d of %d zones read" % [id, got.live_n, want.s, got.live_zn, want.z])
	for c in CardDB.all().values():
		if c.get("artFx") is Dictionary:
			_check(lines.has(c.id), "%s (%s) is animated but has no line: it falls back to its artFx" % [c.id, c.get("name")])
	if art:
		await _on_and_off(str(lines.keys()[0]))
	_veterans(art)
	print("Living art: %d cards, %d problems" % [lines.size(), _bad])
	get_tree().quit(1 if _bad else 0)


## Veteran cards (scripts/ui/veteran_look.gd): every clan's metalwork is there, every living card has places for its scars,
## off its name and its words, and the figures said to step out have their outlines.
func _veterans(art: bool) -> void:
	var Vet := UI.VeteranLook
	var told: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/veteran_cards.json")).cards
	for c in CardDB.all().values():
		var style := str(Vet.style_of(c).style)
		if art:
			for t in 3:
				_check(ResourceLoader.exists("res://assets/veteran/%s_%d.webp" % [style, t + 1]), "%s: no metalwork %s %d" % [c.id, style, t + 1])
		for m in Vet.scars_of(c.id):
			_check(m.w >= 0.0 and m.w < 8.0 and absf(m.z) > 0.03 and absf(m.x) < 0.45, "%s: a scar out of place: %s" % [c.id, m])
	for id in told:
		_check(not CardDB.get_card(id).is_empty(), "%s: veteran directions for no such card" % id)
		_check(told[id].get("scars", []).size() == 2, "%s: no places for its scars" % id)
		if art and told[id].has("out"):
			_check(ResourceLoader.exists("res://assets/live/%s_c.webp" % id), "%s steps out, but has no outline" % id)
	if art:
		for id in told:
			_check(told[id].has("out") or not ResourceLoader.exists("res://assets/live/%s_c.webp" % id), "%s has an outline it doesn't use" % id)


func _on_and_off(id: String) -> void:
	var was := [Game.settings.get("card_motion", true), Game.settings.get("photosensitive", false)]
	Game.settings.card_motion = true
	Game.settings.photosensitive = false
	var c := CardDB.get_card(id)
	var m := UI.card_material(Vector2(300, 424), 3, c, true)
	for i in 600:
		if m.shader == Live.LIVE:
			break
		await get_tree().process_frame
	_check(m.shader == Live.LIVE and m.get_shader_parameter("live_depth") is Texture2D, "an animated card comes alive")
	UI.rarity_fx(m, 3)
	_check(m.shader == Live.FLAT, "a card whose animated version isn't owned is still")
	for off in [["card_motion", false], ["photosensitive", true]]:
		Game.settings[off[0]] = off[1]
		UI.rarity_fx(m, 3, 0.0, c)
		await get_tree().process_frame
		_check(m.shader == Live.FLAT and float(m.get_shader_parameter("art_anim")) == 0.0, "%s: %s keeps it still" % off)
		Game.settings[off[0]] = not off[1]
	UI.rarity_fx(m, 3, 0.0, c)   # (asked for, and let go before it arrives)
	UI.rarity_fx(m, 3)
	for i in 5:
		await get_tree().process_frame
	_check(m.shader == Live.FLAT, "a card let go stays still")
	Game.settings.card_motion = was[0]
	Game.settings.photosensitive = was[1]
