extends Screen
## Deck builder: your collection on the left, the deck on the right.
## Click (or drag) a card to add it, click (or drag back) a deck row to remove one copy.
## 40 cards, max 3 copies, plus an optional leader. A deck holds its leader's clan and Neutral cards only
## (no leader: one clan and Neutral; the server checks it too, shared/clans.js deckClanProblem). Right-click any card to zoom.
## The Hideout (under the deck list) holds the higher levels of your Strivers: click a level 2+ card
## to put it there (up to 3 of each). A Striver only promotes to a level waiting in the Hideout.
## Filters: search, clan, type/role, keyword and Authority. AUTO-FILL makes a deck of what you own, or tops it up to 40
## (ui/deck_maker.gd, which also knows what SUITS THIS DECK), TRY A HAND draws from it (ui/try_hand.gd), and deck codes (AWB1:...) share a deck as text. The server validates and saves the deck.

const TILE := Vector2(150, 212)
const COLS := 7
const Keywords := preload("res://scripts/keywords.gd")
const DeckRecord := preload("res://scripts/ui/deck_record.gd")
const CardSort := preload("res://scripts/ui/card_sort.gd")
const TileFill := preload("res://scripts/ui/tile_fill.gd")
const DeckMaker := preload("res://scripts/ui/deck_maker.gd")
const TryHand := preload("res://scripts/ui/try_hand.gd")
const Library := preload("res://scripts/screens/card_library.gd")   # (whether a card is a boss's prize)
const Cutscene := preload("res://scripts/ui/cutscene.gd")   # (or a campaign's)
const CODE_PREFIX := "AWB1:"
const KINDS := [["all", "ANY TYPE"], ["new", "NEW CARDS"], ["gang_member", "ALL UNITS"], ["striver", "STRIVERS"], ["brawler", "BRAWLERS"],
	["heavy", "HEAVIES"], ["effect", "ALL EFFECTS"], ["hustle", "HUSTLES"], ["ambush", "AMBUSHES"]]
const COSTS := [["all", "ANY AUTHORITY"], ["1-2", "AUTHORITY 1–2"], ["3-4", "AUTHORITY 3–4"], ["5-6", "AUTHORITY 5–6"], ["7-99", "AUTHORITY 7+"]]

const DECK_MIN := 40   # a deck has 40 to 60 cards (the server checks the same: backend/routes/deck.js)
const DECK_MAX := 60

var _inventory: Array = []
var _decks: Array = []
var _deck_idx := 0
var _deck_id = null
var _deck: Array = []          # one entry per copy: {cardId, name, rarity, art_url}
var _hideout: Array = []       # the same, for the Hideout (Strivers' level 2+ cards)
var _leader = null             # inventory row of the chosen leader, or null
var _dirty := false
var _filter_text := ""
var _faction := "all"
var _kind := "all"
var _keyword := "all"
var _cost := "all"

var _grid: GridContainer
var _list: VBoxContainer
var _count: Label
var _deck_name: Label
var _record: Button     # the deck's record: how often it wins (opens all of it: ui/deck_record.gd)
var _leader_box: HBoxContainer
var _stats: VBoxContainer       # the Authority curve, the deck's make-up and anything worth fixing
var _chips := {}
var _suits := {}                # card id -> how well it suits the deck, worked out when the order is asked for (not as each card goes in: they'd jump about)
var _suiting: DeckMaker = null  # (what worked it out: it can say why)
var _shown_ids := ""            # what the collection grid showed last (it deals in when this changes)
var _rows := {}                 # card id -> its row in the deck list
var _curve_was: Array = [0, 0, 0, 0, 0, 0, 0]


func _low() -> bool:
	return true


func _ready() -> void:
	UI.background(self, "menu_background.jpg", 0.72)
	Game.play_menu_music()
	_build_header()
	if not needs_server("The deck editor"):
		return
	_build_collection()
	_build_deck_panel()
	var spin := UI.spinner(self, Vector2(600, 600))
	var inv := await Api.request("GET", "/api/profile/inventory")
	var decks := await Api.request("GET", "/api/deck")
	await Game.load_veterans()   # (each card's veteran marks)
	await Game.load_looks()   # (which cards move, and the covers they wear)
	spin.queue_free()
	if not inv.ok or not decks.ok:
		couldnt_load(inv if not inv.ok else decks, Callable(), func(): Game.go("main_menu"))
		return
	_inventory = inv.data
	var fresh := _inventory.filter(func(i): return Game.is_fresh(i))   # (what you've just got comes first: NEW! on it until you've looked)
	for i in fresh:
		i["just_got"] = true
	_inventory = fresh + _inventory.filter(func(i): return not i.has("just_got"))
	_decks = decks.data if decks.data is Array else []
	if _decks.is_empty():
		_render_all()
		return
	_deck_idx = maxi(0, _decks.find_custom(func(d): return d.get("is_active", false)))
	_load_deck()


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		_exit()


# ── Layout ───────────────────────────────────────────────────────────────────

func _build_header() -> void:
	var back := UI.button("←  BACK", _exit, Vector2(180, 56))
	back.position = Vector2(24, UI.low(20, 10))
	add_child(back)
	var t := UI.panel_title("DECK BUILDER", 44, UI.GOLD, 420.0)
	t.size = Vector2(1920, 60)
	t.position = Vector2(0, UI.low(12, 2))
	add_child(t)
	_count = UI.label("0 / 40", 34, UI.RED, true)
	_count.position = Vector2(1560, UI.low(26, 16))
	add_child(_count)
	var save := UI.button("SAVE", _save, Vector2(180, 56), UI.GREEN)
	save.position = Vector2(1716, UI.low(20, 10))
	add_child(save)
	if Game.offline:
		return
	var order := CardSort.picker("deck_sort", _refilter, Vector2(230, 56), 19, [CardSort.SUITS])
	order.position = Vector2(220, UI.low(20, 10))
	add_child(order)
	# The filters fit above the collection (x 24-1190), clear of the deck switcher: the search box
	# takes what's left. More than three clans: one dropdown instead of a button each.
	var bar := HBoxContainer.new()
	bar.position = Vector2(24, UI.low(96, 76))
	bar.add_theme_constant_override("separation", 10)
	add_child(bar)
	var search := LineEdit.new()
	search.placeholder_text = "Search names, effects, keywords…"
	search.tooltip_text = "Words from a card, a rarity, or numbers: atk>1500, def<=800, cost:3. Strivers: lv:1, levels:4"
	search.clear_button_enabled = true
	search.custom_minimum_size = Vector2(150, 52)
	search.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	search.text_changed.connect(func(t):
		_filter_text = t.strip_edges().to_lower()
		_refilter())
	bar.add_child(search)
	var clans := CardDB.clans()
	if clans.size() <= 3:
		bar.add_child(_chip("faction", "all", "ALL"))
		for c in clans:
			bar.add_child(_chip("faction", c.id, str(c.name).to_upper()))
	else:
		var opts := [["all", "ALL CLANS"]]
		for c in clans:
			opts.append([c.id, str(c.name).to_upper()])
		bar.add_child(_dropdown(opts, func(v): _faction = v))
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(4, 0)
	bar.add_child(gap)
	bar.add_child(_dropdown(KINDS, func(v): _kind = v, 172.0))
	var kws := [["all", "ANY KEYWORD"]]
	for k in Keywords.LIST:
		kws.append([k, Keywords.full_name(k)])
	bar.add_child(_dropdown(kws, func(v): _keyword = v, 172.0))
	bar.add_child(_dropdown(COSTS, func(v): _cost = v, 196.0))
	bar.size = Vector2(1166, 52)
	_sync_chips()

	var sel := HBoxContainer.new()
	sel.position = Vector2(1210, UI.low(96, 76))
	sel.add_theme_constant_override("separation", 8)
	add_child(sel)
	sel.add_child(UI.button("◀", _cycle.bind(-1), Vector2(56, 52)))
	_deck_name = UI.label("—", 24, Color.WHITE, true)
	_deck_name.custom_minimum_size = Vector2(250, 52)
	_deck_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_deck_name.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	sel.add_child(_deck_name)
	sel.add_child(UI.button("▶", _cycle.bind(1), Vector2(56, 52)))
	sel.add_child(UI.button("★ ACTIVE", _set_active, Vector2(150, 52), UI.GOLD))
	sel.add_child(UI.button("+ NEW", _new_deck, Vector2(120, 52), UI.GREEN))
	# The deck's record, in the top row left of the card count (clear of the leader panel)
	_record = UI.button("RECORD", func():
		if not _decks.is_empty():
			DeckRecord.open(self, _decks[_deck_idx], _show_record), Vector2(300, 48), UI.STEEL)
	_record.position = Vector2(1232, UI.low(24, 14))
	_record.add_theme_font_size_override("font_size", 18)
	_record.tooltip_text = "How this deck does, and against which clans"
	_record.visible = false
	add_child(_record)


