extends RefCounted
## How each clan's characters go when they're beaten (duel.gd CLAN_STYLE "ko"), and the mark each leaves on the
## board for a few turns: ash (burnt to flakes the wind takes: a heap of ash), blast (blown to pieces that come
## down and bounce: a crater), stardust (weightless pieces drawn into a dark point: a constellation), fold (cut
## into strips that turn into playing cards: they stay on the table), rift (hands drag it into the ground: a
## glowing crack), sink (it goes down like a ship: a puddle), knockout (sent flying, a chalk outline drawn where
## it stood). The heavier the card (weight_fx.gd), the harder all of it hits.
## d is the duel screen. (No class_name: a patch can't add one. Use preload.)

const Bits := preload("res://scripts/duel/card_bits.gd")
const Weight := preload("res://scripts/duel/weight_fx.gd")
const WORDS := {"ash": "TORCHED!", "blast": "BLOWN AWAY!", "stardust": "VOIDED!", "fold": "BUSTED!", "rift": "DRAGGED UNDER!", "sink": "SUNK!"}


static func play(d: Node, style: String, v: Node2D, col: Color) -> void:
	match style:
		"ash": await _ash(d, v)
		"blast": await _blast(d, v)
		"stardust": await _stardust(d, v, col)
		"fold": await _fold(d, v)
		"rift": await _rift(d, v)
		"sink": await _sink(d, v)
		_: await _knockout(d, v)
	if v == d._hovered:
		d._hovered = null
	v.queue_free()
	if v.weight > 0.6:
		d._cam_reset(0.5)


## The blow that finishes it: everything stops for a moment.
static func _blow(d: Node, v: Node2D, word: String, col: Color, pitch := 1.0) -> void:
	var w: float = v.weight
	Sfx.play("ko", lerpf(1.12, 0.82, w) * pitch)
	Sfx.play("thump", 1.0, lerpf(-9.0, 0.0, w))
	d.shake(lerpf(9.0, 24.0, w))
	d._post_pulse("aberration", lerpf(5.0, 13.0, w), 0.35)
	if w > 0.6:
		d._cam_focus(v.position, 1.0 + 0.08 * w, 0.18)
	v.flash()
	v.kick(Vector2(randf_range(-1, 1), -1), 30.0)
	if word != "":
		d._stamp(_over(d, v), word, col)
	await d._hit_stop(lerpf(0.05, 0.11, w))


## Where its word goes: just off the card, on the side away from the middle, so what happens to it is seen.
static func _over(d: Node, v: Node2D) -> Vector2:
	var tall: float = (v.SIZE.x if absf(sin(v.rotation)) > 0.7 else v.SIZE.y) * v.scale.y
	return v.position + Vector2(0, (tall * 0.5 + 26.0) * (1.0 if v.position.y > d.DIVIDER_Y else -1.0))


## Lasting marks sit with the duel's other ones (_scar) and fade with them.
static func _mark(d: Node, kind: String, at: Vector2) -> Node2D:
	if d._scars == null or Game.arena_level() <= 0.0:
		return null
	if d._scars.get_child_count() >= d.SCAR_MAX:
		d._scars.get_child(0).queue_free()
	var n := Node2D.new()
	n.position = at
	n.set_meta("kind", kind)
	n.set_meta("born", CardView.turn_now)
	d._scars.add_child(n)
	n.modulate.a = 0.0
	n.create_tween().tween_property(n, "modulate:a", 1.0, 0.35)
	return n


static func _blot(parent: Node, what: String, at: Vector2, size: Vector2, col: Color, add: Material = null) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = Weight.picture(what)
	s.position = at
	s.scale = size / 64.0
	s.modulate = col
	s.material = add
	parent.add_child(s)
	return s


## A light on a mark that comes and goes (a few times: nothing on the board runs for ever).
static func _twinkle(s: CanvasItem, low: float, times: int) -> void:
	var a := s.modulate.a
	var t := s.create_tween().set_loops(times)
	var secs := randf_range(0.5, 1.1)
	t.tween_property(s, "modulate:a", a * low, secs).set_trans(Tween.TRANS_SINE)
	t.tween_property(s, "modulate:a", a, secs).set_trans(Tween.TRANS_SINE)
	t.finished.connect(func(): s.create_tween().tween_property(s, "modulate:a", a * low, 0.8))


# ── Arsonists ────────────────────────────────────────────────────────────────

