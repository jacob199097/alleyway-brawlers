extends RefCounted
## Crowd Hype, counted: one side's points and best rank from a 1v1 match's events. The meter (hype.gd) shows it;
## the server counts it the same way (backend/economy/hype.js) and pays for it. Change the two together: the golden
## test (tests/export_golden.gd, shared/duel/engine.test.mjs) plays the same matches through both.

static var DATA: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/hype.json"))
static var G: Dictionary = DATA.gains

var points := 0.0
var best := 0       # the highest rank this match (its place in DATA.ranks)
var seen := {}      # event kind -> times this turn (the same trick again is worth less)
var kos := 0        # this turn


static func rank_at(p: float) -> int:
	var r := 0
	for i in DATA.ranks.size():
		if p >= float(DATA.ranks[i].points):
			r = i
	return r


## One of the match's events → the points it was worth.
func track(ev: Dictionary, me := "player") -> float:
	var mine := str(ev.get("side", "")) == me
	var type := str(ev.get("type", ""))
	match type:
		"turn":
			seen.clear()
			kos = 0
			if not mine:   # (your turn is over: the crowd settles)
				_score(points * float(DATA.cool))
		"summon":
			if mine and not (ev.get("card", {}) as Dictionary).get("face_down", false):
				return _add("summon", G.summon + G.summon_rarity * maxi(0, int(ev.card.get("rarity", 1)) - 2))
		"combo":
			if mine:
				return _add("combo", G.combo + G.combo_link * int(ev.get("n", 2)))
		"hustle", "ambush", "negated", "promote", "awaken", "heist":
			if mine:
				return _add(type, G[type])
		"clash":
			if mine:
				return _add("clash", G.clash) + (_add("overkill", G.overkill) if overkill(ev) else 0.0)
		"ko":
			if mine:
				_score(points - G.lost)
			else:
				kos += 1
				return _add("ko", G.ko + G.ko_more * (kos - 1))
		"leader_down":
			if not mine:
				return _add("leader_down", G.leader_down)
		"damage":
			if not mine:
				return _add("damage", clampf(float(ev.get("amount", 0)) / G.damage_per, G.damage_min, G.damage_max))
	return 0.0


## A brawl won twice over.
static func overkill(ev: Dictionary) -> bool:
	return int(ev.get("def", 0)) > 0 and int(ev.get("att", 0)) >= int(ev.def) * 2 and str(ev.get("vs", "")) in ["ATK", "DEF"]


func _add(kind: String, amount: float) -> float:
	var n := int(seen.get(kind, 0))
	seen[kind] = n + 1
	if kind != "ko":
		amount *= pow(float(DATA.again), n)
	if amount < 1.0:
		return 0.0
	_score(points + amount)
	return amount


func _score(p: float) -> void:
	points = clampf(p, 0.0, float(DATA.top))
	best = maxi(best, rank_at(points))
