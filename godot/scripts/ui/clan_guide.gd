extends VBoxContainer
## How a clan plays: its plan, its own keywords with a card that has each, a line about every one of its leaders, and how to play
## against it. In How to Play (THE CLANS). The words are data (GUIDES in shared/clans.js, which comes with the game as
## data/starters.json); the keywords are worked out from the cards, so a new clan's show up by themselves.
##   ClanGuide.make(clan, width, open_keyword, over)   open_keyword(keyword): what a click on one does; over: what a card shown big lies on
## (No class_name: a patch can't add one. Use preload.)

const Keywords := preload("res://scripts/keywords.gd")
const Entrance := preload("res://scripts/duel/clan_entrance.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const LeaderPicker := preload("res://scripts/ui/leader_picker.gd")
const OWN_LEAST := 0.04   # (a keyword is a clan's own when at least this much of its cards have it...)
const OWN_TIMES := 2.5    # (...and that's this many times as often as in the other clans)

static var _data := {}    # data/starters.json
static var _own := {}     # clan -> its own keywords, worked out once


var _over: Control


static func make(clan: String, wide: float, open_keyword: Callable, over: Control) -> Control:
	var v := new()
	v._over = over
	v._build(clan, wide, open_keyword)
	return v


## {plan: [lines], against, leaders: {card id: line}}, empty for a clan nobody has written about yet.
static func about(clan: String) -> Dictionary:
	return _of(clan).get("guide", {})


## What a leader does for its deck, in a line ("" when nobody has said).
static func leads(c: Dictionary) -> String:
	return str(about(str(c.get("clan", ""))).get("leaders", {}).get(str(c.get("id", "")), ""))


static func _of(clan: String) -> Dictionary:
	if _data.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
		_data = j if j is Dictionary else {"": {}}
	return _data.get(clan, {})


## The keywords this clan has far more of than the others do, the most used first.
static func keywords(clan: String, most := 4) -> Array:
	if _own.is_empty():
		var n := {}      # clan -> how many cards
		var has := {}    # clan -> keyword -> how many of them
		for id in CardDB.all():
			var c: Dictionary = CardDB.all()[id]
			var k := str(c.get("clan", ""))
			if k == "" or c.get("token", false):
				continue
			n[k] = int(n.get(k, 0)) + 1
			for kw in Keywords.found(str(c.get("effectText", ""))):
				var mine: Dictionary = has.get_or_add(k, {})
				mine[kw] = int(mine.get(kw, 0)) + 1
		for k in n:
			var ranked: Array = []
			for kw in has.get(k, {}):
				var here: float = float(has[k][kw]) / n[k]
				var others := 0.0
				var cards := 0
				for o in n:
					if o != k:
						others += int(has.get(o, {}).get(kw, 0))
					cards += int(n[o])
				if here >= OWN_LEAST and here >= OWN_TIMES * others / maxf(cards, 1.0):
					ranked.append([here, kw])
			ranked.sort_custom(func(a, b): return a[0] > b[0])
			_own[k] = ranked.map(func(r): return r[1])
	return _own.get(clan, []).slice(0, most)


## The card that shows a keyword best: a character that does it and little else, the rarer the better, not one already taken.
static func _shows(clan: String, kw: String, taken: Array) -> Dictionary:
	var best := {}
	var top := -INF
	for id in CardDB.all():
		var c: Dictionary = CardDB.all()[id]
		if str(c.get("clan", "")) != clan or c.get("token", false) or c.get("cardType") == "leader" or id in taken or int(c.get("level", 1)) > 1:
			continue
		var text := str(c.get("effectText", ""))
		if not Keywords.found(text).has(kw) or text.contains("immune to"):
			continue
		var score := float(c.get("rarity", 1)) - text.length() / 90.0 + (1.0 if c.get("cardType") == "gang_member" else 0.0)
		if score > top:
			top = score
			best = c
	return best


func _build(clan: String, wide: float, open_keyword: Callable) -> void:
	custom_minimum_size = Vector2(wide, 0)
	add_theme_constant_override("separation", 16)
	var info := CardDB.clan(clan)
	var ink: Color = Cutscene.color_of(clan)
	var said := about(clan)
	var all := LeaderPicker.of_clan(clan)
	add_child(_banner(clan, str(info.get("name", clan)).to_upper(), str(_of(clan).get("blurb", "")), all[0] if not all.is_empty() else {}, Vector2(wide, 168), ink))
	if not said.is_empty():
		_head("THE PLAN", ink)
		for line in said.plan:
			add_child(_point(str(line), ink, wide))
	# Its own keywords: each with a card that shows it. A click on the word opens its page
	var mine := keywords(clan)
	if not mine.is_empty():
		_head("THEIR KEYWORDS", ink)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 20)
		var taken: Array = []
		var each := (wide - 20.0 * 3) / 4.0
		for kw in mine:
			var c := _shows(clan, kw, taken)
			if c.is_empty():
				continue
			taken.append(str(c.id))
			var box := VBoxContainer.new()
			box.add_theme_constant_override("separation", 8)
			var b := UI.button(Keywords.full_name(kw), open_keyword.bind(kw), Vector2(each, 44))
			b.add_theme_color_override("font_color", Keywords.color(kw))
			b.add_theme_color_override("font_hover_color", Keywords.color(kw).lightened(0.3))
			b.add_theme_font_size_override("font_size", 18)
			box.add_child(b)
			box.add_child(_card(c, Vector2(190, 268), each))
			row.add_child(box)
		add_child(row)
	# Its leaders, side by side: the card, and what each does for the deck
	if not all.is_empty():
		_head("%d LEADERS, %d WAYS TO PLAY THEM" % [all.size(), all.size()] if all.size() > 1 else "THEIR LEADER", ink)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 20)
		var across := (wide - 20.0 * (maxi(all.size(), 3) - 1)) / maxi(all.size(), 3)
		for c in all:
			var box := VBoxContainer.new()
			box.add_theme_constant_override("separation", 8)
			box.add_child(_card(c, Vector2(204, 288), across))
			box.add_child(_words(str(c.get("name", "")), 20, UI.GOLD, across, true))
			box.add_child(_words(leads(c), 20, Color(0.88, 0.88, 0.95), across))
			row.add_child(box)
		add_child(row)
	if str(said.get("against", "")) != "":
		_head("PLAYING AGAINST THEM", ink)
		add_child(_point(str(said.against), ink, wide))