static func _ash(d: Node, v: Node2D) -> void:
	var ember := Color(1.0, 0.42, 0.08)
	var hot := Color(1.0, 0.88, 0.5)
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	if absf(sin(v.rotation)) > 0.7:
		size = Vector2(size.y, size.x)
	await _blow(d, v, WORDS.ash, Color(1.0, 0.5, 0.15), 0.95)
	Sfx.play("fire_roar", 1.15, -3.0)
	d._light_burst(at, ember, 1.0)
	var fire: Array = d._flame_row(at + Vector2(0, size.y * 0.5), size.x * 1.2, size.y * 1.35, 5, v.get_parent(), v.z_index + 1, hot, ember, 0.6)
	var roar: Tween = d.create_tween()
	roar.tween_method(d._row_life.bind(fire), 0.0, 1.0, 0.14)
	roar.tween_interval(0.5)
	roar.tween_method(d._row_life.bind(fire), 1.0, 0.0, 0.5)
	roar.tween_callback(d._row_free.bind(fire))
	d._cinders(at, size)
	var char_: Tween = d.create_tween()   # (it blackens)
	char_.tween_property(v, "modulate", Color(0.34, 0.2, 0.15), 0.3).set_trans(Tween.TRANS_SINE)
	await UI.ended(char_)
	# It holds its shape, black and glowing at every crack, then goes from the bottom up as the wind takes it
	var bits: Node2D = Bits.cut(v, 7, 10, 0.36)
	bits.shade = 0.12
	bits.secs = 1.9
	var wind := 1.0 if randf() < 0.5 else -1.0
	for b in bits.bits:
		b.wait = 0.10 + (1.0 - b.u.y) * 0.42 + (0.5 - 0.5 * wind + wind * b.u.x) * -0.12 + randf() * 0.16 + 0.12
		b.tint = Color(0.34, 0.2, 0.15)
		b.spin = randf_range(-7.0, 7.0)
		b.v = Vector2(wind * randf_range(60.0, 210.0), randf_range(-190.0, -50.0))
	bits.step = func(b: Dictionary, delta: float, t: float) -> void:
		var gone: float = t - b.wait
		if gone < 0.0:
			b.edge = Color(1.0, 0.45, 0.1, clampf(t * 5.0, 0.0, 0.8) * (0.6 + 0.4 * sin(t * 26.0 + b.u.x * 9.0 + b.u.y * 5.0)))
			return
		b.v += Vector2(sin(t * 6.0 + b.u.y * 14.0) * 260.0, -60.0) * delta
		b.at += b.v * delta
		b.rot += b.spin * delta
		b.k = maxf(0.0, 1.0 - gone * 0.95)
		var cool := clampf(gone * 2.2, 0.0, 1.0)
		b.edge = Color(1.0, lerpf(0.75, 0.25, cool), 0.08, 0.8 - 0.8 * cool)
		b.tint = Color(1.1, 0.42, 0.14).lerp(Color(0.38, 0.36, 0.35), cool)
		b.tint.a = clampf(1.7 - gone * 1.7, 0.0, 1.0)
	await d._wait(0.55)
	Sfx.play("whoosh", 0.7, -6.0)
	d._smoke_puff(at + Vector2(wind * 30.0, -size.y * 0.2), size.x * 1.7, Color(0.14, 0.12, 0.12))
	var heap := _mark(d, "ash", at + Vector2(0, size.y * 0.28))
	if heap:
		_blot(heap, "dot", Vector2.ZERO, Vector2(size.x * 1.7, size.y * 0.8), Color(0.02, 0.01, 0.01, 0.55))
		for i in 11:
			var x := randf_range(-0.5, 0.5)
			_blot(heap, "puff", Vector2(x * size.x * 0.85, randf_range(-7, 7) - 9.0 * (1.0 - absf(x) * 2.0)), Vector2(randf_range(34, 62), randf_range(17, 30)),
				Color.from_hsv(0.06, 0.06, randf_range(0.2, 0.42), 0.8)).rotation = randf_range(-0.3, 0.3)
		for i in 9:
			_twinkle(_blot(heap, "dot", Vector2(randf_range(-0.45, 0.45) * size.x, randf_range(-12, 9)), Vector2.ONE * randf_range(6, 13), Color(1.0, randf_range(0.4, 0.65), 0.12, 0.95), d._add_mat), 0.2, randi_range(5, 11))
	await d._wait(0.45)


# ── Militia ──────────────────────────────────────────────────────────────────

