extends RefCounted
## A sound lettered as comics letter them, slapped on: "KRAKK!". (No class_name: a patch can't add one. Use preload.)

const LOUD := preload("res://fonts/Bangers-Regular.ttf")
const INK := Color(0.03, 0.025, 0.05)


## words across `wide` pixels round `at` (at most `tall` high), leaning; it stays until it's freed.
static func slap(parent: Node, words: String, at: Vector2, wide: float, colour: Color, under := Color("c4122f"), tall := 210, lean := -0.11) -> Label:
	var big := clampi(int(wide / maxf(LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x, 1.0) * 100.0), 40, tall)
	var l := Label.new()
	l.text = words
	l.add_theme_font_override("font", LOUD)
	l.add_theme_font_size_override("font_size", big)
	l.add_theme_color_override("font_color", colour)
	l.add_theme_color_override("font_outline_color", INK)
	l.add_theme_constant_override("outline_size", int(big * 0.24))
	l.add_theme_color_override("font_shadow_color", under)
	l.add_theme_constant_override("shadow_offset_x", int(big * 0.05))
	l.add_theme_constant_override("shadow_offset_y", int(big * 0.07))
	l.add_theme_constant_override("shadow_outline_size", int(big * 0.24))
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var s := LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, big)
	l.size = s
	l.pivot_offset = s / 2.0
	l.position = at - s / 2.0
	l.rotation = lean
	parent.add_child(l)
	l.scale = Vector2.ONE * 2.2
	l.modulate.a = 0.0
	var t := l.create_tween().set_parallel()
	t.tween_property(l, "modulate:a", 1.0, 0.07)
	t.tween_property(l, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	return l


## A caption box: words in ink on a coloured strip, its corner at `at`.
static func caption(parent: Node, words: String, at: Vector2, size: int, paper: Color, ink := INK) -> Control:
	var font := preload("res://fonts/ComicNeue-Bold.ttf")
	var w := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, size)
	var p := Panel.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = paper
	sb.border_color = INK
	sb.set_border_width_all(4)
	sb.shadow_color = Color(0, 0, 0, 0.45)
	sb.shadow_size = 1
	sb.shadow_offset = Vector2(5, 6)
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.position = at
	p.size = w + Vector2(size * 1.0, size * 0.45)
	var l := Label.new()
	l.text = words
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", ink)
	l.size = p.size
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(l)
	parent.add_child(p)
	return p
