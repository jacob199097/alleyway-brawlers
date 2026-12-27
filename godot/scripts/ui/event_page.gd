extends ColorRect
## What's on (GET /api/events; the server's side: backend/economy/events.js; names, pictures and rewards: data/events.json), laid
## out like a comic's splash page: the picture and what it's about on the left, what there is to open and win on the right. A time
## of the year: a present a day, jobs, and a prize for all of them. The season: its track, a reward every so much XP.
## The main menu opens it once for each new event (screens/main_menu.gd _event_news), and whenever its tag is clicked.

const Page := preload("res://scripts/ui/event_page.gd")
const Holiday := preload("res://scripts/holiday.gd")
const ComicWord := preload("res://scripts/ui/comic_word.gd")
const Seasons := preload("res://scripts/ui/seasons.gd")
const TOLD := preload("res://fonts/ComicNeue-Bold.ttf")

const W := 1600.0
const SPLASH := 560.0      # the left side, across
const PAD := 26.0

static var _data := {}

var events: Array = []     # as the server sends them
var at := 0                # which one's open
var changed: Callable      # told what the server answered to every claim (the menu's counts)

var _panel: Control
var _left: Control
var _right: Control
var _busy := false
var _gifts: Array = []     # the presents' tiles, or the track's
var _tall := 0.0


static func data() -> Dictionary:
	if _data.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/events.json"))
		_data = d if d is Dictionary else {"holidays": {}, "seasons": {}}
	return _data


## What the data says about one of the server's events ({} for one this game doesn't know: a newer server's).
static func about(e: Dictionary) -> Dictionary:
	var id := str(e.get("id", ""))
	if str(e.get("kind", "")) == "holiday":
		return data().get("holidays", {}).get(id, {})
	return data().get("seasons", {}).get(id, data().get("seasons", {}).get("*", {}))


## What's on now, or [] (offline, or an older server).
static func fetch() -> Array:
	if Game.offline:
		return []
	var r := await Api.request("GET", "/api/events")
	var list = r.data.get("events", []) if r.ok and r.data is Dictionary else []
	return list.filter(func(e): return e is Dictionary and not about(e).is_empty()) if list is Array else []


## Its name, as it's lettered: "COLD STREETS", "SEASON 0: ALPHA".
static func title(e: Dictionary) -> String:
	var own := str(about(e).get("name", ""))
	if str(e.get("kind", "")) == "holiday":
		return own.to_upper()
	var season := str(e.get("name", "Season %s" % str(e.get("id", "")))).to_upper()
	return season if own == "" else "%s: %s" % [season, own.to_upper()]


## "10 DAYS LEFT", "LAST DAY", "UNTIL LAUNCH", or "" when nobody knows.
static func left(e: Dictionary) -> String:
	if e.get("ends") == null:
		return "UNTIL LAUNCH" if str(e.get("id", "")) == "0" else ""
	var days := int(floor((float(e.ends) - Time.get_unix_time_from_system()) / 86400.0))
	return "LAST DAY" if days <= 0 else "1 MORE DAY" if days == 1 else "%d DAYS LEFT" % days


static func open(parent: Control, list: Array, first := 0, on_change := Callable()) -> Control:
	if list.is_empty():
		return null
	var p := Page.new()
	p.events = list
	p.at = clampi(first, 0, list.size() - 1)
	p.changed = on_change
	parent.add_child(p)
	return p


func _ready() -> void:
	color = Color(0, 0, 0, 0.78)
	size = UI.frame()
	z_index = 40
	set_meta("ui_dialog", true)
	set_meta("cancel", close)
	focus_mode = Control.FOCUS_ALL
	grab_focus.call_deferred()
	_tall = UI.low(920, 836)
	_panel = UI.panel(UI.STEEL, Color(0.035, 0.035, 0.08, 0.985))
	_panel.position = Vector2((size.x - W) / 2.0, (size.y - _tall) / 2.0)
	_panel.custom_minimum_size = Vector2(W, _tall)
	_panel.size = _panel.custom_minimum_size
	add_child(_panel)
	_show(at, false)
	UI.pop_open(_panel, self)
	Sfx.play("promote", 1.15, -8.0)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		accept_event()
		close()


func close() -> void:
	UI.pop_close(self, _panel)


# ── The page ─────────────────────────────────────────────────────────────────

func _event() -> Dictionary:
	return events[at]


