extends Control
## Everything that goes about in Story Mode's city by itself, over its picture (city_view.gd): cars and buses, the train, boats, people out for a
## walk, a helicopter and an airship, gulls, searchlights, sparks. Where they go is data/story_city.json, in metres (made by
## tools/blender/city_traffic.py); what they look like from every side is assets/city/city_movers.webp. The view's camera is in the data too, so all of it
## goes where the picture has its roads, and city_life.gdshader puts it behind whatever stands before it.
## (No class_name: a patch can't add one. Use preload.)

const LOOKS := "res://assets/city/city_movers.webp"
const SHAPE := 4608.0 / 2160.0           # the pictures'
const WINDOW := 1.24                     # metres walked in one go through the steps

var level: Callable                      # a district's id -> how much of its light is on
var town := "town"

var _live := {}                          # story_city.json
var _on := Vector2.ONE                   # the picture's size on the screen
var _eye := Vector3.ZERO
var _x := Vector3.RIGHT
var _y := Vector3.UP
var _z := Vector3.BACK
var _tan := 0.36
var _smoke: Array = []                   # where it rises from: [across, down, how near, how wide its mouth is, whose]
var _mouth := 1.0                        # the smallest one's
var _ways: Array = []                    # {at, near, big, turn, side, high, step, long, round, ends, who: [[kind, where along it, faster, back?, aside]], ...}
var _looks := {}                         # a kind -> {first, sides, steps, highs, ppm}
var _region: Array[Rect2] = []
var _foot := PackedVector2Array()
var _sheet: Texture2D
var _train := {}
var _smokes: Control
var _things: Control
var _glow: Control
var _t := 0.0
var _lean := Vector2.ZERO
var _seen := Vector2(-1e6, 1e6)          # what of the picture is on the screen, across
var _lit := 1.0
var _much := 1.0


func setup(live: Dictionary, view: Dictionary, on: Vector2, map: Texture2D, much: float) -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_live = live
	_on = on
	size = on      # (as big as the picture: Godot leaves out what a Control draws once its own place is off the screen)
	_much = much
	_smoke = view.get("smoke", [])
	for s in _smoke:
		_mouth = minf(_mouth, s[3])
	var cam: Dictionary = view.get("cam", {})
	if cam.is_empty():
		return
	_eye = _vec(cam.eye)
	_x = _vec(cam.x)
	_y = _vec(cam.y)
	_z = _x.cross(_y)
	_tan = float(cam.tan)
	_smokes = _layer(preload("res://shaders/city_smoke.gdshader"), map, _draw_smoke)
	_things = _layer(preload("res://shaders/city_life.gdshader"), map, _draw_things)
	_glow = _layer(preload("res://shaders/city_glow.gdshader"), map, _draw_glow)
	var movers: Dictionary = live.get("movers", {})
	if movers.is_empty() or not ResourceLoader.exists(LOOKS):
		return
	_sheet = UI.fetch(LOOKS)
	var small := _sheet.get_size() / Vector2(movers.sheet[0], movers.sheet[1])   # (phones have it smaller)
	for f in movers.frames:
		_region.append(Rect2(Vector2(f[0], f[1]) * small, Vector2(f[2], f[3]) * small))
		_foot.append(Vector2(f[4], f[5]))
	for k in movers.kinds:
		var q: Dictionary = movers.kinds[k]
		_looks[k] = {"first": int(q.first), "sides": int(q.sides), "steps": int(q.steps), "highs": q.high, "ppm": float(q.ppm)}
	var rnd := RandomNumberGenerator.new()
	rnd.seed = 11
	for w in live.get("ways", []):
		if w.what is String:
			_train = w
		else:
			_lay(w, rnd)


