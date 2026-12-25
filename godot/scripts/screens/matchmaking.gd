extends Screen
## Online queue: waits for another player, then the match starts (Net handles mp:start). Casual, or
## Ranked when Game.queue_ranked (player against player only: no CPU to fall back on). With nobody there for a while the
## server offers other players' ghosts (mp:ghosts, backend/economy/ghosts.js): pick one, or go on waiting.

const GhostLook := preload("res://scripts/ui/ghost_look.gd")

var _status: Label
var _clock: Label
var _waited := 0.0
var _queued := false
var _sent := false       # mp:queue sent on the current connection
var _cpu: Button
var _scan: TextureRect      # the opponent's frame: faces flicker through it while searching
var _scan_faces: Array = []
var _scan_at := 0.0
var _scan_name: Label
var _vs: Label
var _stage: Control         # you, the rival and VS: they draw back a little when ghosts turn up
var _panel: PanelContainer
var _hint: Label
var _row: HBoxContainer     # CANCEL, and the CPU instead
var _tray: Control          # the ghosts to pick from
var _peek := {}             # the ghost pointed at: it's in the rival's frame
var _picked := false        # one's been taken on


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = ""
	UI.background(self, "arena_lobby.jpg" if UI.tex("arena_lobby.jpg") else "menu_background.jpg", 0.40)   # (the crowd waiting for a fight)
	Game.sound.ambience("crowd")
	var ranked := Game.queue_ranked
	UI.title(self, "RANKED BRAWL" if ranked else "CASUAL BRAWL")
	_face_off()
	var p := UI.glass(UI.panel(UI.GOLD if ranked else UI.BLUE, Color(0.04, 0.04, 0.12, 0.94)), Color(0.02, 0.03, 0.1, 0.62))
	p.position = Vector2(560, UI.low(640, 468))
	p.custom_minimum_size = Vector2(800, 380)
	add_child(p)
	_panel = p
	var col := VBoxContainer.new()
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_theme_constant_override("separation", 22)
	p.add_child(col)
	_status = UI.label("CONNECTING…", 44, UI.BLUE, true)
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_status)
	_clock = UI.label("", 30, UI.MUTED, true)
	_clock.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_clock)
	_hint = UI.label("You'll play another player with your active deck.\n" + ("Win to earn Rank Points; a loss costs some." if ranked \
		else "Casual matches don't change your Rank Points."), 22, UI.MUTED)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_hint)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	col.add_child(row)
	_row = row
	row.add_child(UI.button("CANCEL", _cancel, Vector2(260, 64), UI.RED))
	_cpu = UI.button("PLAY THE CPU INSTEAD", _play_cpu, Vector2(360, 64), Color("b388ff"))
	_cpu.visible = false
	row.add_child(_cpu)
	Net.event.connect(_on_event)
	Net.connect_to_server()
	UI.active_deck_plate(self, Vector2(30, UI.frame().y - 180))


func _exit_tree() -> void:
	if Net.event.is_connected(_on_event):
		Net.event.disconnect(_on_event)


func _process(delta: float) -> void:
	if _picked:   # (on their way to a ghost)
		return
	# Join as soon as the connection is up (and again after a reconnect)
	if Net.is_open and not _sent:
		_join()
	elif not Net.is_open:
		_sent = false
		_queued = false
	if not _queued:
		_waited += delta
		if _waited > 8.0 and not Net.is_open:
			_status.text = "CAN'T REACH THE SERVER"
			_status.label_settings.font_color = UI.RED
		return
	_waited += delta
	_clock.text = "%d:%02d" % [int(_waited) / 60, int(_waited) % 60]
	var t := Time.get_ticks_msec() / 400 % 4
	_status.text = "SEARCHING" + ".".repeat(t) + ("   " + _clock.text if _tray else "")   # (the clock beside it once the ghosts take its room)
	_cpu.visible = _waited > 20.0 and not Game.queue_ranked   # (Ranked is against players only)
	# The opponent's frame flickers through faces, faster than you can read them
	_scan_at += delta
	if _scan and _peek.is_empty() and not _scan_faces.is_empty() and _scan_at > (2.0 if Game.photosafe() else 0.09):
		_scan_at = 0.0
		_scan.texture = _scan_faces[randi() % _scan_faces.size()]
		_scan.modulate = Color(0.55, 0.75, 1.0, 0.6 if Game.photosafe() else randf_range(0.45, 0.8))


