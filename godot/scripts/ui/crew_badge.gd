extends Control
## A crew's badge: its tag on a shape in its colour (backend/economy/crews.js: tag, color, shape 0-5).
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/crew_badge.gd")
const SHAPES := 6
const COLORS := ["#e23b3b", "#ff8a2a", "#ffd23e", "#4fd06a", "#28c9c0", "#3f8cff", "#9a5bff", "#ff5fb0", "#c9ced8", "#6b7487"]

var crew := {}


static func make(c: Dictionary, side := 64.0) -> Control:
	var me := Self.new()
	me.crew = c
	me.custom_minimum_size = Vector2(side, side)
	me.size = Vector2(side, side)
	me.mouse_filter = Control.MOUSE_FILTER_IGNORE
	me.tooltip_text = str(c.get("name", ""))
	return me


static func tint(c: Dictionary) -> Color:
	return CardDB.clan_color(str(c.get("color", "")), UI.GOLD)


## A shape's outline, about the middle, 1 = half the badge.
static func outline(shape: int) -> PackedVector2Array:
	var p := PackedVector2Array()
	match shape:
		1:   # a round one
			for i in 40:
				p.append(Vector2.from_angle(TAU * i / 40.0) * 0.92)
		2:   # a star of eight points
			for i in 16:
				p.append(Vector2.from_angle(TAU * i / 16.0 - PI / 2.0) * (1.0 if i % 2 == 0 else 0.74))
		3:   # a diamond
			p = [Vector2(0, -1), Vector2(1, 0), Vector2(0, 1), Vector2(-1, 0)]
		4:   # a six-sided sign
			for i in 6:
				p.append(Vector2.from_angle(TAU * i / 6.0) * 0.98)
		5:   # a flag, torn at the bottom
			p = [Vector2(-0.9, -0.85), Vector2(0.9, -0.85), Vector2(0.9, 0.62), Vector2(0.6, 0.9), Vector2(0.3, 0.58), Vector2(0, 0.95), Vector2(-0.3, 0.58), Vector2(-0.6, 0.9), Vector2(-0.9, 0.62)]
		_:   # a shield
			p = [Vector2(-0.86, -0.8), Vector2(0, -0.96), Vector2(0.86, -0.8), Vector2(0.84, 0.1), Vector2(0.56, 0.6), Vector2(0, 0.98), Vector2(-0.56, 0.6), Vector2(-0.84, 0.1)]
	return p


func _draw() -> void:
	var half := minf(size.x, size.y) / 2.0
	var mid := size / 2.0
	var col := tint(crew)
	var shape := outline(int(crew.get("shape", 0)))
	for layer in [[1.0, Color(0.02, 0.02, 0.05)], [0.92, col.lightened(0.35)], [0.84, Color(0.02, 0.02, 0.05)], [0.78, col.darkened(0.18)]]:
		var pts := PackedVector2Array()
		for v in shape:
			pts.append(mid + v * half * layer[0])
		draw_colored_polygon(pts, layer[1])
		pts.append(pts[0])
		draw_polyline(pts, layer[1], 1.0, true)
	var tag := str(crew.get("tag", "?"))
	var f := UI.font_of("title")
	var px := int(half * (0.86 if tag.length() <= 2 else 0.66 if tag.length() == 3 else 0.52))
	var w := f.get_string_size(tag, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
	var at := mid + Vector2(-w / 2.0, (f.get_ascent(px) - f.get_descent(px)) / 2.0)
	draw_string_outline(f, at, tag, HORIZONTAL_ALIGNMENT_LEFT, -1, px, maxi(3, int(half * 0.16)), Color(0.02, 0.02, 0.05))
	draw_string(f, at, tag, HORIZONTAL_ALIGNMENT_LEFT, -1, px, Color.WHITE)
