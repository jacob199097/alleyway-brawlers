extends ColorRect
## Who leads the deck (the deck builder's CHANGE LEADER): a clan at a time, all of its leaders side by side with what they do. The ones
## you have can be put in charge; the others say how they're won (Story Mode's endings: data/story.json "leaders").
##   LeaderPicker.open(self, the leaders you own (inventory rows), the one in charge (card id or ""), the clan to open at, done)
## done is called with the chosen one's row, or null for no leader.
## (No class_name: a patch can't add one. Use preload.)

const Cutscene := preload("res://scripts/ui/cutscene.gd")
const Keywords := preload("res://scripts/keywords.gd")

var _own := {}         # card id -> its inventory row
var _now := ""         # who's in charge
var _clan := ""
var _done := Callable()
var _panel: Control
var _tabs := {}        # clan -> its button
var _row: HBoxContainer
var _tall := 0.0


static func open(parent: Control, own: Array, now: String, clan: String, done: Callable) -> Control:
	var v := new()
	for r in own:
		v._own[str(r.get("art_url", ""))] = r
	v._now = now
	v._clan = clan
	v._done = done
	v.z_index = 70
	parent.add_child(v)
	return v


## Every leader of a clan, in the order of their numbers.
static func of_clan(clan: String) -> Array:
	var out: Array = []
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if c.get("cardType") == "leader" and not c.get("token", false) and str(c.get("clan", "")) == clan:
			out.append(c)
	out.sort_custom(func(a, b): return str(a.get("code", a.get("id", ""))) < str(b.get("code", b.get("id", ""))))
	return out


## How a leader you don't have is got.
static func how(c: Dictionary) -> String:
	var id := str(c.get("id", ""))
	var won := Cutscene.leader_from(id)
	var told := "an ending of %s, in Story Mode" % str(won.campaign.get("title", "")).to_upper() if not won.is_empty() else ""
	if told != "" and not Cutscene.campaign_of(id).is_empty():
		return "Won by %s." % told
	return "From %s packs, or crafted for Dust%s." % [str(c.get("clanName", "")), "; or won by " + told if told != "" else ""]


func _ready() -> void:
	color = Color(0, 0, 0, 0.82)
	size = UI.frame()
	set_meta("ui_dialog", true)
	set_meta("cancel", _close)
	focus_mode = Control.FOCUS_ALL
	grab_focus.call_deferred()
	_tall = UI.low(990, 844)
	var p := UI.panel(UI.GOLD, Color(0.035, 0.035, 0.08, 0.985))
	p.position = Vector2(110, (size.y - _tall) / 2.0)
	p.size = Vector2(1700, _tall)
	p.custom_minimum_size = p.size
	add_child(p)
	_panel = p
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", int(UI.low(12, 7)))
	p.add_child(v)
	var title := UI.panel_title("CHOOSE A LEADER", 44, UI.GOLD, 620.0)
	title.custom_minimum_size = Vector2(0, UI.low(62, 54))
	v.add_child(title)
	# The clans: how many of each one's leaders are yours
	var tabs := HBoxContainer.new()
	tabs.alignment = BoxContainer.ALIGNMENT_CENTER
	tabs.add_theme_constant_override("separation", 10)
	v.add_child(tabs)
	var clans: Array = CardDB.clans().map(func(c): return str(c.get("id", ""))).filter(func(k): return not of_clan(k).is_empty())
	if not _clan in clans and not clans.is_empty():
		_clan = clans[0]
	for k: String in clans:
		var all := of_clan(k)
		var b := UI.button("%s  %d/%d" % [str(CardDB.clan(k).get("name", k)).to_upper(), all.filter(func(c): return _own.has(str(c.id))).size(), all.size()],
			_show.bind(k), Vector2(256, UI.low(50, 46)), Cutscene.color_of(k))
		b.add_theme_font_size_override("font_size", 20)
		UI.tab(b, Cutscene.color_of(k))
		tabs.add_child(b)
		_tabs[k] = b
	_row = HBoxContainer.new()
	_row.add_theme_constant_override("separation", 20)
	_row.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(_row)
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 16)
	v.add_child(foot)
	if _now != "":
		foot.add_child(UI.button("NO LEADER", _pick.bind(null), Vector2(200, 54), UI.RED))
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(gap)
	foot.add_child(UI.button("HOW THEY PLAY", func(): load("res://scripts/ui/how_to_play.gd").open(self, "THE CLANS", _clan), Vector2(260, 54), UI.PURPLE))
	foot.add_child(UI.button("CLOSE", _close, Vector2(200, 54)))
	_show(_clan)
	UI.pop_open(p, self)


