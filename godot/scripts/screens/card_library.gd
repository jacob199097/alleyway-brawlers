extends Screen

## Card library: your collection (or every card in the game), with filters and a detail panel
## that follows the mouse (ui/hover_aim.gd: not over every card it passes on its way to the panel). Right-click a card to zoom it; click it to pick it for crafting
## (the bar along the bottom): scrap it into Dust, or craft it from Dust (backend/routes/craft.js).

const Keywords := preload("res://scripts/keywords.gd")
const CoverPicker := preload("res://scripts/ui/cover_picker.gd")   # (variant covers: its picture printed another way)
const HoverAim := preload("res://scripts/ui/hover_aim.gd")
const CardSort := preload("res://scripts/ui/card_sort.gd")
const TileFill := preload("res://scripts/ui/tile_fill.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")   # (which campaign gives a prize card)

const TILE := Vector2(150, 212)

var _owned: Dictionary = {}     # art_url -> inventory row
var _show := "owned"            # owned | missing | all: of the cards, or (with _look on) of that look
var _dust_was := -1   # the Dust the bar last showed (it counts to a new amount)
var _faction := "all"
var _kind := "all"
var _sub := "any"               # the finer filter (dropdown): a role, a Heavy's sacrifices, Continuous / Equip, tokens
## The dropdown's choices: [key, label]
const SUBS := [["any", "ANY KIND"], ["striver", "STRIVERS"], ["brawler", "BRAWLERS"], ["heavy", "HEAVIES"],
	["heavy1", "HEAVIES · SACRIFICE 1"], ["heavy2", "HEAVIES · SACRIFICE 2"], ["heavy3", "HEAVIES · SACRIFICE 3"],
	["continuous", "CONTINUOUS"], ["equip", "EQUIP"], ["wanted", "WANTED (yours)"], ["token", "TOKENS (made by effects)"]]
var _rarities := {}
var _look := ""                 # "": the cards; "anim": their animated versions; "cover": their variant covers (what _show counts)
var _grid: GridContainer
var _total: Label
var _detail: VBoxContainer
var _chips := {}
var _craft: Dictionary = {}     # GET /api/craft: dust, values per rarity, extras
var _pick: Dictionary = {}      # the card picked for crafting
var _tiles := {}                # card id -> its tile
var _bar: HBoxContainer
var _hero: TextureRect          # the side panel's big card (tilts toward the mouse)
var _hero_mat: ShaderMaterial
var _hero_tilt := Vector2.ZERO
static var _told_wanted := false   # what the wanted list does is said once, each time the game's opened
var _detail_id := "-"           # the card the side panel shows ("" = the collection)
var _show_anim := false         # the big card (and its zoom) shows a card's animated version: off at first, kept while browsing
var _detail_panel: Control
var _aim: HoverAim
var _query := ""                # the search box's words (CardDB.search_hit)
var _search_timer: SceneTreeTimer


## How tall the grid's and the card's panels are.
static func _tall() -> float:
	return UI.low(790, 618)


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "main_menu"
	UI.background(self, "menu_background.jpg", 0.78)
	Game.play_menu_music()
	UI.title(self, "CARD LIBRARY")
	UI.back_button(self, func(): Game.go("main_menu"))
	_total = UI.label("", 22, UI.MUTED)
	_total.position = Vector2(1500, UI.low(46, 28))
	add_child(_total)
	# Search: names, effect text (keywords), clan, kind, card number; the grid follows as you type
	var search := LineEdit.new()
	search.placeholder_text = "Search names, effects, keywords…"
	search.tooltip_text = "Words from a card, a rarity, or numbers: atk>1500, def<=800, cost:3. Strivers: lv:1, levels:4"
	search.clear_button_enabled = true
	search.position = Vector2(24, UI.low(34, 14))
	search.size = Vector2(480, 56)
	search.add_theme_font_size_override("font_size", 22)
	search.text_changed.connect(func(t: String):
		_query = t
		var timer := get_tree().create_timer(0.2)   # (once typing pauses: not a re-render per key)
		_search_timer = timer
		timer.timeout.connect(func():
			if _search_timer == timer and is_inside_tree():
				_refilter()))
	add_child(search)
	var order := CardSort.picker("library_sort", _refilter, Vector2(256, 56))
	order.position = Vector2(516, UI.low(34, 14))
	add_child(order)
	_build_filters()
	var p := UI.glass(UI.panel(Color(1, 1, 1, 0.12), Color(0, 0, 0, 0.45)), Color(0.02, 0.02, 0.06, 0.38), 6.0)
	p.position = Vector2(20, UI.low(190, 148))
	p.size = Vector2(1340, _tall())
	add_child(p)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	p.add_child(scroll)
	_grid = GridContainer.new()
	_grid.columns = 8
	_grid.add_theme_constant_override("h_separation", 10)
	_grid.add_theme_constant_override("v_separation", 12)
	scroll.add_child(UI.headroom(_grid))   # (room above the top row for a Striver's stars)
	var dp := UI.glass(UI.panel(UI.BLUE))
	dp.position = Vector2(1380, UI.low(190, 148))
	dp.size = Vector2(520, _tall())
	add_child(dp)
	_detail_panel = dp
	_aim = HoverAim.new(dp, func(t): _show_detail(t.card))
	add_child(_aim)
	_detail = VBoxContainer.new()
	_detail.add_theme_constant_override("separation", 10)
	dp.add_child(_detail)
	_show_detail({})
	if Game.offline:
		_show = "all"
	else:
		var spin := UI.spinner(self, Vector2(690, 580))
		var r := await Api.request("GET", "/api/profile/inventory")
		await Game.load_veterans()   # (each card's veteran marks)
		await Game.load_looks()   # (which cards move, and the covers they wear)
		spin.queue_free()
		if not r.ok or not (r.data is Array):   # (not "none of these yet": they may have them all)
			couldnt_load(r)
			return
		for row in r.data:
			_owned[str(row.get("art_url", ""))] = row
		_build_craft_bar()
		_detail_id = "-"   # (the collection, now that it is known)
		_show_detail({})
	_sync_chips()
	_render()


