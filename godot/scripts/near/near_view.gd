extends RefCounted
## NEARBY PLAY: what each player may see of a match, from their own side of the table. The same as viewFor, filterEvent,
## statsFilter and hideSpend in backend/socket/onlineMatch.js, and namesFor, rename and actionFrom in ffaMatch.js:
## the hosting device runs the rules (near_host.gd), so nobody else's device is ever sent a card it shouldn't know.


## Seat -> what the viewer calls it. Two players: theirs is "player", the other "opponent". More: "player", then
## foe1, foe2... in turn order after them.
static func names_for(seats: Array, viewer: String) -> Dictionary:
	var out := {}
	var i := seats.find(viewer)
	for k in seats.size():
		var d: int = (k - i + seats.size()) % seats.size()
		out[seats[k]] = "player" if d == 0 else "opponent" if seats.size() == 2 else "foe%d" % d
	return out


## A deep copy with every seat's name (values and keys) changed to the viewer's.
static func rename(v, names: Dictionary):
	if v is String or v is StringName:
		return names.get(str(v), v)
	if v is Array:
		return v.map(func(x): return rename(x, names))
	if v is Dictionary:
		var out := {}
		for k in v:
			out[names.get(k, k) if k is String else k] = rename(v[k], names)
		return out
	return v


const TEXTS := {"kind": 24, "position": 8, "foe": 16, "option": 64}
const NUMBERS := ["uid", "slot", "from", "target", "tribute", "fx"]
const NEEDS := {"summon": ["uid", "slot"], "set": ["uid", "slot"], "hustle": ["uid"], "attack": ["from", "target"], "position": ["slot"],
	"promote": ["slot"], "ability": ["slot"], "flip": ["slot"], "activate": ["slot"], "gutter": ["uid"], "choose": ["option"], "discard": ["uid"], "next": []}

## A move as a player's device sent it: only what a move can hold, with opponents by their real seats. {} when it isn't
## one (another device's word is never trusted: the rules read these as they are).
static func action_from(a, seats: Array, seat: String) -> Dictionary:
	if not a is Dictionary or not a.get("kind") is String or not NEEDS.has(a.kind):
		return {}
	var out := {}
	for k in TEXTS:
		if a.get(k) is String:
			out[k] = str(a[k]).left(TEXTS[k])
	for k in NUMBERS:
		if a.get(k) is int or a.get(k) is float:
			out[k] = clampi(int(a[k]), -1000000, 1000000)
	for k in NEEDS[a.kind]:
		if not out.has(k):
			return {}
	for k in ["slot", "from"]:
		if out.has(k) and (out[k] < 0 or out[k] > 9):
			return {}
	if out.has("target") and (out.target < DuelState.LEADER or out.target > 9):
		return {}
	if a.get("tributes") is Array:
		out.tributes = a.tributes.slice(0, 5).filter(func(x): return (x is int or x is float) and x >= 0 and x <= 9).map(func(x): return int(x))
	if out.has("tribute") and (out.tribute < -1 or out.tribute > 9):
		return {}
	var names := names_for(seats, seat)
	for s in names:
		if out.get("foe") == names[s]:
			out.foe = s
			break
	if out.has("foe") and not seats.has(out.foe):
		out.erase("foe")
	for s in names:
		if out.get("option") == names[s]:
			out.option = s
			break
	return out


static func _redact(c: Dictionary) -> Dictionary:
	return {"uid": c.uid, "face_down": true, "position": c.get("position", "atk"), "downed": c.get("downed", false),
		"has_attacked": c.get("has_attacked", false), "deployed_turn": c.get("deployed_turn", 0), "cardType": c.get("cardType", ""), "mods": []}


## Authority paid for a card set face-down stays secret from the other seats: they're shown it as it was.
static func _hide_spend(ev: Dictionary, viewer: String) -> Dictionary:
	var out := ev
	if ev.get("type") == "authority" and ev.get("side") != viewer and ev.get("shown") != null:
		out = ev.duplicate()
		out.erase("shown")
		out.erase("hidden")
		out.value = ev.shown
		if ev.get("hidden", false):
			out.delta = 0
	if out.get("counts") is Dictionary:
		var counts := {}
		for seat in out.counts:
			var c: Dictionary = out.counts[seat]
			if seat == viewer or int(c.get("hidden_spend", 0)) == 0:
				continue
			var shown := c.duplicate()
			shown.erase("hidden_spend")
			shown.authority = int(c.authority) + int(c.hidden_spend)
			counts[seat] = shown
		if not counts.is_empty():
			out = out.duplicate()
			out.counts = (out.counts as Dictionary).merged(counts, true)
	return out


