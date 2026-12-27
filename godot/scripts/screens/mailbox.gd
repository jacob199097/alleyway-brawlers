extends Screen
## Mailbox: message list on the left, the open message on the right: a letter on paper, its postmark and its wax seal.

const INK := Color("2b2118")        # what a letter's written in
const PAPER := Color("dccfb2")
const WAX := Color("8e1f26")
const MONTHS := ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

var _messages: Array = []
var _list: VBoxContainer
var _body: VBoxContainer
var _open_id = null


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "main_menu"
	UI.background(self, "menu_background.jpg", 0.72)
	Game.play_menu_music()
	UI.title(self, "MAILBOX")
	UI.back_button(self, func(): Game.go("main_menu"))
	if not needs_server("The mailbox"):
		return
	var lp := UI.glass(UI.panel(Color(UI.BLUE, 0.6), Color(0.06, 0.06, 0.18, 0.95)), Color(0.03, 0.04, 0.12, 0.6))
	lp.position = Vector2(40, UI.low(130, 92))
	lp.size = Vector2(700, UI.low(820, 672))
	add_child(lp)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	lp.add_child(scroll)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 8)
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_list)
	var bp := UI.glass(UI.panel(Color(UI.BLUE, 0.6), Color(0.06, 0.06, 0.18, 0.95)), Color(0.03, 0.04, 0.12, 0.6))
	bp.position = Vector2(760, UI.low(130, 92))
	bp.size = Vector2(1120, UI.low(820, 672))
	add_child(bp)
	_body = VBoxContainer.new()
	_body.add_theme_constant_override("separation", 14)
	bp.add_child(_body)
	var read_all := UI.button("MARK ALL READ", func():
		await Api.request("POST", "/api/mail/read-all")
		_load(), Vector2(260, 56))
	read_all.position = Vector2(1620, UI.frame().y - 84)
	add_child(read_all)
	_load()


func _load() -> void:
	var r := await Api.request("GET", "/api/mail")
	if not is_inside_tree():
		return
	if not r.ok or not (r.data is Dictionary):
		couldnt_load(r, _load)
		return
	_messages = r.data.get("messages", [])
	_render_list()
	if _messages.is_empty():
		_empty("Inbox empty.")
	else:
		_open(_messages[0])


func _render_list() -> void:
	for c in _list.get_children():
		c.queue_free()
	if _messages.is_empty():
		_list.add_child(UI.label("No messages.", 22, UI.MUTED))
		return
	var unread_n := _messages.filter(func(x): return x.get("read_at") == null).size()
	_list.add_child(UI.label("INBOX  ·  %d MESSAGE%s%s" % [_messages.size(), "" if _messages.size() == 1 else "S",
		"  ·  %d UNREAD" % unread_n if unread_n > 0 else ""], 18, UI.MUTED, true))
	for m in _messages:
		var unread: bool = m.get("read_at") == null
		var b := Button.new()
		b.custom_minimum_size = Vector2(660, 92)
		var selected: bool = m.id == _open_id
		b.add_theme_stylebox_override("normal", UI.box(Color("1d2742") if unread else Color("14141e"),
			UI.GOLD if selected else UI.BLUE if unread else Color("334466"), 2, 8))
		var pic := UI.icon(_about(m), 52)   # (what it's about)
		if pic:
			pic.position = Vector2(26, 20)
			pic.modulate = Color.WHITE if unread or selected else Color(0.62, 0.65, 0.8)
			b.add_child(pic)
		var sender := UI.label(str(m.get("sender", "System")), 18, Color("aaccff"), true)
		sender.position = Vector2(96, 10)
		b.add_child(sender)
		var subject := UI.label(str(m.get("subject", "(no subject)")), 24, Color.WHITE if unread else Color(0.8, 0.8, 0.85), true)
		subject.position = Vector2(96, 42)
		subject.size = Vector2(540, 34)
		subject.clip_text = true
		b.add_child(subject)
		var date := UI.label(_date(str(m.get("created_at", ""))), 16, UI.MUTED)
		date.position = Vector2(440, 12)
		date.size = Vector2(196, 24)
		date.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		b.add_child(date)
		if unread:
			var dot := ColorRect.new()
			dot.color = UI.BLUE
			dot.size = Vector2(10, 10)
			dot.position = Vector2(8, 41)
			b.add_child(dot)
		b.pressed.connect(func():
			Sfx.play("click")
			_open(m))
		_list.add_child(b)


