extends Control
## A leader joins you: what an ending of a Story Mode campaign wins (backend/economy/story.js giveLeader). Its card lies face down
## in the dark with light leaking out round it, shakes, and turns over on a burst of its clan's colours, like a page of a comic;
## beside it what it does, and where to put it in charge. Over whatever's up (the match that's just been won, the story's map):
##   await LeaderWon.reveal(self, card id, the ending's name)
## (No class_name: a patch can't add one. Use preload.)

signal closed

const PAGE := preload("res://shaders/evolve_page.gdshader")
const Keywords := preload("res://scripts/keywords.gd")
const Word := preload("res://scripts/ui/comic_word.gd")
const PAGE_SIZE := Vector2(3900, 2700)   # (the page, its middle behind the card: it reaches past every screen's edges)
const SHAKES := 7

var _id := ""
var _ending := ""
var _card := {}
var _col := Color.WHITE
var _page: ColorRect
var _ink: ShaderMaterial
var _hold: Control       # the card, and what turns with it
var _back: TextureRect
var _art: TextureRect
var _mat: ShaderMaterial
var _told: Control       # who they are
var _word: Label
var _open := false       # it's turned over
var _tilt := Vector2.ZERO
var _t := 0.0


static func reveal(host: Node, id: String, ending := "") -> void:
	if CardDB.get_card(id).is_empty() or not host.is_inside_tree():
		return
	var layer := CanvasLayer.new()
	layer.layer = 61   # (over the story's comic pages: cutscene.gd's is 60)
	host.add_child(layer)
	var v := new()
	v._id = id
	v._ending = ending
	layer.add_child(v)
	await v.closed
	if is_instance_valid(layer):
		layer.queue_free()


func _ready() -> void:
	_card = CardDB.get_card(_id).duplicate()
	_card.id = _id
	_col = CardDB.clan(str(_card.get("clan", ""))).get("color", UI.GOLD)
	theme = UI.theme()   # (on a layer of its own it has nobody to take it from)
	size = UI.frame()
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_ALL
	grab_focus.call_deferred()
	var quiet: bool = Game.photosafe()
	var tall := UI.low(690, 590)
	var at := Vector2(560, size.y / 2.0 + UI.low(44, 34))
	# The page behind it
	_ink = ShaderMaterial.new()
	_ink.shader = PAGE
	_page_set("col", _col)
	_page_set("size", PAGE_SIZE)
	_page_set("soft", 1.0 if quiet else 0.0)
	_page_set("seed", float(_id.hash() % 97))
	_page = ColorRect.new()
	_page.size = PAGE_SIZE
	_page.position = at - PAGE_SIZE / 2.0
	_page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_page.material = _ink
	var under := Node2D.new()   # (a phone's screen stretches what covers it all to its edges: widescreen.gd. Not this)
	add_child(under)
	under.add_child(_page)
	# The card, face down
	var box := Vector2(roundf(tall * 340.0 / 482.0), tall)
	_hold = Control.new()
	_hold.size = box
	_hold.position = at - box / 2.0
	_hold.pivot_offset = box / 2.0
	_hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hold)
	_back = UI.texture_rect(CardDB.back(str(_card.get("clanTag", ""))), box)
	_back.stretch_mode = TextureRect.STRETCH_SCALE
	_art = UI.texture_rect(UI.card_art(_card), box)
	_mat = UI.card_material(box, int(_card.get("rarity", 1)), _card, true)   # (it moves here: this once, whoever has its animated version)
	_art.material = _mat
	for c in [_back, _art]:
		c.pivot_offset = box / 2.0
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_hold.add_child(c)
	_art.visible = false
	_told = _about(Vector2(1010, 0), 800.0)
	_told.modulate.a = 0.0
	_come(quiet, at, tall)


## Who they are: their name, how they were won, their numbers, what they do, and where to put them in charge.
func _about(at: Vector2, wide: float) -> Control:
	var p := UI.panel(_col, Color(0.03, 0.025, 0.06, 0.94))
	p.custom_minimum_size = Vector2(wide, 0)
	add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", int(UI.low(10, 6)))
	p.add_child(v)
	var line := func(words: String, px: int, c: Color, bold := true) -> Label:
		var l := UI.label(words, px, c, bold)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(wide - 60.0, 0)
		v.add_child(l)
		return l
	line.call("A NEW LEADER FOR THE %s" % str(_card.get("clanName", _card.get("clan", ""))).to_upper(), 22, _col.lightened(0.35))
	line.call(str(_card.get("name", "")).to_upper(), 46, Color.WHITE)
	if _ending != "":
		line.call("Won by the ending “%s”" % _ending.capitalize(), 20, UI.GOLD)
	line.call("ATK %d    DEF %d    INFLUENCE %d" % [int(_card.get("attack", 0)), int(_card.get("defense", 0)), int(_card.get("influence", _card.get("defense", 0)))], 26, UI.GOLD)
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.fit_content = true
	t.scroll_active = false
	t.meta_underlined = false
	t.custom_minimum_size = Vector2(wide - 60.0, 0)
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for k in ["normal_font_size", "bold_font_size"]:
		t.add_theme_font_size_override(k, UI.text_size(21))
	t.add_theme_constant_override("line_separation", 3)
	t.add_theme_constant_override("paragraph_separation", int(UI.low(7, 4)))
	t.text = Keywords.markup(str(_card.get("effectText", ""))).replace("AWAKEN:", "[color=#f4c430][b]AWAKEN[/b][/color]:")
	v.add_child(t)
	v.add_child(HSeparator.new())
	line.call("To put them in charge, open one of your %s decks in the deck builder and press CHANGE LEADER." % str(_card.get("clanName", "")), 20, Color(0.86, 0.86, 0.94), false)
	var b := UI.button("CONTINUE", _close, Vector2(300, 60), UI.GOLD)
	b.size_flags_horizontal = Control.SIZE_SHRINK_END
	v.add_child(b)
	var middle := func() -> void: p.position.y = maxf(8.0, (size.y - p.size.y) / 2.0)   # (its words wrap a frame late)
	p.position = at
	p.resized.connect(middle)
	p.reset_size()
	middle.call()
	p.set_meta("button", b)
	return p


