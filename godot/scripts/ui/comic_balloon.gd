extends Control
## A speech balloon, a shout, a caption or a sound effect on a comic page (cutscene.gd). Its shape is drawn by hand-ish
## maths: a fat oval whose tail bends to the speaker's mouth, a spiky one for a shout, a wavering one for a ghost, a
## black one for what isn't anyone, a square one for a machine, a yellow box for the narrator.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/comic_balloon.gd")
const LETTERS := preload("res://fonts/ComicNeue-Bold.ttf")
const LOUD := preload("res://fonts/Bangers-Regular.ttf")
const INK := Color(0.03, 0.025, 0.05)
const FILL := {"say": Color("fffdf6"), "shout": Color("fffdf6"), "tell": Color("ffe59a"), "void": Color("0c0716"), "ghost": Color(0.90, 0.96, 1.0, 0.94), "machine": Color("dff6ff")}
const TYPE := 29                        # the letters' size
const CPS := 85.0

var kind := "say"
var tail := Vector2.INF                 # where the tail points, in here (INF: none)
var col := Color.WHITE                  # the speaker's clan
var _text: RichTextLabel
var type := TYPE                        # its letters' size: a page's, or smaller over a match (duel/foe_talk.gd)
var _k := 1.0                           # and how big the rest of it is beside a page's
var _seed := 0
var _count := 0


## How big a balloon for these words is, w wide inside.
static func measure(words: String, w: float, shape := "say", letters := TYPE) -> Vector2:
	var pad := padding(shape) * letters / float(TYPE)
	var s := LETTERS.get_multiline_string_size(words.to_upper(), HORIZONTAL_ALIGNMENT_CENTER, w, letters)
	return Vector2(minf(w, s.x + 6.0), s.y + 4.0) + pad * 2.0


static func padding(shape: String) -> Vector2:
	return {"tell": Vector2(20, 13), "machine": Vector2(26, 20), "shout": Vector2(56, 42)}.get(shape, Vector2(38, 27))


static func make(words: String, shape: String, who: String, colour: Color, rect: Rect2, mouth := Vector2.INF, letters := TYPE) -> Control:
	var b := Self.new()
	b.type = letters
	b._k = letters / float(TYPE)
	b.kind = shape
	b.col = colour
	b.position = rect.position
	b.size = rect.size
	b.pivot_offset = rect.size / 2.0
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b._seed = hash(words) % 1000
	b.tail = mouth - rect.position if mouth != Vector2.INF else mouth
	var pad := padding(shape) * b._k
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.scroll_active = false
	t.clip_contents = false
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	t.autowrap_mode = TextServer.AUTOWRAP_WORD
	t.position = pad - Vector2(6, 6)
	t.size = rect.size - pad * 2.0 + Vector2(12, 12)
	t.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	t.add_theme_font_override("normal_font", LETTERS)
	t.add_theme_font_size_override("normal_font_size", letters)
	t.add_theme_constant_override("line_separation", 0)
	t.add_theme_color_override("default_color", Color("e9dcff") if shape == "void" else Color("0b3b55") if shape == "machine" else INK)
	t.text = ("%s" if shape == "tell" else "[center]%s[/center]") % _stress(words, shape)
	t.visible_ratio = 0.0
	b.add_child(t)
	b._text = t
	b._count = words.length()
	if who != "":
		b.add_child(_tag(who, colour, shape, b._k))
	return b


## The words the script shouts (in capitals) stand out, as everything is in capitals here.
static func _stress(words: String, shape: String) -> String:
	var out: Array = []
	var all := words == words.to_upper()
	for w in words.replace("[", "(").replace("]", ")").split(" "):
		var bare := w.rstrip(".,!?:;'\"").lstrip("'\"")
		var loud := not all and bare.length() > 1 and bare == bare.to_upper() and bare != bare.to_lower() and not bare.contains("-")
		out.append("[color=%s]%s[/color]" % ["#ff7ad9" if shape == "void" else "#c4122f", w.to_upper()] if loud else w.to_upper())
	return " ".join(out)


## Whose it is, on a slip across its top edge.
static func _tag(who: String, colour: Color, shape: String, k := 1.0) -> Control:
	var l := Label.new()
	l.text = " %s " % who.to_upper()
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_override("font", LOUD)
	l.add_theme_font_size_override("font_size", roundi(25 * k))
	l.add_theme_color_override("font_color", Color.WHITE if colour.get_luminance() < 0.62 else INK)
	var s := StyleBoxFlat.new()
	s.bg_color = colour
	s.border_color = INK
	s.set_border_width_all(3)
	s.skew = Vector2(0.16, 0)
	s.content_margin_left = 6
	s.content_margin_right = 6
	s.content_margin_top = 0
	s.content_margin_bottom = 1
	s.anti_aliasing = true
	l.add_theme_stylebox_override("normal", s)
	l.position = Vector2(30 if shape != "machine" else 14, -17 if shape != "shout" else 2) * k
	l.rotation = -0.025
	return l


