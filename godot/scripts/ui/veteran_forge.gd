extends Control
## A card reaching a new veteran rank (after a match: screens/post_match.gd): the metal's hammered on in three blows, from the
## foot of the card up; then what the rank adds: the scars land, or whoever's in the picture bursts out over the frame.
## A click hurries it along, another closes it. (No class_name: a patch can't add one. Use preload.)

const Word := preload("res://scripts/ui/comic_word.gd")
const WORDS := ["KLANG!", "KLONG!", "KRANG!"]
const MID := Vector2(960, 508)
const CARD := Vector2(452, 640)

signal closed

var _tier := 1
var _card := {}
var _art: TextureRect
var _mat: ShaderMaterial
var _glow: Color
var _tilt := Vector2.ZERO
var _hurry := false
var _done := false


static func open(parent: Control, id: String, tier: int) -> Control:
	var me = load("res://scripts/ui/veteran_forge.gd").new()
	me._card = CardDB.get_card(id)
	me._tier = clampi(tier, 1, 3)
	parent.add_child(me)
	return me


func _ready() -> void:
	size = Vector2(1920, 1080)
	z_index = 95
	mouse_filter = Control.MOUSE_FILTER_STOP
	_glow = Color.html(str(UI.VeteranLook.style_of(_card).get("glow", "ffb347")))
	var metal: Color = UI.VETERAN_COLORS[_tier]
	var veil := ColorRect.new()
	veil.size = size
	veil.color = Color(0.02, 0.015, 0.03, 0.93)
	veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(veil)
	# The light of the forge, from under the card
	var fire := GradientTexture2D.new()
	fire.fill = GradientTexture2D.FILL_RADIAL
	fire.fill_from = Vector2(0.5, 0.5)
	fire.fill_to = Vector2(1.0, 0.5)
	fire.gradient = Gradient.new()
	fire.gradient.set_color(0, Color(_glow.lerp(Color("ff7a1c"), 0.5), 0.55))
	fire.gradient.set_color(1, Color(_glow, 0.0))
	var light := UI.texture_rect(fire, Vector2(1500, 1150))
	light.position = MID - light.size / 2.0
	light.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(light)
	_art = UI.texture_rect(UI.card_art(_card) if UI.card_art(_card) else CardDB.back(), CARD)
	_art.position = MID - CARD / 2.0
	_art.pivot_offset = CARD / 2.0
	_mat = UI.card_material(CARD, int(_card.get("rarity", 1)), Game.anim_card(_card), true)
	_art.material = _mat
	add_child(_art)
	UI.veteran_fx(_mat, _tier - 1, _card)      # (as it was)
	UI.cover_fx(_mat, Game.cover_of(_card), _card)
	var said := UI.label("%s HAS EARNED ITS %s" % [str(_card.get("name", "?")).to_upper(), ["BRONZE", "STEEL", "GOLD"][_tier - 1]], 30, Color(1, 1, 1, 0.9), true)
	said.size = Vector2(1920, 40)
	said.position = Vector2(0, 64)
	said.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(said)
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.25)
	_art.scale = Vector2.ONE * 0.8
	_art.create_tween().tween_property(_art, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.warm(["anvil", "slam", "boom", "promote"])
	light.modulate.a = 0.5
	await _wait(0.8)
	await UI.VeteranLook.ready_to_forge(_mat, _tier, _card)
	# Three blows, each one a third of the way up
	for i in 3:
		_blow(i)
		light.create_tween().tween_property(light, "modulate:a", 0.75 + 0.1 * i, 0.3).from(1.0)
		await _strike(i * 0.16, (i + 1) * 0.16, 0.24)      # (0.48: the metal is all the way up, still hot at the top)
		await _wait(0.36 if i < 2 else 0.1)
	await _strike(0.48, 0.72, 0.5)
	# And what the rank is about
	Sfx.play("boom", 1.05, -3.0)
	Sfx.play("promote", 1.0, -2.0)
	_sparks(MID, 130, 1500.0, metal)
	_flash(metal, 0.55)
	_jolt(18.0)
	var name_l := Word.slap(self, UI.VETERAN_NAMES[_tier] + "!", Vector2(960, 936), 900.0, metal.lightened(0.15), Color(_glow.darkened(0.45), 1.0), 128, -0.03)
	name_l.z_index = 2
	await _strike(0.72, 1.0, 0.45)
	_done = true
	var go := UI.label("CLICK TO GO ON", 18, Color(1, 1, 1, 0.55), true)
	go.size = Vector2(1920, 24)
	go.position = Vector2(0, 1032)
	go.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(go)
	Game.buzz(40)


## The metal goes from this far on to that far.
func _strike(from: float, to: float, secs: float) -> void:
	var t := create_tween()
	t.tween_method(func(v: float): UI.VeteranLook.forging(_mat, v), from, to, 0.05 if _hurry else secs).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	await UI.ended(t)


func _blow(i: int) -> void:
	Sfx.play("anvil", [1.0, 1.06, 0.92][i], -1.0)
	Sfx.play("slam", 1.25, -9.0)
	Game.buzz(18)
	var y := MID.y + CARD.y * (0.5 - (i + 0.6) / 3.0)
	for sx in [-1.0, 1.0]:
		_sparks(Vector2(MID.x + sx * CARD.x * 0.5, y), 46, 1050.0, Color("ffb347"))
	_flash(Color("ffd9a0"), 0.16)
	_jolt(9.0)
	var side := 1.0 if i % 2 == 0 else -1.0
	var w := Word.slap(self, WORDS[i], Vector2(960 + side * 470, y - 40), 330.0, Color("ffd84a"), Color("c4122f"), 110, 0.10 * side)
	var out := w.create_tween()
	out.tween_interval(0.42)
	out.tween_property(w, "modulate:a", 0.0, 0.2)
	out.tween_callback(w.queue_free)
	# The card takes the blow
	var t := _art.create_tween()
	t.tween_property(_art, "scale", Vector2(1.035, 0.965), 0.04)
	t.tween_property(_art, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _sparks(at: Vector2, amount: int, speed: float, col: Color) -> void:
	var p := CPUParticles2D.new()
	p.position = at
	p.amount = amount
	p.lifetime = 0.85
	p.one_shot = true
	p.explosiveness = 1.0
	p.spread = 180.0
	p.initial_velocity_min = speed * 0.2
	p.initial_velocity_max = speed
	p.gravity = Vector2(0, 1500)
	p.damping_min = 100.0
	p.damping_max = 500.0
	p.particle_flag_align_y = true          # (streaks, along the way they fly)
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.3
	var streak := GradientTexture2D.new()
	streak.width = 5
	streak.height = 30
	streak.gradient = Gradient.new()
	streak.gradient.set_color(0, Color(1, 1, 1, 0.0))
	streak.gradient.set_color(1, Color.WHITE)
	streak.fill_to = Vector2(0, 1)
	p.texture = streak
	var g := Gradient.new()
	g.set_color(0, Color(1.0, 0.97, 0.85))
	g.set_color(1, Color(col, 0.0))
	g.add_point(0.35, col)
	p.color_ramp = g
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	p.material = add
	add_child(p)
	p.emitting = true
	get_tree().create_timer(1.4).timeout.connect(p.queue_free)


func _flash(col: Color, much: float) -> void:
	if Game.flash_level() <= 0.0:
		return
	var f := ColorRect.new()
	f.size = size
	f.color = Color(col, much * Game.flash_level())
	f.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(f)
	var t := f.create_tween()
	t.tween_property(f, "color:a", 0.0, 0.3)
	t.tween_callback(f.queue_free)


func _jolt(much: float) -> void:
	much *= Game.flash_level()
	var t := create_tween()
	for i in 5:
		t.tween_property(self, "position", Vector2(randf_range(-1, 1), randf_range(-1, 1)) * much * (1.0 - i / 5.0), 0.035)
	t.tween_property(self, "position", Vector2.ZERO, 0.05)


func _wait(secs: float) -> void:
	while secs > 0.0 and not _hurry:
		await get_tree().process_frame
		secs -= get_process_delta_time()


func _process(_d: float) -> void:
	if _done:      # (it tilts toward the mouse, to look it over)
		var m := ((get_local_mouse_position() - MID) / Vector2(700, 500)).clamp(-Vector2.ONE, Vector2.ONE)
		_tilt = _tilt.lerp(Vector2(-m.x, m.y) * 13.0, 0.12)
		_mat.set_shader_parameter("y_rot", _tilt.x)
		_mat.set_shader_parameter("x_rot", _tilt.y)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		_on()
		accept_event()


func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("ui_accept") or e.is_action_pressed("ui_cancel"):
		_on()
		get_viewport().set_input_as_handled()


func _on() -> void:
	if not _done:
		_hurry = true
		return
	_done = false
	set_process_unhandled_input(false)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var t := create_tween()
	t.tween_property(self, "modulate:a", 0.0, 0.2)
	t.tween_callback(func():
		closed.emit()
		queue_free())