## What the viewer may see of one event (still in real seats: rename it after).
static func event_for(e: Dictionary, viewer: String) -> Dictionary:
	var ev := _hide_spend(e, viewer)
	if ev.get("type") == "stats":   # (their face-down cards' numbers)
		var values := {}
		for seat in ev.values:
			var slots: Dictionary = ev.values[seat]
			values[seat] = {}
			for slot in slots:
				if seat == viewer or not slots[slot][4]:
					values[seat][slot] = slots[slot]
		return ev.merged({"values": values}, true)
	if ev.get("side") == viewer:
		return ev
	match ev.get("type"):
		"draw", "bounce":   # (into a hand)
			return ev.merged({"card": {"uid": ev.card.uid}}, true)
		"summon":
			return ev.merged({"card": _redact(ev.card)}, true) if ev.card.get("face_down", false) else ev
		"set":
			return ev.merged({"card": _redact(ev.card)}, true)
		"effect":   # (a search: what it found stays the searcher's)
			if ev.get("public_text") == null:
				return ev
			var out := ev.duplicate()
			out.text = ev.public_text
			out.erase("public_text")
			return out
		"prompt":
			return {"type": "prompt", "side": ev.side, "kind": ev.get("kind", ""), "key": "hidden", "counts": ev.get("counts", {})}
		"answered":
			return {"type": "answered", "side": ev.side, "key": ev.get("key", ""), "option": "", "counts": ev.get("counts", {})}
		"mulligan":   # (how many went back, not which)
			return {"type": "mulligan", "side": ev.side, "count": ev.count, "counts": ev.get("counts", {})}
	return ev


static func _uids(cards: Array) -> Array:
	return cards.map(func(c): return {"uid": c.uid})


## The whole board as the viewer may see it (real seats: rename it after).
static func view_for(d: DuelState, viewer: String) -> Dictionary:
	var sides := {}
	var marked: Array = d.foes_of(viewer) if d.reveals(viewer) else []   # MARKED: they see their opponents' hidden cards
	for seat in d.seats:
		var s: Dictionary = d.sides[seat]
		var own: bool = seat == viewer
		var sees: bool = own or marked.has(seat)
		var deck: Array = s.deck.map(func(_c): return {})
		if own:   # (yours, for the screen to know what a search can find: sorted, so the order stays hidden)
			deck = s.deck.duplicate()
			deck.sort_custom(func(a, b): return a.uid < b.uid if a.id == b.id else str(a.id) < str(b.id))
		sides[seat] = {
			"morale": s.morale, "authority": int(s.authority) + (0 if sees else int(s.get("hidden_spend", 0))), "authority_max": s.authority_max,
			"brutus_bonus": s.brutus_bonus, "promoted": s.promoted, "mentor_used": s.mentor_used,
			"leader_state": s.leader_state, "leader": s.leader,
			"hand": s.hand if sees else _uids(s.hand),
			"deck": deck,
			"hideout": s.hideout if own else _uids(s.hideout),
			"gutter": s.gutter,
			"field": s.field.map(func(c): return null if c == null else c if sees or not c.get("face_down", false) else _redact(c)),
		}
		if d.ffa:
			sides[seat].out = int(s.get("out", 0))
	var pending := {}
	if not d.pending.is_empty():
		if d.pending.side == viewer:
			pending = d.pending.duplicate()
			for k in ["cb", "still", "refresh"]:
				pending.erase(k)
		else:
			pending = {"kind": d.pending.kind, "side": d.pending.side}
	var out := {"turn": d.turn, "active": d.active, "phase": d.phase, "winner": d.winner, "pending": pending, "sides": sides}
	if d.ffa:
		out.seats = d.seats.duplicate()
	return out