func _show(which: int, turned := true) -> void:
	at = which
	for c in _panel.get_children():
		_panel.remove_child(c)
		c.queue_free()
	_gifts = []
	var look := about(_event())
	var ink := Color(str(look.get("color", "#7fb8ff")))
	var hold := Control.new()   # (placed by hand)
	hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.add_child(hold)
	var margin := Vector2(14, 8)   # (the panel's own)
	_left = Control.new()
	_left.position = Vector2(PAD, PAD) - margin
	_left.size = Vector2(SPLASH, _tall - PAD * 2.0)
	_left.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hold.add_child(_left)
	_right = Control.new()
	_right.position = Vector2(PAD * 2.0 + SPLASH, PAD) - margin
	_right.size = Vector2(W - SPLASH - PAD * 3.0, _tall - PAD * 2.0)
	_right.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hold.add_child(_right)
	_splash(look, ink)
	var top := 0.0
	if events.size() > 1:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		row.position = Vector2(0, 0)
		_right.add_child(row)
		for i in events.size():
			var e: Dictionary = events[i]
			var b := UI.tab(UI.button(title(e), func(): pass, Vector2(0, 50), Color(str(about(e).get("color", "#7fb8ff")))), Color(str(about(e).get("color", "#7fb8ff"))))
			b.button_pressed = i == at
			b.pressed.connect(func():
				if i != at and not _busy:
					_show(i)
				else:
					b.button_pressed = i == at)
			row.add_child(b)
			if int(e.get("waiting", 0)) > 0:
				_dot(b, int(e.waiting))
		top = 66.0
	if str(_event().get("kind", "")) == "holiday":
		_holiday(look, ink, top)
	else:
		_season(look, ink, top)
	if turned:
		Sfx.play("flip", 1.0, -6.0)
		_left.modulate.a = 0.0
		_left.create_tween().tween_property(_left, "modulate:a", 1.0, 0.2)
	UI.stagger(_gifts, 0.12, 0.025)


## So many things waiting, on a tab's corner.
func _dot(on: Control, count: int) -> void:
	var p := PanelContainer.new()
	var round_ := UI.box(UI.RED, Color.WHITE, 2, 14)
	round_.content_margin_left = 9
	round_.content_margin_right = 9
	round_.content_margin_top = 0
	round_.content_margin_bottom = 0
	p.add_theme_stylebox_override("panel", round_)
	p.add_child(UI.label(str(count), 18, Color.WHITE, true))
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	on.add_child(p)
	p.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	p.position = Vector2(on.get_combined_minimum_size().x - 18.0, -10.0)


## The left side: the picture with its name lettered across it, what falls in it, how long there is, and what it's about.
func _splash(look: Dictionary, ink: Color) -> void:
	var e := _event()
	var words := VBoxContainer.new()   # (what it's about, along the bottom: as tall as it needs)
	words.add_theme_constant_override("separation", 12)
	words.custom_minimum_size = Vector2(SPLASH, 0)
	words.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for a in look.get("about", []):
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 14)
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var pic := UI.icon(str(a[0]), 46)
		if pic:
			row.add_child(pic)
		var l := UI.label(str(a[1]), 19, Color(0.90, 0.91, 0.98))
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(SPLASH - 64.0, 0)
		l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		row.add_child(l)
		words.add_child(row)
	_left.add_child(words)
	var foot := 0.0
	for row in words.get_children():   # (a wrapped label is as tall as its lines at its width)
		var l: Label = row.get_child(-1)
		var f: Font = l.label_settings.font if l.label_settings.font else l.get_theme_font("font")
		foot += maxf(46.0, f.get_multiline_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, SPLASH - 64.0, l.label_settings.font_size).y + 2.0) + 12.0
	words.position = Vector2(0, _left.size.y - foot + 6.0)
	var box := Vector2(SPLASH, _left.size.y - foot - 8.0)
	var pic := _picture(look, box)
	_left.add_child(pic)
	var name_ := title(e)
	var two := name_.split(": ")
	var paper := ink.lightened(0.55)
	var low := box.y - 128.0
	var time := left(e)
	if two.size() > 1:   # (a season: its number on a strip in the other corner)
		ComicWord.slap(pic, two[1], Vector2(box.x / 2.0, low - 26.0), box.x - 110.0, Color(1, 0.98, 0.92), Color(str(look.get("accent", "#ffd34d"))).darkened(0.35), 150, -0.05)
		var no := ComicWord.caption(pic, two[0], Vector2(22, 20), 24, paper)
		no.position.x = box.x - no.size.x - 26.0
	else:
		ComicWord.slap(pic, name_, Vector2(box.x / 2.0, low - 20.0), box.x - 60.0, Color(1, 0.98, 0.92), Color(str(look.get("accent", "#ff4a5a"))).darkened(0.2), 150, -0.05)
	var line := Label.new()
	line.text = str(look.get("line", ""))
	line.add_theme_font_override("font", TOLD)
	line.add_theme_font_size_override("font_size", UI.text_size(22))
	line.add_theme_color_override("font_color", Color.WHITE)
	line.add_theme_color_override("font_outline_color", Color(0.02, 0.02, 0.05, 0.95))
	line.add_theme_constant_override("outline_size", 10)
	line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	line.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	line.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	line.position = Vector2(30, box.y - 76.0)
	line.size = Vector2(box.x - 60.0, 64.0)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pic.add_child(line)
	if time != "":
		ComicWord.caption(pic, time, Vector2(22, 20), 24, paper)


