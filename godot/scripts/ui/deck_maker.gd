extends RefCounted
## Which cards go well in a deck: AUTO-FILL's picks, a card at a time, and the deck builder's SUITS THIS DECK order.
## A card counts for more where the deck is short of its kind (UNITS, HUSTLES, AMBUSHES), when it's strong for what it costs, when it's
## the deck's own clan's, when a Striver's next levels are there to promote to, and when it does what other cards in the deck ask for (tags).
## The numbers are the best of some fifty tried, thousands of matches each: picked from a whole collection, its decks win about half
## of theirs against the clans' starters. (The strongest cards first, as it was, made decks of Heavies that won three in ten.)
## Test: tests/deck_test.tscn.

const UNITS := [0, 11, 7, 6, 4, 2, 0, 1]   # how many characters of each Authority a deck of 40 wants (the last: 7 and up)
const HUSTLES := 3
const AMBUSHES := 6
const FAIR := [0, 900, 1600, 2370, 2750, 3500, 4400, 6200]   # ATK + DEF that's usual for each Authority
## What a leader's AWAKEN condition asks the deck for (card data's awakenCondition -> a tag)
const AWAKENS := {"gutter": "gutter", "hustles": "hustle", "promoted": "striver", "chars": "crowd", "plunder": "plunder", "luck": "luck", "rescues": "rescue"}
const STATUSES := ["burn", "shock", "poison", "bleed", "freeze", "stasis", "stun", "blind", "confuse", "corrode", "suppress", "brittle", "charm"]
const FULL := -50.0   # (a card whose every copy is in already comes last in the order)

var clan := ""
var _owned := {}      # card id -> how many copies there are to use
var _in := {}         # card id -> how many are in the deck
var _units := [0, 0, 0, 0, 0, 0, 0, 0]
var _effects := {"hustle": 0, "ambush": 0}
var _gives := {}      # what the deck's cards do (tags) -> how many do it
var _wants := {}      # what they ask for -> how many ask
var _size := 0

static var _tags := {}   # card id -> tags()


## deck: card ids, one a copy; owned: card id -> copies; leader: its card id, or "".
func _init(of_clan: String, leader: String, deck: Array, owned: Dictionary) -> void:
	clan = of_clan
	_owned = owned
	for id in deck:
		_put(str(id))
	if leader != "":
		_count(leader, 3)


## The cards to add (ids, one a copy) for a deck of `size`; fewer when the collection runs out.
func fill(size: int) -> Array:
	var pool := _owned.keys().filter(func(id): return _usable(id))
	var worth := {}
	for id in pool:
		worth[id] = _worth(id)
	var out: Array = []
	while _size < size:
		var best := ""
		var top := -INF
		for id: String in pool:
			if int(_in.get(id, 0)) >= mini(3, int(_owned[id])):
				continue
			var s: float = worth[id] + _room(id) + 0.2 * _fits_in(id)
			if s > top:
				top = s
				best = id
		if best == "":
			break
		_put(best)
		out.append(best)
	return out


## How well each of these cards would suit the deck as it is: card id -> a number, the higher the better. hideout: the card ids
## in the Hideout, one a copy.
func scores(ids: Array, hideout: Array = []) -> Dictionary:
	var out := {}
	var hidden := {}
	for id in hideout:
		hidden[id] = int(hidden.get(id, 0)) + 1
	for id in ids:
		id = str(id)
		var line := CardDB.striver_line(id)
		if not line.is_empty() and line[0] != id:   # (a Striver's higher level waits in the Hideout: worth having when its first is in the deck)
			out[id] = 4.0 - line.find(id) if _in.has(line[0]) else -4.0
			if int(hidden.get(id, 0)) >= mini(3, int(_owned.get(id, 0))):
				out[id] += FULL
		else:
			out[id] = _worth(id) + _room(id) + _fits_in(id) + (FULL if int(_in.get(id, 0)) >= mini(3, int(_owned.get(id, 0))) else 0.0)
	return out


## What it has to do with the deck so far, in words ("" when nothing): "Works with 5 cards here that BURN".
func why(id: String) -> String:
	var most := 0
	var what := ""
	for w in tags(id).wants:
		if int(_gives.get(w, 0)) > most and w != "crowd":
			most = int(_gives[w])
			what = w
	if most < 2:
		return ""
	var words := {"gutter": "fill your Gutter", "hustle": "are Hustles", "plunder": "PLUNDER", "down": "leave enemies Downed", "rescue": "RESCUE characters", "hand": "draw cards",
		"dead": "sacrifice characters", "st:any": "give enemies a status"}
	return "Works with %d cards here that %s" % [most, words.get(what, what.trim_prefix("st:").to_upper())]


## Whether it can go in the deck: the clan's or Neutral, and not a leader, a token or a Striver's higher level.
func _usable(id: String) -> bool:
	var c := CardDB.get_card(id)
	if c.is_empty() or str(c.get("cardType", "")) == "leader" or c.get("token", false):
		return false
	if str(c.get("cardType", "")) == "gang_member" and int(c.get("level", 1)) > 1:
		return false
	return clan == "" or str(c.get("clan", "")) in [clan, CardDB.NEUTRAL]


func _put(id: String) -> void:
	var c := CardDB.get_card(id)
	_in[id] = int(_in.get(id, 0)) + 1
	_size += 1
	var kind := str(c.get("cardType", ""))
	if kind == "gang_member":
		_units[clampi(int(c.get("authority", 1)), 0, 7)] += 1
	elif _effects.has(kind):
		_effects[kind] += 1
	_count(id, 1)


func _count(id: String, times: int) -> void:
	var t := tags(id)
	for g in t.gives:
		_gives[g] = int(_gives.get(g, 0)) + times
	for w in t.wants:
		_wants[w] = int(_wants.get(w, 0)) + times