func _build_filters() -> void:
	var bar := HBoxContainer.new()
	bar.position = Vector2(20, UI.low(116, 84))
	bar.add_theme_constant_override("separation", 6)   # (snug: every filter fits across 1920)
	add_child(bar)
	if not Game.offline:
		bar.add_child(_chip("show", "owned", "OWNED"))
		bar.add_child(_chip("show", "missing", "NOT OWNED"))
		bar.add_child(_chip("show", "all", "ALL"))
		bar.add_child(_spacer())
		bar.add_child(_chip("look", "anim", "✦ ANIMATED"))   # (then the three before count animated versions, not cards)
		bar.add_child(_chip("look", "cover", "COVERS"))
		bar.add_child(_spacer())
	var clans := CardDB.clans()
	if clans.size() <= 3:
		bar.add_child(_chip("faction", "all", "ALL CLANS"))
		for c in clans:
			bar.add_child(_chip("faction", c.id, str(c.name).to_upper()))
	else:   # (more clans than fit as buttons: a list, like the Deck Builder's)
		var pick := OptionButton.new()
		pick.add_item("ALL CLANS")
		pick.set_item_metadata(0, "all")
		for c in clans:
			pick.add_item(str(c.name).to_upper())
			pick.set_item_metadata(pick.item_count - 1, c.id)
		pick.custom_minimum_size = Vector2(250, 58)
		pick.add_theme_font_size_override("font_size", 21)
		pick.item_selected.connect(func(i):
			Sfx.play("click")
			_faction = str(pick.get_item_metadata(i))
			_refilter())
		bar.add_child(pick)
	bar.add_child(_spacer())
	for k in [["all", "ANY TYPE"], ["gang_member", "UNITS"], ["hustle", "HUSTLE"], ["ambush", "AMBUSH"], ["leader", "LEADER"]]:
		bar.add_child(_chip("kind", k[0], k[1]))
	var sub := OptionButton.new()
	for i in SUBS.size():
		sub.add_item(SUBS[i][1], i)
	sub.custom_minimum_size = Vector2(300, 54)
	sub.fit_to_longest_item = false   # (it stays 300 wide, clear of the card count beside it)
	sub.position = Vector2(1180, UI.low(34, 14))
	sub.add_theme_font_size_override("font_size", 20)
	sub.item_selected.connect(func(i):
		Sfx.play("click")
		_sub = SUBS[i][0]
		if _sub == "wanted" and _show == "owned":   # (you haven't got most of them)
			_show = "all"
			_sync_chips()
		_refilter())
	add_child(sub)
	bar.add_child(_spacer())
	for r in range(1, 6):
		var b := _chip("rarity", str(r), str(UI.RARITY_LABEL[r]).to_upper())
		b.add_theme_color_override("font_color", UI.RARITY_COLOR[r])
		bar.add_child(b)


func _spacer() -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(8, 0)
	return c


func _chip(group: String, value: String, text: String) -> Button:
	var b := Button.new()
	b.text = text
	UI.tab(b)
	b.custom_minimum_size = Vector2(0, 58)
	b.add_theme_font_size_override("font_size", 21)
	b.pressed.connect(func():
		Sfx.play("click")
		match group:
			"show":
				_show = value
			"faction":
				_faction = value
			"kind":
				_kind = value
			"rarity":
				if _rarities.has(int(value)):
					_rarities.erase(int(value))
				else:
					_rarities[int(value)] = true
			"look":   # (pressed again: off)
				_look = "" if _look == value else value
				_show_anim = _look == "anim"   # (the big card moves while it's the animated versions you're looking through)
				_detail_id = "-" if _detail_id != "" else ""   # (hovered again, a card is shown the new way)
		_sync_chips()
		_refilter())
	_chips["%s:%s" % [group, value]] = b
	return b


func _sync_chips() -> void:
	for key in _chips:
		var parts: PackedStringArray = key.split(":")
		var on := false
		match parts[0]:
			"show":
				on = _show == parts[1]
			"faction":
				on = _faction == parts[1]
			"kind":
				on = _kind == parts[1]
			"rarity":
				on = _rarities.has(int(parts[1]))
			"look":
				on = _look == parts[1]
		var b: Button = _chips[key]
		b.set_pressed_no_signal(on)
		# The chosen ones light up (a rarity in its own colour)
		var accent: Color = UI.RARITY_COLOR[int(parts[1])] if parts[0] == "rarity" else UI.BLUE
		for state in ["normal", "hover", "pressed"]:
			if on:
				b.add_theme_stylebox_override(state, UI.button_box(accent, "hover" if state == "hover" else "normal", true))
			else:
				b.remove_theme_stylebox_override(state)
		for c in ["font_color", "font_pressed_color", "font_hover_pressed_color"]:
			b.add_theme_color_override(c, Color.WHITE if on else accent if parts[0] == "rarity" else UI.TEXT)


## Every card there is (or every token, under TOKENS): catalog cards merged with the player's inventory row when owned.
func _entries() -> Array:
	var out: Array = []
	var seen := {}
	for id in CardDB.all():
		seen[id] = true   # (before the skip: an owned token isn't an unknown card either)
		if CardDB.get_card(id).get("token", false) != (_sub == "token"):   # tokens (made only by effects): only under TOKENS
			continue
		var c: Dictionary = CardDB.get_card(id).duplicate()
		var row = _owned.get(id)
		if row != null:
			for key in ["name", "rarity", "authority", "attack", "defense"]:
				if row.get(key) != null:
					c[key] = row[key]
			c.quantity = int(row.get("quantity", 0))
		out.append(c)
	for id in _owned:   # owned cards the rules data doesn't know yet
		if not seen.has(id):
			var row: Dictionary = _owned[id]
			out.append({"id": id, "art_url": id, "name": row.name, "rarity": row.rarity, "cardType": row.card_type,
				"clanTag": row.get("clan_tag", ""), "effectText": row.get("effect_text", ""), "quantity": row.quantity})
	return out


## Whether you own this card's animated version (Game.animated: crafted or bought). Tokens never have one.
func _owns_animated(c: Dictionary) -> bool:
	return Game.animated.has(str(c.get("art_url", c.get("id", "")))) and not c.get("token", false)


## Whether a card counts among what's being looked through: every card, those with an animated version, or those that can wear a cover.
func _looked_at(c: Dictionary) -> bool:
	match _look:
		"anim":
			return CardDB.get_card(str(c.get("id", ""))).get("artFx") is Dictionary and not c.get("token", false)
		"cover":
			return not c.get("token", false)
	return true


## Whether you have it: the card, its animated version, or a cover for it. (Tokens are only ever made in matches: nobody's missing them.)
func _got(c: Dictionary) -> bool:
	match _look:
		"anim":
			return _owns_animated(c)
		"cover":
			return not _covers_of(str(c.get("id", ""))).is_empty()
	return int(c.get("quantity", 0)) > 0 or c.get("token", false)


## The covers you have for a card (styles).
func _covers_of(id: String) -> Array:
	return (Game.variants.get("owned", []) as Array).filter(func(o): return o is Dictionary and str(o.get("card", "")) == id).map(func(o): return str(o.get("style", "")))


## The zoom here shows a card still or animated, as the big card beside the grid does (yours or not: a preview).
func _zoom(c: Dictionary) -> void:
	var zc := c.duplicate()
	zc.anim = _show_anim
	UI.card_zoom(self, zc)


