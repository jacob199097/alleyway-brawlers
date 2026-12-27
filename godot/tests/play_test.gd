extends Node
## The Play of the Match (scripts/ui/play_of_match.gd): both players' games must pick the same turn. CPU against CPU, every
## event told to each of them as a real match tells it (what's hidden left out, the names "player" and "opponent" their own
## way round), and the two picks compared.
## Run:  godot --headless --path godot res://tests/play_test.tscn [-- <games>]

const Play := preload("res://scripts/ui/play_of_match.gd")
const View := preload("res://scripts/near/near_view.gd")
const NAMES := {
	"player": {"player": "player", "opponent": "opponent"},
	"opponent": {"player": "opponent", "opponent": "player"},
}


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var games := int(args[0]) if not args.is_empty() else 60
	var starters: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
	var clans: Array = starters.keys()
	var rng := RandomNumberGenerator.new()
	var plays := 0
	var ended := 0   # (plays that won the match)
	var wrong := 0
	var ways := {}
	for g in games:
		rng.seed = 900 + g
		seed(900 + g)
		var setup := {"decks": {}, "hideouts": {}, "leaders": {}}
		for side in ["player", "opponent"]:
			var s: Dictionary = starters[clans[rng.randi_range(0, clans.size() - 1)]]
			setup.decks[side] = _cards(s.deck)
			setup.hideouts[side] = _cards(s.hideout)
			setup.leaders[side] = s.leader
			setup.decks[side].shuffle()
		var d := DuelState.new(setup.decks, setup.hideouts, setup.leaders, "player", g + 1, {})
		var logs := {"player": {}, "opponent": {}}
		var last := {"player": {}, "opponent": {}}
		d.start()
		_tell(d.take_events(), {}, logs, last)
		var steps := 0
		while d.winner == "" and steps < 3000 and d.turn < 80:
			steps += 1
			var side: String = d.pending.side if not d.pending.is_empty() else d.active
			var a := DuelAI.choose(d, side)
			if a.is_empty():
				break
			var was := {}
			for s in ["player", "opponent"]:
				was[s] = {"leader": d.sides[s].leader, "field": d.sides[s].field.duplicate()}
			if not d.do_action(side, a):
				break
			_tell(d.take_events(), was, logs, last)
		var mine := Play.best(logs.player)
		var theirs := Play.best(logs.opponent)
		var why := _compare(mine, theirs)
		if why != "":
			wrong += 1
			print("WRONG game %d: %s" % [g, why])
		elif not mine.is_empty():
			plays += 1
			ended += 1 if mine.last else 0
			ways[mine.side] = int(ways.get(mine.side, 0)) + 1
	print("%d games: %d with a play, the same for both (%d of them won the match; %s), %d not the same" % [games, plays, ended, ways, wrong])
	get_tree().quit(0 if wrong == 0 and plays > games / 2 and ways.size() == 2 else 1)


## The events of one action, told to both.
func _tell(events: Array, was: Dictionary, logs: Dictionary, last: Dictionary) -> void:
	for e in events:
		for viewer in NAMES:
			var ev: Dictionary = View.rename(View.event_for(e, viewer), NAMES[viewer])
			var seen := {}
			match str(ev.get("type", "")):   # (as duel.gd _note_play)
				"summon", "hustle":
					last[viewer] = {"card": ev.card, "side": ev.side}
				"clash":
					var foe := str(ev.get("foe", DuelState.other(ev.side)))
					seen = {"foe": foe, "from": _at(was, viewer, ev.side, ev.from), "target": _at(was, viewer, foe, ev.target)}
				"damage", "ko":
					seen = {"played": last[viewer]}
			Play.note(logs[viewer], ev, seen)


## The card in a slot before the action, as the viewer calls the sides.
func _at(was: Dictionary, viewer: String, side: String, slot) -> Dictionary:
	if was.is_empty():
		return {}
	var s: Dictionary = was[NAMES[viewer][side]]
	if slot is int and slot >= 0 and slot < s.field.size():
		return s.field[slot] if s.field[slot] != null else {}
	return s.leader if slot is int and slot == DuelState.LEADER else {}


func _compare(mine: Dictionary, theirs: Dictionary) -> String:
	if mine.is_empty() != theirs.is_empty():
		return "only one of them has a play"
	if mine.is_empty():
		return ""
	if NAMES.opponent[mine.side] != theirs.side:
		return "whose: %s and %s" % [mine.side, theirs.side]
	for k in ["turn", "worth", "damage", "kos", "last"]:
		if mine[k] != theirs[k]:
			return "%s: %s and %s" % [k, mine[k], theirs[k]]
	var a: Dictionary = Play.star(mine)
	var b: Dictionary = Play.star(theirs)
	return "" if a.damage == b.damage and a.ko == b.ko and a.card.get("uid") == b.card.get("uid") else "another blow of it"


## [[card, how many], ...] → every card
func _cards(list: Array) -> Array:
	var out: Array = []
	for x in list:
		for i in int(x[1]):
			out.append(x[0])
	return out
