extends Screen
## First login: pick a starting clan. The server seeds the starter inventory and deck.
## The clans come from the server (GET /api/onboarding/clans: every clan with a starter deck), so
## a new Card Forge clan appears here by itself. Art: assets/<clan>_deck.png, else its leader.

## Art and words for clans that have them; others use their leader's art and a plain line.
const KNOWN := {
}
const Entrance := preload("res://scripts/duel/clan_entrance.gd")

var _selected := ""
var _tiles := {}
var _confirm: Button


func _low() -> bool:
	return true


func _ready() -> void:
	UI.background(self, "menu_background.jpg", 0.1)
	UI.title(self, "CHOOSE YOUR CLAN")
	var sub := UI.label("Their starter deck is yours. You can win every other clan's cards later.", 24, Color(0.82, 0.84, 0.94))
	sub.size = Vector2(1920, 30)
	sub.position = Vector2(0, UI.low(100, 80))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(sub)
	var r := await Api.request("GET", "/api/onboarding/clans")
	var clans: Array = r.data if r.ok and r.data is Array else []
	if not r.ok:
		couldnt_load(r)
		return
	if clans.is_empty():
		var msg := UI.label("No clans are ready yet. Try again later.", 26, UI.RED, true)
		msg.size = Vector2(1920, 40)
		msg.position = Vector2(0, UI.low(480, 380))
		msg.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		add_child(msg)
	# Centred rows (two once there are more than 4 clans); tiles get narrower the more there are
	var per_row := clans.size() if clans.size() <= 4 else ceili(clans.size() / 2.0)
	var two := clans.size() > 4
	var w := minf(600.0, 1820.0 / maxi(1, per_row) - 40.0)
	var gap := w + 40.0
	var h := UI.low(380, 314) if two else UI.low(780, 640)   # (the rows end at 950, above CONFIRM)
	for i in clans.size():
		var c := _clan_info(clans[i])
		var row := i / per_row
		var in_row := mini(per_row, clans.size() - row * per_row)   # (a shorter last row is centred too)
		var tile := Button.new()
		tile.toggle_mode = true
		tile.custom_minimum_size = Vector2(w, h)
		tile.position = Vector2(960 - in_row * gap / 2 + 20 + (i % per_row) * gap, UI.low(170, 118) + row * (h + UI.low(20, 12)))
		add_child(tile)
		# Its leader's picture, coming out of the dark beside the words (two rows) or over them (one row of tall tiles)
		var words_w := roundf(w * 0.52) if two else w - 48.0
		var under := 0.0 if two else roundf(h * 0.56)
		var art := _picture(c, Vector2(w - 6, h - 6), two)
		art.position = Vector2(3, 3)
		tile.add_child(art)
		var crest := UI.texture_rect(UI.clan_emblem(c.id), Vector2(64, 64))
		crest.position = Vector2(20, 18 + under)
		crest.mouse_filter = Control.MOUSE_FILTER_IGNORE
		tile.add_child(crest)
		var name := UI.label(c.label, 40, c.color, true)
		name.position = Vector2(94, 12 + under)
		name.size = Vector2(w - 110, 50)
		name.label_settings.outline_size = 6
		name.label_settings.outline_color = Color(0.02, 0.015, 0.05, 0.9)
		tile.add_child(name)
		var led := UI.label(c.led, 16, Color(1, 1, 1, 0.72), true)
		led.position = Vector2(95, 58 + under)
		led.size = Vector2(words_w - 80, 24)
		tile.add_child(led)
		# How it plays fills the space between that and the card count, smaller if it has to
		var top := UI.low(112, 98) + under
		var bottom := h - 42.0
		var blurb := UI.label(c.blurb, 21, Color(0.93, 0.93, 0.98))
		blurb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		blurb.size = Vector2(words_w - 24, bottom - top - 8)
		blurb.position = Vector2(24, top)
		blurb.clip_text = true
		tile.add_child(blurb)
		_fit(blurb, 21, 14)
		var count := UI.label(c.count, 16, Color(c.color.lightened(0.35), 0.9), true)
		count.size = Vector2(w - 40, 28)
		count.position = Vector2(24, bottom)
		count.clip_text = true
		tile.add_child(count)
		# In its clan's colour: edged on hover, glowing once chosen
		var col: Color = c.color
		tile.add_theme_stylebox_override("normal", UI.box(Color(0.04, 0.04, 0.1, 0.82), Color(col, 0.35), 2, 14))
		tile.add_theme_stylebox_override("hover", UI._glow(UI.box(Color(col.darkened(0.8), 0.88), col, 3, 14), col, 0.9))
		tile.add_theme_stylebox_override("pressed", UI._glow(UI.box(Color(col.darkened(0.7), 0.92), col, 4, 14), col, 1.6))
		tile.add_theme_stylebox_override("hover_pressed", tile.get_theme_stylebox("pressed"))
		UI.juice(tile)
		tile.pressed.connect(_select.bind(c.id))
		tile.set_meta("label", c.label)
		_tiles[c.id] = tile
	# The tiles are dealt in, one after another
	var order: Array = _tiles.values()
	for i in order.size():
		var t: Button = order[i]
		var to := t.position
		t.position.y += 70.0
		t.modulate.a = 0.0
		var at := 0.08 + i * 0.07
		var deal := t.create_tween().set_parallel()
		deal.tween_property(t, "position:y", to.y, 0.45).set_delay(at).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		deal.tween_property(t, "modulate:a", 1.0, 0.25).set_delay(at)
		deal.tween_callback(Sfx.play.bind("set", 1.0 + i * 0.06, -12.0)).set_delay(at)
	_confirm = UI.button("PICK A CLAN", _do_confirm, Vector2(460, 70), UI.GREEN)
	_confirm.position = Vector2(730, UI.low(975, 780))
	_confirm.disabled = true
	add_child(_confirm)
	# (what a clan plays like, in full: its plan, its keywords, its leaders; the picked one's first)
	var about := UI.button("HOW THEY PLAY", func(): load("res://scripts/ui/how_to_play.gd").open(self, "THE CLANS", _selected), Vector2(260, 54), UI.PURPLE)
	about.position = Vector2(1214, UI.low(983, 788))
	add_child(about)


