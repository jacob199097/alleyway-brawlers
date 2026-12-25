extends Control
## Two crews head to head: the torn panel (shaders/crew_clash.gdshader), their badges, names and stars. The tear sits by the
## score. On the battle screen (screens/crew_battle.gd), small on the crew's (crew.gd) and after a match (post_match.gd).
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/crew_clash.gd")
const Badge := preload("res://scripts/ui/crew_badge.gd")

var us := {}
var them := {}
var _mat: ShaderMaterial
var _sheet: ColorRect
var _count := {}   # "us" / "them": the label its stars are on


## us, them: {name, tag, color, shape, stars}. subs: a line under each name ("" for none).
static func make(ours: Dictionary, theirs: Dictionary, room: Vector2, subs := ["", ""]) -> Control:
	var me := Self.new()
	me.us = ours
	me.them = theirs
	me.custom_minimum_size = room
	me.size = room
	me.mouse_filter = Control.MOUSE_FILTER_IGNORE
	me._build(room, subs)
	return me


## A star with an ink edge; hollow when it wasn't won.
static func star(ci: CanvasItem, at: Vector2, r: float, on := true, col := Color("ffd23e")) -> void:
	for layer in [[1.24, Color(0.02, 0.02, 0.05)], [1.0, col if on else Color(0.16, 0.16, 0.22)], [0.62, col.lightened(0.45) if on else Color(0.1, 0.1, 0.15)]]:
		var pts := PackedVector2Array()
		for i in 10:
			pts.append(at + Vector2.from_angle(TAU * i / 10.0 - PI / 2.0) * r * float(layer[0]) * (1.0 if i % 2 == 0 else 0.47))
		ci.draw_colored_polygon(pts, layer[1])


## A row of `of` stars, `n` of them won.
static func stars(n: int, of := 3, r := 13.0) -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(of * r * 2.5, r * 2.6)
	c.size = c.custom_minimum_size
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.draw.connect(func():
		for i in of:
			star(c, Vector2(r * 1.25 + i * r * 2.5, r * 1.35), r, i < n))
	return c


## Where the tear is for a score: level at 0-0, never quite at an end.
static func meet(a: int, b: int) -> float:
	return 0.5 if a + b == 0 else clampf(0.5 + 0.30 * (a - b) / float(maxi(a + b, 6)), 0.24, 0.76)


func _build(room: Vector2, subs: Array) -> void:
	var tall := room.y
	_sheet = ColorRect.new()
	_sheet.size = room
	_sheet.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_mat = ShaderMaterial.new()
	_mat.shader = load("res://shaders/crew_clash.gdshader")
	_mat.set_shader_parameter("size", room)
	_mat.set_shader_parameter("left_col", Badge.tint(us))
	_mat.set_shader_parameter("right_col", Badge.tint(them))
	_mat.set_shader_parameter("split", 0.5)
	_mat.set_shader_parameter("dots", clampf(tall / 15.0, 6.0, 14.0))
	_mat.set_shader_parameter("calm", 1.0 if Game.photosafe() else 0.0)
	_sheet.material = _mat
	add_child(_sheet)
	var side := tall * 0.80
	var pad := tall * 0.26
	var big := tall >= 130.0
	for who in ["us", "them"]:
		var c: Dictionary = us if who == "us" else them
		var left: bool = who == "us"
		var badge := Badge.make(c, side)
		badge.position = Vector2(pad if left else room.x - pad - side, (tall - side) / 2.0)
		add_child(badge)
		# Its stars, near the middle
		var n := UI.label("0", int(tall * (0.50 if big else 0.56)), Color.WHITE, true)
		n.label_settings.font = UI.font_of("title")
		n.label_settings.outline_size = int(tall * 0.09)
		n.label_settings.outline_color = Color(0.02, 0.02, 0.05)
		n.size = Vector2(tall * 0.95, tall)
		n.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		n.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT if left else HORIZONTAL_ALIGNMENT_LEFT
		add_child(n)
		_count[who] = n
		var pip := Control.new()
		pip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var r := tall * 0.15
		pip.draw.connect(func(): star(pip, Vector2.ZERO, r))
		add_child(pip)
		_count[who + "_star"] = pip
		if not big:
			continue
		var name_l := UI.label(str(c.get("name", "?")), int(tall * 0.21), Color.WHITE, true)
		name_l.label_settings.font = UI.font_of("title")
		name_l.label_settings.outline_size = 10
		name_l.label_settings.outline_color = Color(0.02, 0.02, 0.05, 0.9)
		var sub := UI.label(str(subs[0 if left else 1]), 19, Color(1, 1, 1, 0.82))
		sub.label_settings.outline_size = 6
		sub.label_settings.outline_color = Color(0.02, 0.02, 0.05, 0.8)
		var wide := room.x * 0.30
		for l in [name_l, sub]:
			l.size = Vector2(wide, 0)
			l.clip_text = true
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT if left else HORIZONTAL_ALIGNMENT_RIGHT
			add_child(l)
			l.position.x = pad + side + 20.0 if left else room.x - pad - side - 20.0 - wide
		name_l.position.y = tall * 0.5 - (tall * 0.24 if str(subs[0]) + str(subs[1]) != "" else tall * 0.14)
		sub.position.y = tall * 0.5 + tall * 0.05
	_at(0.5)


## The tear and the two scores beside it, at 0..1 across.
func _at(split: float) -> void:
	_mat.set_shader_parameter("split", split)
	var x := size.x * split
	var gap := size.y * (0.30 if size.y >= 130.0 else 0.42)
	var r := size.y * 0.15
	_count.us.position = Vector2(x - gap - r * 2.6 - _count.us.size.x, 0)
	_count.us_star.position = Vector2(x - gap - r * 0.9, size.y / 2.0)
	_count.them.position = Vector2(x + gap + r * 2.6, 0)
	_count.them_star.position = Vector2(x + gap + r * 0.9, size.y / 2.0)


## The scores count up and the tear is pushed to where they put it. from: what our score was before (a star just won).
func play(delay := 0.2, from := 0) -> void:
	var a := int(us.get("stars", 0))
	var b := int(them.get("stars", 0))
	var began := meet(from, b) if from > 0 else 0.5
	_at(began)
	if from > 0:
		_count.us.text = str(from)
		_count.them.text = str(b)
		UI.count_up(_count.us, from, a, 0.6)
	else:
		UI.count_up(_count.us, 0, a, 0.8)
		UI.count_up(_count.them, 0, b, 0.8)
	var t := create_tween()
	t.tween_interval(delay)
	t.tween_method(_at, began, meet(a, b), 0.9).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
