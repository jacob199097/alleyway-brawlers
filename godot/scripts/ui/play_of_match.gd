extends Control
## PLAY OF THE MATCH: your biggest turn, as a page of a comic. Before the results (screens/post_match.gd), its biggest
## blow lands again in slow motion; SAVE PICTURE keeps the page. duel.gd picks the turn as the match goes (note).
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/play_of_match.gd")
const Panels := preload("res://scripts/ui/comic_panel.gd")
const Word := preload("res://scripts/ui/comic_word.gd")
const Bits := preload("res://scripts/duel/card_bits.gd")
const Entrance := preload("res://scripts/duel/clan_entrance.gd")
const Weight := preload("res://scripts/duel/weight_fx.gd")
const INK := Color(0.03, 0.025, 0.05)
const PAPER := Color("ece3cf")
const KO_WORTH := 800          # (as the MVP: a KO counts for this much Morale)
const LEAST := 800             # a turn has to be worth this to be a play at all
const SHOWN := 3               # how many of its blows are shown
const PAGE := Rect2(150, 48, 1620, 900)
const SCENE := Rect2(668, 72, 1080, 660)

signal closed

var _play := {}
var _stay := false             # opened from the results: it stays until it's closed
var _done := false
var _skip := false
var _scene: Node2D             # what's in the big panel, moved and zoomed as one
var _buttons: HBoxContainer
var _page: Node2D
var _hold := false


# ── Which turn (duel.gd _track) ──────────────────────────────────────────────

## Adds an event to the turn so far. log: {turn, hits, damage, kos, best}, kept by the duel. seen: what the duel knows
## that the event doesn't say: {from, target (cards), played (the card last played, by you), leader (a side's)}.
static func note(log: Dictionary, ev: Dictionary, turn: int, seen: Dictionary) -> void:
	if int(log.get("turn", -1)) != turn:
		log.merge({"turn": turn, "hits": [], "damage": 0, "kos": 0}, true)
	var mine: bool = ev.get("side") == "player"
	match str(ev.get("type", "")):
		"attack", "turn":
			log.now = {}
		"clash":
			log.now = {}
			if mine and str(ev.get("foe", "")) != "player" and not seen.get("from", {}).is_empty():
				log.now = {"card": seen.from, "target": seen.get("target", {}), "leader": seen.get("leader", {}), "damage": 0, "ko": false}
				log.hits.append(log.now)
		"damage", "ko":
			if mine or ev.get("side") == "ally" or ev.get("card", {}).get("token", false):
				return
			var ko: bool = ev.type == "ko"
			var hit: Dictionary = log.get("now", {})
			if hit.is_empty():   # (no blow of yours behind it: what you last played did it, if it was your doing)
				if seen.get("played", {}).is_empty():
					return
				hit = {"card": seen.played, "target": ev.get("card", {}), "leader": seen.get("leader", {}), "damage": 0, "ko": false, "effect": true}
				log.hits.append(hit)
			if ko:
				hit.ko = true
				hit.target = ev.card
				log.kos += 1
			else:
				hit.damage += int(ev.amount)
				log.damage += int(ev.amount)
				hit.last = int(ev.get("morale", 1)) <= 0
			var worth := int(log.damage) + KO_WORTH * int(log.kos) + (1500 if hit.get("last", false) else 0)
			if worth >= LEAST and worth > int(log.get("best", {}).get("worth", 0)):
				log.best = {"turn": turn, "worth": worth, "damage": log.damage, "kos": log.kos, "hits": log.hits.duplicate(true), "last": hit.get("last", false)}


## The blow a play is about: the hardest.
static func star(play: Dictionary) -> Dictionary:
	var best := {}
	for h in play.get("hits", []):
		if best.is_empty() or _worth(h) >= _worth(best):
			best = h
	return best


static func _worth(h: Dictionary) -> int:
	return int(h.get("damage", 0)) + (KO_WORTH if h.get("ko", false) else 0) + (5000 if h.get("last", false) else 0)


# ── The page ─────────────────────────────────────────────────────────────────

## Plays it over a screen; awaitable (closed). stay: until it's closed, not just until it's been seen.
static func open(host: Node, play: Dictionary, arena := "", stay := false) -> Control:
	var me := Self.new()
	me._play = play
	me._stay = stay
	me.set_meta("arena", arena)
	me.size = Vector2(1920, 1080)
	me.z_index = 100
	host.add_child(me)
	return me


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	var night := ColorRect.new()
	night.color = Color("0b0a14")
	night.position = Vector2(-400, -100)
	night.size = Vector2(2720, 1280)
	night.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(night)
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.15)
	_run()