func _chip(group: String, value: String, text: String) -> Button:
	var b := Button.new()
	b.text = text
	UI.tab(b)
	b.custom_minimum_size = Vector2(96, 52)
	b.add_theme_font_size_override("font_size", 18)
	b.pressed.connect(func():
		Sfx.play("click")
		if group == "faction":
			_faction = value
		else:
			_kind = value
		_sync_chips()
		_refilter())
	_chips["%s:%s" % [group, value]] = b
	return b


## A filter dropdown: options [[value, label], ...]; assign(value) stores it, then the grid redraws.
func _dropdown(options: Array, assign: Callable, width := 186.0) -> OptionButton:
	var o := OptionButton.new()
	o.custom_minimum_size = Vector2(width, 52)
	o.add_theme_font_size_override("font_size", 17)
	o.fit_to_longest_item = false
	for opt in options:
		o.add_item(opt[1])
	o.get_popup().add_theme_font_size_override("font_size", 20)
	o.item_selected.connect(func(i: int):
		Sfx.play("click")
		assign.call(options[i][0])
		_refilter())
	return o


func _sync_chips() -> void:
	for key in _chips:
		var parts: PackedStringArray = key.split(":")
		_chips[key].set_pressed_no_signal((_faction if parts[0] == "faction" else _kind) == parts[1])


func _build_collection() -> void:
	# No panel: the collection lies on the workbench in the background art
	var p := UI.panel(Color(0, 0, 0, 0), Color(0, 0, 0, 0))
	p.position = Vector2(20, UI.low(166, 136))
	p.size = Vector2(1170, UI.frame().y - p.position.y - UI.low(20, 10))
	add_child(p)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	p.add_child(scroll)
	_grid = GridContainer.new()
	_grid.columns = COLS
	_grid.add_theme_constant_override("h_separation", 9)
	_grid.add_theme_constant_override("v_separation", 12)
	var room := UI.headroom(_grid)   # (room above the top row for a Striver's stars, and on the left for a card lying askew)
	room.add_theme_constant_override("margin_left", 4)
	scroll.add_child(room)
	# Drop a deck or Hideout row here to remove it
	p.set_drag_forwarding(Callable(), func(_at, d): return d is Dictionary and d.get("source") in ["deck", "hideout"],
		func(_at, d): _remove_hideout(d.cardId) if d.source == "hideout" else _remove(d.cardId))


func _build_deck_panel() -> void:
	var p := UI.glass(UI.panel(Color(1, 1, 1, 0.14), Color(0, 0, 0, 0.45)))
	p.position = Vector2(1206, UI.low(166, 136))
	p.size = Vector2(694, UI.frame().y - p.position.y - UI.low(20, 10))
	add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", int(UI.low(12, 8)))
	p.add_child(col)
	var lp := UI.glass(UI.panel(UI.STEEL, Color(0.05, 0.05, 0.11, 0.95)), Color(0.03, 0.03, 0.08, 0.6))
	col.add_child(lp)
	_leader_box = HBoxContainer.new()
	_leader_box.add_theme_constant_override("separation", 16)
	lp.add_child(_leader_box)
	_stats = VBoxContainer.new()
	_stats.add_theme_constant_override("separation", 4)
	col.add_child(_stats)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(scroll)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 6)
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_list)
	var tools := HBoxContainer.new()
	tools.add_theme_constant_override("separation", 10)
	col.add_child(tools)
	var fill := UI.button("AUTO-FILL", _auto_fill, Vector2(160, 52), UI.GREEN)
	fill.tooltip_text = "Makes a deck of %d out of the cards you own, round the ones you've put in already" % DECK_MIN
	tools.add_child(fill)
	tools.add_child(UI.button("CLEAR", func():
		if _deck.is_empty():
			return
		UI.dialog(self, "CLEAR THE DECK?", "Take every card out of this deck and its Hideout? (Nothing is saved until you press SAVE.)",
			[["CLEAR", func():
				_deck.clear()
				_hideout.clear()
				_suits.clear()
				_dirty = true
				_render_all(), UI.RED], ["CANCEL", func(): pass]]), Vector2(120, 52), UI.RED))
	tools.add_child(UI.button("COPY CODE", _copy_code, Vector2(170, 52)))
	tools.add_child(UI.button("PASTE CODE", _paste_code, Vector2(170, 52)))
	# Drop a collection card here to add it
	p.set_drag_forwarding(Callable(), func(_at, d): return d is Dictionary and d.get("source") == "collection",
		func(_at, d): _add(d.item))


# ── Data ─────────────────────────────────────────────────────────────────────

func _load_deck() -> void:
	var d: Dictionary = _decks[_deck_idx]
	_deck_id = d.id
	_deck_name.text = str(d.get("name", "Deck")).left(18) + ("  ★" if d.get("is_active", false) else "")
	_show_record()
	var r := await Api.request("GET", "/api/deck/%s" % d.id)
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	_deck = []
	for c in r.data.get("cards", []):
		for i in int(c.copies):
			_deck.append({"cardId": c.id, "name": c.name, "rarity": c.rarity, "art_url": c.get("art_url", "")})
	_hideout = []
	for c in r.data.get("hideout", []):
		for i in int(c.copies):
			_hideout.append(_entry(c))
	_leader = r.data.get("leader")
	_suits.clear()
	_dirty = false
	_render_all()


func _show_record() -> void:
	var d: Dictionary = _decks[_deck_idx]
	_record.visible = true
	_record.text = "RECORD  ·  " + ("NO MATCHES YET" if int(d.get("games", 0)) == 0 else "%s  ·  %d%%" % [DeckRecord.score(d), DeckRecord.percent(d)])


func _cycle(dir: int) -> void:
	if _decks.is_empty():
		return
	var go := func():
		_deck_idx = (_deck_idx + dir + _decks.size()) % _decks.size()
		_load_deck()
	if _dirty:
		UI.dialog(self, "UNSAVED CHANGES", "Switch decks and lose your changes?", [["SWITCH", go, UI.RED], ["CANCEL", func(): pass]])
	else:
		go.call()


func _copies(card_id) -> int:
	return _deck.filter(func(c): return c.cardId == card_id).size()


## Copies of a card in the Hideout.
func _hidden(card_id) -> int:
	return _hideout.filter(func(c): return c.cardId == card_id).size()


## A deck or Hideout entry for an inventory row.
static func _entry(item: Dictionary) -> Dictionary:
	return {"cardId": item.id, "name": item.name, "rarity": item.rarity, "art_url": item.get("art_url", ""), "level": int(item.get("level", 1))}


