extends Node2D
## A card's picture in pieces (cut), each moved by whoever broke it (step), or whole but going down into something
## (sink): only the part above the hole's near lip is drawn. Everything is in the board's own directions: down is
## down whichever way the card lay. (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/duel/card_bits.gd")

var tex: Texture2D
var bits: Array = []        # {pts, uv, home, at, v, rot, spin, k, tint, edge, h, vh, wait, u (where in the card, 0..1)}
var step := Callable()      # step(bit, delta, seconds since the start)
var secs := 1.2             # it's gone after this
var shade := 0.3            # how dark the shadow under the pieces
var pace := 1.0             # slow motion
var age := 0.0
# Going down whole
var sinking := false
var size := Vector2.ONE     # the card's, as drawn
var at := Vector2.ZERO
var rot := 0.0
var k := Vector2.ONE
var tint := Color.WHITE
var lip := Rect2()          # the hole, seen at a slant: an ellipse
var under := Color(0, 0, 0, 0)   # the part below the lip, still faintly seen (through water)
var _tex_size := Vector2.ONE


## v's picture cut into cols x rows ragged pieces, where it lies; v itself is hidden.
static func cut(v: Node2D, cols: int, rows: int, ragged := 0.32) -> Node2D:
	var me := _start(v)
	me._grid(cols, rows, ragged, me._bit.bind(me.size, v.rotation))
	return me


## v's picture cut into these shapes (corners 0..1 across and down the card); v itself is hidden.
static func pieces(v: Node2D, shapes: Array) -> Node2D:
	var me := _start(v)
	for shape in shapes:
		me._bit(Array(shape), me.size, v.rotation)
	return me


## Calls each with the corners (0..1 across and down) of every piece of a cols x rows grid, pulled about.
func _grid(cols: int, rows: int, ragged: float, each: Callable) -> void:
	var grid: Array = []
	for y in rows + 1:
		var row: Array = []
		for x in cols + 1:
			var u := Vector2(float(x) / cols, float(y) / rows)
			if x > 0 and x < cols:
				u.x += randf_range(-ragged, ragged) / cols
			if y > 0 and y < rows:
				u.y += randf_range(-ragged, ragged) / rows
			row.append(u)
		grid.append(row)
	for y in rows:
		for x in cols:
			var quad: Array = [grid[y][x], grid[y][x + 1], grid[y + 1][x + 1], grid[y + 1][x]]
			var shapes: Array = [quad]
			if ragged > 0.0 and randf() < 0.4:   # (some in two, one way or the other: splinters among the bigger pieces)
				shapes = [[quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]] if randf() < 0.5 else [[quad[0], quad[1], quad[3]], [quad[1], quad[2], quad[3]]]
			for shape in shapes:
				each.call(shape)


## Any four-cornered picture in pieces: its corners on the board (clockwise from the top left) and in the texture
## (0..1). Its middle is at the node's position (set it), like a card's.
static func shatter(parent: Node, corners: PackedVector2Array, uvs: PackedVector2Array, tex_: Texture2D, cols: int, rows: int, z: int) -> Node2D:
	var me := Self.new()
	me.tex = tex_
	me.z_index = z
	me.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	parent.add_child(me)
	var mid := (corners[0] + corners[1] + corners[2] + corners[3]) / 4.0
	me._grid(cols, rows, 0.36, func(shape: Array):
		var on := PackedVector2Array()
		var uv := PackedVector2Array()
		var c := Vector2.ZERO
		for u in shape:
			on.append(corners[0].lerp(corners[1], u.x).lerp(corners[3].lerp(corners[2], u.x), u.y) - mid)
			uv.append(uvs[0].lerp(uvs[1], u.x).lerp(uvs[3].lerp(uvs[2], u.x), u.y))
			c += on[-1]
		c /= shape.size()
		me._add(Transform2D(0.0, -c) * on, uv, c, c))
	return me


## v's picture whole, to go down into a hole (lip).
static func sink(v: Node2D, hole: Rect2) -> Node2D:
	var me := _start(v)
	me.sinking = true
	me.lip = Rect2(hole.position - v.position, hole.size)
	me.rot = v.rotation
	return me


