extends Node
## What Story Mode's foes and the Turf Defense bosses say in a match (scripts/duel/foe_talk.gd): every line in the data
## fits its balloon, on a PC and a phone, and the balloon stays clear of what's under it; and they speak when they should.
##   godot --headless --path godot res://tests/foe_talk_test.tscn

const FoeTalk := preload("res://scripts/duel/foe_talk.gd")
const Balloon := preload("res://scripts/ui/comic_balloon.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
## [the letters' size, how wide alone, how wide together, how low it may hang]: a PC, a wide phone, a tablet (its screen
## has no room at the sides). What's under it is the list of phases, which may be covered for a moment; its button
## (from 547 down) may not.
const SCREENS := [[21, 330.0, 364.0, 430.0], [25, 470.0, 470.0, 430.0], [25, 330.0, 364.0, 500.0]]

var fails := 0


## As much of the duel screen as they need.
class Match extends Node2D:
	var _panels := {"player": {"shown": 6000.0}, "opponent": {"shown": 6000.0}}
	var _mode := ""
	var _playing := false
	var _right := 0.0
	var duel := {"winner": "", "active": "player"}
	var ui := Control.new()
	var overlay := Control.new()
	func _init() -> void:
		add_child(ui)
		ui.add_child(overlay)
	func _max_morale(_side: String) -> float:
		return 6000.0


func _ready() -> void:
	_lines_fit()
	_speaks()
	print("foe talk: ", "ok" if fails == 0 else "%d wrong" % fails)
	get_tree().quit(1 if fails else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		fails += 1
		print("WRONG: ", what)


func _lines_fit() -> void:
	var voices: Dictionary = Cutscene.comic().voices
	var foes: Array = []   # [who, voice, lines, how it's fought: 1 alone, 2 together]
	for c in Cutscene.story().campaigns:
		for i in c.chapters.size():
			var ch: Dictionary = c.chapters[i]
			for way in [1, 2]:
				foes.append(["%s %d" % [c.clan, i + 1], str(voices.get(ch.foe.who, "say")), ch.lines, way])
	for b in JSON.parse_string(FileAccess.get_file_as_string("res://data/bosses.json")).bosses:
		foes.append([b.id, "say", b.lines, 2])
	var n := 0
	for f in foes:
		var all: Array = [f[2].low] + f[2].intro + ([f[2].player_out] if f[2].has("player_out") else [])
		for v in f[2].chat.values():
			all.append_array(v if v is Array else v.values() if v is Dictionary else [v])
		for text in all:
			for s in SCREENS:
				var letters: int = s[0]
				var wide: float = s[f[3]]
				n += 1
				var shape := FoeTalk.shape_of(text, f[1])
				var sz := FoeTalk.size_of(text, shape, letters, wide)
				var b: Control = Balloon.make(text, shape, "X", Color.RED, Rect2(Vector2.ZERO, sz), Vector2.INF, letters)
				add_child(b)
				_check(b._text.get_content_height() <= b._text.size.y + 1.0, "%s: \"%s\" spills out of its balloon" % [f[0], text])
				_check(252.0 + sz.y <= s[3], "%s: \"%s\" hangs too low (%d)" % [f[0], text, 252 + sz.y])
				_check(sz.x <= wide + 1.0, "%s: \"%s\" is too wide (%d)" % [f[0], text, sz.x])
				b.free()
	print(n, " balloons measured")


func _speaks() -> void:
	var m := Match.new()
	add_child(m)
	var talk := FoeTalk.new()
	var chat := {"me": "ME", "lose": "LOSE", "finish": "FINISH", "cards": {"card_x": "CARD"}, "ko": ["KO"], "hit": ["HIT"], "twist": ["TWIST"], "idle": ["IDLE"]}
	talk.setup(m, {"name": "Foe", "portrait": "card_foe", "lines": {"intro": ["ONE", "TWO"], "chat": chat}}, Color.RED, "opponent")
	m.add_child(talk)
	talk.greet = ["ONE", "TWO"]
	var said := func(ev: Dictionary) -> String:   # (what an event has them want to say)
		talk._next = {}
		talk.hear(ev)
		return str(talk._next.get("text", ""))
	_check(said.call({"type": "turn", "side": "player"}) == "ONE", "opens as the first turn starts")
	_check(said.call({"type": "turn", "side": "player"}) == "", "the second line waits for their own turn")
	_check(said.call({"type": "turn", "side": "opponent"}) == "TWO", "and comes then")
	_check(said.call({"type": "summon", "side": "opponent", "card": {"id": "card_x"}}) == "CARD", "a line for a card they play")
	_check(said.call({"type": "summon", "side": "player", "card": {"id": "card_x"}}) == "", "none for yours")
	_check(said.call({"type": "set", "side": "opponent"}) == "", "none for one face down")
	_check(said.call({"type": "summon", "side": "opponent", "card": {"id": "card_foe"}}) == "ME", "themselves on the field")
	_check(said.call({"type": "damage", "side": "player", "amount": 500, "morale": 900}) == "FINISH", "you're nearly out")
	_check(said.call({"type": "damage", "side": "player", "amount": 900, "morale": 0}) == "", "nothing over the last blow")
	# One line at a time, each once
	talk._next = {}
	talk.hear({"type": "summon", "side": "opponent", "card": {"id": "card_x"}})
	talk._t += 1.0
	talk._process(0.0)
	_check(talk._now != null and talk._said.has("CARD"), "it's said")
	_check(said.call({"type": "summon", "side": "opponent", "card": {"id": "card_x"}}) == "", "once a match")
	talk.say("LOW")
	talk.hear({"type": "summon", "side": "opponent", "card": {"id": "card_foe"}})
	_check(str(talk._next.get("text", "")) == "LOW", "what matters most waits its turn first")
	m.duel.winner = "player"
	talk._process(0.0)
	_check(talk._next.is_empty() and talk._now == null, "quiet once it's over")
	m.free()