## The inventory row for a card game ID ("card_mili_016"), or {}.
func _item_by_art(art: String) -> Dictionary:
	for i in _inventory:
		if str(i.get("art_url", "")) == art:
			return i
	return {}


## Whether a card game ID waits in the Hideout.
func _in_hideout(art: String) -> bool:
	return _hideout.any(func(c): return str(c.art_url) == art)


## A Striver's higher levels that aren't in the Hideout ("Rook LV2"): it can't promote to them.
## owned: only the ones you own (true) or only the ones you haven't collected (false).
func _missing_levels(card_id: String, owned: bool) -> Array:
	var line := CardDB.striver_line(card_id)
	var out: Array = []
	if line.is_empty() or line[0] != card_id:
		return out
	for i in range(1, line.size()):
		if not _in_hideout(line[i]) and (_owned_copies(line[i]) > 0) == owned:
			out.append("%s LV%d" % [CardDB.get_card(line[i]).get("name", line[i]), i + 1])
	return out


func _owned_copies(card_id: String) -> int:
	for i in _inventory:
		if str(i.get("art_url", "")) == card_id:
			return int(i.get("quantity", 0))
	return 0


## Under the deck list: the Hideout, the higher levels of your Strivers you put there (click a row
## to take one out), then the levels the deck's Strivers could promote to that aren't there yet:
## + to add one you own, or NOT COLLECTED.
func _render_hideout(card_ids: Array) -> void:
	var head_row := HBoxContainer.new()
	head_row.add_theme_constant_override("separation", 12)
	_list.add_child(head_row)
	var head := UI.label("HIDEOUT  ·  %d CARD%s" % [_hideout.size(), "" if _hideout.size() == 1 else "S"], 18, UI.GOLD, true)
	head.tooltip_text = "Your Strivers' higher levels wait in the Hideout during a match. A Striver can only promote to a level that's waiting here, so put them in: click a level 2+ card in your collection (up to 3 of each)."
	head.mouse_filter = Control.MOUSE_FILTER_PASS
	head.custom_minimum_size = Vector2(440, 0)
	head_row.add_child(head)
	var wanted: Array = []   # [game id, name] of levels the deck's Strivers could use
	var seen := {}
	for id in card_ids:
		var line := CardDB.striver_line(str(id))
		if line.is_empty() or line[0] != str(id):
			continue
		for i in range(1, line.size()):
			if not seen.has(line[i]) and not _in_hideout(line[i]):
				seen[line[i]] = true
				wanted.append([line[i], "%s LV%d" % [CardDB.get_card(line[i]).get("name", line[i]), i + 1]])
	if wanted.any(func(w): return _owned_copies(w[0]) > 0):
		var all := UI.button("+ ADD ALL", _fill_hideout.bind(true), Vector2(170, 40), UI.GREEN)
		all.tooltip_text = "Put every higher level of this deck's Strivers you own in the Hideout (up to 3 of each)"
		head_row.add_child(all)
	var grouped := {}
	var order: Array = []
	for c in _hideout:
		if not grouped.has(c.cardId):
			grouped[c.cardId] = c.duplicate()
			grouped[c.cardId].count = 0
			order.append(c.cardId)
		grouped[c.cardId].count += 1
	if order.is_empty():
		var none := UI.label("   Empty: Strivers can't promote without their next level here.", 15, UI.MUTED)
		_list.add_child(none)
	for id in order:
		_rows[id] = _deck_row(grouped[id], true)
		_list.add_child(_rows[id])
	for w in wanted:
		var item := _item_by_art(w[0])
		if item.is_empty():
			_list.add_child(UI.label("   %s  —  NOT COLLECTED" % w[1], 15, UI.RED))
			continue
		var add := Button.new()
		add.text = "   +  %s  —  not in the Hideout" % w[1]
		add.alignment = HORIZONTAL_ALIGNMENT_LEFT
		add.flat = true
		add.add_theme_font_size_override("font_size", 15)
		add.add_theme_color_override("font_color", Color("ffb35c"))
		add.tooltip_text = "Click to put %s in the Hideout" % w[1]
		add.pressed.connect(func(): _add(item))
		_list.add_child(add)


## + ADD ALL: every higher level of the deck's Strivers you own goes in the Hideout (up to 3 of each).
func _fill_hideout(tell := true) -> void:
	var added := 0
	var seen := {}
	for e in _deck:
		var line := CardDB.striver_line(str(e.art_url))
		if line.is_empty() or line[0] != str(e.art_url):
			continue
		for i in range(1, line.size()):
			var item := _item_by_art(line[i])
			if item.is_empty() or seen.has(line[i]):
				continue
			seen[line[i]] = true
			while _hidden(item.id) < mini(3, int(item.get("quantity", 0))):
				_hideout.append(_entry(item))
				added += 1
	if added == 0 or not tell:
		return
	_dirty = true
	Sfx.play("draw", 1.2)
	_render_all()
	UI.toast(self, UI.many(added, "card") + " put in the Hideout", UI.GREEN)


## A Striver above level 1 (a promoted form): it never goes in the deck, it waits in the Hideout
## and comes with its level 1 card. Its level, or 0 for any other card.
static func _hideout_level(item: Dictionary) -> int:
	var lv := int(item.get("level", 1))
	return lv if item.get("card_type") == "gang_member" and lv > 1 else 0


func _add(item: Dictionary, from: Control = null) -> void:
	if not _fits(item):
		UI.toast(self, "Only %s and Neutral cards go in this deck" % _clan_name(_deck_clan()), UI.RED)
		return
	if _hideout_level(item) > 0:
		_add_hideout(item, from)
		return
	var have := _copies(item.id)
	if have >= 3:
		UI.toast(self, "Max 3 copies per card", UI.RED)
		return
	if have >= int(item.get("quantity", 0)):
		UI.toast(self, "You only own %d" % int(item.quantity), UI.RED)
		return
	if _deck.size() >= DECK_MAX:
		UI.toast(self, "Deck full (%d cards)" % DECK_MAX, UI.RED)
		return
	_deck.append({"cardId": item.id, "name": item.name, "rarity": item.rarity, "art_url": item.get("art_url", "")})
	_dirty = true
	Sfx.play("draw", 1.2)
	var art := str(item.get("art_url", ""))
	var to_add := _missing_levels(art, true)
	var missing := _missing_levels(art, false)
	if not to_add.is_empty():   # (it can't promote to a level that isn't waiting in the Hideout)
		UI.toast(self, "Put %s in the Hideout so %s can promote" % [" and ".join(to_add), item.get("name", "")], UI.GOLD)
	elif not missing.is_empty():
		UI.toast(self, "%s can't promote yet: you haven't collected %s" % [item.get("name", ""), " and ".join(missing)], UI.GOLD)
	var start := from.get_global_rect() if from and is_instance_valid(from) else Rect2()
	_render_all()
	_fly_in(item, start)
	if _deck.size() == DECK_MIN:
		_complete()


## A Striver's level 2+ card goes in the Hideout (up to 3 of each).
func _add_hideout(item: Dictionary, from: Control = null) -> void:
	if str(item.get("subtype", "")) != "striver":
		UI.toast(self, "Only a Striver's higher levels go in the Hideout", UI.RED)
		return
	var have := _hidden(item.id)
	if have >= 3:
		UI.toast(self, "Max 3 copies per card in the Hideout", UI.RED)
		return
	if have >= int(item.get("quantity", 0)):
		UI.toast(self, "You only own %d" % int(item.quantity), UI.RED)
		return
	_hideout.append(_entry(item))
	_dirty = true
	Sfx.play("draw", 1.2)
	# A hint when its earlier levels aren't in the deck / Hideout (it can't be reached)
	var line := CardDB.striver_line(str(item.get("art_url", "")))
	if not line.is_empty() and not _deck.any(func(c): return str(c.art_url) == line[0]):
		UI.toast(self, "%s is in the Hideout, but this deck has no %s LV1 to promote" % [item.name, CardDB.get_card(line[0]).get("name", line[0])], UI.GOLD)
	var start := from.get_global_rect() if from and is_instance_valid(from) else Rect2()
	_render_all()
	_fly_in(item, start)


