extends RefCounted
## A Striver evolving (duel.gd _ev_promote), told like a comic page. Called up: its card flies to the middle of the board over
## a dark page whose speed lines rush into it, something of its clan's gathering round it (ELEMENTS, by the "kind" in
## data/entrances.json). Breaking open: a beat for each level it's reaching, and at each one cracks run further over the card,
## light pours out of them, and pieces already show the new form. The break: it holds its breath, then flies apart and the new
## form bursts out over a jagged star in its clan's colours (and gold, at level 4). The reveal: its name for it, its new star
## slammed in, its ATK and DEF counted up. Then the page closes and it comes down in its lane.
## Photosensitive mode: one slow swell, no flash, no shaking, nothing that flickers.
## d is the duel screen. (No class_name: a patch can't add one. Use preload.)

const Entrance := preload("res://scripts/duel/clan_entrance.gd")
const Word := preload("res://scripts/ui/comic_word.gd")
const Bits := preload("res://scripts/duel/card_bits.gd")
const Weight := preload("res://scripts/duel/weight_fx.gd")
const Brackets := preload("res://scripts/duel/fx_brackets.gd")
const PAGE := preload("res://shaders/evolve_page.gdshader")
const CRACK := preload("res://shaders/evolve_crack.gdshader")
const FIRE := preload("res://shaders/evolve_fire.gdshader")
const VORTEX := preload("res://shaders/fx_vortex.gdshader")
const INK := Color(0.03, 0.025, 0.05)
const GOLD := Color("ffd23f")
const SHEET := Vector2(3120, 2280)
const SWELL := 3.05          # how big the card stands there
const COLS := 4
const ROWS := 6