static func _blast(d: Node, v: Node2D) -> void:
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	var w: float = v.weight
	# Marked, then hit
	var mark: Node2D = d.FxBrackets.new()
	mark.half = size / 2.0
	mark.position = at
	mark.rotation = v.rotation
	mark.color = Color(1.0, 0.25, 0.2)
	mark.gap = 60.0
	d.fx.add_child(mark)
	Sfx.play("lockon", 1.15, -5.0)
	var lock: Tween = mark.create_tween()
	lock.tween_property(mark, "gap", 2.0, 0.14).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	lock.tween_interval(0.08)
	await UI.ended(lock)
	mark.queue_free()
	Sfx.play("boom", lerpf(0.9, 0.65, w))
	d._flame_burst(at + Vector2(0, size.y * 0.1), size.x * lerpf(2.3, 3.1, w), Color(1.0, 0.85, 0.5), Color(1.0, 0.4, 0.08), 0.6)
	d._shockwave(at, lerpf(0.6, 1.1, w))
	v.modulate = Color(0.55, 0.5, 0.45)
	await _blow(d, v, WORDS.blast, Color(0.75, 1.0, 0.35), 0.9)
	d._rattle(at, v, maxf(w, 0.6))
	d._smoke_puff(at, size.x * 2.6, Color(0.16, 0.15, 0.13))
	d._sparks(at, Vector2.UP, Color(1.0, 0.7, 0.3), 30, 160.0)
	# Its pieces go up toward you, come down and bounce
	var bits: Node2D = Bits.cut(v, 4, 5, 0.42)
	bits.secs = 1.7
	for b in bits.bits:
		var out: Vector2 = (b.home / (size * 0.5)).limit_length(1.2) + Vector2(randf_range(-0.4, 0.4), randf_range(-0.4, 0.4))
		b.v = out * randf_range(170.0, 380.0) * lerpf(0.8, 1.2, w)
		b.vh = randf_range(380.0, 860.0) * lerpf(0.85, 1.15, w)
		b.spin = randf_range(-13.0, 13.0)
	bits.step = func(b: Dictionary, delta: float, t: float) -> void:
		b.vh -= 2300.0 * delta
		b.h += b.vh * delta
		if b.h <= 0.0:
			b.h = 0.0
			if b.vh < -160.0:   # (a bounce, and it loses most of its way)
				b.vh *= -0.34
				b.spin *= 0.45
				b.v *= 0.55
			else:
				b.vh = 0.0
				b.spin = 0.0
				b.v *= exp(-9.0 * delta)
		b.at += b.v * delta
		b.rot += b.spin * delta
		b.k = 1.0 + b.h / 420.0   # (nearer you, bigger)
		var burnt := clampf(t * 3.0, 0.0, 1.0)
		b.tint = Color(1.0, 0.8, 0.6).lerp(Color(0.33, 0.3, 0.27), burnt)
		b.tint.a = clampf((1.7 - t) * 2.6, 0.0, 1.0)
		b.edge = Color(1.0, 0.5, 0.12, 0.7 - burnt * 0.7)
	d._scar(at + Vector2(0, size.y * 0.1), "crack", size.x * lerpf(0.9, 1.4, w), Color.WHITE)
	d._scar(at + Vector2(0, size.y * 0.1), "scorch", size.x * lerpf(1.7, 2.3, w), Color(1.0, 0.5, 0.1))
	await d._wait(0.5)
	Sfx.play("debris", 1.0, -4.0)
	d._smoke_puff(at + Vector2(0, -20), size.x * 1.5, Color(0.2, 0.19, 0.17))
	await d._wait(0.45)


# ── Nebula ───────────────────────────────────────────────────────────────────

static func _stardust(d: Node, v: Node2D, col: Color) -> void:
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	await _blow(d, v, WORDS.stardust, col.lightened(0.35), 1.2)
	Sfx.play("effect", 0.55, -2.0)
	var bits: Node2D = Bits.cut(v, 5, 7, 0.4)
	bits.secs = 1.05
	bits.shade = 0.16
	const HOLD := 0.52
	for b in bits.bits:
		b.spin = randf_range(-1.6, 1.6)
		b.h = randf_range(4.0, 26.0)
		b.wait = randf() * 0.12 + b.home.length() / size.length() * 0.22
	bits.step = func(b: Dictionary, delta: float, t: float) -> void:
		var glow := clampf(t * 4.0, 0.0, 1.0)
		b.tint = Color.WHITE.lerp(Color(1.25, 1.15, 1.5), glow * 0.7)
		b.edge = Color(col.lightened(0.6), glow * 0.38)
		if t < HOLD + b.wait:   # weightless: apart, turning slowly
			var apart := 1.0 + 0.55 * (1.0 - exp(-t * 5.0))
			b.at = b.home * apart + Vector2(0, -b.h * minf(t * 2.0, 1.0))
			b.rot += b.spin * delta
			b.v = b.at
			return
		var pull := clampf((t - HOLD - b.wait) / 0.24, 0.0, 1.0)   # then in, round and round
		var fall := pull * pull * pull
		b.at = (b.v as Vector2).rotated(fall * 3.6) * (1.0 - fall)
		b.rot += (b.spin + 14.0 * pull) * delta
		b.k = 1.0 - 0.9 * fall
		b.tint.a = 1.0 - fall * 0.7
	var hole := Node2D.new()   # the point they're drawn into
	hole.position = at
	hole.z_index = v.z_index + 1
	var st := {"r": 0.0, "ring": 0.0}
	hole.draw.connect(func():
		for i in 5:
			hole.draw_arc(Vector2.ZERO, st.r * (1.15 + i * 0.16), i * 0.9 + st.ring, i * 0.9 + st.ring + 4.4, 40, Color(col.lightened(0.5 - i * 0.1), 0.75 - i * 0.14), 3.5 - i * 0.5, true)
		hole.draw_circle(Vector2.ZERO, st.r, Color(0.02, 0.0, 0.05)))
	v.get_parent().add_child(hole)
	var t: Tween = hole.create_tween().set_parallel()
	t.tween_method(func(x: float):
		st.r = 24.0 * sin(PI * minf(x, 0.96)) * (1.0 + 0.4 * x)
		st.ring = x * 16.0
		hole.queue_redraw(), 0.0, 1.0, 0.72).set_delay(0.32)
	Sfx.play("riser", 0.75, -5.0)
	await d._wait(1.02)
	hole.queue_free()
	# ...and it goes out
	Sfx.play("boom", 1.3, -5.0)
	Sfx.play("shimmer", 1.2, -4.0)
	d._light_burst(at, col, 0.9)
	d.shake(10.0)
	d._shockwave(at, 0.6)
	d._ring(at, col.lightened(0.5), 2.0)
	d._burst(at, col.lightened(0.4), 46, 520.0, 1.1, -60.0)
	d._burst(at, Color.WHITE, 16, 260.0, 0.7, 0.0)
	var sky := _mark(d, "stars", at)
	if sky:
		_blot(sky, "dot", Vector2.ZERO, Vector2.ONE * size.x * 2.1, Color(col.darkened(0.2), 0.3), d._add_mat)
		var stars: Array = []
		var dir := randf() * TAU
		var p := Vector2.from_angle(dir + PI) * size.x * 0.6
		for i in 7:
			stars.append(p)
			p += Vector2.from_angle(dir + randf_range(-1.0, 1.0)) * size.x * randf_range(0.16, 0.3)
		var lines := Line2D.new()
		lines.points = PackedVector2Array(stars)
		lines.width = 1.6
		lines.default_color = Color(col.lightened(0.6), 0.45)
		lines.antialiased = true
		sky.add_child(lines)
		for q in stars:
			_blot(sky, "dot", q, Vector2.ONE * 26.0, Color(col.lightened(0.3), 0.7), d._add_mat)
			_twinkle(_blot(sky, "dot", q, Vector2.ONE * randf_range(8, 14), Color.WHITE, d._add_mat), 0.35, randi_range(6, 12))
	await d._wait(0.2)