func _sub_matches(c: Dictionary) -> bool:
	var sub := str(c.get("subtype", ""))
	match _sub:
		"striver", "brawler", "heavy":
			return c.get("cardType") == "gang_member" and (sub if sub != "" else "brawler") == _sub
		"heavy1", "heavy2", "heavy3":
			return DuelState.needs_tribute(c) and DuelState.tributes_for(c) == int(_sub.substr(5))
		"continuous", "equip":
			return str(c.get("cardType", "")) in ["hustle", "ambush"] and sub == _sub
		"wanted":
			return Game.wants(str(c.get("id", "")))
	return true


## Other cards, or another order: from the top.
func _refilter() -> void:
	(_grid.get_parent().get_parent() as ScrollContainer).scroll_vertical = 0
	_render()


func _render() -> void:
	_tiles.clear()
	var list: Array = []
	var got := 0
	var out_of := 0
	for c in CardSort.sorted(_entries(), CardSort.way("library_sort")):
		if _faction != "all" and str(c.get("clan", "")) != _faction:
			continue
		if _kind != "all" and str(c.get("cardType", "")) != _kind:
			continue
		if not _rarities.is_empty() and not _rarities.has(int(c.get("rarity", 1))):
			continue
		if not _sub_matches(c):
			continue
		if _query != "" and not CardDB.search_hit(c, _query):
			continue
		if not _looked_at(c):
			continue
		var have := _got(c)
		out_of += 1
		got += int(have)
		if _show != "all" and not c.get("token", false) and have != (_show == "owned"):
			continue
		list.append(c)
	TileFill.into(_grid, list, _tile, TILE)
	var shown := list.size()
	var what: String = {"anim": "animated", "cover": "with covers"}.get(_look, "cards")
	match _show:
		"owned":
			_total.text = "%d of %d %s" % [got, out_of, what]
		"missing":
			_total.text = "%d %s" % [shown, {"anim": "to animate", "cover": "without covers"}.get(_look, "to find")]
		_:
			_total.text = "%d %s" % [shown, what if _look == "anim" else ("card" if shown == 1 else "cards")]
	if shown == 0:
		_grid.add_child(_nothing(got, out_of))


## A card's tile in the grid.
func _tile(c: Dictionary) -> CardTile:
	var covers := _covers_of(str(c.get("id", ""))) if _look == "cover" else []
	if not covers.is_empty() and Game.cover_of(c) == "":
		c.cover = covers[0]   # (none put on: one you have, to see it)
	var tile := CardTile.make(c, TILE)
	tile.veteran = Game.veteran_tier(str(c.get("id", "")))
	tile.fresh = Game.is_fresh(_owned.get(str(c.get("id", "")), {}))
	tile.wanted = Game.wants(str(c.get("id", "")))
	var qty := int(c.get("quantity", 0))
	if qty > 1:
		tile.count_badge = "×%d" % qty
	if _look == "cover" and covers.size() > 1:
		tile.badge = "%d" % covers.size()
	elif _look == "anim" and _show == "all" and _got(c):
		tile.badge = "✦"
	tile.dimmed = not Game.offline and qty == 0
	tile.selected = not _pick.is_empty() and str(_pick.get("id", "")) == str(c.get("id", ""))
	_tiles[str(c.get("id", ""))] = tile
	tile.hovered.connect(_aim.over)
	tile.pressed.connect(func(t):
		if Game.offline:
			_zoom(t.card)
		else:
			_select(t.card))
	tile.zoomed.connect(func(t): _zoom(t.card))
	return tile


## An empty grid: why, and the way on.
func _nothing(got: int, out_of: int) -> Control:
	var col := VBoxContainer.new()
	col.custom_minimum_size = Vector2(1270, 0)
	col.add_theme_constant_override("separation", 14)
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, UI.low(150, 90))
	col.add_child(gap)
	var head := "NO CARDS MATCH THESE FILTERS"
	var text := ""
	var act := []   # [the button's words, what it shows]
	if _query.strip_edges() != "" and out_of == 0:
		head = "NO CARDS MATCH \"%s\"" % _query.strip_edges().to_upper()
	elif out_of > 0 and _show == "missing":
		head = {"anim": "YOU HAVE ALL OF THESE ANIMATED", "cover": "THESE ALL HAVE A COVER"}.get(_look, "YOU HAVE ALL OF THESE")
	elif out_of > 0 and got == 0:
		match _look:
			"anim":
				head = "NONE ANIMATED YET"
				text = "Any card you own can be made to move, for good: pick it and craft its animated version for Dust, or look for it in the Shop's ANIMATED for Contraband."
				act = ["SEE THE ANIMATED CARDS", "missing"]
			"cover":
				head = "NO COVERS YET"
				text = "A cover is a card's picture printed another way: a comic book, noir, stained glass and more. Pick a card you own, then press COVERS under it. Some achievements and clan mastery levels give one free."
				act = ["PICK A CARD", "missing"]
			_:
				head = "NONE OF THESE YET"
				text = "Hover a card to see how to get it."
				act = ["SEE THEM", "missing"]
	var h := UI.label(head, 36, UI.GOLD, true)
	h.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(h)
	if text != "":
		var t := UI.label(text, 23, Color(0.86, 0.86, 0.95))
		t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		t.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		t.custom_minimum_size = Vector2(860, 0)
		t.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		col.add_child(t)
	if not act.is_empty():
		var b := UI.button(act[0], func():
			_show = act[1]
			_sync_chips()
			_render(), Vector2(400, 62), UI.GOLD)
		b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		col.add_child(b)
	return col


## The big card's still / animated switch: the card changes in place, and the choice stays for the next card.
func _flip_anim(b: Button, c: Dictionary) -> void:
	_show_anim = not _show_anim
	_anim_label(b)
	if _hero_mat:
		UI.rarity_fx(_hero_mat, int(c.get("rarity", 1)), randf(), c if _show_anim else {})


## The mastery box's buttons: the big card as it'd be at a veteran rank.
func _try_on(tier: int, c: Dictionary) -> void:
	if _hero_mat:
		UI.VeteranLook.try_on(_hero, _hero_mat, tier, c)


## Its variant covers (ui/cover_picker.gd): what's put on shows on its tile and the big card.
## Whether a card can go on the wanted list: one that packs and auctions have, and that a deck could use another copy of.
func _can_want(c: Dictionary) -> bool:
	var id := str(c.get("id", ""))
	return not Game.offline and not CardDB.get_card(id).is_empty() and not c.get("token", false) and _have(c) < _cap(c) \
		and _prize_of(id) == "" and _season_of(id) < 0 and Cutscene.campaign_of(id).is_empty()