## The picture, cut to its box, darker towards the words, and what falls in it. (A holiday's own, when its pack is here.)
func _picture(look: Dictionary, box: Vector2) -> Control:
	var file := Holiday.picture(str(look.get("picture", "")))
	if file == str(look.get("picture", "")) and look.has("without"):
		file = str(look.without)
	var c := Control.new()
	c.size = box
	c.clip_contents = true
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var t := UI.tex(file)
	if t:
		var art := UI.texture_rect(t, box, true)
		art.position = Vector2.ZERO
		var focus: Array = look.get("focus", [])   # (what has to be in it: across and down, and how much bigger it's shown)
		if focus.size() == 3:
			var s := t.get_size()
			var k := maxf(box.x / s.x, box.y / s.y) * float(focus[2])
			art.size = s * k
			art.position = Vector2(clampf(box.x / 2.0 - s.x * k * float(focus[0]), box.x - s.x * k, 0.0), clampf(box.y / 2.0 - s.y * k * float(focus[1]), box.y - s.y * k, 0.0))
		c.add_child(art)
	var dark := Gradient.new()
	dark.colors = PackedColorArray([Color(0.02, 0.02, 0.05, 0.25), Color(0.02, 0.02, 0.05, 0.0), Color(0.02, 0.02, 0.05, 0.0), Color(0.02, 0.02, 0.05, 0.88)])
	dark.offsets = PackedFloat32Array([0.0, 0.2, 0.45, 1.0])
	var g := GradientTexture2D.new()
	g.gradient = dark
	g.fill_from = Vector2(0, 0)
	g.fill_to = Vector2(0, 1)
	g.width = 8
	g.height = 256
	var over := UI.texture_rect(g, box)
	over.stretch_mode = TextureRect.STRETCH_SCALE
	c.add_child(over)
	if str(_event().get("kind", "")) != "holiday":
		_stand(c, look, box)
	match str(look.get("falls", "")):
		"snow":
			c.add_child(_falling(box, false))
		"embers":
			c.add_child(_falling(box, true))
	var edge := Panel.new()   # (a panel's inked edge)
	var sb := StyleBoxFlat.new()
	sb.draw_center = false
	sb.border_color = Color(0.02, 0.02, 0.05)
	sb.set_border_width_all(5)
	edge.add_theme_stylebox_override("panel", sb)
	edge.size = box
	edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.add_child(edge)
	return c


## In front of a season's picture: its card back, and its prize card beside it.
func _stand(on: Control, look: Dictionary, box: Vector2) -> void:
	var high := minf(box.y - 300.0, 330.0)
	var sz := Vector2(roundf(high * 0.7143), high)
	var prize := CardDB.get_card(str(_event().get("card", ""))) if _event().get("card") is String else {}
	var back := CardDB.back(str(look.get("back", ""))) if str(look.get("back", "")) != "" else null
	var stood: Array = []
	if back:
		stood.append([back, null, {}])
	if not prize.is_empty() and UI.card_art(prize):
		stood.append([UI.card_art(prize), UI.card_material(sz, int(prize.get("rarity", 5)), {}, true), prize])
	for i in stood.size():
		var r := UI.texture_rect(stood[i][0], sz)
		r.material = stood[i][1]
		r.position = Vector2(box.x / 2.0 - sz.x / 2.0 + (0.0 if stood.size() == 1 else -0.55 * sz.x if i == 0 else 0.55 * sz.x), 78.0)
		r.pivot_offset = sz / 2.0
		r.rotation = 0.0 if stood.size() == 1 else -0.09 if i == 0 else 0.08
		on.add_child(r)
		if not (stood[i][2] as Dictionary).is_empty():
			var card: Dictionary = stood[i][2]
			r.mouse_filter = Control.MOUSE_FILTER_STOP
			r.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
			r.tooltip_text = "%s: the season's prize card, for Kingpins and Legends" % str(card.get("name", ""))
			r.gui_input.connect(func(ev):
				if ev is InputEventMouseButton and ev.pressed:
					UI.card_zoom(self, card))


func _falling(box: Vector2, embers: bool) -> CPUParticles2D:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.85), Color(1, 1, 1, 0)])
	g.offsets = PackedFloat32Array([0.0, 0.4, 1.0])
	var flake := GradientTexture2D.new()
	flake.gradient = g
	flake.fill = GradientTexture2D.FILL_RADIAL
	flake.fill_from = Vector2(0.5, 0.5)
	flake.fill_to = Vector2(1.0, 0.5)
	flake.width = 24
	flake.height = 24
	var p := CPUParticles2D.new()
	p.texture = flake
	p.amount = (24 if embers else 70) / (2 if Game.mobile() else 1)
	p.lifetime = 9.0
	p.preprocess = 9.0
	p.position = Vector2(box.x / 2.0, box.y + 20.0 if embers else -20.0)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(box.x * 0.65, 8)
	p.direction = Vector2(0.12, -1.0) if embers else Vector2(-0.16, 1.0)
	p.spread = 14.0
	p.gravity = Vector2.ZERO
	p.initial_velocity_min = 45.0
	p.initial_velocity_max = 130.0
	p.scale_amount_min = 0.14
	p.scale_amount_max = 0.5
	p.color = Color(1.0, 0.62, 0.25, 0.8) if embers else Color(0.95, 0.98, 1.0, 0.85)
	return p


