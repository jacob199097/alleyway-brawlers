extends Control
## PLAY OF THE MATCH: its biggest turn, whoever's it was (every player sees the same one), as a page of a comic. Before the results (screens/post_match.gd), its biggest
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

## Adds an event to the turn so far. log: {turn, active, now, sides {side: {hits, damage, kos}}, best {side: its best turn}},
## kept by the duel. seen: what the duel knows that the event doesn't say: {foe, from, target (cards), played ({card, side}:
## the card last played)}. Only what every player's game sees counts, in the order it's seen: they all pick the same turn.
static func note(log: Dictionary, ev: Dictionary, seen: Dictionary) -> void:
	var side := str(ev.get("side", ""))
	match str(ev.get("type", "")):
		"turn":
			log.merge({"turn": int(ev.get("turn", 0)), "active": side, "now": {}, "sides": {}}, true)
		"attack":
			log.now = {}
		"clash":
			log.now = {}
			if str(seen.get("foe", side)) != side and not seen.get("from", {}).is_empty():
				log.now = {"card": seen.from, "target": seen.get("target", {}), "foe": seen.foe, "damage": 0, "ko": false}
				log.by = side
				_of(log, side).hits.append(log.now)
		"damage", "ko":
			if ev.get("card", {}).get("token", false):
				return
			var ko: bool = ev.type == "ko"
			var hit: Dictionary = log.get("now", {})
			var by := str(log.get("by", ""))
			if hit.is_empty():   # (no blow behind it: what the player whose turn it is last played did it)
				var last: Dictionary = seen.get("played", {})
				by = str(last.get("side", ""))
				if by == "" or by != str(log.get("active", "")) or _team(by, side):
					return
				hit = {"card": last.get("card", {}), "target": ev.get("card", {}), "foe": side, "damage": 0, "ko": false, "effect": true}
				_of(log, by).hits.append(hit)
			elif _team(by, side):
				return
			var sum: Dictionary = _of(log, by)
			if ko:
				hit.ko = true
				hit.target = ev.card
				sum.kos += 1
			else:
				hit.damage += int(ev.amount)
				sum.damage += int(ev.amount)
				hit.left = int(ev.get("morale", 0))
				hit.last = int(ev.get("morale", 1)) <= 0
			var worth := int(sum.damage) + KO_WORTH * int(sum.kos) + (1500 if hit.get("last", false) else 0)
			if worth >= LEAST and worth > int(log.get("best", {}).get(by, {}).get("worth", 0)):
				if not log.has("best"):
					log.best = {}
				log.best[by] = {"side": by, "turn": int(log.get("turn", 0)), "worth": worth, "damage": sum.damage, "kos": sum.kos, "hits": sum.hits.duplicate(true), "last": hit.get("last", false)}


static func _of(log: Dictionary, side: String) -> Dictionary:
	if not log.has("sides"):
		log.sides = {}
	if not log.sides.has(side):
		log.sides[side] = {"hits": [], "damage": 0, "kos": 0}
	return log.sides[side]


static func _team(a: String, b: String) -> bool:
	return a == b or (a in ["player", "ally"] and b in ["player", "ally"])


## The match's best turn: the one worth most; as much, the one that ended it, then the later one. only: whose may be
## picked ([]: anyone's).
static func best(log: Dictionary, only: Array = []) -> Dictionary:
	var out := {}
	for side in log.get("best", {}):
		var p: Dictionary = log.best[side]
		if (only.is_empty() or side in only) and (out.is_empty() or _rank(p) > _rank(out)):
			out = p
	return out


