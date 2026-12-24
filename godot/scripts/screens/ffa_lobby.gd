extends Screen
## Free-for-all lobby (backend/socket/ffaMatch.js): up to four players, each readies up. It starts
## as soon as four are ready, or when the timer runs out: anyone not ready drops out and CPUs take
## the empty seats (always four players). Net opens the duel when the match starts (ffa:start).

const SEAT := Vector2(330, 400)
const ACCENT := Color("ff9f43")

var _seats: Array = []          # four seat panels: {root, avatar, name, sub, badge, you}
var _clock: Label
var _ring: Control
var _ready_btn: Button
var _status: Label
var _sent := false              # ffa:queue sent on this connection
var _ready_now := false
var _secs := 0.0
var _total := 60.0
var _count := 0                 # players in the lobby (for the join sound)
var _last_tick := -1


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = ""
	UI.background(self, "arena_lobby.jpg" if UI.tex("arena_lobby.jpg") else "menu_background.jpg", 0.42)   # (the crowd waiting for a fight)
	Game.sound.ambience("crowd")
	UI.title(self, "FREE-FOR-ALL", ACCENT)
	var sub := UI.label("4 players · every one for themselves · last one standing wins", 24, UI.MUTED)
	sub.size = Vector2(1920, 32)
	sub.position = Vector2(0, UI.low(96, 78))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(sub)
	for i in 4:
		_seats.append(_seat(Vector2(960 - 2 * SEAT.x - 45 + i * (SEAT.x + 30), UI.low(170, 118))))
	# The countdown: a ring that empties, and the seconds left
	_ring = Control.new()
	_ring.position = Vector2(960, UI.low(700, 598))
	_ring.draw.connect(_draw_ring)
	add_child(_ring)
	_clock = UI.label("", 52, Color.WHITE, true)
	_clock.size = Vector2(200, 64)
	_clock.position = Vector2(860, UI.low(668, 566))
	_clock.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(_clock)
	var plate := Panel.new()   # (the yard's lamp shines on the ground right behind these two lines)
	plate.add_theme_stylebox_override("panel", UI.box(Color(0.03, 0.03, 0.08, 0.72), Color(1, 1, 1, 0.08), 1, 12))
	plate.position = Vector2(960 - 520, UI.low(780, 678))
	plate.size = Vector2(1040, 88)
	plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(plate)
	_status = UI.label("CONNECTING…", 24, UI.MUTED, true)
	_status.size = Vector2(1920, 34)
	_status.position = Vector2(0, UI.low(790, 686))
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(_status)
	var rules := UI.label("Starts when all 4 are ready, or when the timer runs out. Anyone not ready drops out; CPUs take any empty seats.", 18, UI.MUTED)
	rules.size = Vector2(1920, 26)
	rules.position = Vector2(0, UI.low(830, 726))
	rules.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(rules)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 30)
	add_child(row)
	_ready_btn = UI.button("READY", _toggle_ready, Vector2(360, 76), UI.GREEN)
	_ready_btn.disabled = true
	row.add_child(_ready_btn)
	row.add_child(UI.button("LEAVE", _leave, Vector2(240, 76), UI.RED))
	row.reset_size()
	row.position = Vector2(960 - row.size.x / 2, UI.low(900, 776))
	Net.connect_to_server()


## (Net goes to this screen on ffa:lobby unless it's already showing)
func on_ffa_lobby() -> void:
	pass


## ffa:start: the arena roulette spins and lands on the match's arena (any 1v1 arena, or the
## Crossroads), then the duel opens
func on_online_start(data) -> void:
	var arena = data.get("arena") if data is Dictionary else null
	if arena is String and arena != "" and not data.get("resync", false):
		_ready_btn.disabled = true
		_status.text = "THE FIGHT IS ON"
		var r := preload("res://scripts/ui/arena_roulette.gd").spin(self, arena, Vector2(1440, UI.low(640, 560)), false, true, true)
		await r.landed
		await get_tree().create_timer(0.6).timeout
		if not is_inside_tree():
			return
	Game.go("duel")


var _faces: Array = []   # every character's face: they flicker through the open seats
var _flick := 0.0


func _process(delta: float) -> void:
	_flick += delta
	if _flick > (2.0 if Game.photosafe() else 0.11):
		_flick = 0.0
		if _faces.is_empty():
			for id in CardDB.all():
				var c: Dictionary = CardDB.get_card(id)
				if c.get("cardType") in ["gang_member", "leader"] and not c.get("token", false) and _faces.size() < 40:
					var t := UI.card_crop(id)
					if t:
						_faces.append(t)
		for seat in _seats:
			if seat is Dictionary and not seat.get("filled", true) and not _faces.is_empty():
				seat.avatar.texture = _faces[randi() % _faces.size()]
				seat.avatar.modulate = Color(ACCENT.lightened(0.3), 0.28 if Game.photosafe() else randf_range(0.18, 0.4))
	if Net.is_open and not _sent:
		_sent = true
		Net.send("ffa:queue")
	elif not Net.is_open:
		_sent = false
	while not Net.ffa_inbox.is_empty():
		var m: Array = Net.ffa_inbox.pop_front()
		_on_message(m[0], m[1])
	if _secs > 0.0:
		_secs = maxf(0.0, _secs - delta)
		_clock.text = "%d" % ceili(_secs)
		_clock.label_settings.font_color = UI.RED if _secs <= 10.0 else Color.WHITE
		var whole := ceili(_secs)
		if whole <= 10 and whole != _last_tick:
			_last_tick = whole
			Sfx.play("click", 1.6 if whole <= 3 else 1.2, -4.0)
		_ring.queue_redraw()