# ── What's won ───────────────────────────────────────────────────────────────

## A reward in a few words, for its tile: "100 KARAT", "CARD BACK".
static func said(r: Dictionary) -> String:
	if r.get("back") is String and r.has("title"):
		return "CARD BACK + TITLE"
	for k in [["karat", "KARAT"], ["dust", "DUST"], ["contraband", "CONTRABAND"]]:
		if int(r.get(k[0], 0)) > 0:
			return "%d %s" % [int(r[k[0]]), k[1]]
	if int(r.get("packs", 0)) > 0:
		return "FREE PACK" if int(r.packs) == 1 else "%d FREE PACKS" % int(r.packs)
	return "CARD BACK" if r.get("back") is String else "TITLE" if r.get("title") is String else "FREE COVER" if r.get("cover") is String else ""


## Its picture, this tall: the thing itself, or a card in the cover, or the card back.
func _thing(r: Dictionary, tall: float) -> Control:
	if r.get("back") is String:
		return UI.texture_rect(CardDB.back(str(r.back)), Vector2(roundf(tall * 0.7143), tall))
	if r.get("cover") is String:
		var card := _sample()
		var sz := Vector2(roundf(tall * 0.7143), tall)
		var t := UI.texture_rect(UI.card_art(card), sz)
		var m := UI.card_material(sz, 1)
		UI.cover_fx(m, str(r.cover), card)
		t.material = m
		return t
	var what := "crown" if r.get("title") is String else "pack" if int(r.get("packs", 0)) > 0 else "contraband" if int(r.get("contraband", 0)) > 0 \
		else "dust" if int(r.get("dust", 0)) > 0 else "karats" if int(r.get("karat", 0)) >= 150 else "karat"
	return UI.icon(what, tall)


## The card a cover is shown on: the one in the player's own picture, else a leader.
func _sample() -> Dictionary:
	var own := CardDB.get_card(str(Game.player.get("avatar_url", "")).trim_prefix("card:"))
	if not own.is_empty() and UI.card_art(own):
		return own
	var clan := str(Game.player.get("chosen_clan", ""))
	var leaders: Array = UI._avatar_cards(func(c): return c.get("cardType") == "leader" and c.get("clan") == clan)
	if leaders.is_empty():
		leaders = UI._avatar_cards(func(c): return c.get("cardType") == "leader")
	return CardDB.get_card(str(leaders[0])) if not leaders.is_empty() else {}


func _heading(words: String, y: float, note := "", ink := Color.WHITE) -> void:
	var h := UI.label(words, 28, ink, true)
	h.position = Vector2(0, y)
	_right.add_child(h)
	if note != "":
		var n := UI.label(note, 19, UI.MUTED)
		n.position = Vector2(0, y + 5.0)
		n.size = Vector2(_right.size.x, 26)
		n.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_right.add_child(n)


## A tile there's something in; press: what a click does (none: it can't be clicked).
func _tile(at_: Vector2, sz: Vector2, col: Color, strong: bool, press := Callable()) -> Control:
	var b: Control
	if press.is_valid():
		var btn := Button.new()
		for state in ["normal", "hover", "pressed", "focus"]:
			btn.add_theme_stylebox_override(state, UI.box(Color(col, 0.36 if state == "hover" else 0.24), col.lightened(0.25 if state == "hover" else 0.0), 2, 10))
		btn.pressed.connect(func():
			Sfx.play("click")
			press.call())
		UI.juice(btn)
		b = btn
	else:
		b = Panel.new()
		b.add_theme_stylebox_override("panel", UI.box(Color(col, 0.16) if strong else Color(0.03, 0.035, 0.08, 0.8), Color(col, 0.55 if strong else 0.16), 2, 10))
	b.position = at_
	b.size = sz
	b.custom_minimum_size = sz
	_right.add_child(b)
	return b


static func _put(on: Control, what: Control, middle: Vector2) -> void:
	if what == null:
		return
	what.mouse_filter = Control.MOUSE_FILTER_IGNORE
	on.add_child(what)
	what.size = what.custom_minimum_size
	what.position = middle - what.size / 2.0
	what.pivot_offset = what.size / 2.0


static func _under(on: Control, words: String, y: float, size_: int, col: Color) -> Label:
	var l := UI.label(words, size_, col, true)
	l.position = Vector2(4, y)
	l.size = Vector2(on.size.x - 8.0, 24)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	on.add_child(l)
	return l


static func _breathe(n: CanvasItem) -> void:
	var t := n.create_tween().set_loops()
	t.tween_property(n, "self_modulate", Color(1.4, 1.4, 1.4), 0.7).set_trans(Tween.TRANS_SINE)
	t.tween_property(n, "self_modulate", Color.WHITE, 0.7).set_trans(Tween.TRANS_SINE)


# ── A time of the year ───────────────────────────────────────────────────────