## I WANT IT / WANTED: puts the card on the wanted list, or takes it off.
func _want_button(c: Dictionary) -> Button:
	var id := str(c.get("id", ""))
	var b := UI.button("", func(): pass, Vector2(136, 38), UI.BLUE)
	var show := func():
		b.text = "★ WANTED" if Game.wants(id) else "I WANT IT"
		b.add_theme_color_override("font_color", UI.GOLD if Game.wants(id) else UI.TEXT)
	show.call()
	b.tooltip_text = "Cards you want come first in the Auction House, and a pack tells you when one turns up."
	b.pressed.connect(func():
		b.disabled = true
		var r := await Game.want(id, not Game.wants(id))
		if not is_inside_tree():
			return
		if is_instance_valid(b):
			b.disabled = false
			show.call()
		if not r.ok:
			UI.toast(self, r.error, UI.RED)
			return
		if is_instance_valid(_tiles.get(id)):
			(_tiles[id] as CardTile).wanted = Game.wants(id)
		if Game.wants(id):
			Sfx.play("slam", 1.6, -9.0)
			if _told_wanted:
				return
			_told_wanted = true
			UI.toast(self, "Wanted: it comes first in the Auction House, and a pack tells you when it turns up.", UI.GOLD)
		elif _sub == "wanted":
			_render())
	return b


func _covers(c: Dictionary) -> void:
	CoverPicker.open(self, c, _have_line(c)).changed.connect(func():
		if _look == "cover":
			_render()   # (one more with a cover, or shown in another)
		else:
			for id in CoverPicker.line_of(c):   # (a Striver's: on every level)
				if is_instance_valid(_tiles.get(id)):
					(_tiles[id] as CardTile).recover()
		_detail_id = "-"
		_show_detail(c))


func _anim_label(b: Button) -> void:
	b.text = "■  SHOW STILL" if _show_anim else "▶  SHOW ANIMATED"


func _show_detail(c: Dictionary) -> void:
	var id := str(c.get("id", ""))
	if id == _detail_id:
		return
	_detail_id = id
	for n in _detail.get_children():
		n.queue_free()
	_hero = null
	_hero_mat = null
	_detail.scale = Vector2.ONE
	_detail_panel.size = Vector2(520, _tall())
	_detail.add_theme_constant_override("separation", 10)
	if c.is_empty():
		_show_collection()
		return
	# The card, big, in 3D: it tilts toward the mouse over the panel, and sways gently otherwise
	var holder := CenterContainer.new()
	var big := UI.low(467, 330)
	holder.custom_minimum_size = Vector2(480, big + 3.0)
	_detail.add_child(holder)
	_hero = UI.texture_rect(UI.card_art(c), Vector2(roundf(big * 330.0 / 467.0), big))
	_hero.pivot_offset = _hero.size / 2
	if _hero.texture:
		_hero_mat = UI.card_material(_hero.size, int(c.get("rarity", 1)), c if _show_anim else {}, true)
		UI.cover_fx(_hero_mat, Game.cover_of(c), c)
		_hero.material = _hero_mat
	holder.add_child(_hero)
	var vet := Game.veteran_tier(id)
	if vet > 0 and _hero.texture:   # its veteran frame
		UI.veteran_fx(_hero_mat, vet, c)
	_hero.modulate.a = 0.0
	_hero.scale = Vector2.ONE * 0.9
	var tw := _hero.create_tween().set_parallel()
	tw.tween_property(_hero, "modulate:a", 1.0, 0.14)
	tw.tween_property(_hero, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	# The card is the same size for every card; what is said under it scrolls when it runs long
	var below := ScrollContainer.new()
	below.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	below.custom_minimum_size = Vector2(480, 270)
	_detail.add_child(below)
	var info := VBoxContainer.new()
	info.add_theme_constant_override("separation", 10)
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	below.add_child(info)
	var called := UI.label(str(c.get("name", "?")), 34, Color.WHITE, true)
	var wide := called.get_minimum_size().x
	if wide > 460.0:   # (a long name is written smaller: everything here leaves the scroll bar its room, or the panel grows off the screen)
		called.label_settings.font_size = int(called.label_settings.font_size * 460.0 / wide)
	info.add_child(called)
	var looks := HBoxContainer.new()   # its other looks: the animated version (the card above shows it at a press) and its covers
	looks.add_theme_constant_override("separation", 12)
	info.add_child(looks)
	if CardDB.get_card(id).get("artFx") is Dictionary:
		var mine: bool = Game.animated.has(id)
		var flip := UI.button("", func(): pass, Vector2(222, 42), UI.GOLD if mine else UI.PURPLE)
		flip.pressed.connect(_flip_anim.bind(flip, c))
		flip.tooltip_text = "You have its animated version: every copy moves, in your collection and in your matches." if mine \
			else "Its animated version. Craft it below for Dust, or buy it in the Shop (ANIMATED) for Contraband: every copy of this card moves, in your collection and in your matches."
		_anim_label(flip)
		looks.add_child(flip)
	if not Game.offline and not Game.variants.is_empty() and not CardDB.get_card(id).get("token", false):
		var worn := str(Game.covers.get(id, ""))
		var free := CoverPicker.free_for(c).size()
		var b := UI.button(("COVERS  ·  %s" if UI.CoverLook.title(worn).length() < 11 else "%s") % UI.CoverLook.title(worn).to_upper() if worn != "" else ("COVERS  ·  %d FREE" % free if free > 0 and _have_line(c) > 0 else "COVERS"),
			_covers.bind(c), Vector2(222, 42), Color(str(UI.CoverLook.style(worn).get("color", "#ffd060"))) if worn != "" or free > 0 else UI.BLUE)
		b.tooltip_text = "Its picture printed another way: a comic book, noir, pencils, a street mural, stained glass and more."
		looks.add_child(b)
	var rarity := int(c.get("rarity", 1))
	var kind := str(UI.TYPE_NAMES.get(c.get("cardType", ""), "CARD"))
	var sub = c.get("subtype")
	var line := "%s%s  ·  %s" % [kind, ("  ·  " + str(sub).to_upper()) if sub is String else "", str(UI.RARITY_LABEL.get(rarity, "")).to_upper()]
	var kind_row := HBoxContainer.new()
	info.add_child(kind_row)
	var kind_line := UI.label(line, 17, UI.rarity_color(rarity))
	kind_line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	kind_line.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	kind_row.add_child(kind_line)
	if _can_want(c):
		kind_row.add_child(_want_button(c))
	var vet_box := UI.veteran_box(id, vet, false, 440, -1, _try_on.bind(c))   # (room for its edge and the scroll bar)
	if vet_box:
		info.add_child(vet_box)
	if c.get("cardType") in ["gang_member", "leader"]:
		var q: bool = CardDB.get_card(str(c.get("art_url", c.get("id", "")))).get("varStats", false)
		var st := ("ATK ?   DEF ?" if q else "ATK %d   DEF %d" % [int(c.get("attack", 0)), int(c.get("defense", 0))])
		info.add_child(UI.label("%s   ·   AUTHORITY %d" % [st, int(c.get("authority", 0))], 22, UI.GOLD, true))
	# Keywords are coloured and explain themselves when hovered
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.fit_content = true
	t.scroll_active = false
	t.meta_underlined = false
	t.add_theme_font_size_override("normal_font_size", UI.text_size(18))
	t.add_theme_font_size_override("bold_font_size", UI.text_size(18))
	t.add_theme_color_override("default_color", Color(0.88, 0.88, 0.95))
	t.text = Keywords.markup(str(c.get("effectText", "")))
	t.custom_minimum_size = Vector2(460, 0)
	t.meta_hover_started.connect(func(meta): t.tooltip_text = Keywords.LIST.get(str(meta), [null, ""])[1])
	t.meta_hover_ended.connect(func(_meta): t.tooltip_text = "")
	info.add_child(t)
	if not Game.offline:   # owned: a pip for each copy a deck can hold
		var have := int(c.get("quantity", 0))
		var cap := 1 if c.get("cardType") == "leader" else 3
		var pips := ""
		for i in cap:
			pips += "◆ " if i < have else "◇ "
		var extra := "  +%d" % (have - cap) if have > cap else ""
		info.add_child(UI.label("OWNED  %s%s" % [pips.strip_edges(), extra], 20, UI.BLUE if have > 0 else UI.MUTED, true))
	info.add_child(_obtain(c))
	_fit_detail(below)


## The text under the card gets the rest of the panel's height (it scrolls when it runs long), so the
## big card is always the same size.
func _fit_detail(below: Control) -> void:
	var id := _detail_id
	await get_tree().process_frame   # (laid out: where the column starts in the panel is known)
	if id != _detail_id or not is_instance_valid(below):
		return
	var room := _tall() - 2.0 * _detail.position.y
	below.custom_minimum_size.y = maxf(120.0, room - UI.low(467, 330) - 3.0 - 10.0)
	_detail_panel.size = Vector2(520, _tall())   # (the panel had grown with the text)


## "HOW TO GET IT": a prize card's one way (its boss, its Story Mode campaign, or its ranked season's prize ranks), or the packs it
## drops from, its Dust price and the Auction House (backend/economy: packOpener, crafting, auction).
func _obtain(c: Dictionary) -> Control:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 2)
	box.add_child(UI.label("HOW TO GET IT", 16, UI.MUTED, true))
	var id := str(c.get("id", ""))
	var boss := _prize_of(id)
	var season := _season_of(id)
	var told := Cutscene.campaign_of(id)
	var lines: Array = []
	if boss != "":
		lines = ["Beat %s in Turf Defense: its prize, for the first Street clear." % boss,
			"Not in packs, crafting or the Auction House."]
	elif not told.is_empty():
		var where := "%s, the %s campaign in Story Mode" % [str(told.title).to_upper(), str(CardDB.clan(str(told.clan)).get("name", told.clan))]
		lines = ["Finish %s: its prize, the first time." % where if str(told.get("prize", "")) == id else "See the right one of the two endings of %s: each of them wins a leader." % where,
			"Not in packs, crafting or the Auction House."]
	elif season >= 0:
		lines = ["Reach %s in Ranked Season %d: the season's prize card." % [" or ".join(_craft.get("seasonPrizeRanks", ["Legend"])), season],
			"Not in packs, crafting or the Auction House."]
	else:
		var neutral := str(c.get("clan", "")) == "neutral"
		var craft := int(_values(c).get("craft", 0))
		lines = ["Packs: any clan's pack in the Shop (Neutral cards come in all of them)." if neutral
				else "Packs: %s packs in the Shop." % str(c.get("clanName", str(c.get("clan", "")).capitalize())),
			("Craft it for %d Dust, or buy one in the Auction House." % craft) if craft > 0
				else "Craft it with Dust, or buy one in the Auction House."]
		if c.get("cardType") == "gang_member" and int(c.get("level", 1)) > 1:
			lines.append("In a match: a LV%d copy PROMOTES into it from your Hideout." % (int(c.get("level", 1)) - 1))
	for s in lines:
		var l := UI.label(s, 16, Color(0.8, 0.8, 0.88))
		l.autowrap_mode = TextServer.AUTOWRAP_WORD
		l.custom_minimum_size = Vector2(460, 0)
		box.add_child(l)
	return box