func _open(m: Dictionary) -> void:
	_open_id = m.id
	if m.get("read_at") == null:
		m.read_at = Time.get_datetime_string_from_system(true)
		Api.request("POST", "/api/mail/%s/read" % m.id)
	_render_list()
	for c in _body.get_children():
		c.queue_free()
	# The letter: who it's from and what it's about, then its words, in ink; it takes whatever room is left
	var sheet := _sheet(str(m.get("created_at", "")))
	_body.add_child(sheet)
	var within := MarginContainer.new()
	within.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in [["margin_left", 52], ["margin_right", 52], ["margin_top", 34], ["margin_bottom", 30]]:
		within.add_theme_constant_override(side[0], side[1])
	sheet.add_child(within)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 12)
	within.add_child(col)
	var from := UI.label("FROM  %s" % str(m.get("sender", "System")).to_upper(), 20, Color(INK, 0.72), true)
	col.add_child(from)
	var s := UI.label(str(m.get("subject", "(no subject)")), 40, INK, true)
	s.autowrap_mode = TextServer.AUTOWRAP_WORD
	s.custom_minimum_size = Vector2(730, 88)   # (clear of the postmark, and the words under it too)
	s.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	col.add_child(s)
	for l in [from, s]:   # (ink on paper: no shadow under it, no edge round it)
		l.label_settings.shadow_color = Color.TRANSPARENT
		l.label_settings.outline_size = 0
	var rule := ColorRect.new()
	rule.color = Color(INK, 0.45)
	rule.custom_minimum_size = Vector2(0, 2)
	col.add_child(rule)
	var text := RichTextLabel.new()
	text.text = str(m.get("body", ""))
	text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	text.add_theme_font_size_override("normal_font_size", UI.text_size(25))
	text.add_theme_color_override("default_color", INK)
	text.add_theme_color_override("font_shadow_color", Color.TRANSPARENT)
	text.add_theme_constant_override("line_separation", 5)
	col.add_child(text)
	var seal := _seal(_about(m))
	sheet.add_child(seal)
	sheet.resized.connect(func(): seal.position = sheet.size - Vector2(158, 150))
	# The foot: where this letter is in the pile, and DELETE out of the way on the right
	var foot := HBoxContainer.new()
	_body.add_child(foot)
	var at := UI.label("Message %d of %d" % [_messages.find(m) + 1, _messages.size()], 18, UI.MUTED)
	at.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	at.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	foot.add_child(at)
	foot.add_child(UI.button("DELETE", _delete.bind(m), Vector2(200, 52), UI.RED))
	UI.stagger(_body.get_children(), 0.0, 0.05)   # (the letter unfolds, line by line)
	Sfx.play("flip", 1.2, -8.0)


## What a message is about, as the name of a picture.
static func _about(m: Dictionary) -> String:
	return UI.about("%s %s %s" % [m.get("subject", ""), m.get("sender", ""), m.get("body", "")], "chat")


## The sheet it's written on: old paper folded twice, the comic's dots in a corner, and the postmark with the day it came.
func _sheet(iso: String) -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(1060, 0)
	c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	c.draw.connect(func():
		var z := c.size
		# Its edges, not quite straight (the same every time)
		var edge := PackedVector2Array()
		for side in 4:
			var a: Vector2 = [Vector2(4, 4), Vector2(z.x - 4, 4), z - Vector2(4, 4), Vector2(4, z.y - 4)][side]
			var b: Vector2 = [Vector2(z.x - 4, 4), z - Vector2(4, 4), Vector2(4, z.y - 4), Vector2(4, 4)][side]
			var out := (b - a).normalized().orthogonal()
			for i in 14:
				edge.append(a.lerp(b, i / 14.0) + out * (sin(i * 2.7 + side * 1.9) * 1.6 + sin(i * 5.3 + side) * 1.2))
		var under := PackedVector2Array()
		for p in edge:
			under.append(p + Vector2(7, 9))
		c.draw_colored_polygon(under, Color(0, 0, 0, 0.45))
		var tones := PackedColorArray()
		for p in edge:
			tones.append(PAPER.darkened(0.03 + 0.17 * p.y / z.y + 0.05 * p.x / z.x))
		c.draw_polygon(edge, tones)
		for f in [0.345, 0.68]:   # (where it was folded: a dark line and a light one)
			var y := roundf(z.y * f)
			c.draw_line(Vector2(6, y), Vector2(z.x - 6, y), Color(INK, 0.16), 2.0)
			c.draw_line(Vector2(6, y + 2.0), Vector2(z.x - 6, y + 2.0), Color(1, 1, 1, 0.28), 1.5)
		var dots: Texture2D = UI.tex("ui_dots.png")
		if dots:
			var s := Vector2(z.x * 0.5, z.x * 0.5 * dots.get_height() / dots.get_width())
			c.draw_texture_rect(dots, Rect2(z - s - Vector2(4, 4), s), false, Color(INK, 0.20))
		var line := edge.duplicate()
		line.append(edge[0])
		c.draw_polyline(line, Color(INK, 0.55), 2.0, true)
		_postmark(c, Vector2(z.x - 138, 92), iso))
	return c