## You and an unknown rival in frames either side of a pulsing VS.
func _face_off() -> void:
	_stage = Control.new()
	_stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.size = Vector2(1920, 540)
	_stage.pivot_offset = Vector2(960, UI.low(140, 96))
	add_child(_stage)
	var you := _frame(UI.avatar(Game.player.get("avatar_url")), str(Game.player.get("username", "YOU")).to_upper(), UI.BLUE)
	you.position = Vector2(380, UI.low(140, 96))
	_stage.add_child(you)
	var rival := _frame(null, "???", UI.RED)
	rival.position = Vector2(1220, UI.low(140, 96))
	_stage.add_child(rival)
	_scan = rival.get_meta("art")
	_scan_name = rival.get_meta("name")
	for id in CardDB.all():   # (the faces it flickers through: every character's art)
		var c: Dictionary = CardDB.get_card(id)
		if c.get("cardType") in ["gang_member", "leader"] and not c.get("token", false) and _scan_faces.size() < 40:
			var t := UI.card_crop(id)
			if t:
				_scan_faces.append(t)
	_vs = UI.label("VS", 120, UI.GOLD, true)
	_vs.size = Vector2(300, 160)
	_vs.position = Vector2(960 - 150, UI.low(240, 170))
	_vs.pivot_offset = _vs.size / 2
	_vs.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_vs.label_settings.outline_color = Color(UI.RED, 0.8)
	_vs.label_settings.outline_size = 16
	_stage.add_child(_vs)
	var pulse := _vs.create_tween().set_loops()
	pulse.tween_property(_vs, "scale", Vector2.ONE * 1.1, 0.6).set_trans(Tween.TRANS_SINE)
	pulse.tween_property(_vs, "scale", Vector2.ONE, 0.6).set_trans(Tween.TRANS_SINE)
	# Both slide in from their sides
	for pair in [[you, -400.0], [rival, 400.0]]:
		var n: Control = pair[0]
		var to := n.position
		n.position.x += pair[1]
		n.modulate.a = 0.0
		var t := n.create_tween().set_parallel()
		t.tween_property(n, "position", to, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(n, "modulate:a", 1.0, 0.3)


## A fighter's frame: a picture edged in their side's colour, their name under it.
func _frame(picture: Texture2D, name: String, col: Color) -> Control:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	var frame := PanelContainer.new()
	var fb := UI.box(Color(0, 0, 0, 0.6), col, 4, 14)
	for m in ["content_margin_left", "content_margin_right", "content_margin_top", "content_margin_bottom"]:
		fb.set(m, 6)
	frame.add_theme_stylebox_override("panel", UI._glow(fb, col, 1.0))
	var art := UI.texture_rect(picture, Vector2.ONE * UI.low(300, 270), true)
	frame.add_child(art)
	box.add_child(frame)
	box.set_meta("art", art)
	var l := UI.label(name, 34, col, true)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(l)
	box.set_meta("name", l)
	return box


func _join() -> void:
	_sent = true
	Net.send("mp:queue", {"ranked": Game.queue_ranked})


func _on_event(name: String, data) -> void:
	if name == "mp:queued":
		_queued = true
		_waited = 0.0
		Sfx.play("phase")
	elif name == "mp:ghosts" and data is Dictionary and data.get("ghosts") is Array:
		_show_ghosts(data.ghosts)


# ── Ghosts: nobody's there, so other players' decks are, with the CPU at the wheel ──

func _show_ghosts(list: Array) -> void:
	list = list.filter(func(g): return g is Dictionary and str(g.get("id", "")) != "").slice(0, 3)
	if list.is_empty() or _picked:
		return
	if _tray:
		_tray.queue_free()
	Sfx.play("ghost", 1.0, -4.0)
	# Room for them: you and the rival draw back, the search shrinks to a strip at the bottom
	_hint.visible = false
	_clock.visible = false
	_panel.custom_minimum_size = Vector2(800, 0)
	_panel.reset_size()
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	t.tween_property(_stage, "scale", Vector2.ONE * UI.low(0.84, 0.76), 0.5)
	t.tween_property(_panel, "position:y", UI.low(892, 688), 0.5)
	_tray = Control.new()
	_tray.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_tray)
	var head := HBoxContainer.new()
	head.alignment = BoxContainer.ALIGNMENT_CENTER
	head.add_theme_constant_override("separation", 14)
	head.size = Vector2(1920, 48)
	head.position = Vector2(0, UI.low(452, 344))
	var pic := UI.icon("ghost", 52)
	if pic:
		head.add_child(pic)
	head.add_child(UI.label("NOBODY ABOUT YET?  TAKE ON A GHOST", 34, GhostLook.TINT, true))
	_tray.add_child(head)
	var sub := UI.label("Another player's real deck, played by the CPU. Pays nearly as much as playing a person%s." % (", but no Rank Points" if Game.queue_ranked else ""), 20, Color(0.84, 0.89, 1.0))
	sub.size = Vector2(1920, 28)
	sub.position = Vector2(0, UI.low(504, 392))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_tray.add_child(sub)
	var plates: Array = []
	for i in list.size():
		var p := _ghost_plate(list[i])
		_tray.add_child(p)
		p.position = Vector2(960 - (list.size() * 404.0 - 20.0) / 2.0 + i * 404.0, UI.low(548, 428))
		plates.append(p)
	_tray.set_meta("list", list)
	_tray.set_meta("plates", plates)
	# They rise out of the ground, one after the other
	for n in [head, sub] + plates:
		n.modulate.a = 0.0
		var to: float = n.position.y
		n.position.y += 46.0
		var up: Tween = n.create_tween().set_parallel()
		var wait := 0.15 + 0.10 * maxi(0, plates.find(n) + 1)
		up.tween_property(n, "modulate:a", 1.0, 0.45).set_delay(wait)
		up.tween_property(n, "position:y", to, 0.6).set_delay(wait).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## One of them: whose it is, their clan, how it has done, over their leader's own ghost.