# ── Wildcard ─────────────────────────────────────────────────────────────────

static func _fold(d: Node, v: Node2D) -> void:
	var gold := Color(1.0, 0.82, 0.35)
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	await _blow(d, v, WORDS.fold, gold, 1.1)
	Sfx.play("shuffle", 1.3, -2.0)
	const N := 7
	var bits: Node2D = Bits.cut(v, N, 1, 0.0)   # (dealt into strips, each turning over)
	bits.secs = 0.5
	for b in bits.bits:
		b.wait = b.u.x * 0.22
	bits.step = func(b: Dictionary, _delta: float, t: float) -> void:
		var x := clampf((t - b.wait) / 0.13, 0.0, 1.0)
		b.at = b.home + Vector2(0, -26.0 * sin(PI * x))
		b.k = 1.0 - 0.75 * x
		b.tint = Color(1, 1, 1, 1.0 - x * x)
		b.edge = Color(gold, 0.9 * minf(1.0, t * 8.0) * (1.0 - x))
	for col in [Color(0.85, 0.1, 0.12), Color(0.1, 0.08, 0.1), gold]:   # (chips)
		d._burst(at, col, 9, 420.0, 0.7, 700.0)
	var table := _mark(d, "cards", at)
	for i in N:
		var c: Control = d._playing_card(i)
		c.pivot_offset = Vector2(28, 70)
		c.position = at + Vector2(((i + 0.5) / N - 0.5) * size.x, 0) - c.pivot_offset + Vector2(0, 30)
		c.scale = Vector2(0.0, 1.0)
		c.modulate.a = 0.0
		var fan := (i - (N - 1) / 2.0) * 0.27
		var t: Tween = c.create_tween()
		t.tween_interval(0.08 + 0.22 * (i + 0.5) / N)
		t.tween_property(c, "modulate:a", 1.0, 0.02)
		t.tween_property(c, "scale:x", 1.0, 0.1)
		t.tween_property(c, "rotation", fan, 0.17).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)   # (a hand, fanned)
		t.parallel().tween_property(c, "position", at - c.pivot_offset + Vector2(0, 40), 0.17).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		t.tween_interval(0.16 + 0.03 * (N - i))
		# Thrown in: they skid out over the table, and some stay lying there
		var out := at + Vector2.from_angle(TAU * i / N + randf_range(-0.3, 0.3)) * Vector2(randf_range(90.0, 170.0), randf_range(50.0, 95.0)) - c.size / 2.0
		var turn := randf_range(-2.6, 2.6)
		t.tween_property(c, "position", out, 0.42).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		t.parallel().tween_property(c, "rotation", turn, 0.42).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
		t.parallel().tween_property(c, "scale", Vector2.ONE * 0.8, 0.42)
		if table and i % 2 == 0:
			t.tween_callback(func():
				c.z_index = 0
				c.reparent(table)
				c.modulate = Color(0.72, 0.7, 0.72))
		else:
			t.tween_property(c, "modulate:a", 0.0, 0.25)
			t.tween_callback(c.queue_free)
	d._ring(at, gold, 1.3)
	await d._wait(0.62)
	Sfx.play("whoosh", 1.4, -6.0)
	Sfx.play("karat", 0.9, -8.0)
	await d._wait(0.42)