static func _vec(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _layer(shader: Shader, map: Texture2D, draws: Callable) -> Control:
	var c := Control.new()
	c.size = _on
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var m := ShaderMaterial.new()
	m.shader = shader
	m.set_shader_parameter("map", map)
	m.set_shader_parameter("on", _on)
	c.material = m
	c.draw.connect(draws)
	add_child(c)
	return c


## A place in the city -> where it is in the picture (0 to 1), how near (as the picture's map has it), and how much of the picture's height a metre is there.
func _see(p: Vector3) -> Vector4:
	var q := p - _eye
	var d := maxf(-q.dot(_z), 0.5)
	var k := 0.5 / (d * _tan)
	return Vector4(0.5 + q.dot(_x) * k / SHAPE, 0.5 - q.dot(_y) * k, 1.0 - clampf(log(maxf(d, 60.0) / 60.0) / log(15.0), 0.0, 1.0), k)


## Where that is on the screen, near things having slid past far ones.
func _put(at: Vector2, near: float) -> Vector2:
	return (at - _lean * (near - 0.35)) * _on


## A way, worked out for this view once: where each step of it is, how big things are there, and from which side they're seen.
func _lay(w: Dictionary, rnd: RandomNumberGenerator) -> void:
	var pts: Array = w.way
	var n := pts.size()
	var loop: bool = w["round"]
	var step := _vec(pts[0]).distance_to(_vec(pts[1]))
	var kind0: Dictionary = _looks.get(str(w.what[0]), {})
	if kind0.is_empty():
		return
	var at := PackedVector2Array()
	var near := PackedFloat32Array()
	var big := PackedFloat32Array()
	var turn := PackedFloat32Array()
	var side := PackedVector2Array()
	var high := PackedInt32Array()
	var most := 0.0
	for i in n + (1 if loop else 0):
		var p := _vec(pts[i % n])
		var go := (_vec(pts[(i + 1) % n]) if loop or i < n - 1 else p * 2.0 - _vec(pts[i - 1])) - (_vec(pts[posmod(i - 1, n)]) if loop or i > 0 else p)
		var s := _see(p)
		var back := _eye - p
		at.append(Vector2(s.x, s.y))
		near.append(s.z)
		big.append(s.w)
		if s.x > -0.05 and s.x < 1.05 and s.y > -0.05 and s.y < 1.08:
			most = maxf(most, s.w)
		var a := wrapf(atan2(go.y, go.x) - atan2(back.y, back.x), 0.0, TAU)
		if i > 0:   # (going on from the one before, so nothing spins round where the numbers start again)
			a = turn[i - 1] + wrapf(a - turn[i - 1], -PI, PI)
		turn.append(a)
		var off := _see(p + Vector3(go.y, -go.x, 0.0).normalized())
		side.append(Vector2(off.x - s.x, off.y - s.y))
		var up := rad_to_deg(asin(clampf(back.z / back.length(), -1.0, 1.0)))
		var best := 0
		for j in kind0.highs.size():
			if absf(float(kind0.highs[j]) - up) < absf(float(kind0.highs[best]) - up):
				best = j
		high.append(best)
	var folk: bool = kind0.steps > 1
	if most * _on.y * 2.0 < (7.0 if folk else 4.0):
		return   # (nowhere in this picture, or too small to see)
	var count := int(w.n)
	if _much < 1.0:
		count = 0 if folk else ceili(count * _much)
	var who: Array = []
	for j in count:
		var turned: bool = w.has("both") and j % 2 == 1
		who.append([_looks[str(w.what[j % w.what.size()])], (j + rnd.randf_range(0.0, 0.55)) / count, rnd.randf_range(0.82, 1.2) if folk else 1.0, turned, rnd.randf_range(-0.9, 0.9) if folk else 0.0,
			str(w.what[j % w.what.size()])])
	if count > 0:
		_ways.append({"at": at, "near": near, "big": big, "turn": turn, "side": side, "high": high, "step": step, "long": step * (n if loop else n - 1), "round": loop, "who": who, "speed": float(w.speed),
			"folk": folk, "lamps": w.has("lamps"), "beam": w.get("light", ""), "ends": 5.0 if folk else 70.0, "way": pts})


## Called by the view each frame. lean: how far near things have slid; from, to: what of the picture is on the screen, across.
func go(t: float, lean: Vector2, from: float, to: float) -> void:
	_t = t
	_lean = lean
	_seen = Vector2(from - 40.0, to + 40.0)
	_lit = float(level.call(town))
	for c in get_children():
		(c.material as ShaderMaterial).set_shader_parameter("lean", lean)
		c.queue_redraw()


## One of them, this far along its way: [where on the screen, how near, pixels a metre, which way it's seen, how high from, how much of it]
func _along(w: Dictionary, s: float) -> Array:
	var f := s / float(w.step)
	var i := clampi(int(f), 0, w.at.size() - 2)
	f = clampf(f - i, 0.0, 1.0)
	var near := lerpf(w.near[i], w.near[i + 1], f)
	var at: Vector2 = w.at[i].lerp(w.at[i + 1], f)
	return [_put(at, near), near, lerpf(w.big[i], w.big[i + 1], f) * _on.y, lerpf(w.turn[i], w.turn[i + 1], f), i,
		1.0 if w["round"] else clampf(minf(s, w.long - s) / w.ends, 0.0, 1.0)]


func _picture(kind: Dictionary, high: int, side: int, step: int, p: Vector2, big: float, col: Color) -> void:
	var i: int = kind.first + (mini(high, kind.highs.size() - 1) * kind.sides + posmod(side, kind.sides)) * kind.steps + step
	var k: float = big / kind.ppm
	var r := _region[i]
	var small: float = _sheet.get_width() / float(_live.movers.sheet[0])
	_things.draw_texture_rect_region(_sheet, Rect2(p - _foot[i] * k, r.size / small * k), r, col)


func _draw_things() -> void:
	if _sheet == null:
		return
	var light := 0.42 + 0.58 * _lit
	var puff := _puff()
	for w in _ways:
		if w.lamps:   # (under each of them)
			for one in w.who:
				var q := _along(w, fposmod(one[1] * w.long + _t * w.speed, w.long))
				if q[0].x > _seen.x and q[0].x < _seen.y:
					var r := Vector2(2.7, 1.25) * float(q[2])
					_things.draw_texture_rect(puff, Rect2(q[0] - r, r * 2.0), false, Color(q[1], 0.0, 0.0, 0.62))
		for one in w.who:
			var s := fposmod(one[1] * w.long + _t * w.speed * one[2], w.long)
			if one[3]:
				s = w.long - s
			var q := _along(w, s)
			var p: Vector2 = q[0]
			if p.x < _seen.x or p.x > _seen.y or q[5] <= 0.0:
				continue
			var kind: Dictionary = one[0]
			var big: float = q[2]
			var col := Color(q[1], light, 0.0, q[5])
			if w.folk:
				p += (w.side[q[4]] as Vector2) * float(one[4]) * _on
				var a: float = q[3] + (PI if one[3] else 0.0)
				_picture(kind, 0, roundi(a / TAU * kind.sides), posmod(int(_t * w.speed * one[2] / WINDOW * kind.steps + one[1] * 97.0), kind.steps), p, big, col)
				continue
			if not w.lamps:
				col.g = 0.92   # (out on the water and up in the air it's the moon's light)
				if w.beam == "" and not w["round"]:
					p.y += sin(_t * 1.1 + one[1] * 40.0) * 0.16 * big
			# (from one of its sides to the next in a blink: any longer and it's two of them)
			var turn: float = q[3] / TAU * kind.sides
			var i := floori(turn)
			var u := smoothstep(0.44, 0.56, turn - i)
			var high: int = w.high[q[4]]
			if u < 0.99:
				_picture(kind, high, i, 0, p, big, col)
			if u > 0.01:
				_picture(kind, high, i + 1, 0, p, big, Color(col, col.a * u))
			if w.beam != "":
				_rotor(p, big, float(q[1]))
	_draw_train(light)
	for flock in _live.get("gulls", []):
		_draw_gulls(flock)


## The helicopter's blades.
func _rotor(p: Vector2, big: float, near: float) -> void:
	var hub := p + Vector2(0.0, -3.55 * big)
	var disc := PackedVector2Array()
	for i in 20:
		disc.append(hub + Vector2(cos(TAU * i / 20.0) * 4.9, sin(TAU * i / 20.0) * 0.75) * big)
	_things.draw_colored_polygon(disc, Color(near, 0.35, 0.0, 0.16))
	for i in 2:
		var a := _t * 23.0 + PI * 0.5 * i
		var tip := Vector2(cos(a) * 4.9, sin(a) * 0.75) * big
		_things.draw_line(hub - tip, hub + tip, Color(near, 0.05, 0.0, 0.55), maxf(1.0, 0.16 * big))


## The train's carriages are bent round the railway: their side that's seen, and their roofs.
func _draw_train(light: float) -> void:
	if _train.is_empty() or not _looks.has("carriage_side"):
		return
	var px := _sheet.get_size()
	var side := _region[_looks["carriage_side"].first]
	var roof := _region[_looks["carriage_roof"].first]
	var r: float = _train.r
	var half: float = _train.wide * 0.5
	var z: float = _train.z
	var bits := 4
	for k in int(_train.n):
		var from: float = (_t * _train.speed + k * (_train.long + 0.7)) / r
		var was: Array = []
		for j in bits + 1:
			var a: float = from + _train.long / r * j / bits
			var out := Vector3(cos(a), sin(a), 0.0)
			var near_side := half if (_eye - out * r).dot(out) > 0.0 else -half
			var got: Array = []
			for q in [out * (r + near_side) + Vector3(0, 0, z), out * (r + near_side) + Vector3(0, 0, z + _train.tall), out * (r - near_side) + Vector3(0, 0, z + _train.tall)]:
				var s := _see(q)
				got.append(_put(Vector2(s.x, s.y), s.z))
				got.append(s.z)
			if j > 0:
				var u0 := float(j - 1) / bits
				var u1 := float(j) / bits
				if maxf(got[0].x, was[0].x) > _seen.x and minf(got[0].x, was[0].x) < _seen.y:
					var c := Color(got[1], 0.35 + 0.65 * light, 0.0, 1.0)
					_quad(was[0], got[0], got[2], was[2], side, u0, u1, px, c)
					_quad(was[2], got[2], got[4], was[4], roof, u0, u1, px, Color(c, 1.0) * Color(1.0, 0.42, 1.0, 1.0))
			was = got


func _quad(a: Vector2, b: Vector2, c: Vector2, d: Vector2, from: Rect2, u0: float, u1: float, px: Vector2, col: Color) -> void:
	var x0 := (from.position.x + from.size.x * u0) / px.x
	var x1 := (from.position.x + from.size.x * u1) / px.x
	var y0 := from.position.y / px.y
	var y1 := from.end.y / px.y
	_things.draw_primitive(PackedVector2Array([a, b, c, d]), PackedColorArray([col, col, col, col]),
		PackedVector2Array([Vector2(x0, y1), Vector2(x1, y1), Vector2(x1, y0), Vector2(x0, y0)]), _sheet)


## A gull, seen from wherever: two wings of two pieces each, dark at the tips, and a body. x: across, y: the way it's going, z: how much of the wing's beat.
const GULL := [Vector3(0, 0.24, 0), Vector3(0, -0.20, 0), Vector3(0.62, 0.36, 1), Vector3(0.62, 0.0, 1), Vector3(1.42, -0.08, 1.5), Vector3(-0.62, 0.36, 1), Vector3(-0.62, 0.0, 1), Vector3(-1.42, -0.08, 1.5),
	Vector3(0, 0.62, 0), Vector3(0.13, 0.1, -0.1), Vector3(-0.13, 0.1, -0.1), Vector3(0, -0.62, 0)]
const GULL_PARTS := [0, 2, 1, 1, 2, 3, 2, 4, 3, 0, 5, 1, 1, 5, 6, 5, 7, 6, 8, 9, 10, 9, 11, 10]


func _draw_gulls(flock: Dictionary) -> void:
	var middle := _vec(flock.at)
	var here := _see(middle)
	if here.x < -0.1 or here.x > 1.1 or here.w * _on.y < 2.2 or here.w > 0.016:
		return
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	for i in int(flock.n):
		var own := fmod(absf(sin(i * 12.9 + middle.x) * 437.5), 1.0)
		var way := 1.0 if int(middle.x) % 2 == 0 else -1.0
		var a := _t * (0.30 + 0.10 * own) * way + i * 2.4
		var r: float = flock.r * (0.62 + 0.38 * sin(i * 1.7 + _t * 0.11))
		var p := middle + Vector3(cos(a) * r, sin(a) * r, 3.0 * sin(_t * 0.4 + i * 1.3) + 2.0 * own)
		var ahead := Vector3(-sin(a), cos(a), 0.0) * way
		var lean := Vector3(cos(a), sin(a), 0.42 * -way)                      # (it leans into its turn)
		var glide := smoothstep(-0.2, 0.5, sin(_t * 0.55 + i * 2.1))          # (a few beats, then it glides)
		var beat := lerpf(0.62 * sin(_t * 8.0 + i * 1.9), 0.13, glide)
		var up := 0.62 + 0.38 * smoothstep(-0.4, 0.4, beat)
		var first := pts.size()
		for j in GULL.size():
			var q: Vector3 = GULL[j]
			var s := _see(p + (lean * q.x + ahead * q.y) * 1.15 + Vector3(0, 0, q.z * (beat if q.z < 1.2 else beat * 0.55)))
			pts.append(_put(Vector2(s.x, s.y), s.z))
			cols.append(Color(s.z, (0.16 if absf(q.x) > 1.0 else (0.74 if q.x != 0.0 else 0.92)) * up, 0.0, 1.0))
		for j in GULL_PARTS:
			idx.append(first + j)
	RenderingServer.canvas_item_add_triangle_array(_things.get_canvas_item(), idx, pts, cols)


# ── Lights ───────────────────────────────────────────────────────────────────

func _lamp(p: Vector2, r: float, col: Color, k: float, near: float) -> void:
	_glow.draw_texture_rect(_puff(), Rect2(p - Vector2(r, r), Vector2(r, r) * 2.0), false, Color(col.r * k, col.g * k, col.b * k, near + 0.012))


func _draw_glow() -> void:
	for b in _live.get("beams", []):
		var power := float(level.call(str(b.clan)))
		if power < 0.05:
			continue
		var from := _vec(b.at)
		var tint := Color(str(b.tint))
		for i in int(b.ways):
			var a: float = _t * b.speed + TAU * i / b.ways
			_beam(from, Vector3(cos(a) * sin(b.lean), sin(a) * sin(b.lean), cos(b.lean)), b.long, b.wide, tint, 0.26 * power, true)
	for w in _ways:
		if w.lamps:
			for one in w.who:
				var s := fposmod(one[1] * w.long + _t * w.speed, w.long)
				var q := _along(w, s)
				if q[0].x < _seen.x or q[0].x > _seen.y:
					continue
				var big: float = q[2]
				var up := Vector2(0.0, -0.6 * big)
				var ahead := _along(w, fposmod(s + 2.4, w.long))
				_lamp(ahead[0] + up, maxf(2.6, 1.0 * big), Color(1.0, 0.86, 0.62), 0.85, ahead[1])
				_lamp(_along(w, fposmod(s + 6.5, w.long))[0], 3.6 * big, Color(1.0, 0.80, 0.52), 0.16, q[1])
				_lamp(_along(w, fposmod(s - 2.4, w.long))[0] + up, maxf(2.0, 0.75 * big), Color(1.0, 0.14, 0.08), 0.7, q[1])
				if one[5] == "police":
					var blue := fmod(_t, 0.7) < 0.35
					_lamp(q[0] + Vector2((0.5 if blue else -0.5) * big, -1.6 * big), 2.8 * big, Color(0.2, 0.4, 1.0) if blue else Color(1.0, 0.12, 0.12), 0.8, q[1])
		elif w.beam != "":
			_search(w)
	for ring in _live.get("rings", []):
		var power := float(level.call(str(ring.clan)))
		var middle := _vec(ring.at)
		var x := _vec(ring.x)
		var y := _vec(ring.y)
		var col := Color(str(ring.tint))
		for i in 3:
			for j in 11:
				var a := _t * 0.55 + TAU * i / 3.0 - j * 0.035
				var s := _see(middle + (x * cos(a) + y * sin(a)) * float(ring.r))
				if j == 0 and (s.x < -0.05 or s.x > 1.05):
					break
				_lamp(_put(Vector2(s.x, s.y), s.z), (1.7 - 0.12 * j) * s.w * _on.y, col if j > 1 else col.lerp(Color.WHITE, 0.6), power * (1.0 - j / 11.0), s.z)
	for s in _smoke:   # (sparks, the fire under them breathing, and what the volcano throws up)
		var power := float(level.call(str(s[4])))
		if power < 0.05:
			continue
		var wide := float(s[3]) * _on.y
		var p := _put(Vector2(s[0], s[1]), s[2])
		var big: bool = s[3] > _mouth * 1.8
		_lamp(p + Vector2(0.0, 0.3 * wide), wide * ((2.3 if big else 2.0) + 0.25 * sin(_t * 7.3 + wide) + 0.18 * sin(_t * 12.1)), Color(1.0, 0.42, 0.12), 0.42 * power, s[2])
		for i in (26 if big else 11):
			var own := fmod(absf(sin(i * 91.7 + float(s[0]) * 50.0)) * 437.5, 1.0)
			var age := fposmod(_t * (0.13 + 0.12 * own) + own * 7.0, 1.0)
			var at := p + Vector2((own - 0.5) * 1.1 + age * age * (1.6 + 1.4 * own) + 0.30 * sin(age * 9.0 + i), 0.2 - age * (3.4 + 3.0 * own)) * wide
			_lamp(at, maxf(2.2, (0.085 if big else 0.13) * wide * (1.0 - 0.5 * age)), Color(1.0, 0.60, 0.20), power * 2.4 * (1.0 - age) * (0.65 + 0.35 * sin(_t * 21.0 + i * 2.0)), s[2])
		if not big:
			continue
		for i in 14:   # (gobs of lava: up, over and down again, each with a tail)
			var own := fmod(absf(sin(i * 37.1 + 4.0) * 911.3), 1.0)
			var turn := _t * (0.40 + 0.12 * own) + own * 5.0
			var way := fmod(absf(sin(floorf(turn) * 17.3 + i) * 531.7), 1.0) * 2.0 - 1.0     # (another way each time)
			var age := fposmod(turn, 1.0)
			for j in 4:
				var a := age - j * 0.022
				if a < 0.0:
					break
				var at := p + Vector2(way * (0.35 + 1.35 * a), 0.25 - (4.4 + 1.8 * own) * a + (5.4 + 1.2 * own) * a * a) * wide
				var size := (0.15 - 0.026 * j) * wide * (0.6 + 0.6 * own)
				var k := power * smoothstep(1.0, 0.82, age)
				if j == 0:
					_lamp(at, size * 2.6, Color(1.0, 0.40, 0.08), 0.6 * k, s[2])
				_glow.draw_texture_rect(_puff(true), Rect2(at - Vector2(size, size), Vector2(size, size) * 2.0), false, Color(k, (0.74 - 0.13 * j) * k, (0.30 - 0.09 * j) * k, float(s[2]) + 0.012))


## The helicopter's lamp, looking about on the ground ahead of it.
func _search(w: Dictionary) -> void:
	var s := fposmod(float(w.who[0][1]) * w.long + _t * w.speed, w.long)
	var f: float = s / w.step
	var n: int = w.way.size()
	var from := _vec(w.way[int(f) % n]).lerp(_vec(w.way[(int(f) + 1) % n]), f - int(f)) + Vector3(0, 0, 0.4)
	var ahead := _vec(w.way[(int(f) + 7) % n])
	var to := Vector3(ahead.x, ahead.y, 0.0) * 0.92 + Vector3(sin(_t * 0.7) * 16.0, cos(_t * 0.53) * 16.0, 0.0)
	_beam(from, (to - from).normalized(), from.distance_to(to), 5.0, Color(str(w.beam)), 0.24, false)
	var g := _see(to)
	var r := Vector2(6.5, 3.0) * g.w * _on.y
	var p := _put(Vector2(g.x, g.y), g.z)
	_glow.draw_texture_rect(_puff(), Rect2(p - r, r * 2.0), false, Color(0.40, 0.42, 0.42, g.z + 0.02))


## A shaft of light: strongest along its middle and where it starts. flare: when it comes round to look at you.
func _beam(from: Vector3, way: Vector3, long: float, wide: float, tint: Color, k: float, flare: bool) -> void:
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	var bits := 9
	var a := _see(from)
	if -(from - _eye).dot(_z) < 5.0:
		return
	var p0 := _put(Vector2(a.x, a.y), a.z)
	for i in bits + 1:
		var u := float(i) / bits
		var q := from + way * long * u
		if -(q - _eye).dot(_z) < 14.0:
			break
		var s := _see(q)
		var p := _put(Vector2(s.x, s.y), s.z)
		var s2 := _see(q + way * 2.0)
		var on := _put(Vector2(s2.x, s2.y), s2.z) - p
		var across := (on.orthogonal().normalized() if on.length() > 0.01 else Vector2.UP) * lerpf(0.5, wide * 0.5, u) * s.w * _on.y
		var c := k * (1.0 - u) * (1.0 - u) if not flare else k * pow(1.0 - u, 1.4)
		pts.append_array([p - across, p, p + across])
		cols.append_array([Color(0, 0, 0, s.z + 0.01), Color(tint.r * c, tint.g * c, tint.b * c, s.z + 0.01), Color(0, 0, 0, s.z + 0.01)])
		if i > 0:
			var b := i * 3
			idx.append_array([b - 3, b - 2, b, b, b - 2, b + 1, b - 2, b - 1, b + 1, b + 1, b - 1, b + 2])
	if idx.size() > 0:
		RenderingServer.canvas_item_add_triangle_array(_glow.get_canvas_item(), idx, pts, cols)
	if flare:
		var at_you := pow(maxf(0.0, way.dot((_eye - from).normalized())), 40.0)
		_lamp(p0, (2.2 + 11.0 * at_you) * a.w * _on.y, tint, minf(1.0, k * 4.0) * (0.5 + 0.5 * at_you), a.z + 0.02)


## A square for each chimney and the volcano: city_smoke.gdshader fills it.
func _draw_smoke() -> void:
	for i in _smoke.size():
		var s: Array = _smoke[i]
		var p := _put(Vector2(s[0], s[1]), s[2])
		var wide := float(s[3]) * _on.y
		_smokes.draw_texture_rect(_puff(), Rect2(p - Vector2(4.5, 9.0) * wide, Vector2(9.0, 11.0) * wide), false,
			Color(s[2], float(level.call(str(s[4]))), fmod(i * 0.37, 1.0), 0.0 if s[3] > _mouth * 1.8 else 1.0))


static var _soft: GradientTexture2D
static var _hard: GradientTexture2D


static func _puff(hard := false) -> Texture2D:
	if hard:
		if _hard == null:
			_hard = _puff().duplicate(true)
			_hard.gradient.offsets = PackedFloat32Array([0.0, 0.72, 0.86])
			_hard.gradient.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
		return _hard
	if _soft == null:
		_soft = GradientTexture2D.new()
		_soft.gradient = Gradient.new()
		_soft.gradient.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
		_soft.gradient.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.45), Color(1, 1, 1, 0)])
		_soft.fill = GradientTexture2D.FILL_RADIAL
		_soft.fill_from = Vector2(0.5, 0.5)
		_soft.fill_to = Vector2(1.0, 0.5)
		_soft.width = 64
		_soft.height = 64
	return _soft
