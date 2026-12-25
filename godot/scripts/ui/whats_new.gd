extends RefCounted
## What's New (data/patch_notes.json), laid out like the inside cover of a comic: a leader printed down the left, and each
## version's notes beside them, a line each with a picture of what it's about. The main menu opens it once a version, and
## whenever its version number is clicked.

const W := 1440.0
const COVER := 400.0

## The versions after `seen` up to `mine` ("" seen: just `mine`), newest first: [{version, notes}].
static func since(seen: String, mine: String) -> Array:
	var all = JSON.parse_string(FileAccess.get_file_as_string("res://data/patch_notes.json"))
	if not all is Array:
		return []
	return all.filter(func(e):
		var v := str(e.get("version", ""))
		if newer(v, mine):
			return false   # (not out yet)
		return v == mine if seen == "" else newer(v, seen))


## The last so many versions.
static func latest(count := 8) -> Array:
	var all = JSON.parse_string(FileAccess.get_file_as_string("res://data/patch_notes.json"))
	return all.slice(0, count) if all is Array else []


## a > b, for versions like "0.6.1".
static func newer(a: String, b: String) -> bool:
	var x := a.split(".")
	var y := b.split(".")
	for i in maxi(x.size(), y.size()):
		var p := int(x[i]) if i < x.size() else 0
		var q := int(y[i]) if i < y.size() else 0
		if p != q:
			return p > q
	return false


static func open(parent: Control, versions: Array) -> Control:
	if versions.is_empty():
		return null
	var dlg := UI.dialog(parent, "WHAT'S NEW", "", [["GOT IT", func(): pass, UI.GREEN]], UI.BLUE)
	var p: Control = dlg.get_child(0)
	var col: VBoxContainer = p.get_child(0)
	var tall := UI.low(720, 560)
	var page := HBoxContainer.new()
	page.add_theme_constant_override("separation", 26)
	col.add_child(page)
	col.move_child(page, 1)
	page.add_child(_cover(Vector2(COVER, tall), str(versions[0].get("version", ""))))
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(W - COVER - 60.0, tall)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	page.add_child(scroll)
	var list := VBoxContainer.new()
	list.custom_minimum_size = Vector2(W - COVER - 84.0, 0)
	list.add_theme_constant_override("separation", 12)
	scroll.add_child(list)
	var rows: Array = []
	for i in versions.size():
		if i > 0:
			var gap := Control.new()
			gap.custom_minimum_size = Vector2(0, 10)
			list.add_child(gap)
		var head := _version(str(versions[i].get("version", "")), i == 0)
		list.add_child(head)
		rows.append(head)
		for n in versions[i].get("notes", []):
			var row := _note(str(n), W - COVER - 84.0)
			list.add_child(row)
			rows.append(row)
	UI.stagger(rows.slice(0, 12), 0.12, 0.045)
	p.reset_size()
	p.position = (UI.frame() - p.get_combined_minimum_size()) / 2
	p.pivot_offset = p.get_combined_minimum_size() / 2
	UI.fit(p, UI.frame().y - 20.0)
	return dlg