## A round stamp with the date in it, and its wavy lines, printed a little crooked.
func _postmark(c: Control, mid: Vector2, iso: String) -> void:
	var ink := Color(0.22, 0.16, 0.34, 0.62)
	var when := _local(iso)
	c.draw_set_transform(mid, -0.16)
	c.draw_arc(Vector2.ZERO, 62.0, 0.0, TAU, 72, ink, 3.0, true)
	c.draw_arc(Vector2.ZERO, 44.0, 0.0, TAU, 60, ink, 1.6, true)
	for k in 4:
		var wave := PackedVector2Array()
		for i in 25:
			wave.append(Vector2(-66.0 - i * 6.0, -27.0 + k * 18.0 + sin(i * 0.72) * 4.0))
		c.draw_polyline(wave, Color(ink, 0.42), 2.4, true)
	var f := UI.font_of("heading")
	if not when.is_empty():
		var day := "%d %s" % [int(when.day), MONTHS[int(when.month) - 1]]
		c.draw_string(f, Vector2(-44, 2), day, HORIZONTAL_ALIGNMENT_CENTER, 88, 24, ink)
		c.draw_string(f, Vector2(-44, 24), str(int(when.year)), HORIZONTAL_ALIGNMENT_CENTER, 88, 18, ink)
	var round_ := "ALLEYWAY POST"
	for i in round_.length():   # (its name round the ring)
		var a := -PI / 2.0 + (i - (round_.length() - 1) / 2.0) * 0.235
		c.draw_set_transform(mid + Vector2.from_angle(a - 0.16) * 47.5, a + PI / 2.0 - 0.16)
		c.draw_string(f, Vector2(-6, 0), round_[i], HORIZONTAL_ALIGNMENT_CENTER, 12, 14, ink)
	c.draw_set_transform(Vector2.ZERO)


## Red wax with what it's about pressed into it.
func _seal(about: String) -> Control:
	var c := Control.new()
	c.size = Vector2(124, 124)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.rotation = -0.12
	c.pivot_offset = c.size / 2.0
	c.draw.connect(func():
		var mid := c.size / 2.0
		var blob := func(r: float, at: Vector2) -> PackedVector2Array:   # (it ran a little as it was pressed)
			var pts := PackedVector2Array()
			for i in 64:
				var a := TAU * i / 64.0
				pts.append(at + Vector2.from_angle(a) * (r + sin(a * 5.0 + 0.6) * 2.6 + sin(a * 3.0) * 2.2 + sin(a * 8.0 + 2.0) * 1.1))
			return pts
		c.draw_colored_polygon(blob.call(57.0, mid + Vector2(4, 6)), Color(0, 0, 0, 0.35))
		c.draw_colored_polygon(blob.call(57.0, mid), WAX.darkened(0.45))
		c.draw_colored_polygon(blob.call(54.0, mid - Vector2(1.5, 2)), WAX)
		c.draw_arc(mid - Vector2(1.5, 2), 48.0, PI * 0.9, PI * 1.75, 28, Color(WAX.lightened(0.45), 0.75), 3.0, true)
		c.draw_circle(mid, 42.0, WAX.darkened(0.30))
		c.draw_circle(mid + Vector2(1, 1.5), 40.5, WAX.darkened(0.12))
		c.draw_arc(mid, 41.0, PI * 0.05, PI * 0.8, 28, Color(WAX.lightened(0.5), 0.5), 2.0, true))
	var pic := UI.icon(about, 60)
	if pic:
		pic.position = Vector2(32, 32)
		c.add_child(pic)
	return c


func _delete(m: Dictionary) -> void:
	var r := await Api.request("DELETE", "/api/mail/%s" % m.id)
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	_messages = _messages.filter(func(x): return x.id != m.id)
	_render_list()
	if _messages.is_empty():
		_empty("Inbox empty.")
	else:
		_open(_messages[0])


func _empty(text: String) -> void:
	for c in _body.get_children():
		c.queue_free()
	_body.add_child(UI.label(text, 26, UI.MUTED))


## ISO timestamp → the player's own date and time ({}: none).
static func _local(iso: String) -> Dictionary:
	if iso.length() < 16:
		return {}
	var unix := Time.get_unix_time_from_datetime_string(iso.left(19))
	return Time.get_datetime_dict_from_unix_time(int(unix) + Time.get_time_zone_from_system().bias * 60)


## In the list: "HH:MM" today, else "26 DEC" (and its year, once it's another one).
static func _date(iso: String) -> String:
	var local := _local(iso)
	if local.is_empty():
		return ""
	var now := Time.get_datetime_dict_from_system()
	if now.year == local.year and now.month == local.month and now.day == local.day:
		return "%02d:%02d" % [local.hour, local.minute]
	return "%d %s%s" % [local.day, MONTHS[int(local.month) - 1], "" if now.year == local.year else " %d" % local.year]
