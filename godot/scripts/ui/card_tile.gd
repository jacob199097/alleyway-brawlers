class_name CardTile
extends Control
## A card in a menu grid: art with a rarity border, name, and optional corner badges.
## Left-click → pressed, right-click → zoomed. Lifts slightly on hover with a glow in its rarity's
## colour, and the art tilts in 3D toward the mouse (Epic and Legendary cards shimmer with foil);
## a light runs round the border of Rare and better cards. CardTile.cascade() deals a grid in.
## In a scroll box it has its picture only while it's in view or nearly (tile_watch.gd).

const TileWatch := preload("res://scripts/ui/tile_watch.gd")
const LOUD := preload("res://fonts/Bangers-Regular.ttf")

signal pressed(tile: CardTile)
signal zoomed(tile: CardTile)
signal hovered(tile: CardTile)

var card: Dictionary = {}
var badge := ""          # top-right, e.g. "1/3"
var count_badge := ""    # hung from its foot on the left, e.g. "×2" (clear of its ATK and DEF)
var used_badge := ""     # ... and on the right, e.g. "1/3": bright once there's one in (used)
var used := false
var dimmed := false: set = set_dimmed
var selected := false: set = set_selected   # outlined in gold (the Card Library's crafting pick)
var rest_rotation := 0.0: set = set_rest_rotation   # degrees: laid by hand on a table; it straightens on hover
var kos := -1            # its knockouts, on a veteran's tag (ui/ko_tag.gd); -1: yours (Game.veterans)
var veteran := 0         # its veteran tier (Game.veterans; UI.veteran_fx): set before it's added
var dressed := false     # its picture is on it (dress, undress)
var fresh := false       # one you haven't looked at since you got it (Game.is_fresh): NEW! on it, until it's hovered (set before it's added)

var wanted := false: set = set_wanted   # one you're after (Game.wants): WANTED, on a scrap of a poster, at the foot of its picture

var _art: TextureRect
var _name: Label
var _hover := false
var _overlay: Control
var _mat: ShaderMaterial
var _tilt := Vector2.ZERO
var _glow := 0.0          # 0..1: the hover glow
var _sweep: Control       # Rare+: the light running round the border
var _new: Control         # the NEW! on a fresh one

## A soft round dot (white, fading out): the sweep's streak is drawn with it, since textured rects
## batch into one draw call where circles each cost one (a grid of tiles redraws them every frame).
static var _dot: Texture2D = null


static func _soft_dot() -> Texture2D:
	if _dot == null:
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 1))
		g.set_color(1, Color(1, 1, 1, 0))
		g.add_point(0.45, Color(1, 1, 1, 0.85))
		var t := GradientTexture2D.new()
		t.gradient = g
		t.width = 32
		t.height = 32
		t.fill = GradientTexture2D.FILL_RADIAL
		t.fill_from = Vector2(0.5, 0.5)
		t.fill_to = Vector2(1.0, 0.5)
		_dot = t
	return _dot


## Deals tiles in one after another (a grid just filled or refiltered): each rises and fades in.
static func cascade(tiles: Array, delay := 0.0) -> void:
	var i := 0
	for t in tiles:
		if not t is Control or not is_instance_valid(t):
			continue
		var c: Control = t
		c.modulate.a = 0.0
		c.scale = Vector2.ONE * 0.86
		var tw := c.create_tween().set_parallel()
		var at := delay + minf(i * 0.022, 0.6)
		tw.tween_property(c, "modulate:a", 1.0, 0.22).set_delay(at)
		tw.tween_property(c, "scale", Vector2.ONE, 0.32).set_delay(at).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		i += 1