func _holiday(look: Dictionary, ink: Color, top: float) -> void:
	var e := _event()
	var gifts: Dictionary = e.get("gifts", {})
	var list: Array = gifts.get("list", [])
	var taken := int(gifts.get("taken", 0))
	var waiting: bool = gifts.get("waiting", false)
	var wide := _right.size.x
	var hours := int(ceil(float(gifts.get("next_in", 0)) / 3600.0))
	_heading("ONE A DAY", top, "%d of %d opened" % [taken, list.size()] + ("" if waiting or taken >= list.size() else "  ·  the next in %d hour%s" % [hours, "" if hours == 1 else "s"]), ink)
	var gap := 12.0
	var sz := Vector2((wide - gap * 4.0) / 5.0, UI.low(140, 118))
	var y := top + 42.0
	for i in list.size():
		var here := Vector2((i % 5) * (sz.x + gap), y + floorf(i / 5.0) * (sz.y + gap))
		var next := i == taken and waiting
		var t := _tile(here, sz, ink, i < taken or next, _open_gift if next else Callable())
		var pic := UI.icon(str(look.get("open" if i < taken else "gift", "gift")), sz.y * 0.70)
		_put(t, pic, Vector2(sz.x / 2.0, sz.y * 0.42))
		_under(t, said(list[i]) if i < taken else "OPEN IT!" if next else "DAY %d" % (i + 1), sz.y - 32.0, 18, Color.WHITE if i < taken else UI.GOLD if next else UI.MUTED)
		t.set_meta("pic", pic)
		if i < taken:
			t.modulate = Color(0.80, 0.82, 0.88)
		elif next:
			_breathe(t)
		elif pic:
			pic.modulate = Color(0.62, 0.64, 0.74)
		_gifts.append(t)
	y += sz.y * 2.0 + gap + 18.0
	# The jobs, two across
	var quests: Array = e.get("quests", [])
	var done := quests.filter(func(q): return int(q.get("progress", 0)) >= int(q.get("target", 1))).size()
	_heading("JOBS", y, "%d of %d done" % [done, quests.size()], ink)
	y += 42.0
	var row := Vector2((wide - gap) / 2.0, UI.low(74, 66))
	for i in quests.size():
		var q: Dictionary = quests[i]
		_job(q, Vector2((i % 2) * (row.x + gap), y + floorf(i / 2.0) * (row.y + 10.0)), row, ink)
	y += ceilf(quests.size() / 2.0) * (row.y + 10.0) + 8.0
	# What all of them are for
	var prize: Dictionary = e.get("prize", {})
	var pays: Dictionary = prize.get("reward", {})
	var high := _right.size.y - 66.0 - y
	var ready_: bool = prize.get("ready", false) and not prize.get("claimed", false)
	var band := _tile(Vector2(0, y), Vector2(wide, high), UI.GOLD, true)
	var x := 20.0
	for part in [{"back": pays.get("back")}, {"cover": pays.get("cover")}]:
		if part.values()[0] is String:
			var pic := _thing(part, high - 16.0)
			_put(band, pic, Vector2(x + pic.custom_minimum_size.x / 2.0, high / 2.0))
			x += pic.custom_minimum_size.x + 12.0
	var what: Array = []
	if pays.get("back") is String:
		what.append("the %s card back" % str(look.get("name", "")))
	if pays.get("cover") is String:
		what.append("a free %s cover" % UI.CoverLook.title(str(pays.cover)))
	if pays.get("title") is String:
		what.append("the title “%s”" % str(pays.title))
	var head := UI.label("ALL %d JOBS" % quests.size(), 24, UI.GOLD, true)
	head.position = Vector2(x + 8.0, high / 2.0 - 32.0)
	band.add_child(head)
	var says := UI.label(", ".join(what).left(1).to_upper() + ", ".join(what).substr(1) + ".", 18, Color(0.92, 0.92, 0.98))
	says.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	says.position = Vector2(x + 8.0, high / 2.0 - 1.0)
	says.size = Vector2(wide - x - 210.0, 50)
	band.add_child(says)
	if prize.get("claimed", false):
		var got := UI.label("YOURS  ✓", 24, UI.GREEN, true)
		got.position = Vector2(wide - 160.0, high / 2.0 - 17.0)
		band.add_child(got)
	else:
		var b := UI.button("CLAIM" if ready_ else "%d / %d" % [done, quests.size()], _take.bind("prize"), Vector2(160, 54), UI.GREEN if ready_ else UI.STEEL)
		b.position = Vector2(wide - 178.0, high / 2.0 - 27.0)
		b.disabled = not ready_
		band.add_child(b)
		if ready_:
			_breathe(b)
	var buttons: Array = [["CLOSE", close, UI.BLUE]]
	if waiting:
		buttons.push_front(["OPEN TODAY'S", _open_gift, UI.GREEN, str(look.get("gift", "gift"))])
	_buttons(buttons)