## Label, colour, art and blurb for one clan from the server's list.
func _clan_info(c: Dictionary) -> Dictionary:
	var id := str(c.get("id", ""))
	var known: Dictionary = KNOWN.get(id, {})
	var image: Texture2D = UI.tex("%s_deck.png" % id)
	if image == null and known.has("image"):
		image = UI.tex(known.image)
	if image == null and str(c.get("leader", "")) != "":
		image = CardDB.art(str(c.leader))
	if image == null:
		image = CardDB.back(str(c.get("tag", "")))
	var blurb := str(c.blurb) if str(c.get("blurb", "")) != "" else str(known.get("blurb", ""))
	var leader := CardDB.get_card(str(c.get("leader", "")))
	return {"id": id, "label": str(c.get("name", id)).to_upper(), "color": CardDB.clan_color(str(c.get("color", "#b388ff"))),
		"image": image, "blurb": blurb, "led": "LED BY %s" % str(leader.name).to_upper() if not leader.is_empty() else "",
		"picture": Entrance.picture(leader) if not leader.is_empty() else {}, "count": "%d CARDS  ·  40-CARD STARTER DECK" % int(c.get("cards", 0))}


## A clan's leader, filling its tile: the painting on the right (beside) or along the top, its other side lost in the clan's own dark.
## It drifts a little, and comes nearer while the mouse is on the tile.
func _picture(c: Dictionary, size: Vector2, beside: bool) -> Control:
	var art := Control.new()
	art.size = size
	art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var pic: Dictionary = c.picture
	var tex: Texture2D = pic.get("tex", c.image)
	var window: Rect2 = pic.get("window", Rect2(Vector2.ZERO, tex.get_size()))
	var face: Array = pic.get("face", [])
	var at := Vector2(float(face[0]), float(face[1])) if face.size() == 3 else Vector2(0.5, 0.35)
	var area := Rect2(size.x * 0.30, 0, size.x * 0.70, size.y) if beside else Rect2(0, 0, size.x, size.y * 0.66)
	var dark: Color = c.color.darkened(0.88)
	dark.a = 0.94
	var cut := UI.Plate.cut_for(14.0, size + Vector2(6, 6)) - 1.5
	var near := {"k": 1.0, "drift": 0.0}
	var paint := func():
		# The tile's own shape (two cut corners), in strips along the way the picture fades
		var full := PackedVector2Array([Vector2(cut, 0), Vector2(size.x, 0), Vector2(size.x, size.y - cut), Vector2(size.x - cut, size.y), Vector2(0, size.y), Vector2(0, cut)])
		art.draw_colored_polygon(full, dark)
		var k: float = maxf(area.size.x / window.size.x, area.size.y / window.size.y) * near.k   # (screen px for each of the painting's)
		var part := area.size / k
		var from := Vector2(at.x * window.size.x - part.x * 0.56, at.y * window.size.y - part.y * 0.42 + sin(near.drift) * 5.0)
		from = window.position + from.clamp(Vector2.ZERO, window.size - part)
		var stops := [0.0, 0.12, 0.28, 0.46, 0.62, 0.8, 1.0] if beside else [0.0, 0.3, 0.5, 0.65, 0.8, 0.9, 1.0]
		for i in stops.size() - 1:
			var strip := PackedVector2Array()
			var uvs := PackedVector2Array()
			var tones := PackedColorArray()
			var a: float = stops[i]
			var b: float = stops[i + 1]
			var box := Rect2(area.position.x + area.size.x * a, 0, area.size.x * (b - a), area.size.y) if beside else Rect2(0, area.size.y * a, area.size.x, area.size.y * (b - a))
			for shape in Geometry2D.intersect_polygons(full, PackedVector2Array([box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y)])):
				for p in shape:
					strip.append(p)
					uvs.append((from + (p - area.position) / k) / tex.get_size())
					var t: float = (p.x - area.position.x) / area.size.x if beside else 1.0 - p.y / area.size.y
					tones.append(Color(1, 1, 1, smoothstep(0.02, 0.5, t)))
				art.draw_polygon(strip, tones, uvs, tex)
				break
	art.draw.connect(paint)
	var near_to := func(v: float):
		near.k = v
		art.queue_redraw()
	art.tree_entered.connect(func():
		var tile: Control = art.get_parent()
		var go := func(to: float):
			var t := art.create_tween()
			t.tween_method(near_to, near.k, to, 0.35).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tile.mouse_entered.connect(go.bind(1.07))
		tile.mouse_exited.connect(func(): go.call(1.05 if tile.button_pressed else 1.0))
		var drift := art.create_tween().set_loops()
		drift.tween_method(func(v: float):
			near.drift = v
			art.queue_redraw(), 0.0, TAU, 11.0), CONNECT_ONE_SHOT)
	return art


