class_name CardDB
extends RefCounted
## Card rules data (data/cards.json, exported from shared/cards.js) and card art lookup.
## Newer cards downloaded from the server (scripts/content_sync.gd) live in user://content and
## take priority over the ones built into the game.

const CONTENT_DIR := "user://content"
const MOBILE_ART_HEIGHT := 1024   # card art on a phone (tools/build_android.mjs makes the APK's this size)

static var _cards: Dictionary = {}
static var _from: Dictionary = {}     # card id -> the one that promotes into it (striver_line)
static var _asked: Array = []         # the last search and what it asks for (_asks)
static var _art: Dictionary = {}      # card id -> its picture: the ones asked for last (art); about 2 MB each on a PC, 4 on a phone (its build has them as .webp, which only the file is small in)
static var _about: Dictionary = {}    # card id -> a weak reference to it, for one that's let go here but still shown somewhere
static var _coming: Dictionary = {}   # the ones being read in the background (ready)
const KEPT := 120
const KEPT_PHONE := 70


static func all() -> Dictionary:
	if _cards.is_empty():
		var path := CONTENT_DIR + "/cards.json"
		if not FileAccess.file_exists(path):
			path = "res://data/cards.json"
		var text := FileAccess.get_file_as_string(path)
		_cards = JSON.parse_string(text)
	return _cards


## Every clan with collectable cards: [{id, name, color, tag}], by name. Worked out from the cards
## (each names its clan: clanName/clanColor, shared/cards.js), so new clans need no code.
static func clans() -> Array:
	var seen := {}
	for id in all():
		var c: Dictionary = all()[id]
		var clan := str(c.get("clan", ""))
		if clan == "" or seen.has(clan) or c.get("cardType") == "leader":
			continue
		seen[clan] = {"id": clan, "name": str(c.get("clanName", clan.capitalize())),
			"color": clan_color(str(c.get("clanColor", "#b388ff"))), "tag": str(c.get("clanTag", ""))}
	var out: Array = seen.values()
	out.sort_custom(func(a, b): return a.name < b.name)
	return out


## A clan's colour (its clanColor) bright enough to read as text and to glow: a dark one (Underworld's
## deep purple) keeps its hue and is brightened.
static func clan_color(hex: String, fallback := Color("b388ff")) -> Color:
	if not hex.begins_with("#"):
		return fallback
	var c := Color(hex)
	return Color.from_hsv(c.h, c.s, 0.85) if c.get_luminance() < 0.35 else c


## One clan's entry from clans(), or {} if it has no cards.
static func clan(id: String) -> Dictionary:
	for c in clans():
		if c.id == id:
			return c
	return {}


## Forget loaded cards and art (after new content is downloaded).
static func reload() -> void:
	_cards = {}
	_from = {}
	_art = {}
	_about = {}
	_backs = {}


static func get_card(id: String) -> Dictionary:
	return all().get(id, {})


## A search box's match (Card Library, Deck Builder): every word of the query is somewhere in the card's
## name, effect text (so keywords: "burn", "plunder"), clan, kind or card number ("PIRA-053"). A rarity ("legendary") is that
## one only, and a number can be asked for: "atk>1500", "def<=800", "cost:3", "lv:4" (a Striver's level), "levels:2" (how many its line has).
## c: a card, or a collection row (name, art_url, effect_text, card_type).
static func search_hit(c: Dictionary, query: String) -> bool:
	if _asked.is_empty() or _asked[0] != query:
		_asked = [query, _asks(query)]
	if _asked[1].is_empty():
		return true
	var full := get_card(str(c.get("art_url", c.get("id", ""))))
	var hay := " ".join([c.get("name", ""), full.get("name", ""), full.get("effectText", c.get("effect_text", "")),
		full.get("clanName", ""), full.get("clan", c.get("clan_tag", "")), full.get("subtype", c.get("subtype", "")),
		full.get("cardType", c.get("card_type", "")), full.get("code", "")]).to_lower().replace("_", " ")
	for w in _asked[1]:
		if w is String:
			if not w in hay:
				return false
			continue
		var v = c.get(w[0], full.get(w[0]))   # [what, how, how much]
		if w[0] in ["level", "levels"]:
			var at := striver_stage(full)
			v = (at.x if w[0] == "level" else at.y) if at.y > 0 else null
		if not (v is int or v is float):
			return false
		var much := int(v)
		if not (much > w[2] if w[1] == ">" else much < w[2] if w[1] == "<" else much >= w[2] if w[1] == ">=" else much <= w[2] if w[1] == "<=" else much == w[2]):
			return false
	return true


