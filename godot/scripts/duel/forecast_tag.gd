## What an attack would do to this target, slapped on it like a comic's caption while you aim (forecast.gd works it out,
## duel.gd _forecast puts them up): what happens to it, and the Morale it costs. The one under the arrow comes forward and
## shows the numbers too.
extends Node2D

const GOOD := Color("2fbf71")
const BAD := Color("e63946")
const EVEN := Color("ffb52a")
const WIN := Color("ffe14d")
const INK := Color("0a0810")
const W := 132.0

var near := false: set = set_near   # the arrow is on it
var col := GOOD
var _top := ""
var _low := ""
var _sum := ""   # (only up close)
var _note := ""
var _win := false
var _k := 1.0
var _grow: Tween


## f: forecast.of's answer; k: how big its card is drawn; late: seconds until it pops up
func setup(f: Dictionary, k := 1.0, late := 0.0) -> void:
	_k = k
	_win = f.win
	var words: Array = {"ko": ["K.O.", GOOD], "down": ["DOWNS IT", GOOD], "saved": ["HOLDS ON", EVEN], "blocked": ["BLOCKED", BAD],
		"lost": ["YOU LOSE", BAD], "tie": ["BOTH GO DOWN" if f.mine != "ko" else "BOTH FALL", EVEN], "direct": ["DIRECT HIT", GOOD],
		"influence": ["INFLUENCE", GOOD], "leader_down": ["DEFEATED", GOOD]}.get(f.result, ["", GOOD])
	_top = words[0]
	col = words[1]
	if f.result == "blocked" and f.cost == 0:
		col = EVEN
	if f.cost > 0:
		_low = "YOU  -%d" % f.cost
	elif f.hurt > 0:
		_low = "-%d MORALE" % f.hurt
	elif f.result in ["influence", "leader_down"]:
		_low = "%d → %d" % [f.def, maxi(0, f.def - f.att)]
	if _win:
		_top = "FINISH IT!"
		col = WIN
	if f.vs in ["ATK", "DEF"]:
		_sum = "%d ATK  vs  %d %s" % [f.att, f.def, f.vs]
	if f.luck:
		_note = "LUCK DECIDES"
	elif f.hidden:
		_note = "WATCH THE FACE-DOWN CARDS"
	elif f.maybe:
		_note = "ITS EFFECTS MAY CHANGE THIS"
	elif f.mine != "" and f.result in ["ko", "down", "direct", "influence", "leader_down"]:
		_note = "YOURS GOES DOWN AFTER"
	z_index = 61
	rotation = deg_to_rad(randf_range(-4.0, -1.5))
	scale = Vector2.ZERO
	_grow = create_tween()
	_grow.tween_property(self, "scale", Vector2.ONE * _k, 0.2).set_delay(late).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	set_process(_win)


func set_near(on: bool) -> void:
	if on == near:
		return
	near = on
	z_index = 63 if on else 61
	if _grow and _grow.is_valid():
		_grow.kill()
	_grow = create_tween()
	_grow.tween_property(self, "scale", Vector2.ONE * _k * (1.22 if on else 1.0), 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	queue_redraw()


func leave() -> void:
	if _grow and _grow.is_valid():
		_grow.kill()
	_grow = create_tween()
	_grow.tween_property(self, "scale", Vector2.ZERO, 0.1)
	_grow.tween_callback(queue_free)


func _process(_delta: float) -> void:
	queue_redraw()   # (a winning blow's tag glows)


func _draw() -> void:
	var title := UI.font_of("title")
	var label := UI.font_of("label")
	var lines: Array = [[_top, title, 26 if _top.length() < 10 else 20]]
	if _low != "":
		lines.append([_low, label, 18])
	if near:
		if _sum != "":
			lines.append([_sum, label, 14])
		if _note != "":
			lines.append([_note, label, 12])
	var w := W
	var h := 8.0
	for l in lines:
		w = maxf(w, l[1].get_string_size(l[0], HORIZONTAL_ALIGNMENT_LEFT, -1, l[2]).x + 26.0)
		h += l[2] * 1.06
	var r := Rect2(-w / 2, -h / 2, w, h)
	var plate := _slanted(r, 9.0)
	draw_colored_polygon(_moved(_slanted(r.grow(3.0), 9.0), Vector2(4, 5)), Color(INK, 0.55))
	draw_colored_polygon(_slanted(r.grow(4.0), 9.0), INK)
	draw_colored_polygon(plate, INK.lerp(col, 0.26))
	# Its band of colour, with a comic's dots fading into the plate
	var band := _slanted(Rect2(r.position, Vector2(w, lines[0][2] * 1.06 + 5.0)), 6.0)
	var c := col
	if _win:
		c = col.lerp(Color.WHITE, 0.35 + 0.35 * sin(Time.get_ticks_msec() / 110.0))
	draw_colored_polygon(band, c)
	var y0: float = r.position.y + lines[0][2] * 1.06 + 5.0
	var x := r.position.x + 8.0
	while x < r.end.x - 6.0:
		draw_circle(Vector2(x, y0 + 1.0), 2.4, c)
		draw_circle(Vector2(x + 4.0, y0 + 5.0), 1.3, c)
		x += 8.0
	draw_polyline(plate + PackedVector2Array([plate[0]]), Color(1, 1, 1, 0.5 if near else 0.25), 1.2, true)
	var y := r.position.y + 2.0
	for i in lines.size():
		var l: Array = lines[i]
		var size: int = l[2]
		y += size * 1.06
		var at := Vector2(-w / 2, y - size * 0.12)
		if i == 0:
			draw_string(l[1], at, l[0], HORIZONTAL_ALIGNMENT_CENTER, w, size, INK)
			y += 3.0
		else:
			draw_string_outline(l[1], at, l[0], HORIZONTAL_ALIGNMENT_CENTER, w, size, 4, INK)
			draw_string(l[1], at, l[0], HORIZONTAL_ALIGNMENT_CENTER, w, size, Color.WHITE if i == 1 else Color(0.9, 0.9, 0.96))


static func _slanted(r: Rect2, by: float) -> PackedVector2Array:
	return PackedVector2Array([r.position + Vector2(by, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(by, 0), Vector2(r.position.x, r.end.y)])


static func _moved(p: PackedVector2Array, by: Vector2) -> PackedVector2Array:
	var out := PackedVector2Array()
	for v in p:
		out.append(v + by)
	return out