## The ranked season whose prize card this is (it or a lower level of it), or -1 (GET /api/craft).
func _season_of(id: String) -> int:
	var s = _craft.get("seasonPrizes", {}).get(id)
	return int(s) if s != null else -1


## Before a card is hovered: the collection at a glance (all of it, then each clan, then each
## rarity), every bar filling as it appears.
func _show_collection() -> void:
	var many := CardDB.clans().size() > 4   # (a row per clan: closer together when there are many)
	if many:
		_detail.add_theme_constant_override("separation", 3)
	var all: Array = []
	for id in CardDB.all():
		var cd: Dictionary = CardDB.get_card(id)
		if not cd.get("token", false):
			all.append(cd)
	var owned := func(cd: Dictionary) -> bool:
		var row = _owned.get(str(cd.get("id", "")))
		return Game.offline or (row is Dictionary and int(row.get("quantity", 0)) > 0)
	var head := UI.label("YOUR COLLECTION", 30, UI.GOLD, true)
	_detail.add_child(head)
	var have := all.filter(owned).size()
	var big := UI.label("%d / %d cards" % [have, all.size()], 44, Color.WHITE, true)
	_detail.add_child(big)
	var i := 0
	_detail.add_child(_bar_row("", have, all.size(), UI.GOLD, i))
	_detail.add_child(_gap(14))
	_detail.add_child(UI.label("BY CLAN", 18, UI.MUTED, true))
	for clan in CardDB.clans():
		var of_clan := all.filter(func(cd): return str(cd.get("clan", "")) == clan.id)
		i += 1
		_detail.add_child(_bar_row(str(clan.name).to_upper(), of_clan.filter(owned).size(), of_clan.size(), clan.color, i, many))
	_detail.add_child(_gap(14))
	_detail.add_child(UI.label("BY RARITY", 18, UI.MUTED, true))
	for r in [5, 4, 3, 2, 1]:
		var of_r := all.filter(func(cd): return int(cd.get("rarity", 1)) == r)
		if of_r.is_empty():
			continue
		i += 1
		_detail.add_child(_bar_row(str(UI.RARITY_LABEL.get(r, "")).to_upper(), of_r.filter(owned).size(), of_r.size(), UI.rarity_color(r), i, many))
	_detail.add_child(_gap(18))
	var hint := UI.label(UI.touch_words("Hover a card to see it here. Click one to scrap or craft it."), 17, UI.MUTED)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD
	hint.custom_minimum_size = Vector2(470, 0)
	_detail.add_child(hint)