## (Here, not in ui.gd: the rules read this file, and the checks that run them alone have no interface to load. The website reads it too: backend/site/data.js.)
const RARITY_LABEL := {1: "Common", 2: "Uncommon", 3: "Rare", 4: "Epic", 5: "Legendary"}


## What a search asks for: its words, and [what, how, how much] for each number or rarity in it.
static func _asks(query: String) -> Array:
	var out: Array = []
	var number := RegEx.create_from_string("^(atk|attack|def|defense|cost|authority|auth|lv|level|levels)(<=|>=|<|>|=|:)(\\d+)$")
	var rarity: Array = RARITY_LABEL.values().map(func(l): return str(l).to_lower())
	for w in query.strip_edges().to_lower().split(" ", false):
		var m := number.search(w)
		if m:
			var what: String = {"atk": "attack", "attack": "attack", "def": "defense", "defense": "defense", "lv": "level", "level": "level",
				"levels": "levels"}.get(m.get_string(1), "authority")
			out.append([what, m.get_string(2), int(m.get_string(3))])
		elif w in rarity:
			out.append(["rarity", "=", rarity.find(w) + 1])
		else:
			out.append(w)
	return out


## The form a card promotes into: promotesTo, or the next `_lvN` card (Hunter).
static func next_form(id: String) -> String:
	var card := get_card(id)
	if card.get("promotesTo") is String:
		return card.promotesTo
	var n := id.length()
	if n > 4 and id.substr(n - 4, 3) == "_lv" and id[n - 1].is_valid_int():
		var guess := "%s%d" % [id.left(n - 1), int(id[n - 1]) + 1]
		if all().has(guess):
			return guess
	return ""


## A Striver's whole line, first level to last (ids), or [] for any other card.
static func striver_line(id: String) -> Array:
	var card := get_card(id)
	if str(card.get("subtype", "")) != "striver":
		return []
	if _from.is_empty():
		for other in all():
			var to := next_form(other)
			if to != "" and not _from.has(to):
				_from[to] = other
	var first := id
	for i in 6:   # back to its first level (whoever promotes into it)
		var prev: String = _from.get(first, "")
		if prev == "":
			break
		first = prev
	var line := [first]
	for i in 6:
		var nxt := next_form(line[-1])
		if nxt == "" or line.has(nxt):
			break
		line.append(nxt)
	return line if line.size() > 1 else []


## A Striver's place in its line: Vector2i(its level, how many levels the line has). (0, 0): not a Striver.
static func striver_stage(card: Dictionary) -> Vector2i:
	if str(card.get("subtype", "")) != "striver" or str(card.get("cardType", "gang_member")) != "gang_member":
		return Vector2i.ZERO
	var level := maxi(1, int(card.get("level", 1)))
	var total := level
	var id := str(card.get("id", ""))
	for i in 6:   # (lines are 2 to 4 long; a guard against a loop)
		id = next_form(id)
		if id == "":
			break
		total += 1
	return Vector2i(level, total) if total > 1 else Vector2i.ZERO


## Card art texture, or null when the art isn't synced (see tools/sync_assets).
## A card's artwork as it shows in a match: a token with several artworks (artVariants) shows the
## one its uid picks (<id>.png, <id>_v2.png, ...), the same on both players' screens.
static func art_for(c: Dictionary, id := "") -> Texture2D:
	if id == "":
		id = str(c.get("art_url", c.get("id", "")))
	var n := int(c.get("artVariants", get_card(id).get("artVariants", 1)))
	if n > 1 and c.has("uid"):
		var v := posmod(int(c.uid), n) + 1
		if v > 1:
			var t := art("%s_v%d" % [id, v])
			if t:
				return t
	return art(id)


## A card's picture, kept at hand for the next time. Only the ones asked for last are (a look through the
## whole Card Library held on to all of them, close to a gigabyte): the others go once nothing shows them.
static func art(id: String) -> Texture2D:
	if _art.has(id):
		var had: Texture2D = _art[id]
		_art.erase(id)   # (to the end: the most recently used)
		_art[id] = had
		return had
	var tex: Texture2D = null
	if _about.has(id):
		tex = (_about[id] as WeakRef).get_ref()
	if tex == null:
		tex = _read(id)
	_art[id] = tex
	if tex:
		_about[id] = weakref(tex)
	while _art.size() > (KEPT_PHONE if OS.has_feature("mobile") else KEPT):
		_art.erase(_art.keys()[0])
	return tex