# ── Underworld ───────────────────────────────────────────────────────────────

static func _rift(d: Node, v: Node2D) -> void:
	var violet := Color(0.72, 0.32, 1.0)
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	if absf(sin(v.rotation)) > 0.7:
		size = Vector2(size.y, size.x)
	var foot := at + Vector2(0, size.y * 0.34)
	await _blow(d, v, "", violet, 0.8)
	Sfx.play("slam", 0.5, -2.0)
	Sfx.play("riser", 0.45, -6.0)
	var z := v.z_index
	var rift: ColorRect = d._fx_rect(d.FX_RIFT, foot, Vector2(size.x * 2.4, size.y * 1.1), {"color": violet, "seed": randf() * 50.0, "gain": 0.85}, d.cards_layer, z - 2)
	var rm: ShaderMaterial = rift.material
	d.create_tween().tween_method(func(x: float): rm.set_shader_parameter("open", x), 0.0, 1.0, 0.3).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	var hole := Rect2(foot - Vector2(size.x * 0.78, size.y * 0.13), Vector2(size.x * 1.56, size.y * 0.26))
	var pit := _pit(d, hole, z - 1, Color(0.03, 0.0, 0.06), violet, 0.24)
	d._burst(foot, violet, 18, 260.0, 0.7, -80.0)
	# Hands come up out of it and take hold
	var body: Node2D = Bits.sink(v, hole)
	var arms := Node2D.new()
	arms.position = at
	arms.z_index = z + 1
	d.cards_layer.add_child(arms)
	var st := {"reach": 0.0, "down": 0.0, "a": 1.0}
	var grips: Array = []
	for i in 5:
		var side := -1.0 if i % 2 == 0 else 1.0
		grips.append([Vector2((i - 2) * size.x * 0.27, size.y * 0.36), Vector2(side * size.x * randf_range(0.36, 0.5), size.y * (-0.34 + 0.15 * i)), side, randf_range(0.8, 1.15)])
	arms.draw.connect(func():
		for g in grips:
			_arm(arms, g[0], (g[1] as Vector2) + Vector2(0, st.down), g[2], clampf(st.reach * 1.25 - 0.12 * g[3], 0.0, 1.0), size.x * 0.075 * g[3], Color(violet, st.a), hole.end.y - at.y))
	var up: Tween = d.create_tween()
	up.tween_method(func(x: float):
		st.reach = x
		arms.queue_redraw(), 0.0, 1.0, 0.24).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	await UI.ended(up)
	d.shake(9.0)
	Sfx.play("hit", 0.6, -6.0)
	d._stamp(_over(d, v), WORDS.rift, violet.lightened(0.35))
	# Down, a pull at a time; the last one takes it under
	var deep: float = size.y * 0.95
	var from := 0.0
	for pull in [0.16, 0.42, 1.0]:
		Sfx.play("slam", 0.7 - 0.1 * pull, -8.0)
		d.shake(5.0 + 5.0 * pull)
		d._ring(foot, violet, 0.7)
		var secs := 0.15 if pull < 1.0 else 0.26
		var t: Tween = d.create_tween()
		t.tween_method(func(x: float):
			st.down = x * deep
			body.at = Vector2(sin(x * 24.0) * 4.0, x * deep)
			body.rot = v.rotation + sin(x * 17.0) * 0.07
			body.tint = Color.WHITE.lerp(Color(0.5, 0.3, 0.75), x)
			arms.queue_redraw(), from, pull, secs).set_trans(Tween.TRANS_BACK if pull < 1.0 else Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT if pull < 1.0 else Tween.EASE_IN)
		await UI.ended(t)
		from = pull
		if pull < 1.0:
			await d._wait(0.07)
	body.queue_free()
	arms.queue_free()
	# It shuts
	Sfx.play("slam", 0.45)
	Sfx.play("boom", 0.7, -6.0)
	d.shake(lerpf(10.0, 20.0, v.weight))
	pit.create_tween().tween_property(pit, "scale", Vector2(1.0, 0.0), 0.1)
	d.get_tree().create_timer(0.15).timeout.connect(pit.queue_free)
	d._souls(foot, violet, 16)
	d._flame_burst(foot, size.x * 1.5, Color(1.0, 0.82, 1.0), violet, 0.45)
	var close: Tween = d.create_tween()
	close.tween_method(func(x: float): rm.set_shader_parameter("heat", x), 1.0, 0.0, 0.7)
	close.tween_callback(rift.queue_free)
	var crack := _mark(d, "rift", foot)
	if crack:
		var pts := PackedVector2Array()
		for i in 13:
			var u := i / 12.0 * 2.0 - 1.0
			pts.append(Vector2(u * size.x * 0.75, randf_range(-1.0, 1.0) * 10.0 * (1.0 - absf(u))))
		_blot(crack, "dot", Vector2.ZERO, Vector2(size.x * 1.9, size.y * 0.55), Color(0.02, 0.0, 0.04, 0.6))
		for layer in [[13.0, Color(0.02, 0.0, 0.05, 0.9), null], [9.0, Color(violet, 0.5), d._add_mat], [3.0, violet.lightened(0.6), d._add_mat]]:
			var l := Line2D.new()
			l.points = pts
			l.width = layer[0]
			var thin := Curve.new()
			thin.add_point(Vector2(0, 0.05))
			thin.add_point(Vector2(0.5, 1.0))
			thin.add_point(Vector2(1, 0.05))
			l.width_curve = thin
			l.default_color = layer[1]
			l.material = layer[2]
			l.antialiased = true
			crack.add_child(l)
			if layer[2]:
				_twinkle(l, 0.4, 8)
	await d._wait(0.2)


