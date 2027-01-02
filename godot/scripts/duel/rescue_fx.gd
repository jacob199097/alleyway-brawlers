extends Node2D
## RESCUE: somebody swoops in. A cape sweeps across the character that was saved, from one corner to the other and
## away, its ragged hem streaming behind it, with ink folds and a bright edge (duel.gd _ev_rescue). Nobody is drawn in it: only
## what's seen of them. Comic colours, flat with black lines, like the hits' starbursts.
## (No class_name: a patch can't add one. Use preload.)

const SECS := 0.62          # from the first corner to gone
const LONG := 0.62          # how much of its way the cape is long
const STEPS := 22

var _size := 1.0
var _flip := 1.0            # -1: the far side of the table, so it goes up their way
var _cloth := Color("1d4fa8")
var _t := 0.0
var _hem := PackedFloat32Array()


## Over a card at `at` (half: half its size on the board); cloth: the cape's colour; up: -1 or 1, which way is away.
static func sweep(parent: Node, at: Vector2, half: Vector2, cloth: Color, up: float) -> Node2D:
	var n: Node2D = (load("res://scripts/duel/rescue_fx.gd") as GDScript).new()
	n.position = at
	n._size = half.y / 95.0
	n._flip = -up
	n._cloth = cloth
	n.z_index = 81
	for i in 5:
		n._hem.append(randf_range(0.35, 1.25))
	parent.add_child(n)
	return n


func _process(delta: float) -> void:
	_t += delta / SECS
	if _t >= 1.0:
		queue_free()
	queue_redraw()


## Where the one wearing it is, 0 to 1 along the way (a little past both corners), and which way that goes.
func _at(k: float) -> Vector2:
	var p := Vector2(-235, 150).bezier_interpolate(Vector2(-95, 215), Vector2(35, 10), Vector2(255, -230), k)
	return Vector2(p.x, p.y * _flip) * _size


func _draw() -> void:
	var head := ease(minf(1.0, _t * 1.25), 0.6) * 1.0
	var tail := maxf(0.0, head - LONG) if _t < 0.8 else lerpf(maxf(0.0, head - LONG), 1.0, (_t - 0.8) / 0.2)
	if head - tail < 0.03:
		return
	var left := PackedVector2Array()
	var right := PackedVector2Array()
	var folds := [PackedVector2Array(), PackedVector2Array(), PackedVector2Array()]
	for i in STEPS + 1:
		var k := lerpf(head, tail, float(i) / STEPS)
		var far := (head - k) / LONG              # 0 at the shoulders, 1 at the hem
		var way := (_at(k + 0.01) - _at(k - 0.01)).normalized()
		var out := way.orthogonal()
		var wide := lerpf(11.0, 92.0, pow(far, 0.7)) * _size
		var wave := sin(far * 7.5 - _t * 17.0) * 15.0 * far * _size
		var mid := _at(k) + out * wave
		left.append(mid + out * wide)
		right.append(mid - out * wide * (0.9 + 0.1 * sin(far * 11.0 - _t * 21.0)))
		for f in 3:
			if far > 0.12:
				folds[f].append(mid + out * wide * (-0.5 + 0.48 * f + 0.07 * sin(far * 9.0 + f * 2.0 - _t * 15.0)))
	# The hem: torn points, each of its own length, pulled back the way it came
	var back := (_at(tail) - _at(tail + 0.02)).normalized()
	var hem := PackedVector2Array()
	var a := left[-1]
	var b := right[-1]
	for i in _hem.size():
		var k0 := (i + 0.5) / _hem.size()
		hem.append(a.lerp(b, k0) + back * 46.0 * _hem[i] * _size * clampf((head - tail) / LONG, 0.0, 1.0))
		if i < _hem.size() - 1:
			hem.append(a.lerp(b, (i + 1.0) / _hem.size()) + back * 6.0 * _size)
	var gone := clampf((1.0 - _t) / 0.18, 0.0, 1.0)
	var ink := Color(0.03, 0.04, 0.09, gone)
	var body := left + hem
	var back_side := right.duplicate()
	back_side.reverse()
	body += back_side
	_fill(body, Color(_cloth, gone))
	# The lit side, and the folds
	var lit := PackedVector2Array()
	for i in left.size():
		lit.append(left[i])
	for i in range(left.size() - 1, -1, -1):
		lit.append(left[i].lerp(right[i], 0.3 + 0.1 * sin(i * 0.9)))
	_fill(lit, Color(_cloth.lightened(0.38), gone))
	for f in folds:
		if f.size() > 1:
			draw_polyline(f, Color(ink, 0.75 * gone), 3.0 * _size, true)
	body.append(body[0])
	draw_polyline(body, ink, 6.5 * _size, true)
	var trim := PackedVector2Array([a])
	trim.append_array(hem)
	trim.append(b)
	draw_polyline(trim, Color(1.0, 0.8, 0.34, gone), 4.0 * _size, true)
	# The one in it, too fast to see: a white streak at the front
	var way := (_at(head) - _at(head - 0.03)).normalized()
	var tip := _at(head) + way * 34.0 * _size
	var side := way.orthogonal() * 11.0 * _size
	var streak := PackedVector2Array([tip, _at(head) + side, _at(maxf(0.0, head - 0.16)), _at(head) - side])
	if gone > 0.0 and head < 0.999:
		_fill(streak, Color(1, 1, 1, 0.95 * gone))


## (A shape that crosses itself can't be filled: then only its lines are drawn, for that one frame.)
func _fill(points: PackedVector2Array, color: Color) -> void:
	if not Geometry2D.triangulate_polygon(points).is_empty():
		draw_colored_polygon(points, color)