## How good it is whatever the deck.
func _worth(id: String) -> float:
	var c := CardDB.get_card(id)
	var out := 0.1 * int(c.get("rarity", 1)) + (0.8 if clan != "" and str(c.get("clan", "")) == clan else 0.0)
	if str(c.get("cardType", "")) != "gang_member":
		return out + 0.3
	var points := int(c.get("attack", 0)) + int(c.get("defense", 0)) - int(FAIR[clampi(int(c.get("authority", 1)), 0, 7)])
	out += clampf(points / 1000.0, -1.2, 1.2) * 0.5
	out += 0.04 * mini(3, c.get("effects", []).filter(func(e): return str(e.get("do", "")) != "promote").size())
	var line := CardDB.striver_line(id)
	if line.size() > 1:   # (it can only promote to a level you have: how much of its climb, whether that's two levels or four)
		var reach := 0
		while reach + 1 < line.size() and int(_owned.get(line[reach + 1], 0)) > 0:
			reach += 1
		out += 1.6 * reach / (line.size() - 1) if reach > 0 else -0.5
	return out


## What there's still room for: more, the shorter the deck is of its kind; less, the more it's over.
func _room(id: String) -> float:
	var c := CardDB.get_card(id)
	var kind := str(c.get("cardType", ""))
	var want := 0
	var got := 0
	var again := 0.0
	if kind == "gang_member":
		var a := clampi(int(c.get("authority", 1)), 0, 7)
		want = UNITS[a]
		got = _units[a]
		if a >= 6:   # (one of each big one, not three of the same)
			again = 0.4 * int(_in.get(id, 0))
	else:
		want = HUSTLES if kind == "hustle" else AMBUSHES
		got = int(_effects.get(kind, 0))
	var share := float(maxi(want, 3))
	return (0.9 * (want - got) / share if got < want else -float(got - want + 1) / share - 0.3) - again


## How it goes with the cards there: they do what it asks for, or it does what they ask for.
func _fits_in(id: String) -> float:
	var t := tags(id)
	var out := 0.0
	for w in t.wants:
		out += 0.07 * mini(6, int(_gives.get(w, 0))) if int(_gives.get(w, 0)) >= 2 else -0.35
	for g in t.gives:
		out += 0.08 * mini(4, int(_wants.get(g, 0)))
	return clampf(out, -0.6, 0.9)


## What a card does that others ask for, and what it asks for itself, read from its effects: {gives: [...], wants: [...]}.
static func tags(id: String) -> Dictionary:
	if _tags.has(id):
		return _tags[id]
	var c := CardDB.get_card(id)
	var gives := {}
	var wants := {}
	if str(c.get("cardType", "")) == "hustle":
		gives["hustle"] = true
	if str(c.get("cardType", "")) == "gang_member" and int(c.get("authority", 1)) <= 2 and str(c.get("subtype", "")) != "heavy":
		gives["crowd"] = true
	if str(c.get("subtype", "")) == "striver":
		gives["striver"] = true
	for k in c.get("awakenCondition", {}):
		if AWAKENS.has(k):
			wants[AWAKENS[k]] = true
	for e: Dictionary in c.get("effects", []):
		if str(e.get("luck", "")) != "":
			gives["luck"] = true
		var does := str(e.get("do", ""))
		var cost := str(e.get("cost", ""))
		var per := str(e.get("per", ""))
		var on := str(e.get("when", ""))
		if does in STATUSES:
			gives["st:" + does] = true
			gives["st:any"] = true
		if does in ["mill_self", "loot", "discard_self"] or cost == "discard":
			gives["gutter"] = true
		if does in ["token", "call", "revive"]:
			gives["crowd"] = true
		if does in ["down", "plunder"]:
			gives[does] = true
		if does in ["draw", "search"]:
			gives["hand"] = true
		if cost == "sacrifice":
			gives["dead"] = true
		if on in ["self_ko", "ally_ko"]:
			wants["dead"] = true
		if does in ["recover", "revive"] or cost == "exile_gutter" or per == "gutter" or on in ["gutter", "self_gutter"]:
			wants["gutter"] = true
		if on in ["hustle_played", "dormant_hustle"] or str(e.get("kind", "")) == "hustle":
			wants["hustle"] = true
		if does == "stand" or (on == "ally_attacked" and str(e.get("target", "")) in ["attacked", "attacker"]):   # (kept standing, or stood back up)
			gives["rescue"] = true
		if on in ["rescue", "dormant_rescue"] or per == "rescues":
			wants["rescue"] = true
		if on == "foe_burned":
			wants["st:burn"] = true
		if per == "allies" or (does == "buff" and str(e.get("target", "")) in ["allies", "neighbors"]):
			wants["crowd"] = true
		if per == "hand":
			wants["hand"] = true
		for x in [str(e.get("if", "")), str(e.get("if2", "")), str(e.get("only", "")), per]:
			match x:
				"gutter_ge": wants["gutter"] = true
				"allies": wants["crowd"] = true
				"hustles_ge": wants["hustle"] = true
				"plundered_ge": wants["plunder"] = true
				"rescued_ge": wants["rescue"] = true
				"foe_downed": wants["down"] = true
				"hand_ge": wants["hand"] = true
				"foe_statused": wants["st:any"] = true
				_:
					var s: String = x.trim_prefix("foe_").trim_prefix("vs_")
					if s in ["burning", "burned"]:
						wants["st:burn"] = true
					elif s.begins_with("st_"):
						s = s.trim_prefix("st_")
						wants["st:" + ("burn" if s in ["burning", "burned"] else s)] = true
	_tags[id] = {"gives": gives.keys(), "wants": wants.keys()}
	return _tags[id]