## An arm of shadow from down in the hole to where it holds on, with its hand. grow: 0 to 1, how far up it has come.
static func _arm(on: Node2D, from: Vector2, grip: Vector2, side: float, grow: float, thick: float, col: Color, floor_y: float) -> void:
	if grow <= 0.01 or grip.y > floor_y + 30.0:
		return
	var elbow := from.lerp(grip, 0.5) + Vector2(side * thick * 4.5, 0)
	var pts := PackedVector2Array()
	for i in 13:
		var u := i / 12.0 * grow
		var p := from.lerp(elbow, u).lerp(elbow.lerp(grip, u), u)
		if p.y <= floor_y:
			pts.append(p)
	if pts.size() < 2:
		return
	var wrist := pts[pts.size() - 1]
	var way := (wrist - pts[pts.size() - 2]).normalized()
	for pass_ in 2:   # (a rim of light, then the dark inside it)
		var grow_by := 3.0 if pass_ == 0 else 0.0
		var ink := Color(col.lightened(0.25), col.a * 0.9) if pass_ == 0 else Color(0.09, 0.02, 0.15, col.a)
		for i in pts.size() - 1:
			var u := float(i) / pts.size()
			on.draw_line(pts[i], pts[i + 1], ink, thick * lerpf(1.7, 0.95, u) + grow_by * 1.6, true)
			on.draw_circle(pts[i + 1], (thick * lerpf(1.7, 0.95, u) + grow_by * 1.4) * 0.5, ink)
		on.draw_circle(wrist, thick * 0.95 + grow_by * 0.6, ink)
		if grow > 0.7:
			var close := clampf((grow - 0.7) / 0.3, 0.0, 1.0)
			for f in 4:   # the fingers, closing over the edge
				var a := (f - 1.5) * 0.42
				var knuckle := wrist + way.rotated(a) * thick * 1.5
				var tip := knuckle + way.rotated(a - side * 1.25 * close).normalized() * thick * 1.7
				on.draw_line(wrist, knuckle, ink, thick * 0.6 + grow_by, true)
				on.draw_line(knuckle, tip, ink, thick * 0.42 + grow_by, true)
				on.draw_circle(knuckle, thick * 0.3 + grow_by * 0.5, ink)


## A hole in the ground seen at a slant, opening.
static func _pit(d: Node, hole: Rect2, z: int, dark: Color, rim: Color, secs: float) -> Node2D:
	var n := Node2D.new()
	n.position = hole.get_center()
	n.z_index = z
	var pts := PackedVector2Array()
	for i in 48:
		pts.append(Vector2.from_angle(TAU * i / 48.0) * hole.size / 2.0)
	n.draw.connect(func():
		for i in 4:
			n.draw_colored_polygon(Transform2D(0.0, Vector2.ONE * (1.0 + 0.05 * (4 - i)), 0.0, Vector2.ZERO) * pts, Color(rim, 0.16))
		n.draw_colored_polygon(pts, dark)
		n.draw_colored_polygon(Transform2D(0.0, Vector2(0.86, 0.7), 0.0, Vector2(0, hole.size.y * 0.1)) * pts, Color(0, 0, 0, 0.55))
		var ring := pts.duplicate()
		ring.append(ring[0])
		n.draw_polyline(ring, Color(rim.lightened(0.4), 0.9), 2.5, true))
	d.cards_layer.add_child(n)
	n.scale = Vector2(0.1, 0.0)
	n.create_tween().tween_property(n, "scale", Vector2.ONE, secs).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	return n


# ── Pirates ──────────────────────────────────────────────────────────────────