func _ghost_plate(g: Dictionary) -> Control:
	var clan := CardDB.clan(str(g.get("clan", "")) if g.get("clan") is String else "")
	var col: Color = clan.get("color", GhostLook.TINT)
	var tall := UI.low(322, 246)
	var p := Panel.new()
	p.size = Vector2(384, tall)
	p.pivot_offset = p.size / 2.0
	p.mouse_filter = Control.MOUSE_FILTER_STOP
	var edge := UI.box(Color(0.015, 0.035, 0.07, 0.94), Color(GhostLook.TINT, 0.55), 2, 12)
	p.add_theme_stylebox_override("panel", UI._glow(edge, GhostLook.TINT, 0.35))
	var window := Control.new()
	window.position = Vector2(3, 3)
	window.size = p.size - Vector2(6, 6)
	window.clip_contents = true
	window.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(window)
	var lead: Texture2D = UI.card_crop(str(g.leader)) if g.get("leader") is String else null
	if lead:   # (who leads its deck, faint behind it all)
		var r := UI.texture_rect(lead, Vector2(300, 300), true)
		r.position = Vector2(120, UI.low(-6, -34))
		r.modulate = Color(1, 1, 1, 0.34)
		GhostLook.on(r).set_shader_parameter("fade", 0.45)
		window.add_child(r)
	var shade := TextureRect.new()
	var gt := GradientTexture2D.new()
	gt.gradient = Gradient.new()
	gt.gradient.colors = PackedColorArray([Color(0.015, 0.035, 0.07, 0.95), Color(0.015, 0.035, 0.07, 0.15)])
	shade.texture = gt
	shade.size = window.size
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	window.add_child(shade)
	var side := UI.low(132, 104)
	var frame := PanelContainer.new()
	var fb := UI.box(Color(0.01, 0.03, 0.06, 0.9), col, 3, 10)
	for m in ["content_margin_left", "content_margin_right", "content_margin_top", "content_margin_bottom"]:
		fb.set(m, 4)
	frame.add_theme_stylebox_override("panel", UI._glow(fb, col, 0.6))
	frame.position = Vector2(16, 16)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var art := UI.texture_rect(UI.avatar(g.get("avatar_url")), Vector2(side, side), true)
	UI.season_border(art, g.get("border_tier"), side)
	GhostLook.on(art)
	frame.add_child(art)
	p.add_child(frame)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", int(UI.low(6, 2)))
	v.position = Vector2(side + 40, 14)
	v.size = Vector2(384 - side - 54, side + 8)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(v)
	var who := str(g.get("username", "?"))
	var name_l := UI.label(who.to_upper(), 30 if who.length() <= 10 else 24 if who.length() <= 13 else 20, Color.WHITE, true)
	name_l.clip_text = true
	name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	v.add_child(name_l)
	var lv := HBoxContainer.new()
	lv.add_theme_constant_override("separation", 6)
	lv.add_child(UI.texture_rect(UI.level_icon(int(g.get("level", 1))), Vector2(26, 26)))
	lv.add_child(UI.label("LEVEL %d" % int(g.get("level", 1)), 18, Color(0.84, 0.89, 1.0), true))
	v.add_child(lv)
	if not clan.is_empty():
		var cl := HBoxContainer.new()
		cl.add_theme_constant_override("separation", 6)
		cl.add_child(UI.texture_rect(UI.clan_emblem(clan.id), Vector2(26, 26)))
		var mastery := int(g.clan_level) if g.get("clan_level") != null else 0
		cl.add_child(UI.label(str(clan.name).to_upper() + ("  ·  M%d" % mastery if mastery > 1 else ""), 18, col, true))
		v.add_child(cl)
	var did := UI.label(GhostLook.record(int(g.get("wins", 0)), int(g.get("losses", 0))), 18, GhostLook.TINT, true)
	did.position = Vector2(20, side + UI.low(44, 34))
	did.label_settings.outline_size = 6
	did.label_settings.outline_color = Color(0.01, 0.03, 0.06, 0.9)
	p.add_child(did)
	if g.get("title") is String and str(g.title) != "" and UI.cut() < 100.0:
		var ti := UI.label(str(g.title), 18, UI.MUTED)
		ti.position = Vector2(20, side + 72)
		p.add_child(ti)
	var go := UI.button("FIGHT", func(): _fight_ghost(g, p), Vector2(352, 56), UI.RED)
	go.position = Vector2(16, tall - 72)
	p.add_child(go)
	p.mouse_entered.connect(func():
		if not _picked:
			_rival_is(g)
			Sfx.play("hover", 0.8, -4.0)
			p.create_tween().tween_property(p, "scale", Vector2.ONE * 1.03, 0.14).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
	p.mouse_exited.connect(func():
		if not _picked:
			if _peek == g:
				_rival_is({})
			p.create_tween().tween_property(p, "scale", Vector2.ONE, 0.14))
	return p


## Puts a ghost in the rival's frame ({}: back to searching).
func _rival_is(g: Dictionary) -> void:
	_peek = g
	if g.is_empty():
		GhostLook.off(_scan)
		_scan_name.text = "???"
		_scan_name.label_settings.font_color = UI.RED
		return
	_scan.texture = UI.avatar(g.get("avatar_url"))
	_scan.modulate = Color.WHITE
	var m := GhostLook.on(_scan, 0.0)
	_scan.create_tween().tween_property(m, "shader_parameter/here", 1.0, 0.35)
	_scan_name.text = GhostLook.name_of(str(g.get("username", "?")).left(14))
	_scan_name.label_settings.font_color = GhostLook.TINT


func _fight_ghost(g: Dictionary, plate: Control) -> void:
	if _picked:
		return
	if _peek != g:
		_rival_is(g)
	_picked = true
	_row.modulate.a = 0.0   # (its room kept: nothing jumps)
	for b in _row.get_children():
		b.disabled = true
	Sfx.play("ghost", 0.8)
	Sfx.play("slam", 0.85, -4.0)
	Game.buzz(30)
	_status.text = "%s ANSWERS…" % GhostLook.name_of(str(g.get("username", "?")).left(14))
	_status.label_settings.font_color = GhostLook.TINT
	for c in _tray.get_children():   # (the others sink away)
		if c != plate:
			c.create_tween().tween_property(c, "modulate:a", 0.0, 0.3)
	for b in plate.find_children("*", "Button", true, false):
		b.disabled = true
	var t := plate.create_tween()
	t.tween_property(plate, "scale", Vector2.ONE * 1.12, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(plate, "scale", Vector2.ONE * 1.05, 0.2)
	var hit := _stage.create_tween()
	hit.tween_property(_stage, "scale", Vector2.ONE * UI.low(0.92, 0.82), 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	hit.tween_property(_stage, "scale", Vector2.ONE * UI.low(0.84, 0.76), 0.25)
	await get_tree().create_timer(0.75).timeout
	if is_inside_tree():   # (somebody real may have turned up meanwhile: that match is on already)
		Net.send("mp:ghost", {"id": str(g.id)})


## The ghost's gone (its owner's deck changed, the connection dropped): back to searching, others will turn up.
func _ghost_gone(message: String) -> void:
	_picked = false
	_row.modulate.a = 1.0
	for b in _row.get_children():
		b.disabled = false
	_rival_is({})
	_tray.queue_free()
	_tray = null
	_hint.visible = true
	_clock.visible = true
	_status.label_settings.font_color = UI.BLUE
	_panel.custom_minimum_size = Vector2(800, 380)
	_panel.reset_size()
	_panel.position.y = UI.low(640, 468)
	_stage.scale = Vector2.ONE
	_sent = false   # (in the queue again)
	_queued = false
	UI.toast(self, message, UI.RED)


func on_online_error(message: String) -> void:
	if _picked:
		_ghost_gone(message)
		return
	_queued = false
	_status.text = "CAN'T JOIN"
	_status.label_settings.font_color = UI.RED
	UI.dialog(self, "CAN'T JOIN THE QUEUE", message, [["BACK", func(): Game.go("fight_mode")]], UI.RED)


func _cancel() -> void:
	Net.send("mp:cancel")
	Game.go("fight_mode")


func _play_cpu() -> void:
	Net.send("mp:cancel")
	_queued = false
	_cpu.visible = false
	_status.text = "STARTING A CPU MATCH…"
	var why := await Game.request_cpu_match(false)
	if why != "":
		on_online_error(why)