func _remove_hideout(card_id) -> void:
	for i in range(_hideout.size() - 1, -1, -1):
		if _hideout[i].cardId == card_id:
			_hideout.remove_at(i)
			_dirty = true
			Sfx.play("flip")
			break
	_render_all()


func _remove(card_id) -> void:
	for i in range(_deck.size() - 1, -1, -1):
		if _deck[i].cardId == card_id:
			_deck.remove_at(i)
			_dirty = true
			Sfx.play("flip")
			break
	_render_all()
	var row = _rows.get(card_id)
	if row is Control and is_instance_valid(row):
		row.modulate = Color(1.6, 0.6, 0.6)
		row.create_tween().tween_property(row, "modulate", Color.WHITE, 0.35)


## The card flies from where it was clicked in the grid to its row in the deck list, shrinking as it
## goes; the row pops and lights up when it lands.
func _fly_in(item: Dictionary, start: Rect2) -> void:
	var row = _rows.get(item.id)
	if not row is Control or not is_instance_valid(row):
		return
	var box := _list.get_parent() as ScrollContainer   # (its row, wherever in the list it's gone, comes into view)
	box.ensure_control_visible.call_deferred(row)
	var land := func():
		if not is_instance_valid(row):
			return
		row.pivot_offset = row.size / 2
		row.modulate = Color(1.5, 1.4, 1.0)
		var t: Tween = row.create_tween().set_parallel()
		t.tween_property(row, "scale", Vector2(1.04, 1.12), 0.08)
		t.chain().tween_property(row, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(row, "modulate", Color.WHITE, 0.4)
		_count.pivot_offset = _count.size / 2
		var c := _count.create_tween()
		c.tween_property(_count, "scale", Vector2.ONE * 1.18, 0.07)
		c.tween_property(_count, "scale", Vector2.ONE, 0.2)
	if start.size == Vector2.ZERO:
		land.call()
		return
	var ghost := UI.texture_rect(UI.card_art(item), start.size)
	ghost.top_level = true
	ghost.z_index = 100
	ghost.global_position = start.position
	ghost.pivot_offset = start.size / 2
	add_child(ghost)
	await get_tree().process_frame   # (the row's place, now that the list is laid out)
	if not is_instance_valid(row):
		ghost.queue_free()
		return
	var to: Vector2 = row.get_global_rect().get_center() - start.size / 2
	var t := ghost.create_tween().set_parallel()
	t.tween_property(ghost, "global_position", to, 0.32).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	t.tween_property(ghost, "scale", Vector2.ONE * 0.3, 0.32).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	t.tween_property(ghost, "rotation", 0.25, 0.32)
	t.tween_property(ghost, "modulate:a", 0.0, 0.12).set_delay(0.22)
	t.chain().tween_callback(func():
		ghost.queue_free()
		land.call())


## Forty cards: the count glows gold.
func _complete() -> void:
	Sfx.play("promote", 1.15, -6.0)
	_count.pivot_offset = _count.size / 2
	_count.modulate = Color(1.8, 1.6, 0.8)
	var t := _count.create_tween()
	t.tween_property(_count, "scale", Vector2.ONE * 1.35, 0.12)
	t.tween_property(_count, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	t.parallel().tween_property(_count, "modulate", Color.WHITE, 0.8)
	UI.toast(self, "Deck ready: %d cards (you can add up to %d)" % [DECK_MIN, DECK_MAX], UI.GOLD)


# ── Auto-fill and deck codes ─────────────────────────────────────────────────

func _item_for(card_id) -> Dictionary:
	for i in _inventory:
		if i.id == card_id:
			return i
	return {}


## Your cards: card id -> how many copies you own (not the leaders).
func _owned() -> Dictionary:
	var out := {}
	for i in _inventory:
		if i.get("card_type") != "leader":
			out[str(i.get("art_url", ""))] = int(i.get("quantity", 0))
	return out


func _maker(clan: String) -> DeckMaker:
	return DeckMaker.new(clan, str(_leader.get("art_url", "")) if _leader is Dictionary else "", _deck.map(func(e): return str(e.get("art_url", ""))), _owned())


## Makes the deck up to 40 round what's in it already: characters of every Authority, a few Hustles and Ambushes, the ones that work
## together (ui/deck_maker.gd). Strivers' higher levels go in the Hideout, and with no leader it finds you one.
func _auto_fill() -> void:
	if _deck_id == null:
		UI.toast(self, "Make a deck first (+ NEW)", UI.RED)
		return
	if _deck.size() >= DECK_MIN:
		UI.toast(self, "The deck already has %d or more cards" % DECK_MIN, UI.GOLD)
		return
	var clan := _deck_clan()
	if clan == "":   # (an empty deck with no leader: the clan you own the most cards of)
		var owned := {}
		for i in _inventory:
			var k := _clan_of(i)
			if k != "" and k != CardDB.NEUTRAL and i.get("card_type") != "leader":
				owned[k] = int(owned.get(k, 0)) + int(i.get("quantity", 0))
		for k in owned:
			if clan == "" or owned[k] > owned[clan]:
				clan = k
	var led := ""
	if _leader == null and clan != "":
		var leaders := _inventory.filter(func(i): return i.get("card_type") == "leader" and _clan_of(i) == clan)
		if not leaders.is_empty():
			_leader = CardSort.sorted(leaders, "rarity")[0]
			led = str(_leader.get("name", ""))
	var added := _maker(clan).fill(DECK_MIN)
	for id in added:
		var item := _item_by_art(id)
		_deck.append({"cardId": item.id, "name": item.name, "rarity": item.rarity, "art_url": id})
	if added.is_empty() and led == "":
		UI.toast(self, "No more cards in your collection to add", UI.RED)
		return
	_suits.clear()
	_dirty = true
	Sfx.play("draw", 1.2)
	_fill_hideout(false)   # (and the higher levels of its Strivers in the Hideout)
	_render_all()
	var said := "Added %s" % UI.many(added.size(), "card")
	if led != "":
		said += ", led by %s" % led
	UI.toast(self, said + ("" if _deck.size() >= DECK_MIN else ": your collection ran out at %d of %d" % [_deck.size(), DECK_MIN]),
		UI.GREEN if _deck.size() >= DECK_MIN else UI.GOLD)


## The deck as text: AWB1:<base64 of "leader|card*copies,...|hideout card*copies,...">, by card ID,
## so a code works for anyone who owns the cards. (Older codes have no Hideout part.)
func _deck_code() -> String:
	var counts := {}
	var order: Array = []
	for c in _deck:
		var art := str(c.get("art_url", ""))
		if not counts.has(art):
			order.append(art)
		counts[art] = counts.get(art, 0) + 1
	var parts: Array = order.map(func(a): return "%s*%d" % [a, counts[a]])
	var hcounts := {}
	for c in _hideout:
		hcounts[str(c.art_url)] = hcounts.get(str(c.art_url), 0) + 1
	var hparts: Array = hcounts.keys().map(func(a): return "%s*%d" % [a, hcounts[a]])
	var leader := str(_leader.get("art_url", "")) if _leader is Dictionary else ""
	return CODE_PREFIX + Marshalls.utf8_to_base64("%s|%s|%s" % [leader, ",".join(parts), ",".join(hparts)])


func _copy_code() -> void:
	if _deck.is_empty():
		UI.toast(self, "The deck is empty", UI.RED)
		return
	DisplayServer.clipboard_set(_deck_code())
	UI.toast(self, "Deck code copied. Paste it to a friend!", UI.GREEN)


func _paste_code() -> void:
	if _deck_id == null:
		UI.toast(self, "Make a deck first (+ NEW)", UI.RED)
		return
	var edit := LineEdit.new()
	edit.placeholder_text = "AWB1:…"
	edit.custom_minimum_size = Vector2(700, 56)
	edit.text = DisplayServer.clipboard_get().strip_edges() if DisplayServer.clipboard_get().strip_edges().begins_with(CODE_PREFIX) else ""
	var dlg := UI.dialog(self, "PASTE A DECK CODE", "This replaces the cards in \"%s\" (nothing is saved until you press SAVE)." % _deck_name.text.trim_suffix("  ★"),
		[["LOAD", func(): _load_code(edit.text.strip_edges()), UI.GREEN], ["CANCEL", func(): pass]])
	var col: VBoxContainer = dlg.get_child(0).get_child(0)
	col.add_child(edit)
	col.move_child(edit, 2)
	edit.grab_focus()


func _load_code(code: String, crafted := 0) -> void:
	if not code.begins_with(CODE_PREFIX):
		UI.toast(self, "That isn't a deck code", UI.RED)
		return
	var text := Marshalls.base64_to_utf8(code.trim_prefix(CODE_PREFIX))
	var halves := text.split("|")
	if halves.size() < 2 or halves.size() > 3:
		UI.toast(self, "That deck code is damaged", UI.RED)
		return
	var by_art := {}
	for i in _inventory:
		by_art[str(i.get("art_url", ""))] = i
	var missing: Array = []
	var short := {}   # (the same cards by their id: how many copies to craft)
	var deck: Array = []
	for part in halves[1].split(",", false):
		var bits := part.split("*")
		var want := clampi(int(bits[1]) if bits.size() > 1 else 1, 1, 3)
		var item: Dictionary = by_art.get(bits[0], {})
		if _hideout_level(item) > 0:   # (promoted forms wait in the Hideout, never in the deck)
			continue
		var have := mini(want, int(item.get("quantity", 0)))
		for n in have:
			deck.append({"cardId": item.id, "name": item.name, "rarity": item.rarity, "art_url": item.get("art_url", "")})
		if have < want:
			var name := str(item.get("name", CardDB.get_card(bits[0]).get("name", bits[0])))
			missing.append("%s ×%d" % [name, want - have])
			short[bits[0]] = short.get(bits[0], 0) + want - have
	_deck = deck.slice(0, DECK_MAX)
	_hideout = []
	if halves.size() > 2:
		for part in halves[2].split(",", false):
			var bits := part.split("*")
			var want := clampi(int(bits[1]) if bits.size() > 1 else 1, 1, 3)
			var item: Dictionary = by_art.get(bits[0], {})
			if _hideout_level(item) == 0 or str(item.get("subtype", "")) != "striver":
				if item.is_empty():
					missing.append("%s ×%d (Hideout)" % [CardDB.get_card(bits[0]).get("name", bits[0]), want])
					short[bits[0]] = short.get(bits[0], 0) + want
				continue
			var have := mini(want, int(item.get("quantity", 0)))
			for n in have:
				_hideout.append(_entry(item))
			if have < want:
				missing.append("%s ×%d (Hideout)" % [item.name, want - have])
				short[bits[0]] = short.get(bits[0], 0) + want - have
	var leader: Dictionary = by_art.get(halves[0], {})
	if leader.get("card_type") == "leader":
		_leader = leader
	else:
		if halves[0] != "":
			missing.append("%s (leader)" % CardDB.get_card(halves[0]).get("name", halves[0]))
			short[halves[0]] = 1
		var was = _leader   # (the leader it had stays only when it's of the code's clan: another clan's would leave every card out)
		_leader = null
		var its := _clan_of({"art_url": halves[0]}) if halves[0] != "" else _deck_clan()
		if was is Dictionary and (its == "" or its == _clan_of(was)):
			_leader = was
	var clan := _deck_clan()
	var off := (_deck + _hideout).filter(func(e): return not _fits_clan(_clan_of(e), clan))
	for e in off:
		missing.append("%s (not %s or Neutral)" % [e.name, _clan_name(clan)])
	_deck = _deck.filter(func(e): return _fits_clan(_clan_of(e), clan))
	_hideout = _hideout.filter(func(e): return _fits_clan(_clan_of(e), clan))
	_suits.clear()
	_dirty = true
	_render_all()
	if missing.is_empty():
		UI.toast(self, ("" if crafted == 0 else UI.many(crafted, "card") + " crafted. ") + "Deck loaded (%s)" % UI.many(_deck.size(), "card"), UI.GREEN)
		return
	var told := "Left out:\n" + _few(missing) \
		+ "\n\nThe deck has %s (it needs %d to %d). AUTO-FILL can top it up." % [UI.many(_deck.size(), "card"), DECK_MIN, DECK_MAX]
	var buttons: Array = [["OK", func(): pass]]
	var bill := await _craft_bill(short)
	if not is_inside_tree():
		return
	if not bill.cards.is_empty():
		var n: int = bill.cards.size()
		var what := "the missing card" if n == 1 and missing.size() == 1 else UI.many(n, "missing card")
		if bill.cost <= bill.dust:
			told += "\nCrafting %s costs %d Dust; you have %d." % [what, bill.cost, bill.dust]
			buttons = [["CRAFT %s" % ("IT" if n == 1 else "THEM"), func(): _craft_missing(bill.cards, code), UI.GREEN], ["NOT NOW", func(): pass]]
		else:
			told += "\nCrafting %s would cost %d Dust; you have %d." % [what, bill.cost, bill.dust]
	UI.dialog(self, "DECK LOADED — SOME CARDS MISSING", told, buttons)


## A long list, cut short: its first lines, and how many more there are.
func _few(lines: Array, most := 10) -> String:
	if lines.size() <= most:
		return "\n".join(lines)
	return "\n".join(lines.slice(0, most - 1)) + "\nand %d more" % (lines.size() - most + 1)


## What crafting the cards a deck code asks for would take: {cards: [card id, once a copy], cost, dust}. Prize cards can't be crafted,
## so they aren't in it (the server says so too: backend/economy/crafting.js).
func _craft_bill(short: Dictionary) -> Dictionary:
	var bill := {"cards": [], "cost": 0, "dust": 0}
	if short.is_empty():
		return bill
	var r := await Api.request("GET", "/api/craft")
	if not r.ok or not r.data is Dictionary:
		return bill
	bill.dust = int(r.data.get("dust", 0))
	for id in short:
		var c: Dictionary = CardDB.get_card(id)
		var price = r.data.get("values", {}).get(str(int(c.get("rarity", 1))))
		if c.is_empty() or c.get("token", false) or not price is Dictionary or r.data.get("seasonPrizes", {}).has(id) \
				or Library._prize_of(id) != "" or not Cutscene.campaign_of(id).is_empty():
			continue
		for n in int(short[id]):
			bill.cards.append(id)
			bill.cost += int(price.get("craft", 0))
	return bill


## Crafts them one after the other, then loads the deck again with them in it.
func _craft_missing(ids: Array, code: String) -> void:
	var spin := UI.spinner(self, UI.frame() / 2.0)
	var made := 0
	var refused := ""
	for id in ids:
		var r := await Api.request("POST", "/api/craft/make", {"card": id})
		if not r.ok:
			refused = str(r.error)
			break
		made += 1
	var inv := await Api.request("GET", "/api/profile/inventory")
	if not is_inside_tree():
		return
	spin.queue_free()
	if inv.ok:
		var had := {}
		for i in _inventory:
			had[str(i.get("art_url", ""))] = i.get("just_got", false)
		_inventory = inv.data
		for i in _inventory:
			if had.get(str(i.get("art_url", "")), true):
				i["just_got"] = true
		_inventory = _inventory.filter(func(i): return i.has("just_got")) + _inventory.filter(func(i): return not i.has("just_got"))
	if made > 0:
		Sfx.play("promote", 1.15)
	if refused != "":
		UI.toast(self, refused, UI.RED)
	_load_code(code, made)


func _save(after := Callable()) -> void:
	if _deck_id == null:
		UI.toast(self, "No deck selected", UI.RED)
		return
	if not _deck_ok():
		UI.toast(self, "A deck needs %d to %d cards (have %d)" % [DECK_MIN, DECK_MAX, _deck.size()], UI.RED)
		return
	var grouped := {}
	for c in _deck:
		grouped[c.cardId] = grouped.get(c.cardId, 0) + 1
	var cards: Array = []
	for id in grouped:
		cards.append({"cardId": id, "copies": grouped[id]})
	var hgrouped := {}
	for c in _hideout:
		hgrouped[c.cardId] = hgrouped.get(c.cardId, 0) + 1
	var hideout: Array = []
	for id in hgrouped:
		hideout.append({"cardId": id, "copies": hgrouped[id]})
	var r := await Api.request("PUT", "/api/deck/%s/cards" % _deck_id,
		{"cards": cards, "leaderCardId": _leader.id if _leader is Dictionary else null, "hideout": hideout})
	if r.ok:
		_dirty = false
		_decks[_deck_idx].card_count = _deck.size()
		UI.toast(self, "Deck saved!", UI.GREEN)
		if not _decks[_deck_idx].get("is_active", false):   # (the one you play with: ask)
			var go_on := func(make_active: bool) -> void:
				if make_active:
					await _set_active()
				if after.is_valid():
					after.call()
			UI.dialog(self, "ACTIVE DECK", "Make \"%s\" your active deck? It's the deck you play matches with." % str(_decks[_deck_idx].get("name", "Deck")),
				[["MAKE ACTIVE", go_on.bind(true), UI.GOLD], ["NOT NOW", go_on.bind(false)]])
			return
		if after.is_valid():
			after.call()
	else:
		UI.toast(self, r.error, UI.RED)


func _set_active() -> void:
	if _deck_id == null:
		return
	var r := await Api.request("PATCH", "/api/deck/%s/activate" % _deck_id)
	if r.ok:
		for d in _decks:
			d.is_active = d.id == _deck_id
		_deck_name.text = str(_decks[_deck_idx].name).left(18) + "  ★"
		UI.toast(self, "Set as active deck", UI.BLUE)
	else:
		UI.toast(self, r.error, UI.RED)


func _new_deck() -> void:
	var edit := LineEdit.new()
	edit.placeholder_text = "Deck name"
	edit.custom_minimum_size = Vector2(500, 56)
	var dlg := UI.dialog(self, "NEW DECK", "", [
		["CREATE", func(): _create(edit.text.strip_edges()), UI.GREEN], ["CANCEL", func(): pass]])
	var col: VBoxContainer = dlg.get_child(0).get_child(0)
	col.add_child(edit)
	col.move_child(edit, 1)
	edit.grab_focus()


func _create(name: String) -> void:
	if name == "":
		return
	var r := await Api.request("POST", "/api/deck", {"name": name})
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	r.data.card_count = 0
	_decks.append(r.data)
	_deck_idx = _decks.size() - 1
	_deck_id = r.data.id
	_deck = []
	_hideout = []
	_leader = null
	_suits.clear()
	_dirty = false
	_deck_name.text = name.left(18)
	_render_all()
	UI.toast(self, "Created \"%s\"" % name, UI.BLUE)


func _exit() -> void:
	if not _dirty:
		Game.go("main_menu")
		return
	var text := "Save your changes before leaving?" if _deck_ok() \
		else "Your deck has %s — it needs %d to %d to save. Leave without saving?" % [UI.many(_deck.size(), "card"), DECK_MIN, DECK_MAX]
	var buttons := [["QUIT", func(): Game.go("main_menu"), UI.RED], ["CANCEL", func(): pass]]
	if _deck_ok():
		buttons.push_front(["SAVE & EXIT", func(): _save(func(): Game.go("main_menu")), UI.GREEN])
	UI.dialog(self, "UNSAVED CHANGES", text, buttons)


# ── Rendering ────────────────────────────────────────────────────────────────

func _matches(item: Dictionary) -> bool:
	if item.get("card_type") == "leader":
		return false
	if not _fits(item):   # (another clan's card: it can't go in this deck)
		return false
	if _faction != "all" and item.get("clan") != _faction:
		return false
	match _kind:
		"new":
			if not item.has("just_got"):
				return false
		"gang_member":
			if item.get("card_type") != "gang_member":
				return false
		"effect":
			if item.get("card_type") == "gang_member":
				return false
		"striver", "brawler", "heavy":
			if item.get("card_type") != "gang_member" or str(item.get("subtype", "brawler")) != _kind:
				return false
		"hustle", "ambush":
			if item.get("card_type") != _kind:
				return false
	if _cost != "all":
		var r := _cost.split("-")
		var a := int(item.get("authority", 0))
		if a < int(r[0]) or a > int(r[1]):
			return false
	if _keyword != "all":
		var text := str(item.get("effect_text", "")) + " " + str(CardDB.get_card(str(item.get("art_url", ""))).get("effectText", ""))
		if not Keywords.full_name(_keyword) in text.to_upper():
			return false
	if _filter_text != "":
		return CardDB.search_hit(item, _filter_text)
	return true


func _render_all() -> void:
	_render_collection()
	_render_deck()
	_render_leader()


## Another filter or order: what suits the deck is worked out afresh.
func _refilter() -> void:
	_suits.clear()
	_render_collection()


func _render_collection() -> void:
	if _grid == null:
		return
	var by := CardSort.way("deck_sort")
	var list := _inventory.filter(_matches)
	if by == CardSort.SUITS[0] and _suits.is_empty():
		_suiting = _maker(_deck_clan())
		_suits = _suiting.scores(_inventory.map(func(i): return str(i.get("art_url", ""))), _hideout.map(func(e): return str(e.art_url)))
	list = CardSort.sorted(list, by, _suits)
	if by == "rarity":   # (what you've just got first)
		list = list.filter(func(i): return i.has("just_got")) + list.filter(func(i): return not i.has("just_got"))
	var ids := ",".join(list.map(func(i): return str(i.id)))
	if ids == _shown_ids:   # (a card added or taken out: only the counts have changed)
		for t in _grid.get_children():
			if t is CardTile and not t.is_queued_for_deletion():
				_counts(t)
		return
	_shown_ids = ids
	(_grid.get_parent().get_parent() as ScrollContainer).scroll_vertical = 0
	TileFill.into(_grid, list, _tile, TILE)


## A card's tile in the collection.
func _tile(item: Dictionary) -> CardTile:
	var tile := CardTile.make(item, TILE)
	tile.veteran = Game.veteran_tier(str(item.get("art_url", "")))
	tile.fresh = Game.is_fresh(item)
	tile.rest_rotation = (absi(hash(str(item.id))) % 1000) / 1000.0 * 3.6 - 1.8   # (laid by hand on the bench)
	tile.count_badge = "×%d" % int(item.get("quantity", 0))
	tile.pressed.connect(func(t): _add(item, t))
	tile.zoomed.connect(func(t): UI.card_zoom(self, t.card))
	if CardDB.striver_stage(CardDB.get_card(str(item.get("art_url", "")))).y > 1 and _hideout_level(item) == 0:
		tile.tooltip_text = "A Striver: put its higher levels in the Hideout so it can promote. Right-click to see them."
	if CardSort.way("deck_sort") == CardSort.SUITS[0] and tile.tooltip_text == "" and _suiting:
		tile.tooltip_text = _suiting.why(str(item.get("art_url", "")))
	if _hideout_level(item) > 0:   # (a promoted form: it goes in the Hideout)
		tile.tooltip_text = "Click to put it in the Hideout: a Striver can only promote to a level waiting there"
	tile.set_drag_forwarding(func(_at):
		var prev := UI.texture_rect(UI.card_art(item), TILE * 0.8)
		prev.modulate.a = 0.85
		tile.set_drag_preview(prev)
		return {"source": "collection", "item": item}, Callable(), Callable())
	_counts(tile)
	return tile


## How many of it are in the deck (a promoted form: in the Hideout), of the most there can be.
func _counts(tile: CardTile) -> void:
	var item := tile.card
	var most := mini(3, int(item.get("quantity", 0)))
	var used := _hidden(item.id) if _hideout_level(item) > 0 else _copies(item.id)
	tile.badge = "%d/%d" % [used, most]
	if tile.dimmed != (used >= most):
		tile.dimmed = used >= most
	tile.refresh()


func _render_deck() -> void:
	if _list == null:
		return
	for c in _list.get_children():
		c.queue_free()
	_rows.clear()
	var grouped := {}
	var order: Array = []
	for c in _deck:
		if not grouped.has(c.cardId):
			grouped[c.cardId] = c.duplicate()
			grouped[c.cardId].count = 0
			order.append(c.cardId)
		grouped[c.cardId].count += 1
	# In order of Authority, as they'd come to be played: characters before Hustles before Ambushes, then by name
	var place := {}
	for id in order:
		var card := CardDB.get_card(str(grouped[id].art_url))
		grouped[id].cost = int(card.get("authority", 1))
		place[id] = [grouped[id].cost, ["gang_member", "hustle", "ambush"].find(str(card.get("cardType", ""))), str(grouped[id].name).to_lower().trim_prefix("\"")]
	order.sort_custom(func(a, b): return place[a] < place[b])
	for id in order:
		_rows[id] = _deck_row(grouped[id])
		_list.add_child(_rows[id])
	_render_hideout(order.map(func(id): return str(grouped[id].art_url)))
	_count.text = "%d / %d" % [_deck.size(), DECK_MIN if _deck.size() < DECK_MIN else DECK_MAX]
	_count.label_settings.font_color = UI.BLUE if _deck_ok() else UI.RED
	_render_stats()


## How many cards cost 1, 2, ... 7+ Authority (bars), what kinds they are, and warnings: no leader,
## too few characters, Heavies with too little to sacrifice, Strivers that can't promote (their
## next level isn't owned, so it's not in the Hideout), a top-heavy deck.
func _render_stats() -> void:
	if _stats == null:
		return
	for c in _stats.get_children():
		c.queue_free()
	if _deck.is_empty():
		return
	var curve := [0, 0, 0, 0, 0, 0, 0]
	var kinds := {"gang_member": 0, "hustle": 0, "ambush": 0}
	var cheap := 0          # characters a Heavy could sacrifice without much loss
	var most_tributes := 0
	var stuck := {}         # Strivers whose next level isn't owned
	var owned := {}
	for i in _inventory:
		owned[str(i.get("art_url", ""))] = true
	for e in _deck:
		var c := CardDB.get_card(str(e.get("art_url", "")))
		curve[clampi(int(c.get("authority", 1)), 1, 7) - 1] += 1
		var kind := str(c.get("cardType", ""))
		kinds[kind] = int(kinds.get(kind, 0)) + 1
		if kind == "gang_member" and not DuelState.needs_tribute(c) and int(c.get("authority", 0)) <= 3:
			cheap += 1
		most_tributes = maxi(most_tributes, DuelState.tributes_for(c))
		var next := CardDB.next_form(str(e.get("art_url", "")))
		if c.get("subtype") == "striver" and next != "" and not _in_hideout(next):
			stuck[str(c.get("name", ""))] = ["%s LV%d" % [CardDB.get_card(next).get("name", next), int(CardDB.get_card(next).get("level", 2))], owned.has(next)]
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	_stats.add_child(row)
	var top: int = curve.max()
	var was := _curve_was
	_curve_was = curve.duplicate()
	for i in curve.size():
		var b := VBoxContainer.new()
		b.add_theme_constant_override("separation", 0)
		b.alignment = BoxContainer.ALIGNMENT_END
		b.custom_minimum_size = Vector2(34, 74)
		var n := UI.label(str(curve[i]) if curve[i] > 0 else "", 14, Color.WHITE)
		n.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.add_child(n)
		var bar := ColorRect.new()
		bar.color = UI.GOLD if i < 6 else UI.RED
		var h: float = 2.0 + 40.0 * curve[i] / maxf(1.0, top)
		bar.custom_minimum_size = Vector2(26, 2.0 + 40.0 * int(was[i]) / maxf(1.0, top))   # (grows from where it was)
		bar.create_tween().tween_property(bar, "custom_minimum_size:y", h, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		if curve[i] != int(was[i]):
			bar.modulate = Color(1.6, 1.6, 1.6)
			bar.create_tween().tween_property(bar, "modulate", Color.WHITE, 0.4)
		bar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		b.add_child(bar)
		var a := UI.label(str(i + 1) if i < 6 else "7+", 14, UI.MUTED)
		a.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.add_child(a)
		row.add_child(b)
	var make := UI.label("AUTHORITY\n%s\n%s · %s" % [UI.many(kinds.gang_member, "character"), UI.many(kinds.hustle, "Hustle"), UI.many(kinds.ambush, "Ambush", "Ambushes")], 15, UI.MUTED)
	make.custom_minimum_size = Vector2(196, 0)
	make.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(make)
	var hand := UI.button("TRY A HAND", func(): TryHand.open(self, _deck), Vector2(156, 52), UI.STEEL)
	hand.add_theme_font_size_override("font_size", 18)
	hand.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	hand.tooltip_text = "Shuffle this deck and see what you'd open a match with"
	hand.disabled = _deck.size() < 10
	row.add_child(hand)
	var warn: Array = []
	var clan := _deck_clan()
	var strays := (_deck + _hideout).filter(func(e): return not _fits_clan(_clan_of(e), clan))
	if not strays.is_empty():
		warn.append("%s %s or Neutral: a deck holds only its leader's clan and Neutral cards. Take %s out to save it." % [
			"1 card isn't" if strays.size() == 1 else "%d cards aren't" % strays.size(), _clan_name(clan), "it" if strays.size() == 1 else "them"])
	if _leader == null:
		warn.append("No leader chosen.")
	if kinds.gang_member < 20:
		warn.append("%s: most decks want 25 or more." % ("No characters" if kinds.gang_member == 0 else "Only " + UI.many(kinds.gang_member, "character")))
	if most_tributes > 0 and cheap < 4 + 2 * most_tributes:
		warn.append("Heavies need characters to sacrifice: only %s 3 Authority or less." % ("1 costs" if cheap == 1 else "%d cost" % cheap))
	for own in [true, false]:   # (Strivers that can't promote: one line for the lot once there's more than one)
		var names: Array = stuck.keys().filter(func(n): return stuck[n][1] == own)
		if names.size() == 1:
			warn.append(("%s can't promote: put %s in the Hideout." if own else "%s can't promote: you don't own %s.") % [names[0], stuck[names[0]][0]])
		elif names.size() > 1:
			warn.append(("%d Strivers can't promote (%s): put their next level in the Hideout." if own
				else "%d Strivers can't promote (%s): you don't own their next level.") % [names.size(), ", ".join(PackedStringArray(names))])
	if curve[6] > 6:
		warn.append("%d cards cost 7+ Authority: you may draw them long before you can play them." % curve[6])
	for w in warn.slice(0, 4):
		var l := UI.label("⚠ " + w, 16, Color("ffb35c"))
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(640, 0)
		_stats.add_child(l)
	if warn.size() > 4:
		_stats.add_child(UI.label("  …and %d more" % (warn.size() - 4), 14, UI.MUTED))


func _deck_row(c: Dictionary, in_hideout := false) -> Control:
	var b := Button.new()
	b.custom_minimum_size = Vector2(640, 64)
	b.add_theme_stylebox_override("normal", UI.box(Color("14141e"), UI.rarity_color(c.rarity), 2, 6))
	b.add_theme_stylebox_override("hover", UI.box(Color("1c2238"), UI.HOVER, 2, 6))
	var art := AtlasTexture.new()
	var full := UI.card_art(c)
	if full:
		art.atlas = full
		art.region = Rect2(0, full.get_height() * 0.12, full.get_width(), full.get_height() * 0.3)
	var thumb := UI.texture_rect(art if full else null, Vector2(150, 56), true)
	thumb.position = Vector2(4, 4)
	b.add_child(thumb)
	if c.has("cost"):   # (its Authority, in the corner as on the card)
		var cost := UI.label(str(int(c.cost)), 22, Color.WHITE, true)
		cost.add_theme_stylebox_override("normal", UI.box(Color(0.03, 0.03, 0.08, 0.86), UI.rarity_color(c.rarity), 2, 6))
		cost.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		cost.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		cost.position = Vector2(8, 16)
		cost.custom_minimum_size = Vector2(34, 32)
		b.add_child(cost)
	var n := UI.label(str(c.name) + ("  LV%d" % int(c.get("level", 2)) if in_hideout else ""), 22, UI.GOLD if in_hideout else Color.WHITE, true)
	n.position = Vector2(168, 16)
	b.add_child(n)
	var cnt := UI.label("×%d" % c.count, 28, UI.GOLD, true)
	cnt.position = Vector2(540, 12)
	b.add_child(cnt)
	var minus := UI.label("−", 32, UI.RED, true)
	minus.position = Vector2(604, 8)
	b.add_child(minus)
	b.pressed.connect(func(): _remove_hideout(c.cardId) if in_hideout else _remove(c.cardId))
	b.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_RIGHT:
			var item = _inventory.filter(func(i): return i.id == c.cardId)
			UI.card_zoom(self, item[0] if not item.is_empty() else c))
	b.set_drag_forwarding(func(_at): return {"source": "hideout" if in_hideout else "deck", "cardId": c.cardId}, Callable(), Callable())
	return b


func _render_leader() -> void:
	if _leader_box == null:
		return
	for c in _leader_box.get_children():
		c.queue_free()
	var art := UI.texture_rect(UI.card_art(_leader) if _leader is Dictionary else null, Vector2(96, 136) * UI.low(1.0, 0.65))
	_leader_box.add_child(art)
	var info := VBoxContainer.new()
	info.custom_minimum_size = Vector2(220, 0)
	info.alignment = BoxContainer.ALIGNMENT_CENTER
	_leader_box.add_child(info)
	info.add_child(UI.label("LEADER", 18, UI.GOLD, true))
	if _leader is Dictionary:
		info.add_child(UI.label(str(_leader.name), 30, Color.WHITE, true))
		info.add_child(UI.label("Authority %d" % int(_leader.get("authority", 0)), 20, Color("aaccff")))
	else:
		info.add_child(UI.label("No leader chosen", 24, UI.MUTED))
	# The leader's clan deck box (assets/<clan>_deckbox.png), when there is one
	var clan := str(CardDB.get_card(str(_leader.get("art_url", ""))).get("clanTag", "")) if _leader is Dictionary else ""
	var box := UI.tex("%s_deckbox.png" % clan) if clan != "" else null
	_leader_box.add_child(UI.texture_rect(box, Vector2(136, 136 * UI.low(1.0, 0.65))))
	_leader_box.add_child(UI.button("CHANGE" if _leader is Dictionary else "CHOOSE", _pick_leader, Vector2(150, 56), UI.GOLD))
	_render_stats()   # (the "no leader" warning)


func _pick_leader() -> void:
	var leaders := _inventory.filter(func(i): return i.get("card_type") == "leader")
	var buttons := [["CLEAR LEADER", func():
		_leader = null
		_suits.clear()
		_dirty = true
		_render_leader(), UI.RED], ["CANCEL", func(): pass]]
	var dlg := UI.dialog(self, "CHOOSE A LEADER", "" if not leaders.is_empty() else "No leader cards in your collection.", buttons)
	var col: VBoxContainer = dlg.get_child(0).get_child(0)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 16)
	col.add_child(row)
	col.move_child(row, 1)
	for l in leaders:
		var tile := CardTile.make(l, TILE)
		tile.fresh = Game.is_fresh(l)
		tile.pressed.connect(func(_t):
			dlg.queue_free()
			var to := _clan_of(l)
			var off := (_deck + _hideout).filter(func(e): return not _fits_clan(_clan_of(e), to))
			var choose := func() -> void:
				_leader = l
				_deck = _deck.filter(func(e): return _fits_clan(_clan_of(e), to))
				_hideout = _hideout.filter(func(e): return _fits_clan(_clan_of(e), to))
				_suits.clear()
				_dirty = true
				_render_all()
			if off.is_empty():
				choose.call()
			else:
				UI.dialog(self, "CHANGE LEADER", "%s leads %s: a deck holds only %s and Neutral cards, so %s will come out of this deck." \
					% [str(l.get("name", "")), _clan_name(to), _clan_name(to), UI.many(off.size(), "card")], [["CHANGE", choose, UI.GOLD], ["CANCEL", func(): pass]]))
		tile.zoomed.connect(func(t): UI.card_zoom(self, t.card))
		row.add_child(tile)
	await get_tree().process_frame
	var p: Control = dlg.get_child(0)
	p.reset_size()
	p.position = (UI.frame() - p.size) / 2


## The deck's clan: its leader's, or with no leader the first card that isn't Neutral ("" = any).
func _deck_clan() -> String:
	if _leader is Dictionary:
		return _clan_of(_leader)
	for e in _deck + _hideout:
		var k := _clan_of(e)
		if k != "" and k != CardDB.NEUTRAL:
			return k
	return ""


## Whether a card can go in this deck: Neutral, or the deck's clan.
func _fits(item: Dictionary) -> bool:
	return _fits_clan(_clan_of(item), _deck_clan())


static func _fits_clan(card_clan: String, deck_clan: String) -> bool:
	return card_clan == "" or card_clan == CardDB.NEUTRAL or deck_clan == "" or card_clan == deck_clan


## A card's clan: an inventory row's, or the catalogue's for a deck entry.
func _clan_of(e: Dictionary) -> String:
	var k := str(e.get("clan", ""))
	return k if k != "" else str(CardDB.get_card(str(e.get("art_url", ""))).get("clan", ""))


func _clan_name(id: String) -> String:
	var c := CardDB.clan(id)
	return str(c.get("name", id.capitalize())) if not c.is_empty() else id.capitalize()


func _deck_ok() -> bool:
	return _deck.size() >= DECK_MIN and _deck.size() <= DECK_MAX
