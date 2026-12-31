extends Node
## The deck builder's helpers: AUTO-FILL's decks (scripts/ui/deck_maker.gd) can be played, look like decks, and hold their own against the
## clans' starters; SUITS THIS DECK puts what a deck asks for first; TRY A HAND's odds are the ones a shuffled deck shows.
##   godot --headless --path godot res://tests/deck_test.tscn [-- <matches>]

const DeckMaker := preload("res://scripts/ui/deck_maker.gd")
const TryHand := preload("res://scripts/ui/try_hand.gd")

var _bad := 0
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = 7
	seed(7)
	var args := OS.get_cmdline_user_args()
	var matches := int(args[0]) if not args.is_empty() else 60
	var starters: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
	var clans: Array = starters.keys()
	var won := 0.0
	var played := 0
	var longest := 0
	for g in maxi(matches, clans.size() * 2):
		var clan: String = clans[g % clans.size()]
		var st: Dictionary = starters[clan]
		var owned := _collection(st, g % 3)
		var start: Array = [] if g % 4 else _spread(st.deck).slice(0, 9)   # (some begun already)
		var at := Time.get_ticks_msec()
		var deck: Array = start + DeckMaker.new(clan, st.leader, start, owned).fill(40)
		longest = maxi(longest, Time.get_ticks_msec() - at)
		_check(clan, deck, start, owned)
		if g < matches:
			var other: Dictionary = starters[clans[(g + 1 + _rng.randi_range(0, clans.size() - 2)) % clans.size()]]
			won += _play({"deck": deck, "hideout": _hideout(deck, owned), "leader": st.leader},
				{"deck": _spread(other.deck), "hideout": _spread(other.hideout), "leader": other.leader}, g)
			played += 1
	print("decks made in at most %d ms; won %.1f of %d against the clans' starters" % [longest, won, played])
	if played >= 60 and won < played * 0.28:   # (about half; a run of 60 is some 6% either way)
		_wrong("AUTO-FILL's decks lose too often")
	_order(starters, clans)
	_hands(starters[clans[0]])
	print("deck helpers: %s" % ("all good" if _bad == 0 else "%d WRONG" % _bad))
	get_tree().quit(0 if _bad == 0 else 1)


func _wrong(what: String) -> void:
	_bad += 1
	print("WRONG: ", what)


func _spread(list: Array) -> Array:
	var out: Array = []
	for pair in list:
		for i in int(pair[1]):
			out.append(str(pair[0]))
	return out


## How: 0 the starter and some packs' worth of cards, 1 many more, 2 three of everything.
func _collection(st: Dictionary, how: int) -> Dictionary:
	var own := {}
	var all: Array = CardDB.all().keys().filter(func(id):
		var c := CardDB.get_card(id)
		return str(c.get("cardType", "")) != "leader" and not c.get("token", false))
	if how == 2:
		for id in all:
			own[id] = 3
		return own
	for id in _spread(st.deck) + _spread(st.hideout):
		own[id] = int(own.get(id, 0)) + 1
	for i in (75 if how == 0 else 300):
		var id: String = all[_rng.randi_range(0, all.size() - 1)]
		own[id] = int(own.get(id, 0)) + 1
	return own


func _hideout(deck: Array, owned: Dictionary) -> Array:
	var out: Array = []
	var seen := {}
	for id in deck:
		var line := CardDB.striver_line(id)
		if seen.has(id) or line.is_empty():
			continue
		seen[id] = true
		for up in line.slice(1):
			for i in mini(3, int(owned.get(up, 0))):
				out.append(up)
	return out