func _gap(h: float) -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(0, h)
	return c


## "NEBULA  ███████░░░  31 / 38": the bar fills from empty, one row after another.
func _bar_row(text: String, n: int, of: int, col: Color, i: int, compact := false) -> Control:
	var row := Control.new()
	row.custom_minimum_size = Vector2(470, (25 if compact else 30) if text != "" else 22)
	var y := 0.0
	if text != "":
		var l := UI.label(text, 17, col, true)
		l.position = Vector2(0, 3)
		row.add_child(l)
	var back := ColorRect.new()
	back.color = Color(1, 1, 1, 0.08)
	back.position = Vector2(130 if text != "" else 0, 9 if text != "" else 4)
	back.size = Vector2(240 if text != "" else 470, 12)
	row.add_child(back)
	var fill := ColorRect.new()
	fill.color = col
	fill.position = back.position
	fill.size = Vector2(0, back.size.y)
	row.add_child(fill)
	var k := float(n) / maxf(1.0, of)
	fill.create_tween().tween_property(fill, "size:x", back.size.x * k, 0.7).set_delay(0.15 + i * 0.06).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if text != "":
		var num := UI.label("%d / %d" % [n, of], 16, Color.WHITE if n == of else UI.MUTED, n == of)
		num.position = Vector2(388, 4)
		row.add_child(num)
	return row


func _process(delta: float) -> void:
	if _hero_mat == null or not is_instance_valid(_hero):
		return
	var t := Time.get_ticks_msec() / 1000.0
	var target := Vector2(sin(t * 0.7) * 5.0, cos(t * 0.53) * 3.5)   # (a slow sway)
	if _detail_panel and _detail_panel.get_global_rect().has_point(Game.pad.pointer(self)):
		var c := _hero.get_global_rect().get_center()
		var m := ((Game.pad.pointer(self) - c) / (_hero.size * 0.6)).clamp(-Vector2.ONE, Vector2.ONE)
		target = Vector2(-m.x, m.y) * 14.0
	_hero_tilt = _hero_tilt.lerp(target, 1.0 - exp(-8.0 * delta))
	_hero_mat.set_shader_parameter("y_rot", _hero_tilt.x)
	_hero_mat.set_shader_parameter("x_rot", _hero_tilt.y)
	_hero_mat.set_shader_parameter("glare", clampf(_hero_tilt.length() / 14.0, 0.0, 1.0))


# ── Crafting ─────────────────────────────────────────────────────────────────

## The boss whose Turf Defense prize this card is (it or a lower level of it), or "".
static func _prize_of(id: String) -> String:
	var data = JSON.parse_string(FileAccess.get_file_as_string("res://data/bosses.json"))
	if not data is Dictionary:
		return ""
	for b in data.get("bosses", []):
		var cur := str(b.get("prize", ""))
		var seen := 0
		while cur != "" and seen < 5:
			if cur == id:
				return str(b.get("short", b.get("name", "")))
			var nxt = CardDB.get_card(cur).get("promotesTo")
			cur = str(nxt) if nxt is String else ""
			seen += 1
	return ""

func _build_craft_bar() -> void:
	var p := UI.panel(UI.PURPLE, Color(0.06, 0.03, 0.09, 0.94))
	p.position = Vector2(250, UI.low(992, 778))
	p.size = Vector2(1650, 76)
	add_child(p)
	_bar = HBoxContainer.new()
	_bar.add_theme_constant_override("separation", 16)
	p.add_child(_bar)
	var r := await Api.request("GET", "/api/craft")
	if r.ok and r.data is Dictionary:
		_craft = r.data
	_render_bar()


## Dust, the picked card with its scrap and craft buttons, and "scrap extras".
func _render_bar() -> void:
	if _bar == null:
		return
	for c in _bar.get_children():
		c.queue_free()
	var pile := UI.icon("dust", 46)
	if pile:
		_bar.add_child(pile)
	var dust := UI.label("%d DUST" % int(_craft.get("dust", 0)), 26, UI.PURPLE, true)
	if _dust_was >= 0 and _dust_was != int(_craft.get("dust", 0)):   # (it runs to the new amount)
		UI.count_up(dust, _dust_was, int(_craft.get("dust", 0)), 0.8, "%d DUST", "click")
	_dust_was = int(_craft.get("dust", 0))
	dust.custom_minimum_size = Vector2(190, 0)
	dust.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	dust.tooltip_text = "Scrap cards to make Dust, then spend it crafting the cards you're missing."
	dust.mouse_filter = Control.MOUSE_FILTER_PASS
	_bar.add_child(dust)
	# (two lines: its name, cut short if there's no room for all of it; then its rarity, how many you have and where a prize is from)
	var about := VBoxContainer.new()
	about.add_theme_constant_override("separation", -2)
	about.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	about.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_bar.add_child(about)
	var info := UI.label("", 21, Color(0.9, 0.9, 1.0), true)
	info.clip_text = true
	info.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	about.add_child(info)
	if _pick.is_empty():
		info.text = UI.touch_words("Click a card to scrap or craft it")
		info.add_theme_color_override("font_color", UI.MUTED)
	else:
		var have := _have(_pick)
		var cap := _cap(_pick)
		var v := _values(_pick)
		info.text = str(_pick.get("name", "?")).to_upper()
		info.add_theme_color_override("font_color", UI.rarity_color(_pick.get("rarity")))
		var boss := _prize_of(str(_pick.get("id", "")))
		var season := _season_of(str(_pick.get("id", "")))
		var told := Cutscene.campaign_of(str(_pick.get("id", "")))
		var prize := "BOSS PRIZE  ·  BEAT %s" % boss.to_upper() if boss != "" \
			else ("STORY PRIZE  ·  FINISH %s" if str(told.get("prize", "")) == str(_pick.get("id", "")) else "STORY LEADER  ·  %s") % str(told.title).to_upper() if not told.is_empty() \
			else ("SEASON PRIZE  ·  RANKED SEASON %d" % season if season >= 0 else "")
		var line := HBoxContainer.new()
		line.add_theme_constant_override("separation", 14)
		about.add_child(line)
		line.add_child(UI.label("%s  ·  OWNED %d / %d" % [str(UI.RARITY_LABEL.get(int(_pick.get("rarity", 1)), "")).to_upper(), have, cap], 18, Color(0.8, 0.8, 0.9), true))
		var scrap := UI.button("SCRAP  +%d" % int(v.get("scrap", 0)), _scrap, Vector2(200, 56), UI.RED)
		scrap.disabled = have <= 0 or prize != ""
		scrap.tooltip_text = "A prize card can't be scrapped." if prize != "" else ("Turn one copy into Dust." if have > 0 else "You don't own this card.")
		_bar.add_child(scrap)
		if prize != "":   # (a prize: only beating its boss, finishing its campaign, or reaching its season's prize ranks, gives it)
			var only := UI.label(prize, 18, UI.GOLD, true)
			only.clip_text = true
			only.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			only.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			line.add_child(only)
		else:
			var make := UI.button("CRAFT  −%d" % int(v.get("craft", 0)), _make, Vector2(200, 56), UI.GREEN)
			make.disabled = have >= cap or int(_craft.get("dust", 0)) < int(v.get("craft", 0))
			make.tooltip_text = "You have all a deck can use." if have >= cap else ("Not enough Dust." if make.disabled else "Make a copy from Dust.")
			_bar.add_child(make)
		var offer := _anim_offer(str(_pick.get("id", "")))
		if not offer.is_empty():   # its animated version: crafted here for Dust (or bought in the Shop)
			if offer.get("owned", false):
				var done := UI.label("✦ ANIMATED", 20, UI.GOLD, true)
				done.size_flags_vertical = Control.SIZE_SHRINK_CENTER
				_bar.add_child(done)
			else:
				var cost := int(offer.get("dust", 0))
				var anim := UI.button("✦ ANIMATED  −%d" % cost, _make_animated, Vector2(260, 56), UI.GOLD)
				anim.disabled = have <= 0 or int(_craft.get("dust", 0)) < cost
				anim.tooltip_text = "Craft or find the card first." if have <= 0 else ("Not enough Dust." if anim.disabled \
					else "Every copy of this card moves, in your collection and in your matches. Or buy it in the Shop for Contraband.")
				_bar.add_child(anim)
	var extras := int(_craft.get("extras", 0))
	var all := UI.button("SCRAP EXTRAS  +%d" % int(_craft.get("extrasDust", 0)), _scrap_extras, Vector2(290, 56), UI.PURPLE)
	all.disabled = extras <= 0
	all.tooltip_text = "Scrap every copy beyond what a deck can hold (3 of a card, 1 leader): %d card%s." % [extras, "" if extras == 1 else "s"] \
		if extras > 0 else "No extra copies: you have 3 or fewer of every card."
	_bar.add_child(all)


