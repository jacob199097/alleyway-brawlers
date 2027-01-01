extends RefCounted
## NEARBY PLAY: who you are and what you can play with no server to ask. Your decks and name are kept on this device
## while it's online (remember), and every clan's starter is always there (data/starters.json, written from
## shared/clans.js by tools/make_starters.mjs). Also checks the decks and names other devices send.

const PATH := "user://near_decks.json"
const NEUTRAL := "neutral"

static var _remembering := false


static func _saved() -> Dictionary:
	if not FileAccess.file_exists(PATH):
		return {}
	var v = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	return v if v is Dictionary else {}


## How the others see you: your account's name and picture, or the name you gave yourself here.
static func me() -> Dictionary:
	var p: Dictionary = Game.player
	if Game.offline:
		p = _saved().get("player") if _saved().get("player") is Dictionary else {}
	p = p.duplicate()
	var own := str(Game.settings.get("near_name", ""))
	if own != "" and Game.offline:
		p.username = own
	return clean_profile(p)


## A short plain text from another device ("" when it isn't one).
static func _text(v, most: int) -> String:
	if not v is String:
		return ""
	var out := ""
	for ch in (v as String).left(most * 2):
		if ch.unicode_at(0) >= 32 and not ch in "[]{}<>\\":
			out += ch
	return out.strip_edges().left(most)


## A profile from another device: short plain texts, nothing else.
static func clean_profile(p) -> Dictionary:
	var d: Dictionary = p if p is Dictionary else {}
	var number := func(v) -> bool: return v is int or v is float
	var name := _text(d.get("username"), 16)
	var pic := _text(d.get("avatar_url"), 60)
	var title := _text(d.get("title"), 40)
	var back := _text(d.get("card_back"), 60)
	var banner := _text(d.get("banner"), 60)
	var border = d.get("border_tier")
	return {
		"username": name if name != "" else "Player",
		"level": clampi(int(d.level), 1, 999) if number.call(d.get("level")) else 1,
		"avatar_url": pic if pic.begins_with("card:") or pic.begins_with("clan:") or pic.begins_with("level:") else "",
		"banner": banner if banner == "none" or banner.get_slice(":", 0) in ["card", "clan", "level", "arena"] else null,
		"chosen_clan": _text(d.get("chosen_clan"), 24),
		"title": title if title != "" else null,
		"card_back": back if back != "" and not "/" in back and not ".." in back else null,
		"border_tier": int(border) if number.call(border) else _text(border, 24) if border is String else null,
		"cpu": false,
	}


## The decks to choose from: your own (as this device last saw them), then every clan's starter.
## [{name, clan, leader, deck: [ids], hideout: [ids], own}]
static func all() -> Array:
	var out: Array = []
	var kept = _saved().get("decks")
	for d in (kept if kept is Array else []):
		if problem(d) == "":
			out.append(clean(d).merged({"own": true}))
	return out + starters()


static func starters() -> Array:
	var out: Array = []
	var list = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
	if list is Dictionary:
		for c in CardDB.clans():
			var s = list.get(c.id)
			if s is Dictionary:
				var d := {"name": "%s STARTER" % str(c.name).to_upper(), "clan": c.id, "leader": str(s.leader), "deck": _expand(s.deck), "hideout": _expand(s.hideout), "own": false}
				if problem(d) == "":
					out.append(d)
	return out


## What a CPU plays when there's no server to ask (data/cpu_decks.json: every clan's own decks besides its starter, the newest cards in
## them, made by tools/make_cpu_decks.mjs): one clan's, its starter too. The server picks the same way (shared/cpuDecks.js).
static func rivals(not_clan := "") -> Array:
	var out: Array = starters().filter(func(d): return d.clan != not_clan)
	var list = JSON.parse_string(FileAccess.get_file_as_string("res://data/cpu_decks.json")) if FileAccess.file_exists("res://data/cpu_decks.json") else null
	if not list is Dictionary:
		return out
	var plays: Dictionary = list.get("starter_rivals", {})
	for d in out:
		d.rival = str(plays.get(d.clan, ""))
	for c in CardDB.clans():
		if c.id == not_clan or not list.get(c.id) is Array:
			continue
		for s in list[c.id]:
			var d := {"name": "%s CPU" % str(c.name).to_upper(), "clan": c.id, "leader": str(s.leader), "deck": _expand(s.deck), "hideout": _expand(s.hideout), "own": false, "rival": str(s.get("rival", ""))}
			if problem(d) == "":
				out.append(d)
	return out


## Who a CPU with this deck is, as a match profile: a character of its clan who isn't in it, by their name and picture, and what they say
## as the match starts (the same as the server's: shared/cpuDecks.js rivalProfile).
static func rival_profile(d: Dictionary) -> Dictionary:
	var c: Dictionary = CardDB.get_card(str(d.get("rival", "")))
	var out := {"username": "CPU", "level": 1, "avatar_url": "cpu", "bot": true, "subtitle": "CPU OPPONENT"}
	if not c.is_empty():
		out.username = str(c.name).get_slice(",", 0).get_slice(" — ", 0).get_slice(" – ", 0).strip_edges()
		out.avatar_url = "card:%s" % d.rival
		out.chosen_clan = str(c.clan)   # (the ink their background is printed in)
		if c.get("flavourText") is String and c.flavourText != "":
			out.says = c.flavourText
	return out