## One job: what to do, how far along, what it pays, and CLAIM when it's done.
func _job(q: Dictionary, at_: Vector2, sz: Vector2, ink: Color) -> void:
	var done := int(q.get("progress", 0)) >= int(q.get("target", 1))
	var claimed: bool = q.get("claimed", false)
	var t := _tile(at_, sz, UI.GREEN if done else ink, done and not claimed)
	if claimed:
		t.modulate = Color(0.62, 0.64, 0.70)
	var pic := _thing(q.get("reward", {}), sz.y - 20.0)
	_put(t, pic, Vector2(12.0 + (sz.y - 20.0) / 2.0, sz.y / 2.0))
	var x := sz.y + 2.0
	var l := UI.label(str(q.get("label", "")), 20, Color.WHITE, true)
	l.position = Vector2(x, 7)
	t.add_child(l)
	var pay := UI.label(said(q.get("reward", {})), 16, UI.GOLD, true)
	pay.position = Vector2(x, sz.y - 29.0)
	t.add_child(pay)
	if done and not claimed:
		var b := UI.button("CLAIM", _take.bind(str(q.get("id", ""))), Vector2(116, 44), UI.GREEN)
		b.position = Vector2(sz.x - 128.0, sz.y / 2.0 - 22.0)
		t.add_child(b)
		_breathe(b)
		return
	var end := UI.label("DONE  ✓" if claimed else "%d / %d" % [int(q.get("progress", 0)), int(q.get("target", 1))], 18, UI.GREEN if claimed else UI.MUTED, true)
	end.position = Vector2(sz.x - 128.0, 8)
	end.size = Vector2(114, 24)
	end.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	t.add_child(end)
	if not claimed:
		_bar(t, Vector2(sz.x - 148.0, sz.y - 20.0), 134.0, clampf(float(q.get("progress", 0)) / maxf(1.0, float(q.get("target", 1))), 0.0, 1.0), ink)


static func _bar(on: Control, at_: Vector2, wide: float, part: float, col: Color) -> void:
	var track := ColorRect.new()
	track.color = Color(0.08, 0.09, 0.18)
	track.position = at_
	track.size = Vector2(wide, 8)
	track.mouse_filter = Control.MOUSE_FILTER_IGNORE
	on.add_child(track)
	var fill := ColorRect.new()
	fill.color = col
	fill.size = Vector2(wide * part, 8)
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	track.add_child(fill)
	if part > 0.0:
		UI.grow_bar(fill)


# ── The season ───────────────────────────────────────────────────────────────

const ACROSS := 6

func _season(look: Dictionary, ink: Color, top: float) -> void:
	var e := _event()
	var track: Array = e.get("track", [])
	var step := maxi(1, int(e.get("step", 500)))
	var xp := int(e.get("xp", 0))
	var reached := track.filter(func(t): return t.get("reached", false)).size()
	_heading("THE TRACK", top, "%s season XP" % _thousands(xp) + ("  ·  %d more to the next one" % (step - xp % step) if reached < track.size() else "  ·  all of it reached!"), ink)
	var rows := ceilf(float(track.size()) / ACROSS)
	var gap := 10.0
	var y := top + 42.0
	var sz := Vector2((_right.size.x - gap * (ACROSS - 1)) / ACROSS, floorf((_right.size.y - 70.0 - y - gap * (rows - 1.0)) / maxf(rows, 1.0)))
	for i in track.size():
		var t: Dictionary = track[i]
		var r: Dictionary = t.get("reward", {})
		var got: bool = t.get("claimed", false)
		var yours: bool = t.get("reached", false) and not got
		var big: bool = r.has("back") or r.has("title") or r.has("cover")
		var col := UI.GREEN if yours else UI.GOLD if big else ink
		var tile := _tile(Vector2((i % ACROSS) * (sz.x + gap), y + floorf(float(i) / ACROSS) * (sz.y + gap)), sz, col, got or yours or big, _take.bind("t%d" % (i + 1)) if yours else Callable())
		_put(tile, _thing(r, sz.y - 42.0), Vector2(sz.x / 2.0, (sz.y - 26.0) / 2.0 + 2.0))
		_under(tile, said(r) + (" +" if r.has("cover") and r.has("karat") else ""), sz.y - 28.0, 16, Color.WHITE if yours or got else Color(0.80, 0.82, 0.92))
		var no := UI.label(str(i + 1), 16, col.lightened(0.3) if got or yours or big else UI.MUTED, true)
		no.position = Vector2(9, 4)
		tile.add_child(no)
		if r.has("title"):
			tile.tooltip_text = "The title “%s”" % str(r.title)
		elif r.has("cover"):
			tile.tooltip_text = "A free %s cover, for a card of your choosing%s" % [UI.CoverLook.title(str(r.cover)), "  ·  and %d Karat" % int(r.karat) if r.has("karat") else ""]
		if got:
			tile.modulate = Color(0.60, 0.62, 0.68)
			var tick := UI.label("✓", 28, UI.GREEN, true)
			tick.position = Vector2(sz.x - 32.0, 0)
			tile.add_child(tick)
		elif yours:
			_breathe(tile)
		elif i == reached:   # (the one being worked on: how far)
			_bar(tile, Vector2(10, sz.y - 7.0), sz.x - 20.0, float(xp % step) / step, ink)
		_gifts.append(tile)
	var buttons: Array = [["RANKED REWARDS", _ranked, UI.GOLD], ["CLOSE", close, UI.BLUE]]
	var waiting := int(e.get("waiting", 0))
	if waiting > 0:
		buttons.push_front(["TAKE ALL %d" % waiting if waiting > 1 else "TAKE IT", _take.bind("track"), UI.GREEN])
	_buttons(buttons)