## The card's animated version, if it has one (Game.animated_offers): {id, rarity, dust, contraband, owned}, else {}.
func _anim_offer(id: String) -> Dictionary:
	for o in Game.animated_offers:
		if o is Dictionary and str(o.get("id", "")) == id:
			o.owned = Game.animated.has(id)
			return o
	return {}


func _make_animated() -> void:
	var c := _pick
	var offer := _anim_offer(str(c.get("id", "")))
	UI.dialog(self, "CRAFT THE ANIMATED VERSION?", "Craft the animated %s for %d Dust? Every copy of it moves, in your collection and in your matches (your opponents see it too). It's yours for good." % [
		str(c.get("name", "?")), int(offer.get("dust", 0))], [
		["CRAFT IT", func():
			var r := await Api.request("POST", "/api/animated/craft", {"card": str(c.id)})
			if not r.ok:
				UI.toast(self, r.error, UI.RED)
				return
			Game.animated[str(c.id)] = true
			_craft.dust = int(r.data.get("dust", 0))
			_render()
			_render_bar()
			_detail_id = "-"
			_show_detail(c)
			TileFill.finish(_grid)
			var tile = _tiles.get(str(c.id))
			await _reveal(c, tile)
			Sfx.play("promote", 1.1), UI.GOLD],
		["NOT NOW", func(): pass]], UI.GOLD)


func _select(c: Dictionary) -> void:
	Sfx.play("click")
	_pick = c
	for id in _tiles:
		if is_instance_valid(_tiles[id]):
			_tiles[id].selected = id == str(c.get("id", ""))
	_show_detail(c)
	_render_bar()


func _have(c: Dictionary) -> int:
	var row = _owned.get(str(c.get("id", "")))
	return int(row.get("quantity", 0)) if row is Dictionary else 0


## The same of a Striver's whole line, whichever level they have most of (a cover is for all of it).
func _have_line(c: Dictionary) -> int:
	return CoverPicker.have_of(c, func(id): return _have({"id": id}))


static func _cap(c: Dictionary) -> int:
	return 1 if str(c.get("cardType", "")) == "leader" else 3


func _values(c: Dictionary) -> Dictionary:
	var all: Dictionary = _craft.get("values", {})
	var v = all.get(str(int(c.get("rarity", 1))))
	return v if v is Dictionary else {}


func _scrap() -> void:
	var c := _pick
	var v := _values(c)
	UI.dialog(self, "SCRAP A CARD?", "Scrap one %s for %d Dust?" % [str(c.get("name", "?")), int(v.get("scrap", 0))], [
		["SCRAP", func(): _do("/api/craft/scrap", {"card": str(c.id)}, c, false), UI.RED], ["KEEP IT", func(): pass]], UI.RED)


func _make() -> void:
	var c := _pick
	var v := _values(c)
	UI.dialog(self, "CRAFT A CARD?", "Craft %s for %d Dust?" % [str(c.get("name", "?")), int(v.get("craft", 0))], [
		["CRAFT", func(): _do("/api/craft/make", {"card": str(c.id)}, c, true), UI.GREEN], ["NOT NOW", func(): pass]], UI.PURPLE)


func _do(path: String, body: Dictionary, c: Dictionary, crafting: bool) -> void:
	var r := await Api.request("POST", path, body)
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	var id := str(c.id)
	var qty := int(r.data.get("quantity", 0))
	if qty <= 0:
		_owned.erase(id)
	elif _owned.has(id):
		_owned[id].quantity = qty
	else:
		_owned[id] = {"art_url": id, "quantity": qty}
	_craft.dust = int(r.data.get("dust", 0))
	await _refresh_extras()
	_pick = c.duplicate()
	_pick.quantity = qty
	_render()
	_render_bar()
	_detail_id = "-"   # (its owned count changed)
	_show_detail(_pick)
	TileFill.finish(_grid)
	var tile = _tiles.get(id)
	if crafting:
		await _reveal(c, tile)
	if is_instance_valid(tile):
		_burst(tile, crafting)
	if crafting:
		Sfx.play("promote", 1.15)
	else:
		Sfx.play("ko", 1.3, -6.0)
		UI.toast(self, "+%d Dust" % int(r.data.get("gained", 0)), UI.PURPLE)