func _head(text: String, ink: Color) -> void:
	add_child(UI.label(text, 24, ink, true))


## A line of the plan, with a mark in the clan's colour.
func _point(text: String, ink: Color, wide: float) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	var mark := Control.new()
	mark.custom_minimum_size = Vector2(14, 30)
	mark.draw.connect(func(): mark.draw_colored_polygon(PackedVector2Array([Vector2(7, 9), Vector2(14, 16), Vector2(7, 23), Vector2(0, 16)]), ink))
	row.add_child(mark)
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.fit_content = true
	t.scroll_active = false
	t.meta_underlined = false
	t.mouse_filter = Control.MOUSE_FILTER_PASS
	t.custom_minimum_size = Vector2(wide - 26.0, 0)
	for k in ["normal_font_size", "bold_font_size"]:
		t.add_theme_font_size_override(k, UI.text_size(22))
	t.text = Keywords.markup(text)
	row.add_child(t)
	return row


func _words(text: String, px: int, tone: Color, wide: float, heading := false) -> Label:
	var l := UI.label(text, px, tone, heading)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.custom_minimum_size = Vector2(wide, 0)
	return l


## A card in the middle of its column (click: big).
func _card(c: Dictionary, px: Vector2, wide: float) -> Control:
	var hold := Control.new()
	hold.custom_minimum_size = Vector2(wide, px.y)
	var tile := CardTile.make(c, px)
	tile.position = Vector2((wide - px.x) / 2.0, 0)
	var big := func(_t): UI.card_zoom(_over, c)
	tile.pressed.connect(big)
	tile.zoomed.connect(big)
	hold.add_child(tile)
	return hold


## The clan's name and how it plays in a line, over its first leader's painting.
func _banner(clan: String, title: String, blurb: String, leader: Dictionary, px: Vector2, ink: Color) -> Control:
	var b := Control.new()
	b.custom_minimum_size = px
	b.clip_contents = true
	var pic := Entrance.picture(leader) if not leader.is_empty() else {}
	b.draw.connect(func():
		b.draw_rect(Rect2(Vector2.ZERO, px), Color(ink.darkened(0.86), 0.96))
		if not pic.is_empty():   # (the painting on the right, its face in the middle of it, lost in the clan's dark to the left)
			var tex: Texture2D = pic.tex
			var window: Rect2 = pic.window
			var face: Array = pic.face
			var area := Rect2(px.x * 0.5, 0, px.x * 0.5, px.y)
			var k := maxf(area.size.x / window.size.x, area.size.y / window.size.y)
			var part := area.size / k
			var at := Vector2(float(face[0]), float(face[1])) if face.size() == 3 else Vector2(0.5, 0.3)
			var from := window.position + (at * window.size - part * Vector2(0.5, 0.45)).clamp(Vector2.ZERO, window.size - part)
			for i in 24:
				var a := i / 24.0
				b.draw_texture_rect_region(tex, Rect2(area.position + Vector2(area.size.x * a, 0), Vector2(area.size.x / 24.0 + 0.5, area.size.y)),
					Rect2(from + Vector2(part.x * a, 0), Vector2(part.x / 24.0, part.y)), Color(1, 1, 1, smoothstep(0.0, 0.55, a)))
		b.draw_rect(Rect2(0, px.y - 3, px.x, 3), ink))
	b.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var em := UI.texture_rect(UI.clan_emblem(clan), Vector2(72, 72))
	em.position = Vector2(18, 16)
	b.add_child(em)
	var name_ := UI.label(title, 48, ink, true)
	name_.position = Vector2(106, 20)
	b.add_child(name_)
	var l := UI.label(blurb, 20, Color(0.94, 0.94, 0.99))
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.position = Vector2(20, 96)
	l.size = Vector2(px.x * 0.62, px.y - 100)
	b.add_child(l)
	return b