static func _thousands(n: int) -> String:
	return "%d" % n if n < 1000 else "%d,%03d" % [n / 1000, n % 1000]


func _ranked() -> void:
	var s: Dictionary = await Seasons.fetch()
	if is_inside_tree() and not s.is_empty():
		Seasons.rewards(self, s)


func _buttons(list: Array) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)   # (from the left: a message in the screen's corner never covers them)
	row.position = Vector2(0, _right.size.y - 54.0)
	row.size = Vector2(_right.size.x, 54)
	_right.add_child(row)
	for b in list:
		var button := UI.button(b[0], b[1], Vector2(180 if b[0] == "CLOSE" else 240, 54), b[2])
		if b.size() > 3:   # (with its own picture)
			button.icon = UI.tex("icons/%s.png" % b[3])
			button.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			button.add_theme_constant_override("icon_max_width", 36)
		row.add_child(button)


# ── Taking things ────────────────────────────────────────────────────────────

## Today's present: it shakes, its lid flies off, and what was in it comes out.
func _open_gift() -> void:
	var i := int(_event().get("gifts", {}).get("taken", 0))
	var tile: Control = _gifts[i] if i < _gifts.size() else null
	var pic = tile.get_meta("pic") if tile and tile.has_meta("pic") else null
	if _busy:
		return
	if pic is Control and not Game.photosafe():
		var t: Tween = pic.create_tween()
		for n in 5:
			t.tween_property(pic, "rotation", 0.13 if n % 2 == 0 else -0.13, 0.06)
		t.tween_property(pic, "rotation", 0.0, 0.05)
	await _take("gift", func():
		if pic is TextureRect and is_instance_valid(pic):
			pic.texture = UI.tex("icons/%s.png" % str(about(_event()).get("open", "gift_open")))
			pic.scale = Vector2.ONE * 1.35
			pic.create_tween().tween_property(pic, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
			_paper(pic.global_position + pic.size / 2.0))


## Torn paper, flying off it.
func _paper(from: Vector2) -> void:
	var look := about(_event())
	var p := CPUParticles2D.new()
	p.one_shot = true
	p.explosiveness = 0.95
	p.amount = 34
	p.lifetime = 1.1
	p.position = from - global_position
	p.direction = Vector2(0, -1)
	p.spread = 75.0
	p.initial_velocity_min = 220.0
	p.initial_velocity_max = 560.0
	p.gravity = Vector2(0, 900)
	p.angular_velocity_min = -500.0
	p.angular_velocity_max = 500.0
	p.scale_amount_min = 5.0
	p.scale_amount_max = 13.0
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(str(look.get("color", "#ffffff"))), Color(str(look.get("accent", "#ff4a5a"))), Color.WHITE])
	g.offsets = PackedFloat32Array([0.0, 0.5, 1.0])
	p.color_initial_ramp = g
	add_child(p)
	p.emitting = true
	UI.later(p, 1.6, p.queue_free)


## Asks the server for it; what came is shown, and the page brought up to date. then: what happens the moment it's paid.
func _take(what: String, then := Callable()) -> void:
	if _busy:
		return
	_busy = true
	var from := Time.get_ticks_msec()
	var r := await Api.request("POST", "/api/events/claim", {"event": str(_event().get("key", "")), "what": what})
	if not is_inside_tree():
		return
	if not r.ok or not r.data is Dictionary:
		_busy = false
		UI.toast(self, str(r.error) if not r.ok else "Something went wrong. Try again.", UI.RED)
		return
	if then.is_valid():
		var wait := 0.34 - (Time.get_ticks_msec() - from) / 1000.0
		if wait > 0.0:
			await get_tree().create_timer(wait).timeout
			if not is_inside_tree():
				return
		then.call()
	var d: Dictionary = r.data
	for k in ["karat", "dust", "contraband", "free_packs"]:
		if d.has(k):
			Game.player[k] = int(d[k])
	if d.get("event") is Dictionary:
		events[at] = d.event
	var won: Array = d.get("rewards", [])
	if won.any(func(x): return x is Dictionary and x.has("cover")):
		Game.load_covers()   # (the free one's in the cover picker at once)
	if changed.is_valid():
		changed.call(events)
	Sfx.play("level_up", 1.1, -4.0)
	Game.buzz(30)
	await _won(won)
	if not is_inside_tree():
		return
	_busy = false
	_show(at, false)