## Has a card's picture read in the background: true once art() needn't wait for it.
static func ready(id: String) -> bool:
	for other in _coming.keys():   # (each is taken in once it's there, wanted still or not)
		if ResourceLoader.load_threaded_get_status("res://assets/cards/%s.png" % other) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			_coming.erase(other)
			art(other)
	if _coming.has(id):
		return false
	var path := "res://assets/cards/%s.png" % id
	if _art.has(id) or (_about.has(id) and (_about[id] as WeakRef).get_ref() != null) or ResourceLoader.has_cached(path) \
			or FileAccess.file_exists(CONTENT_DIR + "/cards/%s.png" % id) or not ResourceLoader.exists(path):
		return true
	if ResourceLoader.load_threaded_request(path) != OK:
		return true
	_coming[id] = true
	return false


## The same for a deck's cards ([{id}] or [{art_url}]) as a match is about to start: none has to be read as it's drawn.
static func bring(cards: Array) -> void:
	for c in cards:
		if c is Dictionary:
			var id := str(c.get("art_url", c.get("id", "")))
			if id != "":
				ready(id)


static func _read(id: String) -> Texture2D:
	var tex: Texture2D = null
	var downloaded := CONTENT_DIR + "/cards/%s.png" % id
	if FileAccess.file_exists(downloaded):
		var img := Image.load_from_file(downloaded)
		if img and not img.is_empty():
			if OS.has_feature("mobile") and img.get_height() > MOBILE_ART_HEIGHT:   # (a phone: the size its APK's art has)
				img.resize(img.get_width() * MOBILE_ART_HEIGHT / img.get_height(), MOBILE_ART_HEIGHT, Image.INTERPOLATE_LANCZOS)
			img.generate_mipmaps()   # stays sharp when drawn small
			tex = ImageTexture.create_from_image(img)
	if tex == null:
		var path := "res://assets/cards/%s.png" % id
		if ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			_coming.erase(id)
			tex = ResourceLoader.load_threaded_get(path)
		if tex == null:
			tex = load(path) if ResourceLoader.exists(path) else null
	return tex


## The card back: a clan's own (assets/card_back_<clan tag>.png, e.g. card_back_nebula.png) when
## there is one, otherwise the generic AlleyWay Brawlers back (card_back_neutral.png, Neutral cards'),
## otherwise the first clan's (by name) that has one.
## Clan backs that move (shaders/card.gdshader): "galaxy" turns the nebula around the crest;
## "radar" sweeps a beam around the emblem's radar rings; "streetlight" (the generic back) rains.
## The clan of Neutral cards: they go in any deck (with the leader's clan) and drop from every pack.
const NEUTRAL := "neutral"
const BACK_STYLES := {"nebula": "galaxy", "militia": "radar", "wildcard": "roulette", "underworld": "hellfire", "arsonists": "embers",
		"pirates": "tide", "neutral": "streetlight"}


## How a clan's back moves ("" = it doesn't). A clan without a back of its own wears the generic
## one (back()), so it moves like that one.
static func back_style(clan: String) -> String:
	if _back_texture("card_back_" + clan) == null:
		if _back_texture("card_back_" + NEUTRAL) == null:
			return ""
		clan = NEUTRAL
	return BACK_STYLES.get(clan, "")


static func back(clan := "") -> Texture2D:
	if clan != "":
		var own := _back_texture("card_back_" + clan)
		if own:
			return own
	if _fallback_back == null:
		_fallback_back = _back_texture("card_back_" + NEUTRAL)
	if _fallback_back == null:
		for c in clans():
			_fallback_back = _back_texture("card_back_" + str(c.tag))
			if _fallback_back:
				break
	return _fallback_back


static var _fallback_back: Texture2D = null


static var _backs: Dictionary = {}


## A card back by file name: downloaded (scripts/content_sync.gd) first, then built in.
static func _back_texture(id: String) -> Texture2D:
	if _backs.has(id):
		return _backs[id]
	var tex: Texture2D = null
	var downloaded := CONTENT_DIR + "/backs/%s.png" % id
	if FileAccess.file_exists(downloaded):
		var img := Image.load_from_file(downloaded)
		if img and not img.is_empty():
			img.generate_mipmaps()
			tex = ImageTexture.create_from_image(img)
	if tex == null and ResourceLoader.exists("res://assets/%s.png" % id):
		tex = load("res://assets/%s.png" % id)
	_backs[id] = tex
	return tex