static func _rank(p: Dictionary) -> int:
	return int(p.worth) * 1000 + (500 if p.last else 0) + mini(int(p.turn), 499)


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
	var by := _who(str(_play.get("side", "")))
	if str(by.get("name", "")) != "":   # (whose turn it was)
		var whose := Word.caption(sheet, "BY " + str(by.name), Vector2(190, 634), 20, by.color, INK if (by.color as Color).get_luminance() > 0.35 else Color.WHITE)
		whose.scale = Vector2.ONE * minf(1.0, 440.0 / whose.size.x)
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
	var v := CardView.new()
	var id := str(c.get("id", ""))   # (as its owner has it: its cover, its veteran's border, its animated version)
	var uid := int(c.get("uid", -1))
	v.covers = {id: CardView.cover_uids.get(uid, "")}
	v.vets = {id: CardView.vet_uids.get(uid, 0)}
	v.anims = {id: true} if CardView.anim_uids.get(uid, false) else {}
	v.setup(c, side, true)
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
	var b: Node2D = _card(goal, "opponent") if not goal.is_empty() else _plate(h, ltr)   # (a direct attack: the player themselves)
	var there := spot if b is CardView else spot + Vector2(130 * ltr, 22)
	if b is CardView:
		b.scale = Vector2.ONE * 2.3
	else:
		b.z_index = 2   # (in front of the burst: whose Morale it was, and how much is left, stays in sight)
	b.position = there + Vector2(560 * ltr, 0)
	b.rotation = 0.07 * ltr
	_scene.add_child(b)
	_scene.add_child(a)
	_scene.scale = Vector2.ONE
	_scene.rotation = 0.0
	var quick := 1.0 if last else 0.6
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(a, "position", ready, 0.3 * quick)
	t.tween_property(b, "position", there, 0.3 * quick)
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
	_star(spot if b is CardView else spot + Vector2(40 * ltr, 0), col, last)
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
		elif b is CardView:
			b.visible = false
		else:
			_smash(b, ltr, last, h.get("last", false))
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


## Who's on a side: {name, pic, color, full (their Morale, whole)}.
func _who(side: String) -> Dictionary:
	var w = _play.get("who", {}).get(side)
	return w if w is Dictionary else {"name": "", "pic": null, "color": UI.RED, "full": 6000.0}


const PLATE := Vector2(560, 290)