## What was won, across the page: each thing with its words; gone after a moment, or at a click.
func _won(rewards: Array) -> void:
	var sum := {}
	var things: Array = []
	for r in rewards:
		if not r is Dictionary:
			continue
		for k in ["karat", "dust", "contraband", "packs"]:
			sum[k] = int(sum.get(k, 0)) + int(r.get(k, 0))
		for k in ["back", "cover", "title"]:
			if r.get(k) is String:
				things.append({k: r[k]})
	for k in ["packs", "contraband", "dust", "karat"]:
		if int(sum.get(k, 0)) > 0:
			things.push_front({k: sum[k]})
	if things.is_empty():
		return
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.62)
	veil.position = -Vector2(W, W)
	veil.size = UI.frame() + Vector2(W, W) * 2.0
	veil.z_index = 5
	add_child(veil)
	var band := Panel.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.03, 0.03, 0.07, 0.97)
	sb.border_color = Color(str(about(_event()).get("color", "#7fb8ff")))
	sb.border_width_top = 4
	sb.border_width_bottom = 4
	band.add_theme_stylebox_override("panel", sb)
	band.size = Vector2(UI.frame().x + 800.0, 380)
	band.position = Vector2(W - 400.0, W + UI.frame().y / 2.0 - 190.0)
	band.pivot_offset = band.size / 2.0
	band.mouse_filter = Control.MOUSE_FILTER_IGNORE
	band.clip_contents = true
	veil.add_child(band)
	var ink := Color(str(about(_event()).get("color", "#7fb8ff")))
	var rays := Control.new()   # (light bursting out from behind it, slowly turning)
	rays.position = Vector2(band.size.x / 2.0, 160)
	rays.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rays.draw.connect(func():
		for i in 18:
			var a := TAU * i / 18.0
			rays.draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2.from_angle(a - 0.085) * 1500.0, Vector2.from_angle(a + 0.085) * 1500.0]),
				PackedColorArray([Color(ink, 0.55), Color(ink, 0.0), Color(ink, 0.0)])))
	band.add_child(rays)
	if not Game.photosafe():
		rays.create_tween().tween_property(rays, "rotation", 0.5, 7.0)
	var gap := 24.0
	var each := minf(250.0, (UI.frame().x - 160.0) / things.size() - gap)
	var x := band.size.x / 2.0 - (each * things.size() + gap * (things.size() - 1)) / 2.0
	var shown: Array = []
	for t in things:
		var hold := Control.new()
		hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hold.position = Vector2(x, 0)
		hold.size = Vector2(each, 380)
		band.add_child(hold)
		_put(hold, _thing(t, 210.0 if t.has("back") or t.has("cover") else minf(180.0, each)), Vector2(each / 2.0, 152))
		var name_ := said(t)
		var more := ""
		if t.has("title"):
			name_ = "“%s”" % str(t.title).to_upper()
			more = "A title: your profile's CUSTOMIZE"
		elif t.has("back"):
			name_ = "CARD BACK"
			more = "Put it on in Achievements"
		elif t.has("cover"):
			name_ = "%s COVER" % UI.CoverLook.title(str(t.cover)).to_upper()
			more = "For any card: the Card Library"
		elif t.has("packs"):
			more = "In the Shop"
		var l := Label.new()   # (lettered)
		l.text = name_
		l.add_theme_font_override("font", ComicWord.LOUD)
		var fits := ComicWord.LOUD.get_string_size(name_, HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x
		l.add_theme_font_size_override("font_size", int(clampf(40.0 * (each + gap - 14.0) / maxf(fits, 1.0), 18.0, 40.0)))
		l.add_theme_color_override("font_color", Color(1, 0.90, 0.45))
		l.add_theme_color_override("font_outline_color", ComicWord.INK)
		l.add_theme_constant_override("outline_size", 12)
		l.position = Vector2(-gap / 2.0, 262)
		l.size = Vector2(each + gap, 52)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hold.add_child(l)
		if more != "":
			var m := UI.label(more, 17, Color(0.86, 0.87, 0.95))
			m.position = Vector2(0, 318)
			m.size = Vector2(each, 46)
			m.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			m.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			hold.add_child(m)
		hold.pivot_offset = Vector2(each / 2.0, 190)
		shown.append(hold)
		x += each + gap
	veil.modulate.a = 0.0
	band.scale = Vector2(1, 0.1)
	var t := veil.create_tween().set_parallel()
	t.tween_property(veil, "modulate:a", 1.0, 0.12)
	t.tween_property(band, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	for i in shown.size():
		var h: Control = shown[i]
		h.scale = Vector2.ZERO
		h.create_tween().tween_property(h, "scale", Vector2.ONE, 0.35).set_delay(0.14 + i * 0.09).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var over := [false]
	veil.gui_input.connect(func(ev):
		if (ev is InputEventMouseButton or ev is InputEventScreenTouch) and ev.pressed:
			over[0] = true)
	var until := Time.get_ticks_msec() + 1900 + 450 * things.size()
	while is_inside_tree() and not over[0] and Time.get_ticks_msec() < until:
		await get_tree().process_frame
	if is_instance_valid(veil):
		var out := veil.create_tween()
		out.tween_property(veil, "modulate:a", 0.0, 0.16)
		await UI.ended(out)
		if is_instance_valid(veil):
			veil.queue_free()