static func _sink(d: Node, v: Node2D) -> void:
	var sea := Color(0.2, 0.85, 0.8)
	var foam := Color(0.85, 1.0, 0.98)
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	if absf(sin(v.rotation)) > 0.7:
		size = Vector2(size.y, size.x)
	var foot := at + Vector2(0, size.y * 0.36)
	await _blow(d, v, WORDS.sink, Color(0.35, 0.95, 0.85), 0.9)
	Sfx.play("splash", 0.7, -1.0)
	var z := v.z_index
	var hole := Rect2(foot - Vector2(size.x * 1.0, size.y * 0.19), Vector2(size.x * 2.0, size.y * 0.38))
	var pool := _pit(d, hole, z - 1, Color(0.02, 0.2, 0.25, 0.95), sea, 0.26)
	d._water_spray(foot, size.x * 0.7, 26, sea, foam)
	var swirl := Node2D.new()   # (the water turning round it, and foam where it goes in)
	swirl.position = foot
	swirl.z_index = z - 1
	var st := {"a": 0.0, "t": 0.0}
	swirl.draw.connect(func():
		for i in 4:
			var r := Vector2(size.x * (0.34 + 0.2 * i), size.y * (0.065 + 0.04 * i))
			for j in 3:
				var arc := PackedVector2Array()
				for q in 13:
					arc.append(Vector2.from_angle(j * TAU / 3.0 + i * 0.7 - st.t * (9.0 - i * 1.4) + q * 0.115) * r)
				swirl.draw_polyline(arc, Color(foam if i == 0 else sea.lightened(0.3), (0.85 - 0.16 * i) * st.a), 4.5 - i * 0.8, true))
	d.cards_layer.add_child(swirl)
	var body: Node2D = Bits.sink(v, hole)
	body.under = Color(0.1, 0.5, 0.55, 0.3)
	d._bubbles(at, size)
	# It lists, its stern comes up, and it slides down on its nose
	var list := 1.0 if randf() < 0.5 else -1.0
	var start: float = v.rotation
	var down: Tween = d.create_tween()
	down.tween_method(func(x: float):
		var tip := smoothstep(0.0, 0.42, x)
		var slide := pow(clampf((x - 0.3) / 0.7, 0.0, 1.0), 1.9)
		body.rot = start + list * (0.62 * tip + 0.1 * sin(x * 13.0) * (1.0 - x))
		body.at = Vector2(list * size.x * 0.12 * tip, -size.y * 0.09 * sin(PI * minf(x * 1.6, 1.0)) + slide * size.y * 1.32)
		body.tint = Color.WHITE.lerp(Color(0.55, 0.85, 0.9), slide)
		body.under.a = 0.32 * (1.0 - slide)
		st.a = minf(1.0, x * 5.0)
		st.t = x
		swirl.queue_redraw(), 0.0, 1.0, 1.0)
	d.get_tree().create_timer(0.3).timeout.connect(func(): Sfx.play("creak", 0.6, -3.0))
	await UI.ended(down)
	body.queue_free()
	# The last of its air
	Sfx.play("splash", 1.15, -3.0)
	d._water_spray(foot, size.x * 0.4, 20, sea, foam)
	d._ring(foot, sea, 1.1)
	d.shake(7.0)
	var fade: Tween = swirl.create_tween().set_parallel()
	fade.tween_property(swirl, "modulate:a", 0.0, 0.3)
	fade.tween_property(pool, "modulate:a", 0.0, 0.5)
	fade.chain().tween_callback(func():
		swirl.queue_free()
		pool.queue_free())
	var puddle := _mark(d, "puddle", foot)
	if puddle:
		var shape := PackedVector2Array()
		var wob := randf() * 9.0
		for i in 40:
			var a := TAU * i / 40.0
			shape.append(Vector2.from_angle(a) * Vector2(size.x * 0.85, size.y * 0.24) * (1.0 + 0.09 * sin(a * 3.0 + wob) + 0.06 * sin(a * 5.0 - wob)))
		var life := {"t": 0.0}
		puddle.draw.connect(func():
			puddle.draw_colored_polygon(shape, Color(0.03, 0.22, 0.26, 0.62))
			var line := shape.duplicate()
			line.append(line[0])
			puddle.draw_polyline(line, Color(sea.lightened(0.3), 0.5), 2.0, true)
			var shine := PackedVector2Array()
			for q in 14:
				shine.append(Vector2.from_angle(PI * 1.12 + q * 0.05) * Vector2(size.x * 0.66, size.y * 0.17))
			puddle.draw_polyline(shine, Color(1, 1, 1, 0.5), 3.0, true)
			for r in 2:
				var x := fposmod(life.t * 0.45 + r * 0.5, 1.0)
				var rip := PackedVector2Array()
				for q in 29:
					rip.append(Vector2.from_angle(TAU * q / 28.0) * Vector2(size.x * 0.55, size.y * 0.15) * x)
				puddle.draw_polyline(rip, Color(foam, 0.5 * (1.0 - x)), 1.8, true))
		puddle.create_tween().tween_method(func(x: float):
			life.t = x
			puddle.queue_redraw(), 0.0, 12.0, 12.0)
	await d._wait(0.2)


# ── Neutral ──────────────────────────────────────────────────────────────────

