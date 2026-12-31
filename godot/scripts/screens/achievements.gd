extends Screen
## Achievements (backend/economy/achievements.js): every goal with its progress and reward, and
## on the right the looks they unlock: avatar, title and card back.

const ROW := Vector2(1180, 100)
const TileFill := preload("res://scripts/ui/tile_fill.gd")

var _data: Dictionary = {}
var _filter := "all"
var _list: GridContainer   # (one wide)
var _count: Label
var _look: VBoxContainer
var _chips := {}


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "main_menu"
	UI.background(self, "menu_background.jpg", 0.75)
	Game.play_menu_music()
	UI.title(self, "ACHIEVEMENTS")
	UI.back_button(self, func(): Game.go(back_to))
	_count = UI.label("", 24, UI.GOLD, true)
	_count.position = Vector2(1540, UI.low(46, 30))
	add_child(_count)
	var bar := HBoxContainer.new()
	bar.position = Vector2(40, UI.low(112, 82))
	bar.add_theme_constant_override("separation", 8)
	add_child(bar)
	for f in [["all", "ALL"], ["todo", "TO DO"], ["done", "UNLOCKED"]]:
		var b := Button.new()
		b.text = f[1]
		UI.tab(b)
		b.custom_minimum_size = Vector2(150, 50)
		b.add_theme_font_size_override("font_size", 18)
		var key: String = f[0]
		b.pressed.connect(func():
			Sfx.play("click")
			_filter = key
			_render_list())
		_chips[key] = b
		bar.add_child(b)
	var p := UI.glass(UI.panel(Color(1, 1, 1, 0.12), Color(0, 0, 0, 0.45)), Color(0.02, 0.02, 0.06, 0.42))
	p.position = Vector2(30, UI.low(180, 144))
	p.size = Vector2(1220, UI.low(800, 622))
	add_child(p)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	p.add_child(scroll)
	_list = GridContainer.new()
	_list.add_theme_constant_override("v_separation", 10)
	var page := VBoxContainer.new()
	page.add_child(_list)
	scroll.add_child(page)
	var lp := UI.glass(UI.panel(), Color(0.03, 0.03, 0.08, 0.6))
	lp.position = Vector2(1270, UI.low(112, 82))
	lp.size = Vector2(620, UI.low(938, 766))
	add_child(lp)
	var look_scroll := ScrollContainer.new()   # (it scrolls once there are more pictures and backs than fit)
	look_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	lp.add_child(look_scroll)
	_look = VBoxContainer.new()
	_look.add_theme_constant_override("separation", 12)
	_look.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	look_scroll.add_child(_look)
	await _load()


func _load() -> void:
	var spin := UI.spinner(self, Vector2(640, UI.low(560, 450)))
	var r := await Api.request("GET", "/api/achievements")
	spin.queue_free()
	if not r.ok or not (r.data is Dictionary):
		couldnt_load(r, _load)
		return
	_data = r.data
	_render_list()
	_render_look()
	_intro()


func _render_list() -> void:
	for k in _chips:
		_chips[k].set_pressed_no_signal(k == _filter)
	var all: Array = _data.get("achievements", [])
	var done := all.filter(func(a): return a.get("unlocked", false)).size()
	_count.text = "%d / %d UNLOCKED" % [done, all.size()]
	# Closest to done first; unlocked ones after, newest first
	var rows := all.filter(func(a): return _filter == "all" or (_filter == "done") == bool(a.get("unlocked", false)))
	rows.sort_custom(func(a, b):
		if bool(a.unlocked) != bool(b.unlocked):
			return not a.unlocked
		if a.unlocked:
			return str(a.get("unlockedAt", "")) > str(b.get("unlockedAt", ""))
		return _pct(a) > _pct(b))
	(_list.get_parent().get_parent() as ScrollContainer).scroll_vertical = 0   # (another list: from its top)
	UI.stagger(TileFill.into(_list, rows, _row, ROW, false))   # (a few a frame: there are some sixty)
	if rows.is_empty():
		_list.add_child(UI.label("Nothing here yet." if _filter == "done" else "You've unlocked everything!", 26, UI.MUTED, true))


