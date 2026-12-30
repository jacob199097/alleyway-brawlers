extends RefCounted
## A Legendary's arrival (duel.gd _legendary_entrance): its card flies up and becomes a panel of a comic page, inked
## and then coloured, that something of its clan's happens to (data/entrances.json); then the panel bursts open
## and the card comes out of it. d is the duel screen. (No class_name: a patch can't add one. Use preload.)

const Panels := preload("res://scripts/ui/comic_panel.gd")
const Word := preload("res://scripts/ui/comic_word.gd")
const Bits := preload("res://scripts/duel/card_bits.gd")
const KoFx := preload("res://scripts/duel/ko_fx.gd")
const Weight := preload("res://scripts/duel/weight_fx.gd")
const DATA := "res://data/entrances.json"
const CARD_ART := Rect2(0.062, 0.127, 0.876, 0.432)   # (the picture in a card: as cutscene.gd)
const INK := Color(0.03, 0.025, 0.05)
const FACE_AT := {"void": 0.34}   # (across the panel; the middle for the others: a dark star needs the room)

static var _clans := {}
static var _faces := {}


static func of(clan: String) -> Dictionary:
	if _clans.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_clans = j.get("clans", {}) if j is Dictionary else {}
	return _clans.get(clan, {"kind": "brawl", "word": "KRAKK!", "sounds": []})


## A card's picture, framed on its face where that's known (data/comic.json).
static func picture(c: Dictionary) -> Dictionary:
	var tex: Texture2D = CardDB.art_for(c)
	if tex == null:
		return {}
	if _faces.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/comic.json"))
		_faces = j.get("faces", {}) if j is Dictionary else {"": []}
	var s := tex.get_size()
	return {"tex": tex, "window": Rect2(CARD_ART.position * s, CARD_ART.size * s), "face": _faces.get(str(c.get("id", "")), [])}


