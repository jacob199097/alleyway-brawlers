extends SceneTree
## The attack forecast (scripts/duel/forecast.gd) against what the rules then do: CPU against CPU, and every attack that
## the forecast is sure of must meet with its numbers, do what it says and cost the Morale it says.
## Run:  godot --headless --path godot --script res://tests/forecast_test.gd [-- <games> [<the first one's number>]]

const Forecast := preload("res://scripts/duel/forecast.gd")
const Golden := preload("res://tests/export_golden.gd")   # (its made-up effects: every kind there is)


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var games := int(args[0]) if not args.is_empty() else 240
	var starters: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
	var clans: Array = starters.keys()
	var first := int(args[1]) if args.size() > 1 else 0
	var rng := RandomNumberGenerator.new()
	var seen := {"sure": 0, "unsure": 0, "wrong": 0}
	var results := {}
	for g in range(first, first + games):
		rng.seed = 500 + g
		seed(500 + g)
		var setup := {"decks": {}, "hideouts": {}, "leaders": {}}
		var base := DuelAI.test_setup()
		for side in ["player", "opponent"]:
			if g % 3 == 0:   # made-up effects on the test deck
				var deck: Array = base.decks.player.duplicate(true)
				for i in deck.size():
					if CardDB.get_card(deck[i]).get("cardType", "") == "gang_member":
						deck[i] = {"id": deck[i], "effectKey": "", "effects": Golden.FX_SAMPLES[rng.randi_range(0, Golden.FX_SAMPLES.size() - 1)]}
				setup.decks[side] = deck
				setup.hideouts[side] = base.hideouts.player.duplicate(true)
				setup.leaders[side] = base.leaders.player
			else:   # the clans' own
				var s: Dictionary = starters[clans[rng.randi_range(0, clans.size() - 1)]]
				setup.decks[side] = _cards(s.deck)
				setup.hideouts[side] = _cards(s.hideout)
				setup.leaders[side] = s.leader
			setup.decks[side].shuffle()
		var rules := {}
		if g % 4 == 1:
			rules.arena_bonus = Golden.ARENA_BONUSES[(g / 4) % Golden.ARENA_BONUSES.size()]
		if g % 5 == 2:
			rules.weather = Golden.WEATHER_FRONTS[(g / 5) % Golden.WEATHER_FRONTS.size()]
		var d := DuelState.new(setup.decks, setup.hideouts, setup.leaders, "player", g + 1, rules)
		d.start()
		d.take_events()
		var steps := 0
		while d.winner == "" and steps < 3000 and d.turn < 80:
			steps += 1
			var side: String = d.pending.side if not d.pending.is_empty() else d.active
			var a := DuelAI.choose(d, side)
			if a.is_empty():
				break
			var foe := DuelState.other(side)
			var f := {}
			var was := {}
			if a.kind == "attack":
				var before := var_to_str([d.sides[side].field, d.sides[foe].field])
				f = Forecast.of(d, side, int(a.from), int(a.target), foe)
				if before != var_to_str([d.sides[side].field, d.sides[foe].field]):
					print("CHANGED THE GAME: %s" % f)
					seen.wrong += 1
				was = {"theirs": int(d.sides[foe].morale)}
			if not d.do_action(side, a):
				break
			var evs := d.take_events()
			if f.is_empty():
				continue
			if f.luck or f.maybe or f.hidden or not d.pending.is_empty():
				seen.unsure += 1
				continue
			seen.sure += 1
			results[f.result] = int(results.get(f.result, 0)) + 1
			var why := _compare(f, evs, side, foe, int(a.from), int(a.target))
			if f.win != (int(was.theirs) - f.hurt <= 0) or (f.win and d.winner == ""):
				why = "the match didn't end"
			if why != "":
				seen.wrong += 1
				if seen.wrong <= 12:
					print("WRONG game %d turn %d: %s  %s" % [g, d.turn, why, f])
	print("attacks: %d sure, %d not sure, %d wrong  %s" % [seen.sure, seen.unsure, seen.wrong, results])
	quit(0 if seen.wrong == 0 and seen.sure > 200 else 1)


## [[card, how many], ...] → every card
func _cards(list: Array) -> Array:
	var out: Array = []
	for x in list:
		for i in int(x[1]):
			out.append(x[0])
	return out


## "" when it went as forecast. (Only up to what the brawl itself did: effects set off by it come after.)
func _compare(f: Dictionary, evs: Array, side: String, foe: String, from: int, target: int) -> String:
	var at := -1
	for i in evs.size():
		if evs[i].type == "clash":
			at = i
			break
	if at < 0:
		return "no clash"
	var c: Dictionary = evs[at]
	if int(c.att) != f.att or (int(c.def) != f.def and f.result != "direct"):
		return "met with %d against %d" % [c.att, c.def]
	var hurt := {side: 0, foe: 0}
	var fell := {side: "", foe: ""}
	for i in range(at + 1, evs.size()):
		var ev: Dictionary = evs[i]
		match str(ev.type):
			"damage":
				if hurt[ev.side] == 0 and fell[side] == "" and fell[foe] == "":   # (the brawl's own comes before anyone falls)
					hurt[ev.side] = int(ev.amount)
			"downed", "ko":
				if int(ev.slot) != (from if ev.side == side else target):   # (another card: an effect's doing)
					continue
				if fell[ev.side] == "":
					fell[ev.side] = "down" if ev.type == "downed" else "ko"
			"leader_down":
				fell[ev.side] = "leader_down"
			"effect", "turn", "phase":   # (once the target is down: something else's doing)
				if ev.type != "effect" or fell[foe] != "" and (f.mine == "" or fell[side] != "") and not ("shield" in str(ev.text) or "stays standing" in str(ev.text) or "RECKLESS" in str(ev.text)):
					break
	if hurt[foe] != f.hurt:
		return "it took %d Morale" % hurt[foe]
	if hurt[side] != f.cost:
		return "it cost %d Morale" % hurt[side]
	var want: String = {"ko": "ko", "tie": "", "leader_down": "leader_down", "down": "down"}.get(f.result, "")
	if f.result != "tie" and fell[foe] != want:
		return "the target: %s" % fell[foe]
	if fell[side] != f.mine:
		return "the attacker: %s" % fell[side]
	return ""