func _check(clan: String, deck: Array, start: Array, owned: Dictionary) -> void:
	if deck.size() != 40 or deck.slice(0, start.size()) != start:
		_wrong("%s: %d cards, or what was in it is gone" % [clan, deck.size()])
	var units := 0
	var cost := 0
	var heavies := 0
	for id in deck:
		var c := CardDB.get_card(id)
		if deck.count(id) > mini(3, int(owned.get(id, 0))):
			_wrong("%s: too many of %s" % [clan, id])
		if not str(c.get("clan", "")) in [clan, CardDB.NEUTRAL] or str(c.get("cardType", "")) == "leader" or c.get("token", false):
			_wrong("%s: %s can't be in it" % [clan, id])
		if str(c.get("cardType", "")) == "gang_member":
			units += 1
			if int(c.get("level", 1)) > 1:
				_wrong("%s: %s belongs in the Hideout" % [clan, id])
			heavies += 1 if DuelState.needs_tribute(c) else 0
		cost += int(c.get("authority", 1))
	if units < 24 or units > 36 or heavies > 7 or cost > 40 * 3.4:
		_wrong("%s: %d characters, %d Heavies, Authority %.1f on average" % [clan, units, heavies, cost / 40.0])


func _play(a: Dictionary, b: Dictionary, g: int) -> float:
	for x in [a, b]:
		x.deck.shuffle()
	var d := DuelState.new({"player": a.deck, "opponent": b.deck}, {"player": a.hideout, "opponent": b.hideout},
		{"player": a.leader, "opponent": b.leader}, "player" if g % 2 else "opponent", g + 1, {})
	d.start()
	d.take_events()
	for i in 1500:
		if d.winner != "":
			break
		var side: String = d.pending.side if not d.pending.is_empty() else d.active
		var act := DuelAI.choose(d, side)
		if act.is_empty() or not d.do_action(side, act):
			if not d.do_action(side, {"kind": "next"}):
				break
		d.take_events()
	return 1.0 if d.winner == "player" else (0.0 if d.winner != "" else 0.5)


## A card whose status the deck is full of comes before the same clan's middle card, and one with every copy in comes last.
func _order(starters: Dictionary, clans: Array) -> void:
	for clan in clans:
		var st: Dictionary = starters[clan]
		var owned := _collection(st, 2)
		var deck := _spread(st.deck)
		var maker := DeckMaker.new(clan, st.leader, deck, owned)
		var ids: Array = owned.keys().filter(func(id): return maker._usable(id))
		var s := maker.scores(ids)
		ids.sort_custom(func(x, y): return s[x] > s[y])
		var full: Array = ids.filter(func(id): return deck.count(id) >= 3)
		if not full.is_empty() and ids.find(full[0]) < ids.size() - full.size():
			_wrong("%s: a card that's all in isn't last" % clan)
		var top: Array = ids.slice(0, 20)
		var said := ids.map(func(id): return maker.why(id)).filter(func(w): return w != "")
		if top.filter(func(id): return str(CardDB.get_card(id).get("clan", "")) == clan).size() < 12:
			_wrong("%s: the cards said to suit it best aren't its own" % clan)
		print("  %s: %s  (%d say why: %s)" % [clan, ", ".join(top.slice(0, 5).map(func(id): return str(CardDB.get_card(id).name))), said.size(), said[0] if not said.is_empty() else "-"])


func _hands(st: Dictionary) -> void:
	var deck := _spread(st.deck).map(func(id): return {"art_url": id})
	var told := TryHand.chances(deck)
	var seen := [0, 0]
	for i in 4000:
		deck.shuffle()
		for t in 2:
			if deck.slice(0, 5 + t).any(func(e):
				var c := CardDB.get_card(e.art_url)
				return str(c.get("cardType", "")) == "gang_member" and TryHand.playable(c, t + 1)):
				seen[t] += 1
	for t in 2:
		if absf(seen[t] / 40.0 - told[t]) > 3.0:
			_wrong("TRY A HAND says %d%%, a shuffled deck %.1f%%" % [told[t], seen[t] / 40.0])
	if TryHand.chances([]) != Vector2i.ZERO:
		_wrong("an empty deck's odds")