func pop() -> void:
	scale = Vector2.ONE * 0.6
	modulate.a = 0.0
	var t := create_tween().set_parallel()
	t.tween_property(self, "modulate:a", 1.0, 0.08)
	t.tween_property(self, "scale", Vector2.ONE, 0.26).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## How much of it is lettered, by the clock: returns whether it's all there.
func letter(secs: float) -> bool:
	var share := clampf(secs * CPS / maxf(1.0, _count), 0.0, 1.0)
	_text.visible_ratio = share
	return share >= 1.0


func _process(_d: float) -> void:
	if kind in ["ghost", "void"]:
		queue_redraw()


func _outline(grow: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	var c := size / 2.0
	var r := c + Vector2.ONE * grow
	if kind == "tell" or kind == "machine":
		var cut := 0.0 if kind == "tell" else 14.0
		if cut == 0.0:
			return PackedVector2Array([c + Vector2(-r.x, -r.y), c + Vector2(r.x, -r.y), c + r, c + Vector2(-r.x, r.y)])
		return PackedVector2Array([c + Vector2(-r.x + cut, -r.y), c + Vector2(r.x, -r.y), c + Vector2(r.x, r.y - cut), c + Vector2(r.x - cut, r.y), c + Vector2(-r.x, r.y), c + Vector2(-r.x, -r.y + cut)])
	if kind == "shout":
		var n := clampi(int((size.x + size.y) / 44.0), 14, 34)
		for i in n * 2:
			var a := TAU * i / (n * 2.0)
			var k := (1.0 + 0.10 * _rand(i)) if i % 2 == 0 else 0.86 - 0.05 * _rand(i)
			out.append(c + _fat(a, 3.2) * (r * k))
		return out
	var time := Time.get_ticks_msec() / 1000.0
	for i in 72:
		var a := TAU * i / 72.0
		var wob := 0.0
		if kind == "ghost":
			wob = 0.018 * sin(a * 9.0 + time * 2.2)
		elif kind == "void":
			wob = 0.022 * sin(a * 7.0 - time * 1.6) + 0.012 * sin(a * 13.0 + time * 2.7)
		out.append(c + _fat(a, 2.9) * (r * (1.0 + wob)))
	return out


## A point on a fat oval (n: 2 a true one, more is squarer), a radius of 1.
func _fat(a: float, n: float) -> Vector2:
	var v := Vector2(cos(a), sin(a))
	return Vector2(signf(v.x) * pow(absf(v.x), 2.0 / n), signf(v.y) * pow(absf(v.y), 2.0 / n))


func _rand(i: int) -> float:
	return fposmod(sin((i + _seed) * 12.9898) * 43758.5453, 1.0)


func _tail_shape(grow: float) -> PackedVector2Array:
	if tail == Vector2.INF or kind == "tell":
		return PackedVector2Array()
	var c := size / 2.0
	var way := tail - c
	if absf(way.x) < size.x * 0.4 and absf(way.y) < size.y * 0.4:
		return PackedVector2Array()
	# It leaves the balloon on the side the speaker is, and stops short of the mouth
	var root := c + Vector2(clampf(way.x, -size.x * 0.26, size.x * 0.26), clampf(way.y, -size.y * 0.22, size.y * 0.22))
	var dir := (tail - root).normalized()
	var tip := root + dir * minf((tail - root).length() * 0.80, (size * 0.5 * dir.abs()).length() + 120.0 * _k)
	var side := dir.orthogonal() * (17.0 * _k + grow)
	if kind == "machine":
		var m := root.lerp(tip, 0.72)
		return PackedVector2Array([root + side, m + side * 0.35 + dir.orthogonal() * 10.0, tip + dir * grow * 2.0, m - side * 0.5, root - side])
	var bend := dir.orthogonal() * (14.0 if _seed % 2 == 0 else -14.0) * _k
	var out := PackedVector2Array()
	for i in 9:
		var t := i / 8.0
		out.append(root.lerp(tip + dir * grow * 2.2, t) + bend * sin(t * PI) + side * (1.0 - t))
	for i in range(8, -1, -1):
		var t := i / 8.0
		out.append(root.lerp(tip + dir * grow * 2.2, t) + bend * sin(t * PI) - side * (1.0 - t))
	return out


func _draw() -> void:
	var fill: Color = FILL.get(kind, FILL.say)
	var edge := Color("9a5cff") if kind == "void" else Color("7fb4ff") if kind == "ghost" else INK
	if kind == "tell":
		draw_rect(Rect2(Vector2(6, 7), size), Color(INK, 0.55))
	for pass_i in 2:
		var g := 4.0 if pass_i == 0 else 0.0
		var c := edge if pass_i == 0 else fill
		var t := _tail_shape(g)
		if t.size() > 2 and not Geometry2D.triangulate_polygon(t).is_empty():
			draw_colored_polygon(t, c)
			draw_polyline(t, c, 1.5, true)
		var o := _outline(g)
		draw_colored_polygon(o, c)
		o.append(o[0])
		draw_polyline(o, c, 1.5, true)
