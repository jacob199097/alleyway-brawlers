extends Screen
## Mailbox: message list on the left, the open message on the right.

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
	if not r.ok:
		_empty(r.error)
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
		var date := UI.label(_date(str(m.get("created_at", "")), false), 16, UI.MUTED)
		date.position = Vector2(520, 12)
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
	# The letter's head: an envelope seal, the subject, who sent it and when
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 20)
	_body.add_child(head)
	head.add_child(_seal(_about(m)))
	var titles := VBoxContainer.new()
	titles.add_theme_constant_override("separation", 4)
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(titles)
	var s := UI.label(str(m.get("subject", "(no subject)")), 36, UI.GOLD, true)
	s.autowrap_mode = TextServer.AUTOWRAP_WORD
	s.custom_minimum_size = Vector2(940, 0)
	titles.add_child(s)
	titles.add_child(UI.label("From %s  ·  %s" % [m.get("sender", "System"), _date(str(m.get("created_at", "")), true)], 20, UI.MUTED))
	_body.add_child(HSeparator.new())
	var text := RichTextLabel.new()   # (the letter itself takes whatever room is left)
	text.text = str(m.get("body", ""))
	text.custom_minimum_size = Vector2(1060, 0)
	text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	text.add_theme_font_size_override("normal_font_size", UI.text_size(24))
	_body.add_child(text)
	_body.add_child(HSeparator.new())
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


## What it's about in a gold ring, at the head of the open letter.
func _seal(about: String) -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(76, 76)
	c.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	c.draw.connect(func():
		var mid := c.size / 2.0
		c.draw_circle(mid, 36.0, Color(0.05, 0.06, 0.14, 0.95))
		c.draw_arc(mid, 36.0, 0.0, TAU, 48, UI.GOLD, 2.5, true)
		c.draw_arc(mid, 30.0, 0.0, TAU, 48, Color(UI.GOLD, 0.3), 1.0, true))
	var pic := UI.icon(about, 48)
	if pic:
		pic.position = Vector2(14, 14)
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


## ISO timestamp → "HH:MM" today / "YYYY-MM-DD", or the full local date and time.
static func _date(iso: String, full: bool) -> String:
	if iso.length() < 16:
		return ""
	var unix := Time.get_unix_time_from_datetime_string(iso.left(19))
	var local := Time.get_datetime_dict_from_unix_time(int(unix) + Time.get_time_zone_from_system().bias * 60)
	var stamp := "%04d-%02d-%02d" % [local.year, local.month, local.day]
	var clock := "%02d:%02d" % [local.hour, local.minute]
	if full:
		return "%s %s" % [stamp, clock]
	var now := Time.get_datetime_dict_from_system()
	return clock if now.year == local.year and now.month == local.month and now.day == local.day else stamp
