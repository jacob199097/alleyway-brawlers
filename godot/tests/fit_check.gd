extends RefCounted
## Finds words that don't fit, on whatever is on the screen: running out of their box, over other words, cut short, or off
## the screen. The screens tour asks after every picture (screens_tour.gd _shot) and prints what it finds ("FIT ...").
## Words are measured by their capitals, not the line they stand on, so what's reported can be seen.

const SLACK := 2.0      # (pixels let off)

static var _said := {}
static var _boxes: Array = []   # [box, its sheet, where, how many had been drawn before it]


## Each thing found on the screen that hasn't been said yet.
static func look(root: Node) -> Array[String]:
	var found: Array[String] = []
	var words: Array = []       # [what's written, where on the screen, the box it's in, its node]
	var screen := Rect2(-Game.wide.margin, (root.get_viewport() as Viewport).get_visible_rect().size)   # (a phone's is wider than the frame)
	_boxes.clear()
	_walk(root, 1.0, words, found, screen)
	# Half under a box laid over it (all of it under, nobody sees)
	for w in words:
		for b in _boxes:
			if b[0].is_ancestor_of(w[3]) or w[3].get_viewport() != b[0].get_viewport():
				continue
			if (b[3] <= int(w[4]) or b[1] != _sheet(w[3])) and not _side_panel(b[0], w[3]):
				continue
			for r in w[1]:
				var hid: Rect2 = r.intersection(b[2])
				if hid.size.x > 3.0 and hid.size.y > 3.0 and hid.get_area() < r.get_area() * 0.97:
					_say(found, "UNDER", w[3], '"%s" is partly under a box (%s)' % [_short(w[0]), _path(b[0])])
					break
	for i in words.size():
		for j in range(i + 1, words.size()):
			var a: Array = words[i]
			var b: Array = words[j]
			if a[2] != b[2] or a[0] == b[0]:   # (the same words twice: a glow behind them)
				continue
			for ra in a[1]:
				for rb in b[1]:
					var both: Rect2 = ra.intersection(rb)
					if both.size.x > SLACK and both.size.y > SLACK:
						_say(found, "OVER", a[3], '"%s" and "%s" cross, %d x %d px (%s)' % [_short(a[0]), _short(b[0]), both.size.x, both.size.y, _path(b[3])])
						break
	return found


static func _walk(n: Node, alpha: float, words: Array, found: Array[String], screen: Rect2) -> void:
	if n is CanvasItem:
		if not n.visible:
			return
		alpha *= n.modulate.a
		if alpha < 0.3:
			return
	elif n is CanvasLayer and not n.visible:
		return
	elif n is SubViewport:
		return
	var s = n.get_script()
	if s and str(s.resource_path).ends_with("card_view.gd"):   # (cards have their own ways)
		return
	if (n is Panel or n is PanelContainer or n is Button) and alpha > 0.6 and not (n is Button and n.flat):
		var look: StyleBox = n.get_theme_stylebox("normal" if n is Button else "panel")
		if look is not StyleBoxEmpty and not (look is StyleBoxFlat and look.bg_color.a < 0.5):
			_boxes.append([n, _sheet(n), n.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, n.size), words.size()])
	if n is Label and n.text.strip_edges() != "":
		_label(n, alpha * n.self_modulate.a, words, found, screen)
	elif n is RichTextLabel and n.text.strip_edges() != "":
		_rich(n, found, screen)
	elif n is Button and n.text.strip_edges() != "":
		_button(n, found)
	for c in n.get_children():
		_walk(c, alpha, words, found, screen)


static func _label(l: Label, alpha: float, words: Array, found: Array[String], screen: Rect2) -> void:
	var font: Font = l.label_settings.font if l.label_settings and l.label_settings.font else l.get_theme_font("font")
	var size: int = l.label_settings.font_size if l.label_settings else l.get_theme_font_size("font_size")
	var ink: Color = l.label_settings.font_color if l.label_settings else l.get_theme_color("font_color")
	if alpha * ink.a < 0.25:
		return
	# Each line's capitals, in the label
	var lines: Array = []
	var total := l.text.length()
	for i in total:
		if l.text[i] in [" ", "\n", "\t"]:
			continue
		var b := l.get_character_bounds(i)
		if b.size.x <= 0.0:
			continue
		var r := Rect2(b.position.x, b.position.y + font.get_ascent(size) - size * 0.7, b.size.x, size * 0.7)
		if not lines.is_empty() and absf(lines[-1].position.y - r.position.y) < 1.0:
			lines[-1] = lines[-1].merge(r)
		else:
			lines.append(r)
	if lines.is_empty():
		return
	var all: Rect2 = lines[0]
	for r in lines:
		all = all.merge(r)
	# Cut short
	if (l.clip_text or l.text_overrun_behavior != TextServer.OVERRUN_NO_TRIMMING) and l.autowrap_mode == TextServer.AUTOWRAP_OFF:
		var wide := font.get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
		if wide > l.size.x + SLACK:
			_say(found, "CUT", l, '"%s" needs %d px, has %d' % [_short(l.text), wide, l.size.x])
	elif l.get_visible_line_count() < l.get_line_count():
		_say(found, "CUT", l, '"%s" shows %d of %d lines' % [_short(l.text), l.get_visible_line_count(), l.get_line_count()])
	if absf(l.get_global_transform_with_canvas().get_rotation()) > 0.001:   # (lettering at a slant)
		return
	var where: Array = []
	for r in lines:
		where.append(l.get_global_transform_with_canvas() * (r as Rect2))
	var box := _box(l)
	var scroll := _scroll(l)
	if box:
		_out_of(found, l, l.text, l.get_global_transform_with_canvas() * all, box, scroll)
	var on := l.get_global_transform_with_canvas() * all
	if scroll == null and not screen.grow(SLACK).encloses(on) and screen.intersects(on):
		_say(found, "OFF", l, '"%s" runs off the screen: %s' % [_short(l.text), on])
	if scroll:   # (what's scrolled away is nobody's business)
		var seen := scroll.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, scroll.size)
		where = where.filter(func(r): return seen.encloses(r))
	if not where.is_empty():
		words.append([l.text, where, box if box else _sheet(l), l, words.size()])