static func make(c: Dictionary, size := Vector2(150, 212)) -> CardTile:
	var t := CardTile.new()
	t.card = c
	t.custom_minimum_size = size
	t.size = size
	return t


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	pivot_offset = size / 2
	# (a grid lays its cells out straight, so the tilt goes back on after every layout)
	var box := get_parent() as Container
	if box and rest_rotation != 0.0:
		box.sort_children.connect(func(): if not _hover: rotation_degrees = rest_rotation)
	_art = UI.texture_rect(null, size - Vector2(8, 8))
	_art.position = Vector2(4, 4)
	add_child(_art)
	set_process(false)
	_overlay = Control.new()
	_overlay.size = size
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.draw.connect(_draw_overlay)
	add_child(_overlay)
	if int(card.get("rarity", 1)) >= 3:
		_sweep = Control.new()
		_sweep.size = size
		_sweep.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_sweep.draw.connect(_draw_sweep)
		_sweep.visible = false
		add_child(_sweep)
	var scroll: Node = get_parent()
	while scroll and not scroll is ScrollContainer:
		scroll = scroll.get_parent()
	if scroll:
		TileWatch.of(scroll).add(self)
	else:
		dress()
	if fresh:
		_mark_new()
	mouse_entered.connect(func():
		_hover = true
		if _new:   # (rested on, not only passed over on the way to another)
			UI.later(self, 0.16, func(): if _hover: _looked_at())
		hovered.emit(self)
		set_process(true)
		Sfx.play("hover", randf_range(1.15, 1.3), -14.0)
		create_tween().tween_property(self, "scale", Vector2.ONE * 1.06, 0.1).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		if rest_rotation != 0.0:
			create_tween().tween_property(self, "rotation_degrees", 0.0, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		create_tween().tween_property(self, "_glow", 1.0, 0.15)
		z_index = 2)
	mouse_exited.connect(func():
		_hover = false
		create_tween().tween_property(self, "scale", Vector2.ONE, 0.14)
		if rest_rotation != 0.0:
			create_tween().tween_property(self, "rotation_degrees", rest_rotation, 0.3).set_trans(Tween.TRANS_SINE)
		var t := create_tween()
		t.tween_property(self, "_glow", 0.0, 0.2)
		t.tween_callback(func(): z_index = 0))
	set_dimmed(dimmed)


## Which picture that is (tile_watch.gd has it brought in first).
func picture_id() -> String:
	for key in ["art_url", "cardId", "id"]:
		if card.get(key) is String and card[key] != "":
			return card[key]
	return ""


## Its picture goes on, with what its owner has made of it (its animated version, its cover, its metal).
func dress(softly := false) -> void:
	if dressed:
		return
	dressed = true
	queue_redraw()
	var tex := UI.card_art(card)
	_art.texture = tex
	if tex:
		_mat = UI.card_material(_art.size, int(card.get("rarity", 1)), Game.anim_card(card), true)
		UI.veteran_fx(_mat, veteran, card)
		UI.cover_fx(_mat, Game.cover_of(card), card)
		_art.material = _mat
		if softly:
			_art.modulate.a = 0.0
			_art.create_tween().tween_property(_art, "modulate:a", 1.0, 0.14)
	elif _name == null:
		_name = UI.label(str(card.get("name", "?")), 18, Color.WHITE, true)
		_name.autowrap_mode = TextServer.AUTOWRAP_WORD
		_name.size = size - Vector2(16, 16)
		_name.position = Vector2(8, 8)
		_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_name.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		add_child(_name)
		move_child(_name, _art.get_index() + 1)
	if _sweep:
		_sweep.visible = true
		# (redrawn once a frame; asking for a redraw from inside its own draw would never end)
		get_tree().process_frame.connect(_sweep.queue_redraw)


## ... and comes off again, a long way out of view: only its border's left.
func undress() -> void:
	if not dressed:
		return
	dressed = false
	queue_redraw()
	_art.texture = null
	_art.material = null
	_mat = null
	if _sweep:
		_sweep.visible = false
		get_tree().process_frame.disconnect(_sweep.queue_redraw)


func _process(delta: float) -> void:
	queue_redraw()   # (the glow)
	if _mat == null:
		if not _hover and _glow <= 0.0:
			set_process(false)
		return
	var target := Vector2.ZERO
	if _hover:
		var m := ((get_local_mouse_position() - size / 2) / (size / 2)).clamp(-Vector2.ONE, Vector2.ONE)
		target = Vector2(-m.x, m.y) * 12.0
	_tilt = _tilt.lerp(target, 1.0 - exp(-12.0 * delta))
	_mat.set_shader_parameter("y_rot", _tilt.x)
	_mat.set_shader_parameter("x_rot", _tilt.y)
	_mat.set_shader_parameter("glare", clampf(_tilt.length() / 12.0, 0.0, 1.0))
	if not _hover and _tilt.length() < 0.05 and _glow <= 0.0:
		set_process(false)


## The light running round a Rare+ border: a streak brightest at its head.
func _draw_sweep() -> void:
	if not is_visible_in_tree():
		return
	var r := int(card.get("rarity", 1))
	var col := UI.rarity_color(r)
	var per := 2.0 * (size.x + size.y)
	var speed := 0.16 if r >= 5 else 0.12 if r == 4 else 0.08
	var head := fmod(Time.get_ticks_msec() / 1000.0 * speed + float(hash(str(card.get("id", "")))) / 4294967296.0, 1.0) * per
	var tail := 70.0 if r >= 4 else 50.0
	var dot := _soft_dot()
	for k in 10:
		var p := _perimeter_point(fposmod(head - k * tail / 10.0, per))
		var rad := (3.2 - k * 0.22) * 1.6   # (the dot fades out towards its edge, so it's drawn a little larger)
		_sweep.draw_texture_rect(dot, Rect2(p - Vector2(rad, rad), Vector2(rad, rad) * 2.0), false,
			Color(col.lightened(0.5), 0.9 * (1.0 - k / 10.0)))


## A point at distance d along the border, clockwise from the top-left corner.
func _perimeter_point(d: float) -> Vector2:
	var w := size.x
	var h := size.y
	if d < w:
		return Vector2(d, 0)
	d -= w
	if d < h:
		return Vector2(w, d)
	d -= h
	if d < w:
		return Vector2(w - d, h)
	return Vector2(0, h - (d - w))


## Its variant cover, as it is now (put on or taken off while it's showing).
func recover() -> void:
	if _mat:
		UI.cover_fx(_mat, Game.cover_of(card), card)


func set_rest_rotation(v: float) -> void:
	rest_rotation = v
	rotation_degrees = v


func set_dimmed(v: bool) -> void:
	dimmed = v
	modulate = Color(0.45, 0.45, 0.5) if v else Color.WHITE
	queue_redraw()


func set_wanted(v: bool) -> void:
	wanted = v
	if _overlay:
		_overlay.queue_redraw()


func set_selected(v: bool) -> void:
	selected = v
	queue_redraw()


func refresh() -> void:
	if _overlay:
		_overlay.queue_redraw()


var _down_at := Vector2(-1, -1)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			# A click is press + release in place (a drag doesn't count)
			if e.pressed:
				_down_at = e.position
				create_tween().tween_property(self, "scale", Vector2.ONE * 0.97, 0.05)
			elif _down_at.distance_to(e.position) < 12 and not get_viewport().gui_is_dragging():
				var t := create_tween()
				t.tween_property(self, "scale", Vector2.ONE * 1.1, 0.07)
				t.tween_property(self, "scale", Vector2.ONE * (1.06 if _hover else 1.0), 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
				_looked_at()
				pressed.emit(self)
		elif e.button_index == MOUSE_BUTTON_RIGHT and e.pressed:
			_looked_at()
			zoomed.emit(self)
			accept_event()


## NEW! on a comic's burst, over the corner of its picture (clear of its cost, its name and the counts).
func _mark_new() -> void:
	var r := clampf(size.x * 0.2, 20.0, 40.0)
	var tag := Control.new()
	tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tag.position = Vector2(size.x * 0.25, size.y * 0.255)
	tag.rotation = -0.2
	tag.draw.connect(func():
		var spikes := func(grow: float) -> PackedVector2Array:
			var pts := PackedVector2Array()
			for i in 22:
				var far := (r + grow) * (1.0 if i % 2 == 0 else 0.76) * (1.0 + 0.09 * sin(i * 2.4))
				pts.append(Vector2.from_angle(TAU * i / 22.0) * far * Vector2(1.16, 0.80))
			return pts
		var shadow: PackedVector2Array = spikes.call(3.0)
		for i in shadow.size():
			shadow[i] += Vector2(3, 4)
		tag.draw_colored_polygon(shadow, Color(0, 0, 0, 0.45))
		tag.draw_colored_polygon(spikes.call(3.0), Color(0.05, 0.03, 0.02))
		tag.draw_colored_polygon(spikes.call(0.0), Color("ffd23c"))
		var pt := roundi(r * 0.72)
		var wide := LOUD.get_string_size("NEW!", HORIZONTAL_ALIGNMENT_LEFT, -1, pt)
		var at := Vector2(-wide.x / 2.0, (LOUD.get_ascent(pt) - LOUD.get_descent(pt)) / 2.0)
		tag.draw_string_outline(LOUD, at, "NEW!", HORIZONTAL_ALIGNMENT_LEFT, -1, pt, maxi(3, pt / 6), Color(0.05, 0.03, 0.02))
		tag.draw_string(LOUD, at, "NEW!", HORIZONTAL_ALIGNMENT_LEFT, -1, pt, Color("ff3b2f")))
	add_child(tag)
	_new = tag
	var beat := tag.create_tween().set_loops()
	beat.tween_property(tag, "scale", Vector2.ONE * 1.09, 0.45).set_trans(Tween.TRANS_SINE)
	beat.tween_property(tag, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_SINE)


## You've seen it: the NEW! comes off, for good.
func _looked_at() -> void:
	if _new == null:
		return
	var tag := _new
	_new = null
	fresh = false
	Game.looked_at(str(card.get("art_url", card.get("id", ""))))
	var t := tag.create_tween().set_parallel()
	t.tween_property(tag, "scale", Vector2.ONE * 1.5, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(tag, "modulate:a", 0.0, 0.18)
	t.chain().tween_callback(tag.queue_free)


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	if _glow > 0.0:   # the hover glow: soft rings in the rarity's colour
		var gc := UI.rarity_color(card.get("rarity"))
		for k in 6:
			draw_rect(r.grow(3.0 + k * 3.0), Color(gc, 0.1 * _glow * (1.0 - k / 6.0)), false, 3.0)
	draw_rect(Rect2(r.position + Vector2(4, 6 + 4 * _glow), r.size), Color(0, 0, 0, 0.4 + 0.2 * _glow))
	draw_rect(r, Color("0d1020"))
	var col := UI.rarity_color(card.get("rarity"))
	if not dressed and size.x >= 90.0:   # (its picture's on its way: which one it'll be)
		var pt := UI.text_size(clampi(int(size.x / 8.0), 14, 24))
		draw_multiline_string(UI.font(), Vector2(10, size.y * 0.36), str(card.get("name", "")), HORIZONTAL_ALIGNMENT_CENTER, size.x - 20.0, pt, 4, Color(col.lightened(0.3), 0.75))
	if veteran > 0 and not selected:   # (its metal's its border: its rarity shines out from behind it)
		for k in 4:
			draw_rect(r.grow(1.0 + k * 2.0), Color(UI.GOLD if _hover else col, 0.34 * (1.0 - k / 4.0)), false, 2.5)
	else:
		draw_rect(r, UI.GOLD if _hover or selected else col, false, 6.0 if selected else 4.0 if _hover else 3.0)
	if selected:
		draw_rect(r.grow(5), Color(UI.GOLD, 0.45), false, 3.0)


func _draw_overlay() -> void:
	var f := UI.font()
	# (on a veteran at the foot of its picture: its metal's crest is at the top)
	UI.draw_level_stars(_overlay, Vector2(size.x / 2, 3.0 if veteran == 0 else size.y * 0.548), CardDB.striver_stage(card), clampf(size.x / 18.0, 6.0, 11.0))
	if veteran > 0 and size.x >= 100.0:
		var n := kos if kos >= 0 else Game.veteran_kos(str(card.get("art_url", card.get("cardId", card.get("id", "")))))
		if n > 0:
			UI.KoTag.paint(_overlay, Vector2(size.x + 1.0, size.y * 0.468), clampf(size.x * 0.112, 13.0, 30.0), veteran, n)
	if wanted:
		poster(_overlay, Vector2(size.x * 0.245, size.y * 0.497), clampf(size.x * 0.2, 24.0, 64.0))
	if badge != "":   # (on the art's top right corner, just under the name strip, so the name stays readable)
		var br := Rect2(size.x - 64, size.y * 0.135, 58, 28)
		_overlay.draw_style_box(_pill(UI.GOLD), br)
		_overlay.draw_string(f, br.position + Vector2(0, 22), badge, HORIZONTAL_ALIGNMENT_CENTER, br.size.x, 20, UI.GOLD)
	if count_badge != "":
		_foot_tag(count_badge, 0.02, UI.BLUE)
	if used_badge != "":
		_foot_tag(used_badge, 0.98, UI.GOLD if used else UI.MUTED)


## A small tag hung from the card's foot, at `along` its width (0: its left corner, 1: its right): on the strip under its
## numbers and a little over the edge, so its ATK and DEF can be read and its picture is clear.
func _foot_tag(text: String, along: float, col: Color) -> void:
	var k := clampf(size.x / 150.0, 0.8, 1.5)
	var pt := UI.text_size(clampi(roundi(18.0 * k), 16, 24))
	var f := UI.font()
	var tag := Vector2(maxf(42.0 * k, f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, pt).x + 16.0 * k), 24.0 * k)
	var at := Vector2((size.x - tag.x) * along, size.y * 0.934)
	_overlay.draw_style_box(_pill(col), Rect2(at, tag))
	_overlay.draw_string(f, at + Vector2(0, (tag.y + f.get_ascent(pt) - f.get_descent(pt)) / 2.0), text, HORIZONTAL_ALIGNMENT_CENTER, tag.x, pt, col.lightened(0.15))


## WANTED, printed on a torn scrap of paper, pinned a little crooked: its middle, and half its width.
static func poster(on: CanvasItem, at: Vector2, half: float) -> void:
	var pt := roundi(half * 0.56)
	var wide := LOUD.get_string_size("WANTED", HORIZONTAL_ALIGNMENT_LEFT, -1, pt).x
	var tall := half * 0.36
	half = wide / 2.0 + half * 0.16
	var paper := PackedVector2Array()
	for i in 9:   # (its long edges cut straight, its ends torn)
		paper.append(Vector2(lerpf(-half, half, i / 8.0), -tall + 0.05 * tall * sin(i * 2.7)))
	for i in 4:
		paper.append(Vector2(half + tall * (0.16 if i % 2 == 0 else -0.05), lerpf(-tall * 0.6, tall * 0.8, i / 3.0)))
	for i in 9:
		paper.append(Vector2(lerpf(half, -half, i / 8.0), tall + 0.05 * tall * sin(i * 1.9 + 1.0)))
	for i in 4:
		paper.append(Vector2(-half - tall * (0.16 if i % 2 == 0 else -0.05), lerpf(tall * 0.7, -tall * 0.7, i / 3.0)))
	var shadow := PackedVector2Array()
	for p in paper:
		shadow.append(p + Vector2(tall * 0.14, tall * 0.2))
	on.draw_set_transform(at, -0.09)
	on.draw_colored_polygon(shadow, Color(0, 0, 0, 0.5))
	on.draw_colored_polygon(paper, Color("e9d6a6"))
	paper.append(paper[0])
	on.draw_polyline(paper, Color("3a2412"), maxf(1.2, tall * 0.09), true)
	on.draw_string(LOUD, Vector2(-wide / 2.0, (LOUD.get_ascent(pt) - LOUD.get_descent(pt)) / 2.0), "WANTED", HORIZONTAL_ALIGNMENT_LEFT, -1, pt, Color("a3140f"))
	on.draw_set_transform(Vector2.ZERO)


static func _pill(col: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.02, 0.02, 0.06, 0.88)
	sb.border_color = Color(col, 0.9)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(14)
	sb.shadow_color = Color(col, 0.35)
	sb.shadow_size = 4
	return sb