static func play(d: Node, v: CardView, c: Dictionary, old: Dictionary, stage: Vector2, home: Vector2) -> void:
	var quiet: bool = Game.photosafe()
	var fxk: float = d._fx_level()
	var col: Color = d._clan_color(c)
	var pale := col.lerp(Color.WHITE, 0.45)
	var lv_new := CardDB.striver_stage(c)
	var lv_old := CardDB.striver_stage(old) if not old.is_empty() else Vector2i(maxi(1, lv_new.x - 1), lv_new.y)
	var peak := lv_new.x >= 4   # (few lines go up to level 4: gold on top of their clan's colour)
	var full := lv_new.x > 1 and lv_new.x == lv_new.y
	var big := SWELL / maxf(v.board_scale, 0.01)
	var size := CardView.SIZE * SWELL
	var next := CardDB.art_for(c)

	# ── Called up ──
	d._dim(0.72, 0.3)
	d._cam_focus(stage, 1.05, 0.5)
	Sfx.play("whoosh", 0.75)
	Sfx.play("riser", 0.72 if peak else 0.8)
	var page := ColorRect.new()
	page.size = SHEET
	page.position = stage - SHEET / 2.0
	page.z_index = 420
	page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var ink := ShaderMaterial.new()
	ink.shader = PAGE
	var put := func(what: String, x): ink.set_shader_parameter(what, x)
	put.call("col", col)
	put.call("size", SHEET)
	put.call("seed", randf() * 20.0)
	put.call("soft", 1.0 if quiet else 0.0)
	page.material = ink
	d.cards_layer.add_child(page)
	page.create_tween().tween_method(func(x: float): put.call("gather", x), 0.0, 1.0, 0.3)
	var run := page.create_tween()   # (the lines run faster and faster)
	run.tween_method(func(x: float): put.call("rush", x * (0.6 + 0.5 * x) if not quiet else x * 0.25), 0.0, 3.2, 2.6)
	var round_ := Node2D.new()   # (what's of its clan, round it)
	round_.z_index = 436
	d.cards_layer.add_child(round_)
	var element := Element.new()
	element.start(d, round_, str(Entrance.of(d._clan_key(c)).get("kind", "brawl")), stage, size, col, quiet)
	v.lift_most = -0.25   # (held up against a page: its shadow close under it)
	d._ring(home, pale, 1.3)
	d._burst(home, pale, 16, 300.0, 0.6, -200.0)
	element.grow(0.3, 0.45)
	v.move_to(stage, big * 0.94, 0.0, 0.42, Tween.TRANS_BACK)
	await d._wait(0.46)

	# ── Breaking open ──
	var pieces := _pieces()
	var shell := _shell(v, pieces, next, col)
	var skin: ShaderMaterial = shell.material
	var beats := clampi(lv_new.x, 2, 4)
	var order: Array = range(pieces.size())
	order.shuffle()
	var beat := 0.34
	if quiet:
		var t := shell.create_tween().set_parallel()
		t.tween_method(func(x: float): skin.set_shader_parameter("front", x), 0.0, 1.35, 0.9).set_trans(Tween.TRANS_SINE)
		t.tween_method(func(x: float):
			skin.set_shader_parameter("heat", x * 0.6)
			put.call("light", x * 0.5), 0.0, 1.0, 0.9)
		element.grow(1.0, 0.9)
		await d._wait(0.92)
	else:
		for i in beats:
			var x := float(i + 1) / beats
			var reach0 := 0.0 if i == 0 else lerpf(0.1, 1.3, float(i) / beats)
			var heat0 := float(i) / beats
			var t := shell.create_tween().set_parallel()
			t.tween_method(func(k: float): skin.set_shader_parameter("front", k), reach0, lerpf(0.1, 1.3, x), beat * 0.55).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
			t.tween_method(func(k: float):   # (the light jumps, and sinks back a little before the next)
				var h := lerpf(heat0, x, k) + 0.32 * sin(k * PI)
				skin.set_shader_parameter("heat", minf(h, 1.15))
				put.call("light", h), 0.0, 1.0, beat * 0.95)
			if i > 0:   # (pieces come open and show what it's becoming)
				var some: Array = order.slice((i - 1) * 3, (i - 1) * 3 + 3 + (2 if i == beats - 1 else 0))
				t.tween_method(func(k: float):
					var o := PackedFloat32Array()
					o.resize(30)
					for j in pieces.size():
						o[j] = 1.0 if order.find(j) < (i - 1) * 3 else k if j in some else 0.0
					skin.set_shader_parameter("open", o), 0.0, 1.0, 0.1)
			var swell := big * lerpf(0.96, 1.08, x)
			v.scale = Vector2.ONE * swell * v.board_scale * 1.06
			v.rotation = (0.05 if i % 2 == 0 else -0.05) * (0.6 + 0.4 * x)
			var jolt := v.create_tween().set_parallel()
			jolt.tween_property(v, "scale", Vector2.ONE * swell * v.board_scale, beat * 0.8).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			jolt.tween_property(v, "rotation", 0.0, beat * 0.8).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
			element.grow(lerpf(0.3, 1.0, x), beat * 0.7)
			element.beat(i, x)
			Sfx.play("slam", 0.8 + 0.16 * i, -5.0 + 2.0 * x)
			Sfx.play("debris", 1.25 + 0.15 * i, -7.0 + 3.0 * x)
			d.shake(lerpf(4.0, 10.0, x))
			d._sparks(stage + Vector2(randf_range(-60, 60), randf_range(-90, 90)), Vector2.from_angle(randf() * TAU), pale, 8, 180.0)
			await d._wait(beat)
			beat *= 0.84   # (quicker each time)
		# It holds its breath
		v.create_tween().tween_property(v, "scale", Vector2.ONE * big * 0.9 * v.board_scale, 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		skin.set_shader_parameter("heat", 1.2)
		element.hush()
		await d._wait(0.13)

	# ── The break ──
	shell.queue_free()
	var bits := _apart(v, pieces, pale, quiet)
	v.set_card(c)
	v.set_face(true)
	v.visible = true
	v.rotation = 0.0
	v._flash = 0.16 if quiet else 0.5
	v.create_tween().tween_property(v, "_flash", 0.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	v.scale = Vector2.ONE * big * (0.95 if quiet else 0.74) * v.board_scale
	v.move_to(stage, big, 0.0, 0.36, Tween.TRANS_BACK)
	if not quiet:
		v.kick(Vector2(1, -0.4), 24.0)
		_echo(d, next, stage, pale)
		d._impact_frame(0.045)
		d._shockwave(stage, 1.0)
		d._post_pulse("aberration", 10.0, 0.5)
		d.shake(20.0 if full else 15.0)
		d._ring(stage, pale, 2.6)
	v.holo_boost = 0.55   # (a gleam across it, not so much that its picture's colours are lost)
	v.create_tween().tween_property(v, "holo_boost", 0.0, 0.7).set_trans(Tween.TRANS_SINE)
	d._light_burst(stage, col, 1.3)
	v.rest_tilt = Vector2(-13, 5)   # (it turns slowly to face you)
	v.create_tween().tween_property(v, "rest_tilt", Vector2(7, -2), 2.0).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	d._burst(stage, pale, 22 if quiet else 60, 820.0, 1.1, -60.0)
	element.burst()
	Sfx.play("glass_smash", 0.85)
	Sfx.play("boom", 1.1, -4.0)
	Sfx.play("promote")
	if full:
		Sfx.play("legendary", 0.9 if peak else 1.15, -2.0 if peak else -6.0)
	put.call("gold", 1.0 if peak else 0.0)
	page.create_tween().tween_method(func(x: float): put.call("burst", x), 0.0, 1.0, 0.6 if quiet else 0.34).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var spiky := page.create_tween()
	spiky.tween_method(func(x: float): put.call("star", x), 0.55 if quiet else 0.2, 1.0, 0.5 if quiet else 0.4).set_trans(Tween.TRANS_SINE if quiet else Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	page.create_tween().tween_method(func(x: float): put.call("turn", x), 0.0, 0.08 if quiet else 0.3, 2.4).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	d._show_detail(c)

	# ── The reveal ──
	var over := Node2D.new()   # (what's lettered and counted, over the card)
	over.z_index = 462
	d.cards_layer.add_child(over)
	var words := "LEVEL %d!" % lv_new.x if peak else "FULLY EVOLVED!" if full else "EVOLVED!"
	var word := Word.slap(over, words, stage + Vector2(0, -size.y / 2.0 - 76.0), 640.0 if full and not peak else 470.0,
		Color("ffe98a") if peak else col.lerp(Color.WHITE, 0.62), Color("b3541e") if peak else col.darkened(0.45), 112, -0.05)
	var stars := Stars.new()
	stars.level = Vector2i(lv_new.x - 1, lv_new.y) if lv_new.y > 1 else Vector2i.ZERO
	stars.position = stage + Vector2(0, size.y / 2.0 + 42.0)
	over.add_child(stars)
	_pop(stars, 0.06)
	var tally := Tally.new()
	tally.position = stage + Vector2(0, size.y / 2.0 + 116.0)
	tally.from = [int(old.get("attack", old.get("base_attack", 0))), int(old.get("defense", old.get("base_defense", 0)))]
	tally.to = [int(c.get("attack", c.get("base_attack", 0))), int(c.get("defense", c.get("base_defense", 0)))]
	over.add_child(tally)
	_pop(tally, 0.14)
	await d._wait(0.34)
	if stars.level.y > 1:   # its new star comes down on its place
		stars.slam(0.3 if quiet else 0.2)
		await d._wait(0.3 if quiet else 0.2)
		Sfx.play("anvil", 1.5 if not peak else 1.2, -5.0)
		Sfx.play("coin_land", 1.3, -6.0)
		var at: Vector2 = stars.position + stars.place(lv_new.x - 1)
		d._ring(at, GOLD, 1.0)
		d._burst(at, GOLD, 12 if quiet else 24, 320.0, 0.6, 300.0)
		d.shake(6.0)
	if peak:
		d._ring(stage, GOLD, 3.0)
		d._burst(stage, GOLD, 20 if quiet else 50, 900.0, 1.3, -60.0)
	tally.count(0.55)
	await d._wait(0.62)
	Sfx.play("click", 1.5, -6.0)
	await d._wait(1.0 if peak else 0.8 if full else 0.6)

	# ── Down again ──
	var out: Tween = d.create_tween().set_parallel()
	out.tween_property(over, "modulate:a", 0.0, 0.16)
	out.tween_property(word, "scale", Vector2.ONE * 1.35, 0.16)
	out.tween_property(round_, "modulate:a", 0.0, 0.16)
	# (the page closes on it, like an old film)
	out.tween_method(func(x: float): put.call("star", x), 1.0, 0.0, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
	out.tween_method(func(x: float): put.call("burst", x), 0.62, 0.0, 0.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	put.call("gather", 0.0)
	var all: Array = [over, page, round_, bits]   # (the pieces may have gone by themselves)
	out.chain().tween_callback(func():
		for n in all:
			if is_instance_valid(n):
				n.queue_free())
	d._dim(0.0, 0.36)
	d._cam_reset(0.5)
	v.create_tween().tween_property(v, "lift_most", 1.0, 0.4)
	v.create_tween().tween_property(v, "rest_tilt", Vector2.ZERO, 0.2)


## A node popping up from nothing.
static func _pop(n: Node2D, wait: float) -> void:
	n.scale = Vector2(0.0, 1.0)
	n.create_tween().tween_property(n, "scale", Vector2.ONE, 0.2).set_delay(wait).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## The new form's picture thrown outward twice as it breaks out, fading as it grows.
static func _echo(d: Node, tex: Texture2D, at: Vector2, tint: Color) -> void:
	if tex == null:
		return
	for i in 2:
		var s := Sprite2D.new()
		s.texture = tex
		s.position = at
		s.z_index = 438
		s.modulate = Color(tint, 0.5 - 0.18 * i)
		s.scale = CardView.SIZE * SWELL / tex.get_size()
		d.cards_layer.add_child(s)
		var t := s.create_tween().set_parallel()
		t.tween_property(s, "scale", s.scale * (1.4 + 0.45 * i), 0.5).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		t.tween_property(s, "modulate:a", 0.0, 0.5)
		t.chain().tween_callback(s.queue_free)


# ── The pieces ───────────────────────────────────────────────────────────────

## How it will break: [{"seed": its middle, "shape": its corners}], across 0..1 and down 0..the card's height over its width.
static func _pieces() -> Array:
	var tall := CardView.SIZE.y / CardView.SIZE.x
	var seeds := PackedVector2Array()
	for y in ROWS:
		for x in COLS:
			seeds.append(Vector2((x + 0.5 + randf_range(-0.38, 0.38)) / COLS, (y + 0.5 + randf_range(-0.38, 0.38)) / ROWS * tall))
	var got: Array = []
	for i in seeds.size():
		var shape := PackedVector2Array([Vector2.ZERO, Vector2(1, 0), Vector2(1, tall), Vector2(0, tall)])
		for j in seeds.size():   # (cut by the line halfway to each of the others: what's left is nearer this one than any)
			if i != j:
				shape = _cut(shape, (seeds[i] + seeds[j]) / 2.0, seeds[j] - seeds[i])
		got.append({"seed": seeds[i], "shape": shape})
	return got


## The part of a shape on this side of a line through `at`, its other side toward `way`.
static func _cut(shape: PackedVector2Array, at: Vector2, way: Vector2) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in shape.size():
		var a := shape[i]
		var b := shape[(i + 1) % shape.size()]
		var da := (a - at).dot(way)
		var db := (b - at).dot(way)
		if da <= 0.0:
			out.append(a)
		if (da < 0.0 and db > 0.0) or (da > 0.0 and db < 0.0):
			out.append(a.lerp(b, da / (da - db)))
	return out


## The cracks, on the card (they move with it).
static func _shell(v: CardView, pieces: Array, next: Texture2D, col: Color) -> ColorRect:
	var r := ColorRect.new()
	r.size = CardView.SIZE
	r.position = -CardView.SIZE / 2.0
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.z_index = 3
	var m := ShaderMaterial.new()
	m.shader = CRACK
	var seeds := PackedVector2Array()
	for p in pieces:
		seeds.append(p.seed)
	seeds.resize(30)
	m.set_shader_parameter("seeds", seeds)
	m.set_shader_parameter("count", pieces.size())
	m.set_shader_parameter("tall", CardView.SIZE.y / CardView.SIZE.x)
	m.set_shader_parameter("next_tex", next)
	m.set_shader_parameter("col", col)
	var none := PackedFloat32Array()
	none.resize(30)
	m.set_shader_parameter("open", none)
	r.material = m
	v.add_child(r)
	return r


## The old card flying apart in those pieces, toward you and past.
static func _apart(v: CardView, pieces: Array, edge: Color, quiet: bool) -> Node2D:
	var tall := CardView.SIZE.y / CardView.SIZE.x
	var shapes: Array = []
	for p in pieces:
		if p.shape.size() >= 3:
			var s := PackedVector2Array()
			for q in p.shape:
				s.append(Vector2(q.x, q.y / tall))
			shapes.append(s)
	var bits: Node2D = Bits.pieces(v, shapes)
	bits.z_index = 456
	bits.shade = 0.0
	bits.secs = 1.1 if quiet else 0.9
	for b in bits.bits:
		var out: Vector2 = b.home / 150.0
		b.v = out * randf_range(160.0, 240.0) if quiet else out * randf_range(620.0, 1150.0) + Vector2(randf_range(-160, 160), randf_range(-320, 40))
		b.spin = randf_range(-0.8, 0.8) if quiet else randf_range(-7.0, 7.0)
		b.grow = randf_range(0.1, 0.3) if quiet else randf_range(0.5, 1.7)
	bits.step = func(b: Dictionary, delta: float, t: float) -> void:
		if not quiet:
			b.v.y += 1500.0 * delta
		b.at += b.v * delta
		b.rot += b.spin * delta
		b.k = 1.0 + t * b.grow
		var left := clampf((1.0 - t) * 1.3 if quiet else 1.9 - t * 2.4, 0.0, 1.0)
		b.tint = Color(1.0, 1.0, 1.0, left)
		b.edge = Color(edge, left)
	return bits


# ── What's of its clan ───────────────────────────────────────────────────────

## What gathers round it as it breaks open, and flies off as it breaks out.
class Element extends RefCounted:
	var d: Node
	var on: Node2D
	var kind := ""
	var at := Vector2.ZERO
	var size := Vector2.ZERO
	var col := Color.WHITE
	var quiet := false
	var much := 0.0
	var parts: Array = []
	var rects: Array = []

	func start(duel: Node, where: Node2D, what: String, stage: Vector2, card: Vector2, tint: Color, calm: bool) -> void:
		d = duel
		on = where
		kind = what
		at = stage
		size = card
		col = tint
		quiet = calm
		match kind:
			"fire":   # flames behind it, and low ones in front of its foot
				for f in [[3.6, 1.55, 1, 0.0], [1.75, 0.62, 14, 0.62]]:
					var box := Vector2(size.x * f[0], size.y * f[1])
					rects.append(d._fx_rect(FIRE, at + Vector2(0, size.y * 0.5 + 40.0 - box.y / 2.0), box, {"wide": box.x / box.y, "bare": f[3], "seed": randf() * 9.0}, on, f[2]))
			"void":   # a dark star opening behind it
				rects = [d._fx_rect(VORTEX, at, Vector2(1240, 1240), {"glow": col, "seed": randf() * 20.0}, on, 1)]
				rects[0].rotation = -0.3
				_hoops(2, 0.0, 9.0)
			"water":   # the sea swirling up round it
				_hoops(3, 30.0, 30.0)
			"grave":   # a summoning circle, and the dead rising out of it
				rects = [d._fx_rect(d.FX_RUNES, at, Vector2(860, 860), {"color": col.lightened(0.2), "open": 0.0, "life": 0.9, "seed": randf() * 9.0}, on, 1)]
			"cards":   # a pack of cards flying round it
				for i in 14:
					var c: Control = d._playing_card(i)
					c.reparent(on)
					c.scale = Vector2.ZERO
					parts.append(c)
			"guns":   # locked on to, from further and further in
				for i in 2:
					var b: Node2D = Brackets.new()
					b.half = size / 2.0
					b.color = Color(1.0, 0.86, 0.42) if i == 0 else col.lightened(0.35)
					b.arm = 64.0 - 20.0 * i
					b.width = 7.0 - 2.0 * i
					b.gap = 260.0 + 120.0 * i
					b.position = at
					b.z_index = 14
					b.modulate.a = 0.0
					on.add_child(b)
					parts.append(b)
				var sight := Sight.new()
				sight.position = at
				sight.reach = size.y * 0.78
				sight.col = col.lightened(0.3)
				sight.speed = 0.25 if quiet else 0.9
				sight.z_index = 1
				on.add_child(sight)
				parts.append(sight)
		for r in rects:
			r.pivot_offset = r.size / 2.0
		if kind in ["void", "cards", "fire"]:
			var clock := on.create_tween()   # (turning, quicker and quicker)
			clock.tween_method(_turn, 0.0, 4.0, 4.0)

	func _hoops(n: int, thick: float, wide: float) -> void:
		for i in n:
			for front in [false, true]:
				var h := Hoop.new()
				h.rx = size.x * (0.86 + 0.12 * i)
				h.ry = size.y * 0.15
				h.tilt = [-0.3, 0.26, -0.08][i]
				h.phase = i * 2.1
				h.speed = (1.1 if quiet else 2.4) + 0.5 * i
				h.col = col
				h.front = front
				h.water = thick > 0.0
				h.wide = wide
				h.position = at + Vector2(0, size.y * [0.26, -0.02, -0.3][i])
				h.z_index = 16 if front else 2
				on.add_child(h)
				parts.append(h)

	func _turn(t: float) -> void:
		if kind != "cards":
			for r in rects:
				(r.material as ShaderMaterial).set_shader_parameter("angle" if kind == "void" else "clock", t * (0.45 if kind == "fire" and quiet else 1.2 if quiet or kind == "fire" else 3.4))
			return
		for i in parts.size():
			var c: Control = parts[i]
			if not is_instance_valid(c) or c.has_meta("off"):
				continue
			var a := TAU * i / parts.size() + t * t * 0.5 + t * (0.8 if quiet else 1.8)
			var near := sin(a)
			c.position = at + Vector2(cos(a) * size.x * 1.12, near * size.y * 0.2).rotated(-0.16) - c.pivot_offset
			c.z_index = 16 if near > 0.0 else 2
			c.rotation = cos(a) * 0.5
			c.scale = Vector2.ONE * much * (1.02 + 0.24 * near)

	## More of it: x 0..1, over secs.
	func grow(x: float, secs: float) -> void:
		var was := much
		var t := on.create_tween()
		t.tween_method(func(k: float):
			much = lerpf(was, x, k)
			_show(), 0.0, 1.0, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)

	func _show() -> void:
		match kind:
			"fire":
				for r in rects:
					(r.material as ShaderMaterial).set_shader_parameter("life", 0.22 + 0.68 * much)
			"void":   # (seen at a slant, like the rings of a planet)
				for r in rects:
					r.scale = Vector2(1.0, 0.42) * (0.3 + 0.7 * much)
			"grave":
				for r in rects:
					(r.material as ShaderMaterial).set_shader_parameter("open", minf(much * 1.1, 1.0))
			"guns":
				for i in 2:
					parts[i].gap = lerpf(260.0 + 120.0 * i, 16.0 + 30.0 * i, much)
					parts[i].modulate.a = minf(much * 3.0, 1.0)
				parts[2].much = much
		for p in parts:
			if p is Hoop:
				p.much = much

	func beat(i: int, x: float) -> void:
		var foot := at + Vector2(0, size.y * 0.5)
		match kind:
			"fire":
				d._cinders(at + Vector2(0, 60), size * 1.1)
				if i == 0:
					Sfx.play("ignite", 0.9, -2.0)
			"void":
				d._souls(at + Vector2(0, 60), col.lightened(0.3), 10)
			"water":
				d._bubbles(at + Vector2(0, 90), Vector2(size.x * 2.4, 240))
				Sfx.play("splash", 1.2 + 0.1 * i, -8.0)
			"grave":
				d._souls(foot, col, 22)
			"cards":
				Sfx.play("shuffle", 1.1 + 0.15 * i, -6.0)
			"guns":
				Sfx.play("lockon", 1.0 + 0.2 * i, -6.0)
				for k in 2:
					d._sparks(at + Vector2(randf_range(-0.4, 0.4) * size.x, randf_range(-0.4, 0.4) * size.y), Vector2.from_angle(randf() * TAU), Color(1.0, 0.8, 0.4), 10, 90.0)
			_:
				Weight.land(on, foot, Vector2(size.x * 0.6, 12.0), 0.4 + 0.5 * x, {"kind": "dust", "color": "#c9bda8"}, 0.7)
				for k in 3:   # (blows landing on it from all round)
					var a := i * 1.9 + k * TAU / 3.0 + randf_range(-0.4, 0.4)
					_pow(at + Vector2(cos(a) * size.x * 0.66, sin(a) * size.y * 0.56), randf_range(54.0, 84.0) * (0.8 + 0.4 * x), k * 0.05)

	## A blow landing: a little jagged star of paper and ink, there and gone.
	func _pow(p: Vector2, r: float, wait: float) -> void:
		var n := Node2D.new()
		n.position = p
		n.z_index = 17
		var shape := PackedVector2Array()
		for k in 18:
			shape.append(Vector2.from_angle(TAU * k / 18.0) * r * (randf_range(0.85, 1.15) if k % 2 == 0 else 0.5))
		var inner := Transform2D(0.0, Vector2.ONE * 0.55, 0.0, Vector2.ZERO) * shape
		var ring := shape.duplicate()
		ring.append(shape[0])
		ring.append(shape[1])
		var tone := col.lerp(Color("ffcf3a"), 0.75)
		n.draw.connect(func():
			n.draw_polyline(ring, Color(0.03, 0.025, 0.05), 9.0, true)
			n.draw_colored_polygon(shape, tone)
			n.draw_colored_polygon(inner, Color("fff6dc")))
		on.add_child(n)
		n.scale = Vector2.ZERO
		n.rotation = randf_range(-0.5, 0.5)
		var t := n.create_tween()
		t.tween_property(n, "scale", Vector2.ONE, 0.3 if quiet else 0.1).set_delay(wait).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_interval(0.12)
		t.tween_property(n, "scale", Vector2.ZERO, 0.14).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		t.tween_callback(n.queue_free)

	## Everything stops for the moment before it breaks.
	func hush() -> void:
		for p in parts:
			if p is Hoop:
				p.create_tween().tween_property(p, "speed", 0.3, 0.1)

	func burst() -> void:
		var foot := at + Vector2(0, size.y * 0.5)
		var secs := 0.7 if quiet else 0.45
		match kind:
			"fire":
				for r in rects:   # (it roars up, and dies down)
					var t: Tween = r.create_tween()
					var burn := func(x: float): (r.material as ShaderMaterial).set_shader_parameter("life", x)
					t.tween_method(burn, 0.9, 1.25, 0.1)
					t.tween_method(burn, 1.25, 0.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
				d._cinders(at, size * 1.8)
				Sfx.play("fire_roar", 1.0, -3.0)
			"void":
				for r in rects:
					_off(r, Vector2(1.9, 0.8), secs)
				d._souls(at, col.lightened(0.35), 26)
			"water":
				for k in 2:
					Weight.land(on, foot - Vector2(0, k * 40.0), Vector2(size.x * (0.6 + 0.4 * k), 16.0), 1.0, {"kind": "water", "color": "#a9f0ea"}, 0.6 if quiet else 1.0)
				Sfx.play("splash", 0.8, 0.0)
			"grave":
				for r in rects:
					_off(r, Vector2.ONE * 1.5, secs)
				d._souls(foot, col, 44)
			"cards":
				for i in parts.size():
					var c: Control = parts[i]
					c.set_meta("off", true)
					var out := (c.position + c.pivot_offset - at).normalized()
					var t := c.create_tween().set_parallel()
					t.tween_property(c, "position", c.position + out * randf_range(420.0, 760.0), secs * 1.6).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
					t.tween_property(c, "rotation", randf_range(-1.0, 1.0) if quiet else randf_range(-9.0, 9.0), secs * 1.6)
					t.tween_property(c, "modulate:a", 0.0, secs).set_delay(secs * 0.6)
				d._suits(at, 12)
			"guns":
				for b in parts:
					var t: Tween = b.create_tween().set_parallel()
					t.tween_property(b, "reach" if b is Sight else "gap", 760.0 if b is Sight else 420.0, secs).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
					t.tween_property(b, "modulate:a", 0.0, secs)
				Weight.land(on, foot, Vector2(size.x * 0.7, 14.0), 1.0, {"kind": "sparks", "color": "#ffc46a"}, 0.5 if quiet else 1.0)
			_:
				Weight.land(on, foot, Vector2(size.x * 0.7, 14.0), 1.0, {"kind": "dirt", "color": "#c9bda8"}, 0.6 if quiet else 1.0)
		for p in parts:
			if p is Hoop:
				var t: Tween = p.create_tween().set_parallel()
				t.tween_property(p, "rx", p.rx * 2.6, secs).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
				t.tween_property(p, "ry", p.ry * 3.4, secs).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
				t.tween_property(p, "modulate:a", 0.0, secs)

	func _off(r: Control, to: Vector2, secs: float) -> void:
		var t := r.create_tween().set_parallel()
		t.tween_property(r, "scale", to, secs).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		t.tween_property(r, "modulate:a", 0.0, secs)


## A gunsight turning behind the card: two rings, marks round them, its cross.
class Sight extends Node2D:
	var reach := 300.0
	var col := Color.WHITE
	var speed := 0.9
	var much := 0.0
	var _a := 0.0

	func _process(delta: float) -> void:
		_a += delta * speed
		queue_redraw()

	func _draw() -> void:
		if much <= 0.01:
			return
		var r := reach * (1.45 - 0.45 * much)
		var tone := Color(col, 0.85 * minf(much * 1.6, 1.0))
		for k in 4:
			var a := _a + k * PI / 2.0
			draw_arc(Vector2.ZERO, r, a + 0.16, a + PI / 2.0 - 0.16, 24, tone, 7.0, true)
			var way := Vector2.from_angle(a)
			draw_line(way * r * 0.86, way * r * 1.16, tone, 5.0, true)
		draw_arc(Vector2.ZERO, r * 0.88, 0.0, TAU, 72, Color(tone, tone.a * 0.45), 2.5, true)
		for k in 48:
			var way := Vector2.from_angle(TAU * k / 48.0 - _a * 0.6)
			draw_line(way * r * 0.9, way * r * (0.955 if k % 4 == 0 else 0.925), Color(tone, tone.a * 0.8), 3.0, true)


## Half a hoop turning round the card: the back half behind it, the front half over it. Water: a band of it with a white crest,
## inked; else a string of stars.
class Hoop extends Node2D:
	var rx := 300.0
	var ry := 60.0
	var tilt := 0.0
	var phase := 0.0
	var speed := 2.0
	var wide := 30.0
	var much := 0.0
	var col := Color.WHITE
	var front := true
	var water := true

	func _process(delta: float) -> void:
		phase = fmod(phase + speed * delta, TAU)
		queue_redraw()

	func _draw() -> void:
		if much <= 0.01:
			return
		var turned := Transform2D(tilt, Vector2.ZERO)
		if not water:   # (stars, the nearer the bigger)
			for i in 26:
				var a := phase + TAU * i / 26.0
				var near := sin(a)
				if (near >= 0.0) != front:
					continue
				var p := turned * Vector2(cos(a) * rx, near * ry)
				var s := (3.0 + 7.0 * fposmod(i * 0.618, 1.0)) * (0.8 + 0.35 * near) * much
				var pts := PackedVector2Array()
				for k in 8:
					pts.append(p + Vector2.from_angle(k * PI / 4.0) * (s * 1.7 if k % 2 == 0 else s * 0.42))
				draw_colored_polygon(pts, Color(col.lightened(0.7), 0.95 if front else 0.6))
			return
		var top := PackedVector2Array()
		var foot := PackedVector2Array()
		for k in 41:
			var a := (0.0 if front else PI) + PI * k / 40.0
			var on_ := turned * Vector2(cos(a) * rx, sin(a) * ry)
			var w := wide * much * (0.35 + 0.65 * absf(sin(a))) * (0.72 + 0.28 * sin(a * 3.0 - phase * 2.0))
			top.append(on_ + Vector2(0, -w + 7.0 * sin(a * 6.0 - phase * 4.0) * much))
			foot.append(on_ + Vector2(0, w * 0.7))
		var ink := Color(0.03, 0.025, 0.05, 0.95)
		draw_polyline(foot, ink, 7.0, true)
		draw_polyline(top, ink, 12.0, true)
		var at := PackedVector2Array()
		var tint := PackedColorArray()
		var tris := PackedInt32Array()
		var shade := 0.0 if front else 0.45
		for k in top.size():
			at.append_array([top[k], top[k].lerp(foot[k], 0.45), foot[k]])
			tint.append_array([Color(col.lightened(0.45).darkened(shade), 0.96), Color(col.darkened(0.1 + shade), 0.94), Color(col.darkened(0.55 + shade * 0.5), 0.94)])
			if k > 0:
				for j in 2:
					var p := (k - 1) * 3 + j
					tris.append_array([p, p + 3, p + 1, p + 1, p + 3, p + 4])
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), tris, at, tint)
		for run in [0.34, 0.66]:   # (light running along it)
			var glint := PackedVector2Array()
			for k in top.size():
				glint.append(top[k].lerp(foot[k], run + 0.1 * sin(k * 0.5 - phase * 5.0)))
			draw_polyline(glint, Color(0.88, 1.0, 0.98, 0.4 if front else 0.16), 2.5, true)
		draw_polyline(top, Color(0.92, 1.0, 0.99, 1.0 if front else 0.55), 5.5, true)


# ── What's lettered under it ─────────────────────────────────────────────────

## Its level's stars, inked; slam() brings the next one down on its place.
class Stars extends Node2D:
	const S := 23.0
	var level := Vector2i.ZERO   # (how many, out of how many)
	var falling := -1.0          # 1: high over its place, 0: there

	func place(i: int) -> Vector2:
		return Vector2((i - (level.y - 1) / 2.0) * S * 2.35, 0)

	func slam(secs: float) -> void:
		falling = 1.0
		var t := create_tween()
		t.tween_method(func(x: float):
			falling = x
			queue_redraw(), 1.0, 0.0, secs).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_IN)
		t.tween_callback(func():
			level.x += 1
			falling = -1.0
			queue_redraw()
			scale = Vector2(1.16, 0.84)
			create_tween().tween_property(self, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT))

	func _draw() -> void:
		if level.y <= 1:
			return
		var half := Vector2(level.y * S * 1.175 + 16.0, S * 1.4)
		var plate := PackedVector2Array([Vector2(-half.x, -half.y), Vector2(half.x + 12.0, -half.y), Vector2(half.x, half.y), Vector2(-half.x - 12.0, half.y)])
		draw_colored_polygon(Transform2D(0.0, Vector2(5, 7)) * plate, Color(0, 0, 0, 0.5))
		draw_colored_polygon(plate, Color(0.06, 0.045, 0.12, 0.97))
		plate.append(plate[0])
		draw_polyline(plate, Color("fff3d6"), 3.0, true)
		for i in level.y:
			_star(place(i), S, 0.0, i < level.x)
		if falling >= 0.0:
			_star(place(level.x) + Vector2(0, -90.0 * falling), S * (1.0 + 2.6 * falling), falling * 2.2, true, 1.0 - falling * 0.5)

	func _star(p: Vector2, s: float, turned: float, lit: bool, a := 1.0) -> void:
		var pts := PackedVector2Array()
		for k in 10:
			pts.append(p + Vector2.from_angle(k * PI / 5.0 - PI / 2.0 + turned) * (s if k % 2 == 0 else s * 0.46))
		var ring := pts.duplicate()
		ring.append(ring[0])
		ring.append(ring[1])
		draw_polyline(ring, Color(0.03, 0.025, 0.05, a), s * 0.34, true)
		if not lit:
			draw_colored_polygon(pts, Color(0.24, 0.22, 0.33, a))
			return
		draw_colored_polygon(pts, Color(1.0, 0.76, 0.16, a))
		for k in 5:   # (cut like a jewel: one side of each point in the light)
			draw_colored_polygon(PackedVector2Array([p, pts[k * 2], pts[(k * 2 + 9) % 10]]), Color(1.0, 0.93, 0.56, a))


## Its ATK and DEF on two leaning plates, counted from what they were to what they are, and by how much.
class Tally extends Node2D:
	const HALF := Vector2(146, 27)
	const LEAN := 12.0
	var from: Array = [0, 0]
	var to: Array = [0, 0]
	var x := 0.0
	var done := 0.0

	func count(secs: float) -> void:
		var t := create_tween()
		t.tween_method(func(k: float):
			x = k
			queue_redraw(), 0.0, 1.0, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		t.tween_method(func(k: float):
			done = k
			queue_redraw(), 0.0, 1.0, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

	func _draw() -> void:
		var f := UI.font_of("title")
		for i in 2:
			var mid := Vector2((i * 2 - 1) * (HALF.x + 12.0), 0)
			var tone: Color = [Color("ff5a4d"), Color("4da3ff")][i]
			var plate := PackedVector2Array([mid + Vector2(-HALF.x + LEAN, -HALF.y), mid + Vector2(HALF.x + LEAN, -HALF.y), mid + Vector2(HALF.x - LEAN, HALF.y), mid + Vector2(-HALF.x - LEAN, HALF.y)])
			draw_colored_polygon(Transform2D(0.0, Vector2(5, 7)) * plate, Color(0, 0, 0, 0.5))
			draw_colored_polygon(plate, Color(0.06, 0.045, 0.12, 0.97))
			var tag := PackedVector2Array([plate[0], plate[0] + Vector2(74, 0), plate[3] + Vector2(74, 0), plate[3]])
			draw_colored_polygon(tag, tone.darkened(0.25))
			plate.append(plate[0])
			draw_polyline(plate, Color("fff3d6"), 3.0, true)
			_say(f, ["ATK", "DEF"][i], mid + Vector2(-HALF.x + 37.0, 0), 26, Color.WHITE)
			_say(f, str(int(lerpf(from[i], to[i], x))), mid + Vector2(-4.0, 0), 38, GOLD)
			var by: int = int(to[i]) - int(from[i])
			if by != 0 and done > 0.0:
				draw_set_transform(mid + Vector2(HALF.x - 46.0, 0), 0.0, Vector2.ONE * done)
				_say(f, ("+%d" if by > 0 else "%d") % by, Vector2.ZERO, 27, Color("7dff9a") if by > 0 else Color("ff8d7d"))
				draw_set_transform(Vector2.ZERO)

	func _say(f: Font, words: String, mid: Vector2, s: int, tone: Color) -> void:
		var w := f.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x
		var at := mid + Vector2(-w / 2.0, (f.get_ascent(s) - f.get_descent(s)) / 2.0)
		draw_string_outline(f, at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, s, 8, Color(0.03, 0.025, 0.05))
		draw_string(f, at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, s, tone)