func _page_set(what: String, x) -> void:
	_ink.set_shader_parameter(what, x)


func _come(quiet: bool, at: Vector2, tall: float) -> void:
	_hold.scale = Vector2.ONE * 0.72
	_hold.modulate.a = 0.0
	Sfx.play("whoosh", 0.75)
	var t := create_tween()
	t.set_parallel()
	t.tween_method(func(x: float): _page_set("gather", x), 0.0, 1.0, 0.35)
	t.tween_property(_hold, "modulate:a", 1.0, 0.25)
	t.tween_property(_hold, "scale", Vector2.ONE * 0.9, 1.5).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	t.tween_method(func(x: float): _page_set("light", x), 0.0, 0.5 if quiet else 1.0, 1.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	Sfx.play("riser", 0.8, -5.0)
	var shake := create_tween()
	shake.tween_interval(0.55)
	for i in SHAKES:   # (harder and harder)
		shake.tween_property(_hold, "rotation_degrees", (1.0 + i * 0.5) * (1.0 if i % 2 == 0 else -1.0) * (0.4 if quiet else 1.0), 0.95 / SHAKES)
	await UI.ended(t)
	if not is_inside_tree():
		return
	# It turns over, and the page bursts
	var turn := create_tween()
	turn.tween_property(_hold, "rotation_degrees", 0.0, 0.05)
	turn.tween_property(_hold, "scale", Vector2(0.0, 0.98), 0.13).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	await UI.ended(turn)
	if not is_inside_tree():
		return
	_back.visible = false
	_art.visible = true
	_open = true
	Sfx.play("pack_open", 0.9, -1.0)
	Sfx.play("promote", 1.0, -3.0)
	if not quiet:
		Game.buzz(60)
	var out := create_tween().set_parallel()
	out.tween_property(_hold, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	out.tween_method(func(x: float): _page_set("burst", x), 0.0, 1.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	out.tween_method(func(x: float): _page_set("gold", x), 0.0, 1.0, 0.3)
	out.tween_method(func(x: float): _page_set("star", x), 0.0, tall / 540.0, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT).set_delay(0.06)
	out.tween_method(func(x: float): _mat.set_shader_parameter("glare", x), 1.0, 0.0, 0.7)
	_sparks(at, quiet)
	_word = Word.slap(self, "NEW LEADER!", Vector2(at.x, at.y - tall / 2.0 - UI.low(30, 24)), 560.0, UI.GOLD, _col.darkened(0.45), int(UI.low(104, 88)), -0.06)
	await UI.ended(out)
	if not is_inside_tree():
		return
	_told.position.x += 60.0
	var say := create_tween().set_parallel()
	say.tween_property(_told, "modulate:a", 1.0, 0.25)
	say.tween_property(_told, "position:x", _told.position.x - 60.0, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	(_told.get_meta("button") as Button).grab_focus()


func _sparks(at: Vector2, quiet: bool) -> void:
	var p := CPUParticles2D.new()
	p.position = at
	p.amount = 40 if quiet else 110
	p.lifetime = 1.5
	p.one_shot = true
	p.explosiveness = 0.95
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = _hold.size * 0.42
	p.spread = 180.0
	p.initial_velocity_min = 260.0
	p.initial_velocity_max = 1050.0
	p.damping_min = 300.0
	p.damping_max = 700.0
	p.gravity = Vector2(0, 260)
	p.scale_amount_min = 3.0
	p.scale_amount_max = 9.0
	p.color = UI.GOLD.lightened(0.2)
	var fade := Gradient.new()
	fade.set_color(0, Color.WHITE)
	fade.set_color(1, Color(1, 1, 1, 0))
	p.color_ramp = fade
	add_child(p)
	move_child(p, _hold.get_index())
	p.emitting = true


func _process(delta: float) -> void:
	_t += delta
	_page_set("rush", _t * 1.3)
	_page_set("turn", _t * 0.035)
	if not _open:
		return
	# The card leans toward the mouse, and catches the light
	var m := ((get_local_mouse_position() - _hold.position - _hold.size / 2.0) / (size * 0.5)).clamp(-Vector2.ONE, Vector2.ONE)
	_tilt = _tilt.lerp(Vector2(-m.x, m.y) * 11.0, 1.0 - exp(-6.0 * delta))
	_mat.set_shader_parameter("y_rot", _tilt.x)
	_mat.set_shader_parameter("x_rot", _tilt.y)


func _unhandled_input(e: InputEvent) -> void:
	if _open and e.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_close()


func _close() -> void:
	if not _open:
		return
	_open = false
	Sfx.play("click")
	var t := create_tween()
	t.tween_property(self, "modulate:a", 0.0, 0.2)
	await UI.ended(t)
	closed.emit()