static func _pct(a: Dictionary) -> float:
	return float(a.get("progress", 0)) / maxf(1.0, float(a.get("target", 1)))


func _row(a: Dictionary) -> Control:
	var got: bool = a.get("unlocked", false)
	var clan_col := _clan_color(a.get("clan"))
	var p := UI.panel(UI.GOLD if got else Color(1, 1, 1, 0.14), Color(0.09, 0.07, 0.02, 0.62) if got else Color(0.03, 0.03, 0.08, 0.5))
	p.custom_minimum_size = ROW
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 18)
	p.add_child(row)
	# What it's about (its clan's emblem, or a picture by its words), dim until it's done, with a lock or a trophy on its corner
	var emblem: Texture2D = UI.clan_emblem(str(a.clan)) if a.get("clan") is String else null
	var icon: Control = UI.texture_rect(emblem, Vector2(60, 60)) if emblem else UI.icon(UI.about("%s %s" % [a.get("desc", ""), a.get("name", "")], "star"), 60)
	if icon == null:
		icon = UI.achievement_icon(got, 60, UI.GOLD if got else Color(0.45, 0.47, 0.6))
	else:
		icon.modulate = Color.WHITE if got else Color(0.46, 0.49, 0.66)
		var mark := UI.achievement_icon(got, 32, UI.GOLD)
		mark.modulate = Color.WHITE if got else Color(1.9, 1.9, 1.8)   # (its picture's dimmed: the lock isn't)
		mark.position = Vector2(38, 36)
		icon.add_child(mark)
	var at := CenterContainer.new()
	at.custom_minimum_size = Vector2(72, 0)
	at.add_child(icon)
	row.add_child(at)
	if got:   # (a trophy that catches the light now and then)
		var shine := icon.create_tween().set_loops()
		shine.tween_interval(randf_range(2.0, 6.0))
		shine.tween_property(icon, "self_modulate", Color(1.6, 1.5, 1.1), 0.25)
		shine.tween_property(icon, "self_modulate", Color.WHITE, 0.6)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_theme_constant_override("separation", 4)
	row.add_child(col)
	col.add_child(UI.label(str(a.get("name", "")).to_upper(), 26, clan_col if clan_col != Color.TRANSPARENT else (UI.GOLD if got else Color.WHITE), true))
	col.add_child(UI.label(str(a.get("desc", "")), 19, Color(0.86, 0.86, 0.95)))
	var target := int(a.get("target", 1))
	if not got and target > 1:
		var line := HBoxContainer.new()
		line.add_theme_constant_override("separation", 12)
		var track := ColorRect.new()
		track.color = Color("1a1a3a")
		track.custom_minimum_size = Vector2(420, 10)
		track.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var fill := ColorRect.new()
		fill.color = UI.BLUE
		fill.size = Vector2(420 * _pct(a), 10)
		track.add_child(fill)
		UI.grow_bar(fill, 0.35)
		line.add_child(track)
		line.add_child(UI.label("%d / %d" % [int(a.get("progress", 0)), target], 17, UI.BLUE, true))
		col.add_child(line)
	elif got:
		col.add_child(UI.label("Unlocked %s" % str(a.get("unlockedAt", "")).left(10), 16, UI.MUTED))
	var gift := UI.label("", 18, UI.GOLD if got else UI.MUTED, true)
	gift.text = _by_parts(UI.reward_text(a.get("reward", {})), gift.label_settings, 322.0)
	gift.custom_minimum_size = Vector2(330, 0)
	gift.autowrap_mode = TextServer.AUTOWRAP_WORD
	gift.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	gift.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(gift)
	return p


## A reward line broken between its parts ("300 Karat · Title: Loyalist" / "Avatar · Card back"), never inside one.
static func _by_parts(text: String, ls: LabelSettings, width: float) -> String:
	var sep := "  ·  "
	var lines: Array = []
	var line := ""
	for part in text.split(sep):
		var longer: String = part if line == "" else line + sep + part
		if line != "" and ls.font.get_string_size(longer, HORIZONTAL_ALIGNMENT_LEFT, -1, ls.font_size).x > width:
			lines.append(line)
			line = part
		else:
			line = longer
	lines.append(line)
	return "\n".join(PackedStringArray(lines))


