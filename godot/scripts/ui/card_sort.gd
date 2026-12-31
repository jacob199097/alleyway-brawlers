extends RefCounted
## What order a grid of cards goes in (the Card Library, the deck builder): a list to pick from, kept on this device.

const WAYS := [["rarity", "RAREST FIRST"], ["low", "LOWEST AUTHORITY"], ["high", "HIGHEST AUTHORITY"], ["atk", "HIGHEST ATK"],
	["def", "HIGHEST DEF"], ["name", "NAME A TO Z"], ["clan", "CLAN BY CLAN"]]
const SUITS := ["suits", "SUITS THIS DECK"]   # (the deck builder's own: ui/deck_maker.gd has the numbers)


## The list to pick from. setting: where the choice is kept ("library_sort"); changed: called once it's made; more: a screen's own ways.
static func picker(setting: String, changed: Callable, size: Vector2, words := 20, more := []) -> OptionButton:
	var ways := WAYS + more
	var o := OptionButton.new()
	o.custom_minimum_size = size
	o.size = size
	o.fit_to_longest_item = false
	o.tooltip_text = "The order the cards are in"
	o.add_theme_font_size_override("font_size", words)
	o.allow_reselect = true   # (what suits the deck may have changed since)
	for w in ways:
		o.add_item(w[1])
		if w[0] == way(setting):
			o.select(o.item_count - 1)
	o.get_popup().add_theme_font_size_override("font_size", 20)
	o.item_selected.connect(func(i: int):
		Sfx.play("click")
		Game.set_setting(setting, ways[i][0])
		changed.call())
	return o


static func way(setting: String) -> String:
	return str(Game.settings.get(setting, WAYS[0][0]))


## The cards (from the catalogue, or a player's own) in that order. One without the number asked for comes last; a Striver's
## levels, and any others that are level, go by their card numbers. scores: card id -> a number, for the order that goes by it (SUITS).
static func sorted(cards: Array, by: String, scores := {}) -> Array:
	var keyed: Array = []
	for c: Dictionary in cards:
		var id := str(c.get("art_url", c.get("id", "")))
		var name := str(c.get("name", "")).to_lower().trim_prefix("\"")
		var cost := _number(c, "authority")
		var rarity := -_number(c, "rarity")
		var first: Array
		match by:
			"low": first = [cost if cost >= 0 else 99, rarity, name]
			"high": first = [-cost, rarity, name]
			"atk": first = [-_number(c, "attack"), -_number(c, "defense"), name]
			"def": first = [-_number(c, "defense"), -_number(c, "attack"), name]
			"name": first = [name]
			"clan": first = [str(c.get("clan", ""))]
			"suits": first = [-float(scores.get(id, 0.0)), rarity, name]
			_: first = [rarity, name]
		keyed.append(first + [id, keyed.size(), c])
	keyed.sort()
	return keyed.map(func(k): return k.back())


static func _number(c: Dictionary, key: String) -> int:
	var v = c.get(key)
	return int(v) if v is int or v is float else -1