func _on_message(name: String, data) -> void:
	if not data is Dictionary:
		return
	match name:
		"ffa:lobby":
			_render(data)
		"ffa:left":
			var why := str(data.get("reason", ""))
			if why != "":
				UI.dialog(self, "OUT OF THE LOBBY", why, [["BACK", func(): Game.go("fight_mode")]], UI.RED)


func _render(data: Dictionary) -> void:
	var players: Array = data.get("players", [])
	_secs = float(data.get("secs", 0))
	_total = maxf(_total, _secs)
	_ready_btn.disabled = false
	if players.size() > _count:
		Sfx.play("phase", 1.0, -4.0)   # someone joined
	_count = players.size()
	var ready := 0
	for i in 4:
		var p: Dictionary = players[i] if i < players.size() else {}
		_fill_seat(_seats[i], p)
		if p.get("ready", false):
			ready += 1
		if p.get("you", false):
			_ready_now = p.get("ready", false)
	_ready_btn.text = "✓  READY" if _ready_now else "READY"
	_status.text = "%d / 4 PLAYERS  ·  %d READY" % [players.size(), ready]
	_status.label_settings.font_color = UI.GREEN if ready == players.size() and ready > 0 else UI.MUTED


func _seat(at: Vector2) -> Dictionary:
	var p := Panel.new()
	p.add_theme_stylebox_override("panel", UI.box(Color(0.04, 0.04, 0.1, 0.9), Color(1, 1, 1, 0.15), 2, 12))
	p.position = at
	p.size = SEAT
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(p)
	UI.glass(p, Color(0.03, 0.03, 0.08, 0.6))
	var av := UI.texture_rect(null, Vector2(180, 180), true)
	av.position = Vector2((SEAT.x - 180) / 2.0, 30)
	p.add_child(av)
	var name := UI.label("", 30, Color.WHITE, true)
	name.size = Vector2(SEAT.x, 40)
	name.position = Vector2(0, 226)
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	p.add_child(name)
	var row := HBoxContainer.new()   # their level emblem, then "LV n · TITLE"
	row.size = Vector2(SEAT.x, 30)
	row.position = Vector2(0, 266)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 6)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(row)
	var lv := UI.texture_rect(null, Vector2(28, 28))
	lv.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(lv)
	var sub := UI.label("", 18, UI.MUTED)
	sub.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(sub)
	var badge := UI.label("", 28, UI.MUTED, true)
	badge.size = Vector2(SEAT.x, 40)
	badge.position = Vector2(0, 330)
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	p.add_child(badge)
	var you := UI.label("YOU", 18, ACCENT, true)
	you.position = Vector2(14, 10)
	p.add_child(you)
	return {"root": p, "avatar": av, "name": name, "sub": sub, "lv": lv, "badge": badge, "you": you, "filled": false}


func _fill_seat(seat: Dictionary, p: Dictionary) -> void:
	var root: Panel = seat.root
	var empty := p.is_empty()
	seat.you.visible = p.get("you", false)
	if empty:
		seat.avatar.texture = null   # (faces flicker through it while it waits: _process)
		seat.name.text = "OPEN SEAT"
		seat.name.label_settings.font_color = Color(1, 1, 1, 0.35)
		seat.sub.text = "a CPU takes it if nobody does"
		seat.lv.visible = false
		seat.badge.text = "SEARCHING…"
		seat.badge.label_settings.font_color = Color(ACCENT, 0.7)
		root.modulate = Color(1, 1, 1, 0.75)
		seat.filled = false
		return
	if not seat.filled:   # someone sat down: the seat pops in
		root.pivot_offset = SEAT / 2
		root.scale = Vector2.ONE * 0.9
		root.create_tween().tween_property(root, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	seat.filled = true
	root.modulate = Color.WHITE
	seat.avatar.modulate = Color.WHITE
	seat.avatar.texture = UI.avatar(str(p.get("avatar_url", "")) if p.get("avatar_url") else "")
	seat.name.text = str(p.get("username", "PLAYER")).to_upper().left(14)
	seat.name.label_settings.font_color = Color.WHITE
	var title = p.get("title")
	seat.sub.text = "LV %d%s" % [int(p.get("level", 1)), "  ·  %s" % str(title).to_upper() if title is String and title != "" else ""]
	seat.lv.texture = UI.level_icon(int(p.get("level", 1)))
	seat.lv.visible = true
	var ready: bool = p.get("ready", false)
	seat.badge.text = "✓ READY" if ready else "NOT READY"
	seat.badge.label_settings.font_color = UI.GREEN if ready else UI.MUTED
	root.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.04, 0.04, 0.1, 0.92), UI.GREEN if ready else ACCENT, 2, 12), UI.GREEN if ready else ACCENT, 0.6 if ready else 0.3))


func _draw_ring() -> void:
	var k := clampf(_secs / maxf(1.0, _total), 0.0, 1.0)
	_ring.draw_arc(Vector2.ZERO, 70.0, 0.0, TAU, 64, Color(1, 1, 1, 0.1), 10.0, true)
	if k > 0.0:
		_ring.draw_arc(Vector2.ZERO, 70.0, -PI / 2, -PI / 2 + TAU * k, 64, UI.RED if _secs <= 10.0 else ACCENT, 10.0, true)


func _toggle_ready() -> void:
	Sfx.play("click")
	Net.send("ffa:ready", {"ready": not _ready_now})


func _leave() -> void:
	Net.send("ffa:leave")
	Game.go("fight_mode")


func on_online_error(message: String) -> void:
	_status.text = "CAN'T JOIN"
	_status.label_settings.font_color = UI.RED
	UI.dialog(self, "CAN'T JOIN THE FREE-FOR-ALL", message, [["BACK", func(): Game.go("fight_mode")]], UI.RED)