static func _clan_color(clan) -> Color:
	if not clan is String:
		return Color.TRANSPARENT
	var c := CardDB.clan(clan)
	return c.get("color", UI.PURPLE) if not c.is_empty() else Color.TRANSPARENT


# ── Your look: avatar, title, card back ──────────────────────────────────────

func _render_look() -> void:
	for c in _look.get_children():
		c.queue_free()
	var cos: Dictionary = _data.get("cosmetics", {})
	var eq: Dictionary = _data.get("equipped", {})
	_look.add_child(UI.label("YOUR LOOK", 30, UI.GOLD, true))

	_look.add_child(UI.label("AVATAR", 18, UI.MUTED, true))
	var avs := HFlowContainer.new()
	avs.add_theme_constant_override("h_separation", 10)
	avs.add_theme_constant_override("v_separation", 10)
	_look.add_child(avs)
	var current := str(eq.get("avatar", ""))
	# Each picture once: two unlocks can show the same card (a clan Loyalist picture and a level picture can
	# both be the clan's rarest card); the one you're wearing wins
	var shown := {}
	if current != "":
		shown[UI.avatar_source(current)] = current
	for key in cos.get("avatars", []):
		var src := UI.avatar_source(key)
		if shown.has(src) and shown[src] != str(key):
			continue
		shown[src] = str(key)
		avs.add_child(_pick(UI.avatar(key), Vector2(84, 84), str(key) == current, func(): _equip({"avatar": key})))
	if current.begins_with("card:") and not current in cos.get("avatars", []):   # (one worn from before)
		avs.add_child(_pick(UI.avatar(current), Vector2(84, 84), true, func(): pass))
	var more := UI.label("More pictures: every 5 levels, each clan's Loyalist achievement and Clan Mastery (on your profile).", 16, UI.MUTED)
	more.autowrap_mode = TextServer.AUTOWRAP_WORD
	more.custom_minimum_size = Vector2(560, 0)
	_look.add_child(more)

	_look.add_child(UI.label("TITLE", 18, UI.MUTED, true))
	var titles := OptionButton.new()
	titles.add_theme_font_size_override("font_size", 20)
	titles.custom_minimum_size = Vector2(560, 50)
	titles.add_item("%s  (level title)" % UI.player_title(int(Game.player.get("level", 1))))
	titles.set_item_metadata(0, null)
	var chosen = eq.get("title")
	for t in cos.get("titles", []):
		titles.add_item(str(t.text))
		titles.set_item_metadata(titles.item_count - 1, str(t.id))
		if chosen is String and chosen == str(t.id):
			titles.select(titles.item_count - 1)
	titles.item_selected.connect(func(i): _equip({"title": titles.get_item_metadata(i)}))
	_look.add_child(titles)

	# Season borders: the highest rank reached in each Ranked season (Street Tough and up), round your picture
	_look.add_child(UI.label("SEASON BORDER", 18, UI.MUTED, true))
	var borders := HFlowContainer.new()
	borders.add_theme_constant_override("h_separation", 12)
	borders.add_theme_constant_override("v_separation", 12)
	_look.add_child(borders)
	var border_now = eq.get("border")
	var none := VBoxContainer.new()
	none.add_child(_pick(UI.avatar(current), Vector2(84, 84), border_now == null, func(): _equip({"border": null})))
	none.add_child(_caption("NONE"))
	borders.add_child(none)
	for b in cos.get("borders", []):
		if not b is Dictionary:
			continue
		var v := VBoxContainer.new()
		var pick := _pick(UI.avatar(current), Vector2(84, 84), border_now is String and border_now == str(b.get("id", "")),
			func(): _equip({"border": str(b.get("id", ""))}))
		UI.season_border(pick.get_child(0), b.get("tier"), 84.0)
		v.add_child(pick)
		var cap := _caption(str(b.get("text", "")).to_upper())
		cap.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART   # ("SEASON 0 / KINGPIN")
		v.add_child(cap)
		borders.add_child(v)
	var bnote := UI.label("Reach Street Tough or higher in a Ranked season to earn its border and title (they rise with your rank while the season runs).", 16, UI.MUTED)
	bnote.autowrap_mode = TextServer.AUTOWRAP_WORD
	bnote.custom_minimum_size = Vector2(560, 0)
	_look.add_child(bnote)

	_look.add_child(UI.label("CARD BACK", 18, UI.MUTED, true))
	var backs := HFlowContainer.new()
	backs.add_theme_constant_override("h_separation", 12)
	backs.add_theme_constant_override("v_separation", 12)
	_look.add_child(backs)
	var back_now = eq.get("back")
	var own_clan := str(Game.player.get("chosen_clan", ""))
	var clan_back := VBoxContainer.new()
	clan_back.add_child(_pick(CardDB.back(own_clan), Vector2(96, 134), back_now == null, func(): _equip({"back": null})))
	clan_back.add_child(_caption("YOUR DECK'S"))
	backs.add_child(clan_back)
	for key in cos.get("backs", []):
		if key == "default":   # the retired Classic back (older servers still list it)
			continue
		var v := VBoxContainer.new()
		v.add_child(_pick(CardDB.back(str(key)), Vector2(96, 134), back_now is String and back_now == key,
			func(): _equip({"back": key})))
		v.add_child(_caption(_back_name(str(key)).to_upper()))
		backs.add_child(v)
	var note := UI.label("Your card back shows on your cards in every match, for both players.", 16, UI.MUTED)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD
	note.custom_minimum_size = Vector2(560, 0)
	_look.add_child(note)