## Shrinks a wrapped label's font (from `size`, down to `smallest`) until its text fits its height.
## (UI.label sizes its text with LabelSettings, which wins over a theme override)
func _fit(l: Label, size: int, smallest: int) -> void:
	l.label_settings.font_size = size
	while size > smallest and l.get_visible_line_count() < l.get_line_count():
		size -= 1
		l.label_settings.font_size = size


func _select(id: String) -> void:
	_selected = id
	Sfx.play("promote", 1.2, -6.0)
	for k in _tiles:
		var t: Button = _tiles[k]
		t.set_pressed_no_signal(k == id)
		# The others step back; the chosen one pops
		t.create_tween().tween_property(t, "modulate", Color.WHITE if k == id else Color(0.55, 0.55, 0.62), 0.25)
		if k == id:
			var pop := t.create_tween()
			pop.tween_property(t, "scale", Vector2.ONE * 1.06, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			pop.tween_property(t, "scale", Vector2.ONE * 1.03, 0.2)
			_confirm.text = "JOIN  ·  %s" % t.get_meta("label")
	_confirm.disabled = false


func _do_confirm() -> void:
	_confirm.disabled = true
	_confirm.text = "SAVING…"
	var r := await Api.request("POST", "/api/onboarding/start-clan", {"clan": _selected})
	if not r.ok:
		_confirm.disabled = false
		_confirm.text = "JOIN  ·  %s" % _tiles[_selected].get_meta("label")
		UI.toast(self, r.error, UI.RED)
		return
	Game.player.chosen_clan = _selected
	await _pick_avatar()
	Game.go("main_menu")


signal _avatar_done


## A new player picks their profile picture: any of the free ones (each clan's leader and starter
## characters), their own clan's first. SKIP keeps the default; it can be changed any time on the
## Achievements screen, where more unlock (levels, achievements, clan mastery).
func _pick_avatar() -> void:
	var r := await Api.request("GET", "/api/achievements")
	var keys: Array = []
	if r.ok and r.data is Dictionary and r.data.get("cosmetics") is Dictionary:
		keys = r.data.cosmetics.get("avatars", [])
	if keys.is_empty() or not is_inside_tree():
		return
	var mine: Array = []
	var rest: Array = []
	var seen := {}
	for k in keys:   # (each picture once)
		var src := UI.avatar_source(k)
		if seen.has(src):
			continue
		seen[src] = true
		var c := CardDB.get_card(src)
		(mine if str(c.get("clan", "")) == _selected or str(c.get("clanTag", "")) == _selected else rest).append(k)
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.8)
	veil.size = UI.frame()
	add_child(veil)
	var p := UI.glass(UI.panel(UI.STEEL, Color(0.04, 0.04, 0.1, 0.96)), Color(0.02, 0.02, 0.06, 0.6))
	p.position = Vector2(230, UI.low(90, 14))
	p.custom_minimum_size = Vector2(1460, 0)
	add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	p.add_child(col)
	var title := UI.panel_title("PICK YOUR PROFILE PICTURE", 44, UI.BLUE, 620.0)
	col.add_child(title)
	var sub := UI.label("Other players see it next to your name. More unlock as you play (levels, achievements, clan mastery): change it any time on the Achievements screen.", 20, UI.MUTED)
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD
	sub.custom_minimum_size = Vector2(1400, 0)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(sub)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1420, UI.low(640, 500))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	col.add_child(scroll)
	var grid := HFlowContainer.new()
	grid.custom_minimum_size = Vector2(1400, 0)
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 14)
	scroll.add_child(grid)
	var busy := [false]
	for k in mine + rest:
		var key: String = str(k)
		var frame := PanelContainer.new()
		frame.add_theme_stylebox_override("panel", UI.box(Color(0, 0, 0, 0.5), Color(1, 1, 1, 0.25), 2, 10))
		frame.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		var pic := UI.texture_rect(UI.avatar(key), Vector2(150, 150), true)
		pic.mouse_filter = Control.MOUSE_FILTER_IGNORE
		frame.add_child(pic)
		frame.mouse_entered.connect(func(): frame.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0, 0, 0, 0.5), UI.HOVER, 3, 10), UI.BLUE, 0.6)))
		frame.mouse_exited.connect(func(): frame.add_theme_stylebox_override("panel", UI.box(Color(0, 0, 0, 0.5), Color(1, 1, 1, 0.25), 2, 10)))
		frame.gui_input.connect(func(e: InputEvent):
			if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and not busy[0]:
				busy[0] = true
				Sfx.play("click")
				var put := await Api.request("PATCH", "/api/profile/me", {"avatarUrl": key})
				if put.ok:
					Game.player.avatar_url = key
				_avatar_done.emit())
		grid.add_child(frame)
	var skip_box := CenterContainer.new()
	skip_box.add_child(UI.button("SKIP FOR NOW", func(): _avatar_done.emit(), Vector2(300, 56)))
	col.add_child(skip_box)
	UI.pop_open(p, veil)   # (the same open and close as every panel)
	await _avatar_done
	UI.pop_close(veil)
	UI.pop_close(p, p)
