extends Node2D
## One panel of a comic page (cutscene.gd): a picture cut to the panel's shape, framed on the face it's about, inked
## then coloured (comic.gdshader), its black border over it. Everything is in the page's own coordinates.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/ui/comic_panel.gd")
const SHADER := preload("res://shaders/comic.gdshader")
const INK := Color(0.03, 0.025, 0.05)
const BORDER := 7.0

var shape: PackedVector2Array
var box := Rect2()                 # round the shape
var face := Rect2()                # where the face ended up (nothing: no face in it)
var _mat: ShaderMaterial
var _uv: PackedVector2Array        # each corner in the texture, 0..1
var _line: Line2D


## picture: {tex, window (the part of the texture that's picture, in its pixels), face [x, y, tall] or none}.
## at: where across the panel the face should be (0 to 1). close: 0 the whole picture, 1 as near as the art allows.
static func make(points: PackedVector2Array, picture: Dictionary, at := 0.5, close := 0.4) -> Node2D:
	var p := Self.new()
	p._build(points, picture, at, close)
	return p


func _build(points: PackedVector2Array, picture: Dictionary, at: float, close: float) -> void:
	shape = points
	box = Rect2(points[0], Vector2.ZERO)
	for q in points:
		box = box.expand(q)
	var tex: Texture2D = picture.get("tex")
	var win: Rect2 = picture.get("window", Rect2(Vector2.ZERO, tex.get_size() if tex else Vector2.ONE))
	var f: Array = picture.get("face", [])
	var aspect := box.size.x / box.size.y
	# As much of the picture as fits the panel, then nearer
	var w := minf(win.size.x, win.size.y * aspect)
	var near := maxf(box.size.x * 0.62, w * 0.42)     # (no nearer than its pixels stand)
	if not f.is_empty():
		near = maxf(near, float(f[2]) * win.size.y * 2.1 * aspect)
	else:
		close = 0.0      # (no face known, a ship, a beast, a blast: all of it that fits, or it'd be of an arm)
	w = lerpf(w, minf(near, w), close)
	var crop := Rect2(Vector2.ZERO, Vector2(w, w / aspect))
	var look := win.position + win.size * (Vector2(f[0], f[1]) if not f.is_empty() else Vector2(0.5, 0.45))
	crop.position = look - crop.size * Vector2(at, 0.4 if f.is_empty() else 0.36)
	crop.position = crop.position.clamp(win.position, win.end - crop.size)
	if not f.is_empty():
		var k := box.size.x / crop.size.x
		var tall := float(f[2]) * win.size.y * k
		face = Rect2(box.position + (look - crop.position) * k - Vector2(tall * 0.42, tall * 0.5), Vector2(tall * 0.84, tall))
	var pic := Polygon2D.new()
	pic.polygon = shape
	pic.texture = tex
	pic.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var uv := PackedVector2Array()
	for q in shape:
		uv.append(crop.position + (q - box.position) / box.size * crop.size)
	pic.uv = uv
	for q in uv:
		_uv.append(q / tex.get_size() if tex else Vector2.ZERO)
	_mat = ShaderMaterial.new()
	_mat.shader = SHADER
	var size := tex.get_size() if tex else Vector2.ONE
	_mat.set_shader_parameter("focus", look / size)
	_mat.set_shader_parameter("size", crop.size.x)
	pic.material = _mat
	add_child(pic)
	_line = Line2D.new()
	_line.points = shape
	_line.closed = true
	_line.width = BORDER
	_line.joint_mode = Line2D.LINE_JOINT_SHARP
	_line.default_color = INK
	_line.antialiased = true
	add_child(_line)


func uv() -> PackedVector2Array:
	return _uv


## Onto the page: the ink first, then the colour. quick: it's all there at once.
func enter(quick := false, dim := 0.0) -> void:
	set_dark(dim, 0.0)
	var mid := box.get_center()
	_mat.set_shader_parameter("wash", 1.0 if quick else 0.0)
	create_tween().tween_method(func(v: float): _mat.set_shader_parameter("push", v), 0.0, 0.07, 14.0).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	if quick:
		return
	modulate.a = 0.0
	var from := 0.92
	_about(from, mid)
	var t := create_tween().set_parallel()
	t.tween_property(self, "modulate:a", 1.0, 0.12)
	t.tween_method(_about.bind(mid), from, 1.0, 0.26).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_method(func(v: float): _mat.set_shader_parameter("wash", v), 0.0, 1.0, 0.8).set_delay(0.12)


func _about(k: float, mid: Vector2) -> void:
	scale = Vector2.ONE * k
	position = mid * (1.0 - k)


func set_dark(v: float, secs := 0.6) -> void:
	_to("dark", v, secs)


func border(c: Color, secs := 0.6) -> void:
	create_tween().tween_property(_line, "default_color", c, maxf(secs, 0.01))


## Lines rushing in at whoever is shouting.
func rush(v := 1.0) -> void:
	_to("rush", v, 0.15)


## The lights in it come on, too bright at first.
func light_up() -> void:
	_to("dark", 0.0, 0.25)
	_mat.set_shader_parameter("glow", 1.0)
	_to("glow", 0.0, 1.4)


func _to(what: String, v: float, secs: float) -> void:
	if secs <= 0.0:
		_mat.set_shader_parameter(what, v)
		return
	var was = _mat.get_shader_parameter(what)
	create_tween().tween_method(func(x: float): _mat.set_shader_parameter(what, x), float(was) if was != null else 0.0, v, secs)