## Whose back it is: a clan's, or the event's it came from (data/events.json).
static func _back_name(key: String) -> String:
	var events: Dictionary = preload("res://scripts/ui/event_page.gd").data()
	for h in events.get("holidays", {}).values():
		if str(h.get("prize", {}).get("back", "")) == key:
			return str(h.get("name", key))
	for s in events.get("seasons", {}).values():
		if str(s.get("back", "")) == key:
			return str(s.get("name", key))
	return str(CardDB.clan(key).get("name", key))


func _caption(t: String) -> Label:
	var l := UI.label(t, 13, UI.MUTED, true)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.custom_minimum_size = Vector2(96, 0)
	return l


## A clickable picture, outlined in gold when it's the one in use.
func _pick(t: Texture2D, sz: Vector2, on: bool, cb: Callable) -> Control:
	var b := Button.new()
	b.custom_minimum_size = sz + Vector2(8, 8)
	b.add_theme_stylebox_override("normal", UI.box(Color(0, 0, 0, 0.3), UI.GOLD if on else Color(1, 1, 1, 0.15), 3 if on else 1, 8))
	b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.08), UI.GOLD if on else UI.HOVER, 3 if on else 2, 8))
	b.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.12), UI.GOLD, 3, 8))
	var img := UI.texture_rect(t, sz, true)
	img.position = Vector2(4, 4)
	b.add_child(img)
	b.pressed.connect(func():
		Sfx.play("click")
		cb.call())
	return b


func _equip(change: Dictionary) -> void:
	var r := await Api.request("POST", "/api/achievements/equip", change)
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	var eq: Dictionary = _data.get("equipped", {})
	for k in change:
		eq[k] = change[k]
	if change.has("avatar"):
		Game.player.avatar_url = change.avatar
	if change.has("back"):
		Game.player.card_back = change.back
	if change.has("border"):
		var tier = null
		for b in _data.get("cosmetics", {}).get("borders", []):
			if change.border != null and b is Dictionary and str(b.get("id", "")) == str(change.border):
				tier = b.get("tier")
		Game.player.border_tier = tier
	if change.has("title"):
		var text = null
		for t in _data.get("cosmetics", {}).get("titles", []):
			if change.title != null and str(t.id) == str(change.title):
				text = t.text
		Game.player.title = text
	_render_look()
	UI.toast(self, "Saved", UI.GREEN)