## Ends with the card at mid = (1080, the middle), 2.5 times its size, out of its panel.
static func play(d: Node, v: Node2D, c: Dictionary, title: String, col: Color) -> void:
	var mid := Vector2(1080, d.DIVIDER_Y)
	var how := of(d._clan_key(c))
	var kind := str(how.get("kind", "brawl"))
	var pic := picture(c)
	var quiet: bool = Game.photosafe()
	d._dim(0.84, 0.25)
	Sfx.play("whoosh", 0.8)
	await UI.ended(v.move_to(mid, 2.2, 0.0, 0.24, Tween.TRANS_QUAD, Tween.EASE_IN))
	if pic.is_empty():
		return
	v.modulate.a = 0.0
	# The panel, over a burst in the clan's colours
	var stage := Node2D.new()
	stage.z_index = 445
	d.cards_layer.add_child(stage)
	var burst := _burst(stage, mid, col)
	var pts := PackedVector2Array([mid + Vector2(-450, -262), mid + Vector2(470, -300), mid + Vector2(436, 268), mid + Vector2(-476, 292)])
	var backing := Polygon2D.new()   # (the page's paper round it, and its shadow)
	backing.polygon = _grown(pts, 17.0)
	backing.color = Color("ece3cf")
	var under := Polygon2D.new()
	under.polygon = backing.polygon
	under.color = Color(0, 0, 0, 0.55)
	under.position = Vector2(16, 20)
	stage.add_child(under)
	stage.add_child(backing)
	var panel: Node2D = Panels.make(pts, pic, float(FACE_AT.get(kind, 0.5)), 0.75)
	stage.add_child(panel)
	panel.enter()
	Sfx.play("slam", 1.1, -2.0)
	d.shake(9.0)
	_thump(stage, mid)
	var name_box := Word.caption(stage, title, Vector2.ZERO, 34, Color("ffd84a"))
	name_box.position = Vector2(mid.x - name_box.size.x / 2.0, pts[2].y - 14.0)
	name_box.scale = Vector2(0.0, 1.0)
	name_box.pivot_offset = name_box.size / 2.0
	name_box.z_index = 3
	name_box.create_tween().tween_property(name_box, "scale:x", 1.0, 0.16).set_delay(0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	await d._wait(0.42)
	# What its clan does to it
	for s in how.get("sounds", []):
		Sfx.play(str(s[0]), float(s[1]), float(s[2]))
	if not quiet:
		panel.rush()
	# (lettered over the panel's top edge, on the side its face isn't: never on the face)
	var face: Rect2 = panel.face
	var aside := -1.0 if face.size.x <= 0.0 or face.get_center().x >= mid.x - 30.0 else 1.0
	var word := Word.slap(stage, str(how.get("word", "KRAKK!")), mid + Vector2(aside * 200.0, -290.0 - (10.0 if aside > 0.0 else 0.0)), 500.0,
		col.lightened(0.45), col.darkened(0.45), 128)
	_off_the_face(word, face, pts[0].x - 40.0, pts[1].x + 40.0)
	d.shake(7.0)
	await _doing(d, stage, panel, kind, mid, pts, col)
	# It bursts open
	var totem: Node2D = d._totem_behind(c)
	var bits: Node2D = Bits.shatter(d.cards_layer, pts, panel.uv(), pic.tex, 6, 4, 446)
	bits.position = mid
	bits.secs = 0.85
	bits.shade = 0.0
	for b in bits.bits:
		var out: Vector2 = b.home / 300.0
		b.v = out * randf_range(700.0, 1350.0) + Vector2(randf_range(-120, 120), randf_range(-260, 60))
		b.spin = randf_range(-6.0, 6.0)
	bits.step = func(b: Dictionary, delta: float, t: float) -> void:
		b.v.y += 1500.0 * delta
		b.at += b.v * delta
		b.rot += b.spin * delta
		b.k = 1.0 + t * 0.9          # (toward you)
		b.tint = Color(1.0, 1.0, 1.0, clampf(2.2 - t * 2.8, 0.0, 1.0))
		b.edge = Color(0.03, 0.025, 0.05, b.tint.a)
	for n in stage.get_children():   # (the page and all that was happening on it)
		if not n in [burst, word, name_box]:
			n.queue_free()
	burst.create_tween().tween_property(burst, "modulate:a", 0.0, 0.5)
	for n in [word, name_box]:
		var t: Tween = n.create_tween().set_parallel()
		t.tween_property(n, "scale", Vector2.ONE * 1.5, 0.22).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		t.tween_property(n, "modulate:a", 0.0, 0.22)
	v.position = mid
	v.modulate.a = 1.0
	v.scale = Vector2.ONE * 1.4
	v.z_index = 447
	v.create_tween().tween_property(v, "scale", Vector2.ONE * 2.5, 0.26).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	v.kick(Vector2(1, -0.4), 34.0)
	d._shockwave(mid, 1.1)
	d._impact_frame(0.05)
	d.shake(24.0)
	d._post_pulse("aberration", 13.0, 0.45)
	d._burst(mid, col.lightened(0.4), 60, 900.0, 1.0, 100.0)
	d._ring(mid, Color.WHITE, 3.0)
	d._splash_name(str(c.get("name", "")), col, mid.y + 292.0)
	Sfx.play("glass_smash", 0.7)
	Sfx.play("legendary")
	if totem:
		totem.knock(0.5)
	await d._wait(0.72)
	if totem:
		totem.leave()
	stage.queue_free()


## The lettering moved clear of a face: up, as far as the screen goes, then out to the side.
static func _off_the_face(word: Label, face: Rect2, left: float, right: float) -> void:
	if face.size.x <= 0.0:
		return
	var keep := face.grow(12.0)
	var half := word.size / 2.0
	var turned := Vector2(half.x * cos(word.rotation) + half.y * absf(sin(word.rotation)), half.y * 0.72 + half.x * absf(sin(word.rotation)))
	var at := word.position + half
	if not Rect2(at - turned, turned * 2.0).intersects(keep):
		return
	at.y = maxf(keep.position.y - turned.y, turned.y + 8.0)
	if Rect2(at - turned, turned * 2.0).intersects(keep):
		at.x = maxf(keep.position.x - turned.x, left + turned.x) if at.x < keep.get_center().x else minf(keep.end.x + turned.x, right - turned.x)
	word.position = at - half


## A point where something lands on the page, out from under a face: below it.
static func _clear(at: Vector2, half: Vector2, face: Rect2) -> Vector2:
	if face.size.x > 0.0 and Rect2(at - half, half * 2.0).intersects(face):
		at.y = face.end.y + half.y
	return at


## The thud of the panel onto the page: comic action lines at its corners.
static func _thump(stage: Node2D, mid: Vector2) -> void:
	for i in 14:
		var a := TAU * i / 14.0 + 0.1
		var dir := Vector2.from_angle(a)
		var l := Line2D.new()
		var from := mid + dir * Vector2(560, 370)
		l.points = PackedVector2Array([from, from + dir * randf_range(70.0, 130.0)])
		l.width = 9.0
		var taper := Curve.new()
		taper.add_point(Vector2(0, 1))
		taper.add_point(Vector2(1, 0))
		l.width_curve = taper
		l.default_color = Color(1, 1, 1, 0.9)
		stage.add_child(l)
		var t := l.create_tween().set_parallel()
		t.tween_property(l, "position", dir * 70.0, 0.25).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		t.tween_property(l, "modulate:a", 0.0, 0.25)


## Rays in the clan's two tones, turning slowly, and their dots: what's behind the panel.
static func _burst(stage: Node2D, mid: Vector2, col: Color) -> Node2D:
	var n := Node2D.new()
	n.position = mid
	n.draw.connect(func():
		const N := 22
		for i in N:
			var a := TAU * i / N
			n.draw_colored_polygon(PackedVector2Array([Vector2.ZERO, Vector2.from_angle(a) * 1500.0, Vector2.from_angle(a + TAU / N) * 1500.0]),
				Color(col.darkened(0.35), 0.75) if i % 2 == 0 else Color(col.darkened(0.72), 0.75))
		for ring in 9:   # (dots, bigger further out)
			var r := 420.0 + ring * 62.0
			for i in 44:
				n.draw_circle(Vector2.from_angle(TAU * (i + 0.5 * (ring % 2)) / 44.0) * r, 3.0 + ring * 1.7, Color(col.lightened(0.25), 0.3)))
	stage.add_child(n)
	n.scale = Vector2.ONE * 0.3
	n.modulate.a = 0.0
	var t := n.create_tween().set_parallel()
	t.tween_property(n, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(n, "modulate:a", 1.0, 0.12)
	t.tween_property(n, "rotation", 0.3, 2.2)
	return n


static func _grown(pts: PackedVector2Array, by: float) -> PackedVector2Array:
	var got := Geometry2D.offset_polygon(pts, by, Geometry2D.JOIN_MITER)
	return got[0] if not got.is_empty() else pts


static func _doing(d: Node, stage: Node2D, panel: Node2D, kind: String, mid: Vector2, pts: PackedVector2Array, col: Color) -> void:
	match kind:
		"fire":   # it catches from below, and its edge burns
			panel.border(Color(1.0, 0.5, 0.1), 0.2)
			var high := 520.0 if panel.face.size.x <= 0.0 else clampf(pts[2].y + 36.0 - panel.face.end.y + 70.0, 260.0, 520.0)   # (to its chin)
			var row: Array = d._flame_row(Vector2(mid.x, pts[2].y + 36.0), 1000.0, high, 9, stage, 1, Color(1.0, 0.88, 0.5), Color(1.0, 0.4, 0.06), 0.62)
			var t: Tween = d.create_tween()
			t.tween_method(d._row_life.bind(row), 0.0, 1.0, 0.4).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			t.tween_interval(0.25)
			t.tween_method(d._row_life.bind(row), 1.0, 0.0, 0.3)
			d._cinders(mid + Vector2(0, 120), Vector2(900, 300))
			await d._wait(0.62)
		"guns":   # a burst across it, hole by hole
			for i in 9:
				var at := _clear(mid + Vector2(-390 + i * 97, 60 - 120 * sin(i * 0.8) + randf_range(-22, 22)), Vector2(34, 34), panel.face)
				_hole(stage, at)
				Sfx.play("gunshot", randf_range(0.95, 1.15), -5.0)
				d.shake(6.0)
				await d._wait(0.055)
			await d._wait(0.14)
		"void":   # it's bent in toward a dark star that opens in it
			var face: Rect2 = panel.face
			var hole := mid if face.size.x <= 0.0 else Vector2(clampf(face.end.x + 215.0, mid.x, pts[2].x - 170.0), mid.y + 40.0)
			if face.size.x > 0.0 and hole.x - 150.0 < face.end.x:   # (no room to the right of the face: to its left, where there's more)
				var left := clampf(face.position.x - 215.0, pts[0].x + 170.0, mid.x)
				if face.position.x - left > hole.x - face.end.x:
					hole.x = left
			var star := Node2D.new()
			star.position = hole
			stage.add_child(star)
			var st := {"x": 0.0}
			star.draw.connect(func():
				for i in 7:
					star.draw_arc(Vector2.ZERO, 150.0 * st.x * (1.1 + i * 0.22), i * 1.1 + st.x * 7.0, i * 1.1 + st.x * 7.0 + 4.0, 48, Color(col.lightened(0.55 - i * 0.07), 0.85 - i * 0.1), 7.0 - i * 0.7, true)
				star.draw_circle(Vector2.ZERO, 150.0 * st.x, Color(0.01, 0.0, 0.03)))
			var t: Tween = star.create_tween()
			t.tween_method(func(x: float):
				st.x = x
				star.queue_redraw(), 0.0, 1.0, 0.6).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
			panel.create_tween().tween_method(func(x: float): panel._about(1.0 - 0.12 * x, hole), 0.0, 1.0, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			d._souls(hole, col, 20)
			await UI.ended(t)
			star.queue_free()
		"water":   # the sea comes up inside it: over the top, or to the chin of whoever's in it
			var full: float = pts[0].y + 60.0 if panel.face.size.x <= 0.0 else minf(panel.face.end.y - 6.0, pts[2].y - 150.0)
			var sea := Node2D.new()
			stage.add_child(sea)
			var st := {"x": 0.0, "t": 0.0}
			sea.draw.connect(func():
				for layer in 3:
					var top := lerpf(pts[2].y + 30.0, full + layer * 46.0, st.x)
					var wave := PackedVector2Array()
					for i in 41:
						var x := lerpf(pts[3].x, pts[1].x, i / 40.0)
						wave.append(Vector2(x, minf(top + sin(x * 0.012 + st.t * (7.0 + layer * 2.0) + layer * 2.0) * 22.0, pts[3].y)))
					var crest := wave.duplicate()
					wave.append(Vector2(pts[1].x, pts[3].y))
					wave.append(Vector2(pts[3].x, pts[3].y))
					var cut := Geometry2D.intersect_polygons(wave, pts)
					for q in cut:
						sea.draw_colored_polygon(q, Color(Color(0.04, 0.32, 0.4).lerp(Color(0.12, 0.6, 0.62), layer / 2.0), 0.36))
					for q in Geometry2D.intersect_polyline_with_polygon(crest, pts):
						sea.draw_polyline(q, Color(0.86, 1.0, 0.98, 0.95), 7.0 - layer * 1.6, true))
			var t: Tween = sea.create_tween()
			t.tween_method(func(x: float):
				st.x = 1.0 - pow(1.0 - x, 2.0)
				st.t = x
				sea.queue_redraw(), 0.0, 1.0, 0.62)
			d._bubbles(mid + Vector2(0, 160), Vector2(760, 300))
			Weight.land(stage, Vector2(mid.x, pts[2].y), Vector2(420, 14), 1.0, {"kind": "water", "color": "#a9f0ea"})
			await UI.ended(t)
		"grave":   # hands come up over its edge and pull it open
			var arms := Node2D.new()
			stage.add_child(arms)
			var grips: Array = []
			for i in 8:
				var side := -1.0 if i < 4 else 1.0
				grips.append([mid + Vector2((i - 3.5) * 128.0, 420.0), _clear(mid + Vector2((i - 3.5) * 112.0 + side * 20.0, randf_range(-60.0, 150.0)), Vector2(50, 60), panel.face), side, randf_range(0.8, 1.2)])
			var st := {"x": 0.0}
			arms.draw.connect(func():
				for g in grips:
					KoFx._arm(arms, g[0], g[1], g[2], clampf(st.x * 1.35 - 0.3 * absf(g[3] - 0.8), 0.0, 1.0), 19.0 * g[3], col, 9999.0))
			var t: Tween = arms.create_tween()
			t.tween_method(func(x: float):
				st.x = x
				arms.queue_redraw(), 0.0, 1.0, 0.36).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			d._souls(Vector2(mid.x, pts[2].y), col, 26)
			await UI.ended(t)
			for i in 3:
				d.shake(8.0 + i * 3.0)
				Sfx.play("slam", 0.6, -6.0)
				await d._wait(0.09)
			arms.create_tween().tween_property(arms, "modulate:a", 0.0, 0.2)
		"cards":   # a whole deck dealt across it
			for i in 13:
				var c: Control = d._playing_card(i)
				c.reparent(stage)
				c.scale = Vector2.ONE * 1.5
				c.position = mid + Vector2(0, 520) - c.size / 2.0
				c.rotation = randf_range(-3.0, 3.0)
				var a := lerpf(-PI * 0.96, -PI * 0.04, i / 12.0)
				var to: Vector2 = _clear(mid + Vector2(cos(a) * 470.0, 250.0 + sin(a) * 410.0), c.size * 0.8, panel.face) - c.size / 2.0
				var t := c.create_tween()
				t.tween_interval(i * 0.022)
				t.tween_property(c, "position", to, 0.2).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
				t.parallel().tween_property(c, "rotation", a + PI / 2, 0.2).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
				t.tween_interval(0.3 - i * 0.01)
				t.tween_property(c, "position", to + Vector2.from_angle(a) * 620.0, 0.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
				t.parallel().tween_property(c, "rotation", a + randf_range(3.0, 7.0), 0.3)
				t.parallel().tween_property(c, "modulate:a", 0.0, 0.3)
			d._suits(mid + Vector2(0, 100), 12)
			await d._wait(0.62)
		_:   # three punches, cracking it further each time
			for i in 3:
				var at := _clear(mid + Vector2([-230.0, 220.0, 0.0][i], [60.0, -40.0, 30.0][i]), Vector2(60, 60), panel.face)
				_cracks(stage, at, 170.0 + i * 90.0)
				Sfx.play("hit", 1.05 - i * 0.12)
				Sfx.play("boom", 1.2 - i * 0.15, -7.0)
				d.shake(9.0 + i * 4.0)
				panel._about(1.05, mid)
				panel.create_tween().tween_method(panel._about.bind(mid), 1.05, 1.0, 0.12)
				await d._wait(0.17)


## A bullet hole through the page, its paper torn back round it.
static func _hole(stage: Node2D, at: Vector2) -> void:
	var n := Node2D.new()
	n.position = at
	var torn := PackedVector2Array()
	var hole := PackedVector2Array()
	for i in 14:
		var dir := Vector2.from_angle(TAU * i / 14.0)
		torn.append(dir * (26.0 if i % 2 == 0 else 17.0) * randf_range(0.85, 1.3))
		hole.append(dir * randf_range(11.0, 14.0))
	n.draw.connect(func():
		n.draw_colored_polygon(torn, Color("ece3cf"))
		var ring := torn.duplicate()
		ring.append(ring[0])
		n.draw_polyline(ring, INK, 2.5, true)
		n.draw_colored_polygon(hole, INK))
	stage.add_child(n)
	n.scale = Vector2.ONE * 1.8
	n.create_tween().tween_property(n, "scale", Vector2.ONE, 0.08)
	var gone := n.create_tween()
	gone.tween_interval(0.85)
	gone.tween_property(n, "modulate:a", 0.0, 0.05)


static func _cracks(stage: Node2D, at: Vector2, reach: float) -> void:
	for i in 9:
		var dir := Vector2.from_angle(TAU * i / 9.0 + randf_range(-0.2, 0.2))
		var p := at
		var pts := PackedVector2Array([p])
		for k in 5:
			p += dir.rotated(randf_range(-0.5, 0.5)) * reach / 5.0 * randf_range(0.6, 1.3)
			pts.append(p)
		for layer in [[9.0, INK], [3.5, Color("ece3cf")]]:
			var l := Line2D.new()
			l.points = pts
			l.width = layer[0]
			var taper := Curve.new()
			taper.add_point(Vector2(0, 1))
			taper.add_point(Vector2(1, 0.1))
			l.width_curve = taper
			l.default_color = layer[1]
			l.antialiased = true
			stage.add_child(l)
			var t := l.create_tween()
			t.tween_interval(0.6 if reach < 200.0 else 0.4)
			t.tween_property(l, "modulate:a", 0.0, 0.08)