static var _been := {}   # the rivals' decks that have been out since the last time round: "<leader>,<deck>" -> true


## One of rivals() a CPU plays next: never one that's been out until all of them have.
static func next_rival(not_clan := "") -> Dictionary:
	var all := rivals(not_clan)
	if all.is_empty():
		return {}
	var left := all.filter(func(d): return not _been.has(_key(d)))
	if left.is_empty():
		_been.clear()
		left = all
	var out: Dictionary = left.pick_random()
	_been[_key(out)] = true
	return out


static func _key(d: Dictionary) -> String:
	return "%s,%d" % [d.leader, hash(d.deck)]


static func _expand(pairs: Array) -> Array:
	var out: Array = []
	for p in pairs:
		for i in int(p[1]):
			out.append(str(p[0]))
	return out


## A checked deck (problem() == ""), with only what a deck has.
static func clean(d: Dictionary) -> Dictionary:
	var name := _text(d.get("name"), 24)
	var out := {"name": name if name != "" else "DECK", "leader": d.leader, "deck": d.deck, "hideout": d.hideout, "clan": ""}
	for id in [d.leader] + d.deck:
		var clan := str(CardDB.get_card(id).get("clan", ""))
		if clan != "" and clan != NEUTRAL:
			out.clan = clan
			break
	return out


## Why a deck can't be played here ("" = it can): the deck rules (backend/routes/deck.js), except owning its cards,
## which only the server knows.
static func problem(d) -> String:
	if not d is Dictionary or not d.get("deck") is Array or not d.get("hideout") is Array or not d.get("leader") is String:
		return "That isn't a deck."
	if d.deck.size() < 40 or d.deck.size() > 60:
		return "A deck has 40 to 60 cards."
	if d.hideout.size() > 180:
		return "That deck breaks the deck rules."
	var clan := ""
	if d.leader != "":
		var l := CardDB.get_card(d.leader)
		if l.get("cardType") != "leader":
			return "This game doesn't have that deck's leader yet: update the game on both devices."
		clan = str(l.get("clan", ""))
	for part in ["deck", "hideout"]:
		var copies := {}
		for id in d[part]:
			var c: Dictionary = CardDB.get_card(id) if id is String else {}
			if c.is_empty():
				return "That deck has cards this game doesn't have yet: update the game on both devices."
			copies[id] = int(copies.get(id, 0)) + 1
			var promoted: bool = c.get("cardType") == "gang_member" and int(c.get("level", 1)) > 1
			if copies[id] > 3 or c.get("token", false) or c.get("cardType") == "leader" or promoted != (part == "hideout"):
				return "That deck breaks the deck rules."
			var own := str(c.get("clan", ""))
			if own != "" and own != NEUTRAL:
				if clan == "":
					clan = own
				elif own != clan:
					return "A deck holds only its leader's clan and Neutral cards."
	return ""


## Keeps the player's decks and name on this device while the server can be reached (the main menu asks), so they can
## be played with no internet. Only decks that changed are fetched again.
static func remember() -> void:
	if Game.offline or Api.token == "" or _remembering or Net.near.on():
		return
	_remembering = true
	var r: Dictionary = await Api.request("GET", "/api/deck")
	if r.ok and r.data is Array:
		var kept := _saved()
		var was := {}
		if kept.get("decks") is Array:
			for d in kept.decks:
				if d is Dictionary:
					was[str(d.get("id", ""))] = d
		var list: Array = []
		for row in r.data.slice(0, 30):
			var id := str(row.get("id", ""))
			if int(row.get("card_count", 0)) < 40:
				continue
			if was.has(id) and was[id].get("at") == row.get("updated_at") and was[id].get("name") == row.get("name"):
				list.append(was[id])
				continue
			var full: Dictionary = await Api.request("GET", "/api/deck/%s" % id)
			if not full.ok or not full.data is Dictionary:
				continue
			var d := {"id": id, "at": row.get("updated_at"), "name": row.get("name"), "leader": "", "deck": [], "hideout": []}
			if full.data.get("leader") is Dictionary:
				d.leader = str(full.data.leader.get("art_url", ""))
			for part in [["cards", "deck"], ["hideout", "hideout"]]:
				for c in (full.data.get(part[0]) if full.data.get(part[0]) is Array else []):
					for i in int(c.get("copies", 1)):
						d[part[1]].append(str(c.get("art_url", "")))
			list.append(d)
		var p := {}
		for k in ["username", "level", "avatar_url", "banner", "chosen_clan", "title", "card_back", "border_tier"]:
			p[k] = Game.player.get(k)
		var text := JSON.stringify({"player": p, "decks": list})
		if text != JSON.stringify(kept):
			var f := FileAccess.open(PATH, FileAccess.WRITE)
			if f:
				f.store_string(text)
	_remembering = false
