extends Node
## The Daily Puzzles on the game's own rules: every board of shared/puzzles.json laid out here as on the server, and its
## answer played as the match screen plays it, the hard CPU answering for the rival. Each has to win here too, move for move
## (the server checks them with shared/puzzles.js: shared/puzzles.test.mjs).
##   godot --headless --path godot res://tests/puzzle_test.tscn

func _ready() -> void:
	var file := ProjectSettings.globalize_path("res://").path_join("../shared/puzzles.json")
	var all: Array = JSON.parse_string(FileAccess.get_file_as_string(file)).puzzles
	var Puzzle: GDScript = load("res://scripts/duel/puzzle.gd")
	var bad := 0
	var said := {}
	for p in all:
		var d: DuelState = Puzzle.board(p)
		var why := ""
		if d.active != "player" or d.phase != "deployment" or int(d.sides.opponent.morale) != int(p.sides.opponent.morale):
			why = "laid out wrong"
		for a in p.answer:
			if str(a.kind) != "next" and not said.has(a.kind):
				said[a.kind] = Puzzle.say(d, a)
			_rival(d)
			if d.winner != "" or why != "":
				break
			if not d.do_action("player", a):
				why = "%s refused" % JSON.stringify(a)
		_rival(d)
		if why == "" and d.winner != "player":
			why = "not won: %d Morale left" % int(d.sides.opponent.morale)
		if why != "":
			bad += 1
			print("puzzle %d: %s" % [int(p.id), why])
	for k in said:
		print("  %s: \"%s\"" % [k, said[k]])
	print("%d puzzles, %d wrong" % [all.size(), bad])
	get_tree().quit(1 if bad else 0)


func _rival(d: DuelState) -> void:
	for i in 50:
		if d.winner != "" or d.pending.is_empty() or d.pending.side != "opponent":
			return
		if not d.do_action("opponent", DuelAI.choose(d, "opponent", "hard")):
			return