static func _start(v: Node2D) -> Node2D:
	var me := Self.new()
	me.tex = v._front.texture if v.face_up else v._back.texture
	if me.tex:
		me._tex_size = me.tex.get_size()
	me.size = v.SIZE * v.scale
	me.position = v.position
	me.z_index = v.z_index
	me.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	v.get_parent().add_child(me)
	v.visible = false
	return me


func _bit(shape: Array, s: Vector2, turned: float) -> void:
	var mid := Vector2.ZERO
	for u in shape:
		mid += u
	mid /= shape.size()
	var pts := PackedVector2Array()
	var uv := PackedVector2Array()
	for u in shape:
		pts.append(((u - mid) * s).rotated(turned))
		uv.append(u)
	var home := ((mid - Vector2(0.5, 0.5)) * s).rotated(turned)
	_add(pts, uv, home, mid)


func _add(pts: PackedVector2Array, uv: PackedVector2Array, home: Vector2, mid: Vector2) -> void:
	bits.append({"pts": pts, "uv": uv, "home": home, "at": home, "v": Vector2.ZERO, "rot": 0.0, "spin": 0.0, "k": 1.0, "tint": Color.WHITE,
		"edge": Color(0, 0, 0, 0), "h": 0.0, "vh": 0.0, "wait": 0.0, "u": mid})


func _process(delta: float) -> void:
	delta *= pace
	age += delta
	if not sinking:
		for b in bits:
			step.call(b, delta, age)
		if age >= secs:
			queue_free()
			return
	queue_redraw()


func _draw() -> void:
	if sinking:
		_draw_sinking()
		return
	var shown: Array = []
	for b in bits:
		if b.tint.a > 0.01 and b.k > 0.02:
			var xf := Transform2D(b.rot, Vector2.ONE * b.k, 0.0, b.at + Vector2(0, -b.h))
			shown.append([b, xf * (b.pts as PackedVector2Array)])
			if shade > 0.0:
				draw_colored_polygon(Transform2D(b.rot, Vector2.ONE * b.k, 0.0, b.at + Vector2(4, 6) + Vector2(b.h, b.h) * 0.12) * (b.pts as PackedVector2Array), Color(0, 0, 0, shade * b.tint.a))
	for s in shown:
		var b: Dictionary = s[0]
		draw_polygon(s[1], PackedColorArray([b.tint]), b.uv, tex)
		if b.edge.a > 0.02:
			var ring: PackedVector2Array = s[1]
			ring.append(ring[0])
			draw_polyline(ring, b.edge, 1.3, true)


func _draw_sinking() -> void:
	var xf := Transform2D(rot, k, 0.0, at)
	var quad := PackedVector2Array()
	for c in [Vector2(-0.5, -0.5), Vector2(0.5, -0.5), Vector2(0.5, 0.5), Vector2(-0.5, 0.5)]:
		quad.append(xf * (c * size))
	# All above the near lip: straight up from its two ends, round its front edge
	var c := lip.get_center()
	var r := lip.size / 2.0
	var above := PackedVector2Array([Vector2(c.x - r.x, c.y - 2000.0), Vector2(c.x + r.x, c.y - 2000.0)])
	for i in 25:
		above.append(c + Vector2(cos(PI * i / 24.0) * r.x, sin(PI * i / 24.0) * r.y))
	if under.a > 0.0:
		for p in Geometry2D.clip_polygons(quad, above):
			if not Geometry2D.is_polygon_clockwise(p):
				_paint(p, xf, under)
	for p in Geometry2D.intersect_polygons(quad, above):
		_paint(p, xf, tint)


func _paint(p: PackedVector2Array, xf: Transform2D, col: Color) -> void:
	if p.size() < 3 or col.a <= 0.0 or absf(xf.determinant()) < 0.0001:
		return
	var back := xf.affine_inverse()
	var uv := PackedVector2Array()
	for q in p:
		uv.append((back * q) / size + Vector2(0.5, 0.5))
	draw_polygon(p, PackedColorArray([col]), uv, tex)