static func _out_of(found: Array[String], n: Control, text: String, on: Rect2, box: Control, scroll: Control) -> void:
	var b := box.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, box.size)
	if absf(box.get_global_transform_with_canvas().get_rotation()) > 0.001:
		return
	var out := maxf(maxf(b.position.x - on.position.x, on.end.x - b.end.x), maxf(b.position.y - on.position.y, on.end.y - b.end.y))
	if scroll and scroll.is_ancestor_of(n) and box.is_ancestor_of(scroll):   # (only across: down, it scrolls)
		var s := scroll.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, scroll.size)
		out = maxf(s.position.x - on.position.x, on.end.x - s.end.x)
	if out > SLACK:
		_say(found, "OUT", n, '"%s" is %d px out of its box (%s, %d x %d)' % [_short(text), out, box.name, b.size.x, b.size.y])


static func _rich(l: RichTextLabel, found: Array[String], screen: Rect2) -> void:
	if not l.scroll_active and not l.fit_content and l.get_content_height() > l.size.y + 4.0:
		_say(found, "CUT", l, '"%s" is %d px high in %d' % [_short(l.get_parsed_text()), l.get_content_height(), l.size.y])
	var on := l.get_global_transform_with_canvas() * Rect2(0, 0, minf(l.size.x, l.get_content_width()), minf(l.size.y, l.get_content_height()))
	var box := _box(l)
	if box and on.has_area():
		_out_of(found, l, l.get_parsed_text(), on.grow(-3.0), box, _scroll(l))
	elif on.has_area() and _scroll(l) == null and not screen.grow(SLACK).encloses(on) and screen.intersects(on):
		_say(found, "OFF", l, '"%s" runs off the screen: %s' % [_short(l.get_parsed_text()), on])


static func _button(b: Button, found: Array[String]) -> void:
	var size := b.get_theme_font_size("font_size")
	var wide := 0.0
	if not b.clip_text and b.text_overrun_behavior == TextServer.OVERRUN_NO_TRIMMING:   # (it can't be smaller than its words)
		wide = -10000.0
	for line in b.text.split("\n"):
		wide = wide if wide < 0.0 else maxf(wide, b.get_theme_font("font").get_string_size(line, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x)
	if b.icon:
		var most := b.get_theme_constant("icon_max_width")
		wide += (b.size.y * 0.6 if b.expand_icon else float(mini(b.icon.get_width(), most) if most > 0 else b.icon.get_width())) + b.get_theme_constant("h_separation")
	if b.autowrap_mode == TextServer.AUTOWRAP_OFF and wide > b.size.x - 4.0:
		_say(found, "CUT", b, 'button "%s" needs %d px, has %d' % [_short(b.text), wide, b.size.x])
	var box := _box(b)
	if box and not b.flat:
		_out_of(found, b, b.text, b.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, b.size), box, _scroll(b))


## The nearest thing round it that's drawn as a box.
static func _box(n: Control) -> Control:
	var p := n.get_parent()
	while p:
		if p is Panel or p is PanelContainer or p is Button:
			return p
		if p is ColorRect and p.color.a > 0.3 and p.size.y > 20.0:
			return p
		p = p.get_parent()
	return null


## What's drawn as one sheet with it: a screen, or something laid over the whole of one.
static func _sheet(n: Control) -> Node:
	var p := n.get_parent()
	while p:
		if p.get_script() != null or p is CanvasLayer or (p is Control and p.size.x > 1700.0 and p.size.y > 780.0):
			return p
		p = p.get_parent()
	return null


## A match's side panels stand over the board for good: a word on the board mustn't go under one, mid-attack either.
static func _side_panel(box: Control, word: Control) -> bool:
	return word.get_canvas_layer_node() == null and "/HUD/UI/" in str(box.get_path()) and box.size.y > 100.0


static func _scroll(n: Node) -> Control:
	var p := n.get_parent()
	while p:
		if p is ScrollContainer or (p is Control and p.clip_contents):
			return p
		p = p.get_parent()
	return null


static func _short(s: String) -> String:
	return s.replace("\n", " / ").left(48)


## Where it is: the last few names, and the script of the screen it's on.
static func _path(n: Node) -> String:
	var bits := PackedStringArray()
	var p := n
	while p and bits.size() < 4:
		bits.insert(0, str(p.name))
		p = p.get_parent()
	p = n
	while p and (p.get_script() == null or str(p.get_script().resource_path) == ""):
		p = p.get_parent()
	return "%s in %s" % ["/".join(bits), str(p.get_script().resource_path).get_file() if p else "?"]


static func _say(found: Array[String], kind: String, n: Node, what: String) -> void:
	var key := kind + what.left(60)
	if _said.has(key):
		return
	_said[key] = true
	found.append("%s %s | %s" % [kind, what, _path(n)])