func _scrap_extras() -> void:
	UI.dialog(self, "SCRAP EXTRAS?", "Scrap %d extra card%s for %d Dust? You keep 3 of every card (1 of each leader), so your decks don't change." % [
		int(_craft.get("extras", 0)), "" if int(_craft.get("extras", 0)) == 1 else "s", int(_craft.get("extrasDust", 0))], [
		["SCRAP THEM", func():
			var r := await Api.request("POST", "/api/craft/extras")
			if not r.ok:
				UI.toast(self, r.error, UI.RED)
				return
			var inv := await Api.request("GET", "/api/profile/inventory")
			if inv.ok:
				_owned.clear()
				for row in inv.data:
					_owned[str(row.get("art_url", ""))] = row
			_craft.dust = int(r.data.get("dust", 0))
			await _refresh_extras()
			Sfx.play("ko", 1.2, -4.0)
			UI.toast(self, "Scrapped %s: +%d Dust" % [UI.many(int(r.data.get("scrapped", 0)), "card"), int(r.data.get("gained", 0))], UI.PURPLE)
			_render()
			_render_bar(), UI.PURPLE],
		["CANCEL", func(): pass]], UI.PURPLE)


func _refresh_extras() -> void:
	var r := await Api.request("GET", "/api/craft")
	if r.ok and r.data is Dictionary:
		_craft = r.data


## A crafted card's reveal: purple dust pulls together in the middle of the screen, a flash, and the
## card turns in under light in its rarity's colour; a click (or a moment) sends it into its slot.
func _reveal(c: Dictionary, tile) -> void:
	var col := UI.rarity_color(c.get("rarity"))
	var rarity := int(c.get("rarity", 1))
	var centre := Vector2(960, UI.low(520, 400))
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0)
	veil.size = UI.frame()
	veil.z_index = 60
	add_child(veil)
	veil.create_tween().tween_property(veil, "color:a", 0.86, 0.25)
	# The dust: specks from all round that rush in
	Sfx.play("riser", 1.1, -4.0)
	for i in 36:
		var speck := ColorRect.new()
		speck.size = Vector2(6, 6)
		speck.color = UI.PURPLE.lerp(col, randf() * 0.6)
		speck.rotation = PI / 4
		var from := centre + Vector2.from_angle(randf() * TAU) * randf_range(420, 760)
		speck.position = from
		veil.add_child(speck)
		var t := speck.create_tween()
		t.tween_property(speck, "position", centre, randf_range(0.45, 0.7)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		t.tween_callback(speck.queue_free)
	await get_tree().create_timer(0.7).timeout
	# The flash, the light and the card
	var flash := ColorRect.new()
	flash.color = Color(col.lightened(0.5), 0.85)
	flash.size = veil.size
	veil.add_child(flash)
	flash.create_tween().tween_property(flash, "color:a", 0.0, 0.5)
	Sfx.play("boom", 1.2, -4.0)
	Sfx.play("legendary" if rarity >= 5 else "promote", 1.0, -2.0)
	var rays := Node2D.new()
	rays.position = centre
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	rays.material = add
	var count := 10 + rarity * 2
	rays.draw.connect(func():
		for k in count:
			var a := k * TAU / count
			var w := 0.1 if k % 2 == 0 else 0.05
			rays.draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2.from_angle(a - w) * 900.0, Vector2.from_angle(a + w) * 900.0]),
				PackedColorArray([Color(col, 0.26), Color(col, 0.0), Color(col, 0.0)])))
	veil.add_child(rays)
	rays.create_tween().set_loops().tween_property(rays, "rotation", TAU, 18.0).from(0.0)
	var size := Vector2(380, 538)
	var art := UI.texture_rect(UI.card_art(c), size)
	art.position = centre - size / 2
	art.pivot_offset = size / 2
	var mat := UI.card_material(size, rarity, c)
	UI.cover_fx(mat, Game.cover_of(c), c)
	art.material = mat
	veil.add_child(art)
	art.scale = Vector2.ONE * 0.2
	var pop := art.create_tween().set_parallel()
	pop.tween_property(art, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	pop.tween_method(func(d: float): mat.set_shader_parameter("y_rot", d), 180.0, 0.0, 0.6).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var word := UI.label("CRAFTED", 54, col, true)
	word.size = Vector2(1920, 70)
	word.position = Vector2(0, centre.y + size.y / 2 + 20)
	word.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	veil.add_child(word)
	var name := UI.label(str(c.get("name", "")).to_upper() + "   ·   " + str(UI.RARITY_LABEL.get(rarity, "")).to_upper(), 24, Color.WHITE, true)
	name.size = Vector2(1920, 30)
	name.position = Vector2(0, word.position.y + 70)
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	veil.add_child(name)
	# Wait for a click, or a moment
	var done := [false]
	veil.mouse_filter = Control.MOUSE_FILTER_STOP
	veil.gui_input.connect(func(e): if e is InputEventMouseButton and e.pressed: done[0] = true)
	for i in 28:
		if done[0]:
			break
		await get_tree().create_timer(0.05).timeout
	# Into its slot
	var to: Vector2 = tile.global_position + tile.size / 2 if is_instance_valid(tile) else centre
	var fly := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	fly.tween_property(art, "position", to - size / 2, 0.35)
	fly.tween_property(art, "scale", Vector2.ONE * 0.36, 0.35)
	fly.tween_property(veil, "color:a", 0.0, 0.35)
	fly.tween_property(rays, "modulate:a", 0.0, 0.25)
	fly.tween_property(word, "modulate:a", 0.0, 0.2)
	fly.tween_property(name, "modulate:a", 0.0, 0.2)
	await UI.ended(fly)
	veil.queue_free()


## Sparks over a tile: purple dust drifting up when scrapped, a bright pop when crafted.
func _burst(tile: Control, crafting: bool) -> void:
	var p := CPUParticles2D.new()
	p.position = tile.global_position + tile.size / 2
	p.z_index = 50
	p.amount = 40
	p.one_shot = true
	p.explosiveness = 0.9
	p.lifetime = 0.9
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = tile.size / 2
	p.direction = Vector2.UP
	p.spread = 70.0 if crafting else 30.0
	p.initial_velocity_min = 80.0
	p.initial_velocity_max = 260.0 if crafting else 140.0
	p.gravity = Vector2(0, 120 if crafting else -60)
	p.scale_amount_min = 2.0
	p.scale_amount_max = 5.0
	p.color = UI.GOLD if crafting else UI.PURPLE
	var mat := CanvasItemMaterial.new()
	mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	p.material = mat
	add_child(p)
	p.emitting = true
	get_tree().create_timer(1.5).timeout.connect(p.queue_free)
	tile.pivot_offset = tile.size / 2
	var t := tile.create_tween()
	t.tween_property(tile, "scale", Vector2.ONE * 1.12, 0.1)
	t.tween_property(tile, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK)