## The cover: a leader's art printed in their clan's ink (ghost.gdshader, standing still), with the version stamped over it.
static func _cover(size_: Vector2, version: String) -> Control:
	var c := Control.new()
	c.custom_minimum_size = size_
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var leaders := UI._avatar_cards(func(x): return x.get("cardType") == "leader")
	if not leaders.is_empty():
		var id := str(leaders[randi() % leaders.size()])
		var art: Texture2D = CardDB.art(id)
		var ink: Color = CardDB.clan(str(CardDB.get_card(id).get("clan", ""))).get("color", UI.BLUE)
		if art:
			var s := art.get_size()
			var framed: Dictionary = load("res://scripts/duel/clan_entrance.gd").picture(CardDB.get_card(id))   # (its picture, and where the face is)
			var window: Rect2 = framed.get("window", Rect2(Vector2(0.062, 0.127) * s, Vector2(0.876, 0.432) * s))
			var face: Array = framed.get("face", [])
			var from := Rect2(window.position, Vector2(window.size.y * size_.x / size_.y, window.size.y))
			from.position.x += clampf(window.size.x * (float(face[0]) if face.size() == 3 else 0.5) - from.size.x / 2.0, 0.0, maxf(0.0, window.size.x - from.size.x))
			var pic := Control.new()
			pic.size = size_
			pic.mouse_filter = Control.MOUSE_FILTER_IGNORE
			var m := ShaderMaterial.new()
			m.shader = preload("res://shaders/ghost.gdshader")
			var look := {"size": size_, "here": 0.78, "calm": 1.0, "dots": 11.0, "fade": 0.66, "ink": Color(ink.darkened(0.93), 1.0), "mid": Color(ink.darkened(0.35), 1.0), "lit": Color(ink.lightened(0.66), 1.0)}
			for k in look:
				m.set_shader_parameter(k, look[k])
			pic.material = m
			pic.draw.connect(func():
				var pts := PackedVector2Array([Vector2(16, 0), Vector2(size_.x, 0), size_, Vector2(0, size_.y), Vector2(0, 16)])
				var uvs := PackedVector2Array()
				for q in pts:
					uvs.append((from.position + q / size_ * from.size) / s)
				pic.draw_polygon(pts, PackedColorArray([Color.WHITE]), uvs, art))
			c.add_child(pic)
	var stamp := UI.label(version, 84, Color.WHITE, true)
	stamp.label_settings.font = UI.font_of("title")
	stamp.label_settings.outline_size = 16
	stamp.label_settings.outline_color = Color(0.02, 0.02, 0.06, 0.95)
	stamp.size = Vector2(size_.x, 100)
	stamp.position = Vector2(0, size_.y - 150)
	stamp.pivot_offset = stamp.size / 2.0
	stamp.rotation_degrees = -4.0
	stamp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	c.add_child(stamp)
	var under := UI.label("THIS IS THE NEWEST VERSION", 20, UI.GOLD, true)
	under.label_settings.outline_size = 8
	under.label_settings.outline_color = Color(0.02, 0.02, 0.06, 0.95)
	under.size = Vector2(size_.x, 30)
	under.position = Vector2(0, size_.y - 46)
	under.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	c.add_child(under)
	return c


static func _version(v: String, first: bool) -> Control:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 14)
	h.add_child(UI.label(v, 32, UI.GOLD if first else Color(0.72, 0.75, 0.9), true))
	var line := Control.new()
	line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.draw.connect(func():
		var c := UI.GOLD if first else UI.STEEL
		line.draw_polygon(PackedVector2Array([Vector2(0, line.size.y / 2 - 1), Vector2(line.size.x, line.size.y / 2 - 1), Vector2(line.size.x, line.size.y / 2 + 1), Vector2(0, line.size.y / 2 + 1)]),
			PackedColorArray([Color(c, 0.8), Color(c, 0.0), Color(c, 0.0), Color(c, 0.8)])))
	h.add_child(line)
	return h


## One note: a picture of what it's about, what it's called (the words before its colon) and what it says.
static func _note(text: String, wide: float) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	var pic := UI.icon(UI.about(text), 44)
	if pic:
		pic.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		row.add_child(pic)
	var words := RichTextLabel.new()
	words.bbcode_enabled = true
	words.fit_content = true
	words.mouse_filter = Control.MOUSE_FILTER_PASS
	words.custom_minimum_size = Vector2(wide - 64.0, 44)
	words.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	words.add_theme_font_size_override("normal_font_size", UI.text_size(21))
	words.add_theme_font_size_override("bold_font_size", UI.text_size(22))
	words.add_theme_font_override("bold_font", UI.font())
	var at := text.find(": ")
	if at > 0 and at <= 46:
		words.text = "[b][color=#f4d35e]%s[/color][/b]  %s" % [text.left(at).to_upper().replace("[", "[lb]"), text[at + 2].to_upper() + text.substr(at + 3).replace("[", "[lb]")]
	else:
		words.text = text.replace("[", "[lb]")
	row.add_child(words)
	return row