func _show(clan: String) -> void:
	_clan = clan
	for k in _tabs:
		_tabs[k].button_pressed = k == clan
		_tabs[k].modulate = Color.WHITE if k == clan else Color(0.78, 0.78, 0.84)
	for c in _row.get_children():
		_row.remove_child(c)
		c.queue_free()
	var all := of_clan(clan)
	for c in all:
		_row.add_child(_one(c, (1660.0 - 20.0 * (maxi(all.size(), 3) - 1)) / maxi(all.size(), 3)))
	UI.stagger(_row.get_children(), 0.0, 0.06)


## One leader: the card, its numbers, what it does, and its button (or how it's won).
func _one(c: Dictionary, wide: float) -> Control:
	var id := str(c.id)
	var mine := _own.has(id)
	var on := id == _now
	var col := Cutscene.color_of(_clan)
	var box := PanelContainer.new()
	box.custom_minimum_size = Vector2(wide, 0)
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var look := UI.box(Color(col.darkened(0.82), 0.72) if mine else Color(0.03, 0.03, 0.06, 0.72), UI.GOLD if on else Color(col, 0.75 if mine else 0.28), 3 if on else 2, 12)
	look.set_content_margin_all(UI.low(16, 12))
	box.add_theme_stylebox_override("panel", look)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", int(UI.low(8, 4)))
	box.add_child(v)
	# The card (click: big)
	var tall := UI.low(352, 244)
	var side := Vector2(roundf(tall * 340.0 / 482.0), tall)
	var hold := Control.new()
	hold.custom_minimum_size = side
	hold.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(hold)
	var tile := CardTile.make(_own[id] if mine else c, side)
	tile.fresh = mine and Game.is_fresh(_own[id])
	if not mine:   # (still there to be seen: it's something to win)
		tile.modulate = Color(0.66, 0.66, 0.76)
	tile.pressed.connect(func(_t): UI.card_zoom(self, c))
	tile.zoomed.connect(func(_t): UI.card_zoom(self, c))
	hold.add_child(tile)
	if not mine:
		var lock := UI.icon("lock", 72)   # (over its rules, which are written out below: not over its face)
		if lock:
			lock.position = Vector2(side.x / 2.0 - 36.0, side.y * 0.74 - 36.0)
			lock.mouse_filter = Control.MOUSE_FILTER_IGNORE
			hold.add_child(lock)
	var said := UI.label(str(c.get("name", "")), 24, Color.WHITE if mine else Color(0.78, 0.78, 0.86), true)
	said.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	said.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	said.custom_minimum_size = Vector2(wide - 40.0, 0)
	v.add_child(said)
	var nums := UI.label("ATK %d   DEF %d   INFLUENCE %d" % [int(c.get("attack", 0)), int(c.get("defense", 0)), int(c.get("influence", c.get("defense", 0)))], 18, UI.GOLD, true)
	nums.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(nums)
	var way: String = load("res://scripts/ui/clan_guide.gd").leads(c)   # (loaded here: it has this page's list of leaders itself)
	if way != "":
		var told := UI.label(way, 18, Cutscene.color_of(_clan).lightened(0.45))
		told.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		told.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		told.custom_minimum_size = Vector2(wide - 40.0, 0)
		v.add_child(told)
	# What it does (it scrolls when it runs long)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(scroll)
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.fit_content = true
	t.scroll_active = false
	t.meta_underlined = false
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	t.mouse_filter = Control.MOUSE_FILTER_PASS
	for k in ["normal_font_size", "bold_font_size"]:
		t.add_theme_font_size_override(k, UI.text_size(18))
	t.add_theme_color_override("default_color", Color(0.88, 0.88, 0.95) if mine else Color(0.7, 0.7, 0.78))
	t.add_theme_constant_override("paragraph_separation", 4)
	t.text = Keywords.markup(str(c.get("effectText", ""))).replace("AWAKEN:", "[color=#f4c430][b]AWAKEN[/b][/color]:")
	scroll.add_child(t)
	if mine:
		var b := UI.button("✓  IN CHARGE" if on else "PUT IN CHARGE", _pick.bind(_own[id]) if not on else _close, Vector2(260, UI.low(54, 48)), UI.GOLD if on else UI.GREEN)
		b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		v.add_child(b)
	else:
		var l := UI.label(how(c), 18, UI.GOLD)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(wide - 40.0, UI.low(54, 48))
		v.add_child(l)
	return box


func _pick(row) -> void:
	_close()
	_done.call(row)


func _close() -> void:
	if is_queued_for_deletion():
		return
	set_meta("ui_dialog", null)
	UI.pop_close(self, _panel)