static func _knockout(d: Node, v: Node2D) -> void:
	var at := v.position
	var size: Vector2 = v.SIZE * v.scale
	var w: float = v.weight
	d._comic_burst(at + Vector2(0, -size.y * 0.2), "KO!", true)
	await _blow(d, v, "", Color.WHITE, 1.0)
	Sfx.play("slam", 0.8)
	d._action_lines(at, 12)
	var away := 1.0 if at.y > d.DIVIDER_Y else -1.0   # (back toward its owner's side)
	var side := 1.0 if randf() < 0.5 else -1.0
	var land := at + Vector2(side * lerpf(110.0, 70.0, w), away * lerpf(105.0, 70.0, w))
	d._speed_lines(at, (land - at).normalized(), 9)
	# Up, over and over, and flat on its back: it bounces once
	var spin: float = v.rotation + side * TAU * 1.12
	var rest: Vector2 = v.scale
	var t: Tween = d.create_tween().set_parallel()
	t.tween_property(v, "position", land, 0.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_property(v, "rotation", spin, 0.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_method(func(x: float): v.scale = rest * (1.0 + 0.42 * sin(PI * x)), 0.0, 1.0, 0.42)
	await UI.ended(t)
	Sfx.play("slam", lerpf(1.1, 0.75, w), -2.0)
	d.shake(lerpf(6.0, 16.0, w))
	d._ground_burst(land, v, w)
	v.kick(Vector2(side, away), 26.0)
	d._dizzy_stars(land + Vector2(0, -size.y * 0.3), size.x * 0.45)
	# The chalk goes round where it stood
	var chalk := _mark(d, "chalk", at)
	if chalk:
		chalk.rotation = v.home_rot + randf_range(-0.05, 0.05)
		var rim: PackedVector2Array = _outline(size * 0.98)
		var lines: Array = []
		for i in 2:
			var l := Line2D.new()
			l.width = 5.5 if i == 0 else 2.5
			l.default_color = Color(0.93, 0.93, 0.88, 0.5 if i == 0 else 0.8)
			l.joint_mode = Line2D.LINE_JOINT_ROUND
			l.position = Vector2(randf_range(-1.5, 1.5), randf_range(-1.5, 1.5))
			l.antialiased = true
			chalk.add_child(l)
			lines.append(l)
		chalk.create_tween().tween_method(func(x: float):
			for l in lines:
				l.points = rim.slice(0, maxi(2, roundi(x * rim.size()))), 0.0, 1.0, 0.55)
		var count := int(d._scars.get_meta("evidence", 0)) + 1
		d._scars.set_meta("evidence", count)
		var tent := Node2D.new()   # (and its number, as at any scene of a crime)
		tent.position = Vector2(size.x * 0.34, size.y * 0.36).rotated(-chalk.rotation)
		tent.rotation = -chalk.rotation
		var font := UI.font_of("title")
		tent.draw.connect(func():
			tent.draw_colored_polygon(PackedVector2Array([Vector2(-15, 12), Vector2(19, 12), Vector2(25, 17), Vector2(-9, 17)]), Color(0, 0, 0, 0.35))
			tent.draw_colored_polygon(PackedVector2Array([Vector2(-10, -16), Vector2(10, -16), Vector2(15, 13), Vector2(-15, 13)]), Color(0.98, 0.79, 0.12))
			tent.draw_line(Vector2(-10, -16), Vector2(10, -16), Color(1, 0.95, 0.6), 2.0)
			tent.draw_string(font, Vector2(-15, 9), str(count), HORIZONTAL_ALIGNMENT_CENTER, 30, 22, Color(0.08, 0.07, 0.05)))
		chalk.add_child(tent)
		tent.scale = Vector2.ZERO
		tent.create_tween().tween_property(tent, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT).set_delay(0.5)
	await d._wait(0.32)
	var out: Tween = d.create_tween().set_parallel()
	out.tween_property(v, "modulate", Color(0.4, 0.38, 0.37, 0.0), 0.3)
	out.tween_property(v, "scale", rest * 0.9, 0.3)
	await UI.ended(out)


## A card's outline drawn by hand, in chalk.
static func _outline(size: Vector2) -> PackedVector2Array:
	var out := PackedVector2Array()
	var h := size / 2.0
	var r := 9.0
	var corners := [[Vector2(h.x - r, -h.y + r), -PI / 2], [Vector2(h.x - r, h.y - r), 0.0], [Vector2(-h.x + r, h.y - r), PI / 2], [Vector2(-h.x + r, -h.y + r), PI]]
	var pts: Array = []
	for c in corners:
		for i in 5:
			pts.append(c[0] + Vector2.from_angle(c[1] + i * PI / 8.0) * r)
	pts.append(pts[0])
	for i in pts.size() - 1:
		var n := maxi(1, int(pts[i].distance_to(pts[i + 1]) / 7.0))
		for q in n:
			out.append(pts[i].lerp(pts[i + 1], float(q) / n) + Vector2(randf_range(-1.1, 1.1), randf_range(-1.1, 1.1)))
	out.append(out[0])
	return out