func _run() -> void:
	var blow := star(_play)
	var c: Dictionary = blow.get("card", {})
	var col := CardDB.clan_color(str(c.get("clanColor", "")), UI.GOLD)
	_rays(col)
	_page = Node2D.new()
	_page.position = PAGE.get_center()
	add_child(_page)
	var sheet := Node2D.new()   # (the page turns about its middle; what's on it is placed as on the screen)
	sheet.position = -PAGE.get_center()
	_page.add_child(sheet)
	_paper(sheet)
	_page.rotation = 0.05
	_page.scale = Vector2.ONE * 0.8
	var t := create_tween().set_parallel()
	t.tween_property(_page, "rotation", -0.008, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(_page, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.play("whoosh", 0.9, -3.0)
	Word.slap(sheet, "PLAY OF THE MATCH", Vector2(410, 134), 470.0, Color("ffd84a"), Color("c4122f"), 90, -0.035)
	# Who it was
	var pic: Dictionary = Entrance.picture(c)
	var side := PackedVector2Array([Vector2(172, 206), Vector2(642, 190), Vector2(626, 730), Vector2(172, 746)])
	if not pic.is_empty():
		var who: Node2D = Panels.make(side, pic, 0.5, 0.35)
		sheet.add_child(who)
		who.enter()
	var tag := Word.caption(sheet, str(c.get("name", "?")).to_upper(), Vector2(190, 676), 26, Color("ffd84a"))
	if tag.size.x > 440.0:
		tag.scale = Vector2.ONE * 440.0 / tag.size.x
	await _wait(0.4)
	# The blows, in the big panel
	await _scene_of(sheet, col)
	# What it came to
	await _sum(sheet, col)
	_done = true
	_foot()
	if not _stay:
		await _wait(2.4)
		if not _hold and is_inside_tree():
			close()


## Waits, unless it's been skipped.
func _wait(secs: float) -> void:
	var left := secs
	while left > 0.0 and not _skip and is_inside_tree():
		await get_tree().process_frame
		left -= get_process_delta_time()


func _input(e: InputEvent) -> void:
	var press: bool = (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or (e is InputEventKey and e.pressed and not e.echo and e.keycode in [KEY_SPACE, KEY_ENTER, KEY_ESCAPE])
	if not press:
		return
	if e is InputEventMouseButton and _buttons and _buttons.get_global_rect().has_point(get_global_mouse_position()):
		return
	accept_event()
	if not _done:
		_skip = true
	elif e is InputEventKey or not _stay:
		close()


func close() -> void:
	if is_queued_for_deletion():
		return
	set_process_input(false)
	var t := create_tween()
	t.tween_property(self, "modulate:a", 0.0, 0.18)
	t.tween_callback(func():
		closed.emit()
		queue_free())


func _rays(col: Color) -> void:
	var n := Node2D.new()
	n.position = Vector2(960, 560)
	n.draw.connect(func():
		for i in 26:
			var a := TAU * i / 26.0
			if i % 2 == 0:
				n.draw_colored_polygon(PackedVector2Array([Vector2.ZERO, Vector2.from_angle(a) * 1600.0, Vector2.from_angle(a + TAU / 26.0) * 1600.0]), Color(col.darkened(0.55), 0.55)))
	add_child(n)
	n.create_tween().tween_property(n, "rotation", 0.35, 14.0)


func _paper(sheet: Node2D) -> void:
	var r := PAGE
	var pts := PackedVector2Array([r.position, Vector2(r.end.x, r.position.y + 6), r.end, Vector2(r.position.x + 5, r.end.y - 4)])
	for layer in [[Vector2(18, 22), Color(0, 0, 0, 0.55)], [Vector2.ZERO, PAPER]]:
		var p := Polygon2D.new()
		p.polygon = pts
		p.position = layer[0]
		p.color = layer[1]
		sheet.add_child(p)
	var foot := UI.label("ALLEYWAY BRAWLERS  ·  ALLEYWAYBRAWLERS.COM", 17, Color(INK, 0.55), true)
	foot.position = Vector2(r.position.x + 24, r.end.y - 34)
	sheet.add_child(foot)
	var turn := UI.label("TURN %d" % int(_play.get("turn", 0)), 17, Color(INK, 0.55), true)
	turn.position = Vector2(r.end.x - 110, r.end.y - 34)
	sheet.add_child(turn)


# ── The blows ────────────────────────────────────────────────────────────────

func _scene_of(sheet: Node2D, col: Color) -> void:
	var r := SCENE
	var shape := PackedVector2Array([r.position + Vector2(0, 12), Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x - 18, r.end.y - 6)])
	var window := Polygon2D.new()   # (everything in it is cut to its shape)
	window.polygon = shape
	window.color = Color("14121f")
	window.clip_children = CanvasItem.CLIP_CHILDREN_AND_DRAW
	sheet.add_child(window)
	var edge := Line2D.new()
	edge.points = shape
	edge.closed = true
	edge.width = 7.0
	edge.default_color = INK
	edge.joint_mode = Line2D.LINE_JOINT_SHARP
	edge.antialiased = true
	sheet.add_child(edge)
	_scene = Node2D.new()
	_scene.position = r.get_center()
	window.add_child(_scene)
	var arena: Dictionary = preload("res://scripts/ui/arena_roulette.gd").find(str(get_meta("arena", "")))
	var tex := UI.tex(str(arena.get("image", "arena_1v1.jpg")))
	if tex:
		var back := UI.texture_rect(tex, r.size * 1.35, true)
		back.position = -back.size / 2.0
		back.modulate = Color(0.55, 0.52, 0.66)
		_scene.add_child(back)
	var rush := Node2D.new()   # (lines of speed streaming past)
	var st := {"t": 0.0}
	rush.draw.connect(func():
		for i in 34:
			var y := fposmod(i * 73.7, 900.0) - 450.0
			var x := fposmod(i * 311.0 - st.t * (900.0 + (i * 37) % 700), 2200.0) - 1100.0
			rush.draw_line(Vector2(x, y), Vector2(x + 220.0 + (i * 53) % 260, y - 60.0), Color(1, 1, 1, 0.10 + 0.05 * (i % 3)), 3.0 + i % 4))
	_scene.add_child(rush)
	var going := rush.create_tween()
	going.tween_method(func(x: float):
		st.t = x
		rush.queue_redraw(), 0.0, 9.0, 24.0)
	var hits: Array = _play.get("hits", []).duplicate()
	var best := star(_play)
	hits = hits.filter(func(h): return h != best and _worth(h) > 0)
	hits = hits.slice(maxi(0, hits.size() - (SHOWN - 1)))
	hits.append(best)   # (the hardest last, and slowly)
	for i in hits.size():
		if _skip and i < hits.size() - 1:
			continue
		await _blow(hits[i], i == hits.size() - 1, col, i)


func _card(c: Dictionary, side: String) -> CardView:
	var v := CardView.new().setup(c, side, true)
	v.set_process(false)   # (posed by hand here: no breathing, no arena light)
	return v


func _blow(h: Dictionary, last: bool, col: Color, n: int) -> void:
	var ltr := 1.0 if n % 2 == 0 or last else -1.0
	var from := Vector2(-760 * ltr, 210)
	var ready := Vector2(-370 * ltr, 90)
	var spot := Vector2(110 * ltr, 20)
	var a := _card(h.card, "player")
	a.scale = Vector2.ONE * 2.3
	a.position = from
	a.rotation = -0.2 * ltr
	a.z_index = 3
	var goal: Dictionary = h.get("target", {})
	if goal.is_empty():
		goal = h.get("leader", {})
	var b: Node2D = _card(goal, "opponent") if not goal.is_empty() else _plate()
	if b is CardView:
		b.scale = Vector2.ONE * 2.3
	b.position = spot + Vector2(500 * ltr, 0)
	b.rotation = 0.07 * ltr
	_scene.add_child(b)
	_scene.add_child(a)
	_scene.scale = Vector2.ONE
	_scene.rotation = 0.0
	var quick := 1.0 if last else 0.6
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(a, "position", ready, 0.3 * quick)
	t.tween_property(b, "position", spot, 0.3 * quick)
	await _wait(0.34 * quick)
	# Back, then in
	Sfx.play("riser", 1.0 if last else 1.4, -6.0)
	t = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	t.tween_property(a, "position", ready + Vector2(-90 * ltr, 34), 0.24 * quick)
	t.tween_property(a, "rotation", -0.36 * ltr, 0.24 * quick)
	await _wait(0.26 * quick)
	var at := spot + Vector2(-190 * ltr, 26)
	t = create_tween()
	t.tween_property(a, "position", ready.lerp(at, 0.62), 0.09).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(a, "rotation", 0.1 * ltr, 0.09)
	if last and not _skip:   # the last of the way, in slow motion, closing in on it
		Sfx.play("whoosh", 0.45)
		t.tween_property(a, "position", at, 0.85).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
		t.parallel().tween_property(a, "rotation", 0.24 * ltr, 0.85)
		t.parallel().tween_property(_scene, "scale", Vector2.ONE * 1.32, 0.85).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
		t.parallel().tween_property(_scene, "rotation", -0.035 * ltr, 0.85)
		await _wait(0.96)
	else:
		t.tween_property(a, "position", at, 0.05)
		await _wait(0.14)
	t.kill()
	a.position = at
	# It lands
	var hard := Weight.of(h.card)
	Sfx.play("hit", 0.7 if last else 1.1)
	Sfx.play("boom", 0.75 if last else 1.2, 0.0 if last else -6.0)
	Game.buzz(90 if last else 30, 1.0 if last else 0.5)
	_flash(0.55 if last else 0.25)
	_star(spot, col, last)
	var words: String = "KO!" if h.get("ko", false) else ["KRAKOOM!", "WHAM!", "THOOM!"][int(h.get("damage", 0)) % 3]
	if h.get("last", false):
		words = "KRAKOOM!"
	var slam := Word.slap(_scene, words, spot + Vector2(130 * ltr, -205), 500.0 if last else 380.0, Color("ffd84a"), Color("c4122f"), 170 if last else 120)
	slam.z_index = 6
	Weight.land(_scene, spot + Vector2(0, 120), Vector2(90, 30), hard, {"kind": "dust", "color": "#b8ab9a"})
	if h.get("ko", false) or h.get("last", false) or goal.is_empty():   # to pieces, hanging in the air
		if b is CardView and b._front.texture:
			var bits: Node2D = Bits.cut(b, 6, 8, 0.38)
			bits.z_index = 2
			bits.secs = 30.0
			bits.pace = 0.16 if last else 1.0
			for p in bits.bits:
				p.v = p.home * randf_range(3.0, 6.5) + Vector2(ltr * randf_range(200, 620), randf_range(-260, 120))
				p.spin = randf_range(-9.0, 9.0)
			bits.step = func(p: Dictionary, delta: float, _t: float) -> void:
				p.v.y += 620.0 * delta
				p.at += p.v * delta
				p.rot += p.spin * delta
				p.edge = Color(col.lightened(0.4), 0.55)
			if last:
				var air: Tween = bits.create_tween()
				air.tween_property(bits, "pace", 0.035, 1.6)   # (slower and slower: a picture by the end)
		else:
			b.visible = false
	else:
		var push := create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		push.tween_property(b, "position", spot + Vector2(70 * ltr, -26), 0.7)
		push.tween_property(b, "rotation", 0.34 * ltr, 0.7)
	if int(h.get("damage", 0)) > 0:
		var num := Word.slap(_scene, "-%d" % int(h.damage), spot + Vector2(150 * ltr, 205), 300.0, Color.WHITE, Color("c4122f"), 120, 0.06)
		num.z_index = 6
	_jolt(16.0 if last else 8.0)
	if last:
		create_tween().tween_property(_scene, "scale", Vector2.ONE * 1.12, 1.5).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		await _wait(1.15)
	else:
		await _wait(0.42)
		for x in _scene.get_children().slice(2):
			x.queue_free()


## What a direct attack hits when their leader isn't known: their Morale.
func _plate() -> Node2D:
	var n := Node2D.new()
	var l := Word.slap(n, "MORALE", Vector2.ZERO, 360.0, Color("ff5a5a"), INK, 130, 0.05)
	l.modulate.a = 1.0
	return n


func _flash(a: float) -> void:
	if Game.flash_level() <= 0.0:
		return
	var f := Polygon2D.new()   # (the panel's own shape: the page around it stays as it is)
	f.polygon = (_scene.get_parent() as Polygon2D).polygon
	f.color = Color(1, 1, 1, a * Game.flash_level())
	f.z_index = 8
	_scene.get_parent().add_child(f)
	var t := f.create_tween()
	t.tween_property(f, "color:a", 0.0, 0.3)
	t.tween_callback(f.queue_free)


## The burst a blow lands in.
func _star(at: Vector2, col: Color, big: bool) -> void:
	for layer in [[1.0, INK], [0.93, col.lightened(0.15)], [0.66, Color("fff4b8")]]:
		var pts := PackedVector2Array()
		seed(7)
		for i in 32:
			pts.append(Vector2.from_angle(TAU * i / 32.0) * (330.0 if big else 230.0) * layer[0] * (randf_range(0.85, 1.15) if i % 2 == 0 else 0.58))
		randomize()
		var p := Polygon2D.new()
		p.polygon = pts
		p.color = layer[1]
		p.position = at
		p.z_index = 1
		p.scale = Vector2.ONE * 0.2
		_scene.add_child(p)
		p.create_tween().tween_property(p, "scale", Vector2.ONE, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _jolt(power: float) -> void:
	power *= Game.flash_level()
	if power <= 0.0:
		return
	var home := SCENE.get_center()
	var t := create_tween()
	for i in 7:
		t.tween_property(_scene, "position", home + Vector2(randf_range(-1, 1), randf_range(-1, 1)) * power * (1.0 - i / 7.0), 0.035)
	t.tween_property(_scene, "position", home, 0.04)


# ── What it came to, and keeping it ──────────────────────────────────────────

func _sum(sheet: Node2D, col: Color) -> void:
	var parts: Array = []
	if int(_play.get("damage", 0)) > 0:
		parts.append(["%d" % int(_play.damage), "MORALE TAKEN"])
	if int(_play.get("kos", 0)) > 0:
		parts.append([str(int(_play.kos)), "KNOCKOUT" if int(_play.kos) == 1 else "KNOCKOUTS"])
	if _play.get("last", false):
		parts.append(["THE END", "THE BLOW THAT WON IT"])
	var wide := 1540.0 / maxf(1.0, parts.size())
	for i in parts.size():
		var x := 190.0 + wide * i
		var cell := PackedVector2Array([Vector2(x + 8, 766), Vector2(x + wide - 14, 758), Vector2(x + wide - 24, 896), Vector2(x - 6, 896)])
		var p := Polygon2D.new()   # (in front of whatever flew out of the panel above)
		p.z_index = 7
		p.polygon = cell
		p.color = [col.darkened(0.25), Color("c4122f"), INK][i % 3]
		sheet.add_child(p)
		var e := Line2D.new()
		e.points = cell
		e.closed = true
		e.width = 6.0
		e.default_color = INK
		e.antialiased = true
		e.z_index = 7
		sheet.add_child(e)
		Word.slap(sheet, parts[i][0], Vector2(x + wide / 2.0, 812), wide * 0.6, Color("ffd84a"), INK, 96, -0.03).z_index = 7
		var l := UI.label(parts[i][1], 24, Color.WHITE, true)
		l.z_index = 7
		l.size = Vector2(wide - 20, 30)
		l.position = Vector2(x, 860)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sheet.add_child(l)
		Sfx.play("slam", 1.2 + i * 0.12, -5.0)
		await _wait(0.2)


func _foot() -> void:
	_buttons = HBoxContainer.new()
	_buttons.add_theme_constant_override("separation", 20)
	add_child(_buttons)
	_buttons.add_child(UI.button("SAVE PICTURE", _save, Vector2(300, 64), UI.GOLD))
	_buttons.add_child(UI.button("CLOSE" if _stay else "THE RESULTS", close, Vector2(300, 64), UI.BLUE))
	_buttons.position = Vector2(960 - 310, 976)
	_buttons.mouse_entered.connect(func(): _hold = true)
	for b in _buttons.get_children():
		b.mouse_entered.connect(func(): _hold = true)   # (reaching for a button: it waits)


## The page as it stands, to the player's Pictures folder (or the game's own, where that can't be written).
func _save() -> void:
	_hold = true
	_buttons.visible = false
	_skip = true
	for i in 3:
		await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	_buttons.visible = true
	if img == null:
		return
	var k := Vector2(img.get_size()) / get_viewport_rect().size
	var on := get_viewport().get_canvas_transform() * get_global_transform()
	var r := on * PAGE.grow(30)
	img = img.get_region(Rect2i(Rect2(r.position * k, r.size * k)).intersection(Rect2i(Vector2i.ZERO, img.get_size())))
	var file := "Play of the Match %s.png" % Time.get_datetime_string_from_system().replace("T", " ").replace(":", "-")
	var pictures := OS.get_system_dir(OS.SYSTEM_DIR_PICTURES)
	var path := ""
	for dir in [pictures.path_join("AlleyWay Brawlers") if pictures != "" else "", ProjectSettings.globalize_path("user://pictures")]:
		if dir != "" and DirAccess.make_dir_recursive_absolute(dir) == OK and img.save_png(dir.path_join(file)) == OK:
			path = dir.path_join(file)
			break
	if path == "":
		UI.toast(self, "Couldn't save the picture.", UI.RED)
		return
	UI.toast(self, "Saved to your Pictures folder: AlleyWay Brawlers" if path.begins_with(pictures) and pictures != "" else "Saved to %s" % path, UI.GREEN)
	if not Game.mobile():
		OS.shell_show_in_file_manager(path)