## What a direct attack hits: the player, as on their plate: their picture, their name and the Morale it takes.
## It's drawn to a picture of its own, in splinters that lie together until it's hit (_smash).
func _plate(h: Dictionary, ltr := 1.0) -> Node2D:
	var who := _who(str(h.get("foe", "")))
	var after := int(h.get("left", 0))
	var before := after + int(h.get("damage", 0))
	var view := SubViewport.new()
	view.size = Vector2i(PLATE)
	view.transparent_bg = true
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var back := Panel.new()
	back.size = PLATE
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color("17131f")
	sb.border_color = INK
	sb.set_border_width_all(10)
	back.add_theme_stylebox_override("panel", sb)
	view.add_child(back)
	var rim := Panel.new()
	rim.position = Vector2(10, 10)
	rim.size = PLATE - Vector2(20, 20)
	var rb := StyleBoxFlat.new()
	rb.draw_center = false
	rb.border_color = who.color
	rb.set_border_width_all(6)
	rim.add_theme_stylebox_override("panel", rb)
	view.add_child(rim)
	var x := 34.0
	if who.get("pic") is Texture2D:
		var frame := ColorRect.new()
		frame.color = who.color
		frame.position = Vector2(30, 32)
		frame.size = Vector2(136, 136)
		view.add_child(frame)
		var pic := UI.texture_rect(who.pic, Vector2(128, 128), true)
		pic.position = Vector2(34, 36)
		view.add_child(pic)
		x = 188.0
	var room := PLATE.x - x - 34.0
	var name_l := UI.label(str(who.name) if str(who.name) != "" else "RIVAL", 50, Color.WHITE, true)
	name_l.position = Vector2(x, 26)
	view.add_child(name_l)
	name_l.scale = Vector2.ONE * minf(1.0, room / maxf(1.0, name_l.get_minimum_size().x))
	var cap := UI.label("MORALE", 26, Color(0.68, 0.7, 0.84), true)
	cap.position = Vector2(x, 84)
	view.add_child(cap)
	var num := Label.new()
	num.text = str(before)
	num.add_theme_font_override("font", Word.LOUD)
	num.add_theme_font_size_override("font_size", 104)
	num.add_theme_color_override("font_color", Color.WHITE)
	num.add_theme_color_override("font_outline_color", INK)
	num.add_theme_constant_override("outline_size", 22)
	num.position = Vector2(x, 96)
	num.size = Vector2(room, 120)
	num.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	view.add_child(num)
	var track := ColorRect.new()
	track.color = Color(1, 1, 1, 0.12)
	track.position = Vector2(34, 226)
	track.size = Vector2(PLATE.x - 68, 28)
	view.add_child(track)
	var full := maxf(maxf(1.0, before), float(who.get("full", 6000.0)))
	var bar := ColorRect.new()
	bar.color = who.color
	bar.position = track.position
	bar.size = Vector2(track.size.x * before / full, track.size.y)
	view.add_child(bar)
	var n := Node2D.new()
	n.add_child(view)
	n.set_meta("fall", func(k: float):
		num.text = str(roundi(lerpf(before, after, k)))
		num.add_theme_color_override("font_color", Color("ff5a4a").lerp(Color.WHITE, 0.0 if after <= 0 else k * k * k))
		bar.size.x = track.size.x * lerpf(before, after, k) / full)
	# The splinters: rays from where it'll be hit out to its edges, each in two
	var hit := Vector2(PLATE.x * (0.5 - 0.22 * ltr), PLATE.y * 0.56)
	var rand := RandomNumberGenerator.new()
	rand.seed = 11
	var edge: Array[Vector2] = []
	for side in [[Vector2.ZERO, Vector2(PLATE.x, 0), 4], [Vector2(PLATE.x, 0), PLATE, 2], [PLATE, Vector2(0, PLATE.y), 4], [Vector2(0, PLATE.y), Vector2.ZERO, 2]]:
		for i in side[2]:
			edge.append((side[0] as Vector2).lerp(side[1], (i + (rand.randf_range(-0.22, 0.22) if i > 0 else 0.0)) / float(side[2])))
	var mids: Array[Vector2] = []
	for p in edge:
		mids.append(hit.lerp(p, rand.randf_range(0.38, 0.62)))
	var shards: Array[Polygon2D] = []
	for i in edge.size():
		var j := (i + 1) % edge.size()
		for shape in [[hit, mids[i], mids[j]], [mids[i], edge[i], edge[j], mids[j]]]:
			var s := Polygon2D.new()
			var mid := Vector2.ZERO
			for p in shape:
				mid += p / shape.size()
			var pts := PackedVector2Array()
			for p in shape:
				pts.append(p - mid)
			s.polygon = pts
			s.uv = PackedVector2Array(shape)
			s.texture = view.get_texture()
			s.position = mid - PLATE / 2.0
			s.set_meta("out", (mid - hit) / PLATE.x)
			n.add_child(s)
			shards.append(s)
	n.set_meta("shards", shards)
	return n


## The plate is hit: the Morale runs down, and it cracks; the blow that ends it all breaks it to pieces.
func _smash(b: Node2D, ltr: float, slow: bool, ends: bool) -> void:
	var fall: Callable = b.get_meta("fall")
	var t := b.create_tween()
	t.tween_method(fall, 0.0, 1.0, 0.55 if slow else 0.3).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var shards: Array = b.get_meta("shards")
	for s: Polygon2D in shards:
		var out: Vector2 = s.get_meta("out")
		var line := Line2D.new()   # (the crack round it)
		line.points = s.polygon
		line.closed = true
		line.width = 5.0 if ends else 3.5
		line.default_color = INK
		line.antialiased = true
		s.add_child(line)
		var move := s.create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		var far := (900.0 if ends else 15.0) * randf_range(0.7, 1.2)
		var secs := (2.6 if slow else 0.9) if ends else 0.5
		move.tween_property(s, "position", s.position + out * far + Vector2(ltr * far * (0.35 if ends else 0.0), 0.0), secs)
		move.tween_property(s, "rotation", randf_range(-1.0, 1.0) * (1.3 if ends else 0.025), secs)
	if not ends:
		var push := b.create_tween().set_parallel().set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		push.tween_property(b, "position", b.position + Vector2(24 * ltr, -14), 0.7)
		push.tween_property(b, "rotation", b.rotation + 0.10 * ltr, 0.7)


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
