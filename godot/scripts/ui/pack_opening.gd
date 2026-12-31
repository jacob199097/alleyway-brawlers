extends Control
## The pack opening, full screen, for the cards the server rolled (shop.gd buys the pack; nothing here
## decides what's in it):
##   1. You're sat at a table (assets/bg_pack.jpg). The pack comes down on the mat in front of you: off the shop's shelf the first
##      time, slid or tossed across after that. Light leaks out from under it in the colour of the best card inside, and one holding
##      an Epic rattles. Click it, or drag it up, and it's in your hands: it leans and swings with them (up and down shakes it).
##   2. The player tears it open: the strip comes away as far as they pull, notch by notch, and stays there when they let go; a click
##      (or SPACE) does it all. Light pours out, the pack shakes, then bursts.
##   3. The cards land on the mat face down, light coming out from under them by rarity. Drag one up for a peek, all the way (or click
##      it) to turn it over: Commons flip, Rares charge up and burst, Epics and Legendaries take centre stage. REVEAL ALL turns the rest.
##   4. NEW on cards they didn't have, the clan's collection filling up, and OPEN ANOTHER (free packs
##      first), which buys the next one without leaving this screen.
## Keys: SPACE/ENTER picks the pack up and tears it, turns the next card, then opens another. ESC: reveal all, then done.
## No class_name (patches can't add one):
##   load("res://scripts/ui/pack_opening.gd").open(parent, pack, data, currency, from_rect)
## signal another(currency): the shop buys one more and calls next_pack(data), or buy_failed().

const Pack3D := preload("res://scripts/ui/pack_3d.gd")     # (the pack in real foil; without its model, the flat one)
const Totem := preload("res://scripts/duel/totem.gd")
const ClipList := preload("res://scripts/ui/clip_list.gd")

signal another(currency: String)
signal closed

const CARD := Vector2(300, 424)
const PACK := Vector2(396, 528)
const STAGE := Vector2(960, 470)     # in your hands
const TABLE := Vector2(960, 700)     # the middle of the mat (tools/blender/render_rooms.py, stall)
const LIE := 57.0                    # how far back what lies there leans, from where you sit
const FAR := 0.84                    # how big a pack is down there, being further off
const MAT := {"gap": 0.80, "size": 0.66, "y": 716.0}     # the cards on it: how much closer together than in your hands, how big, where
const NOTCH := 0.05                  # foil tears in little jerks
const STRIP := 0.105                 # how much of the pack's height tears off (below the crimp)
const COST := {"karat": 200, "contraband": 100, "free": 1}
const BIG_WORD := {3: "RARE", 4: "EPIC!", 5: "LEGENDARY!"}
## How strongly a face-down card glows by rarity (a wide halo and a tight neon rim), and once it's turned over
const AURA := {1: 0.08, 2: 0.3, 3: 0.6, 4: 0.9, 5: 1.0}
const AURA_SHOWN := {1: 0.0, 2: 0.08, 3: 0.18, 4: 0.32, 5: 0.42}
const RIM := {1: 0.0, 2: 0.45, 3: 0.8, 4: 1.0, 5: 1.0}
const RIM_SHOWN := {1: 0.0, 2: 0.12, 3: 0.3, 4: 0.5, 5: 0.6}

enum Phase { ENTER, READY, TEARING, OPENING, PICK, MOMENT, DONE, LYING }

var pack: Dictionary = {}
var currency := "karat"
var from_rect := Rect2()
var hand := Vector2.INF             # (tests: a hand of their own)
var _stand: Control

var _phase := Phase.ENTER
var _result: Dictionary = {}
var _best := 1
var _tease := Color.WHITE           # the colour of the best card inside
var _clan_col := Color("b388ff")
var _add: CanvasItemMaterial
var _bg: ColorRect
var _stage_mat: ShaderMaterial
var _layer: Control                 # pack and cards (this is what shakes)
var _ui: Control                    # words and buttons
var _zoom_host: Control             # a card zoomed in (UI.card_zoom), over everything
var _post_mat: ShaderMaterial
var _post: ColorRect
var _fx := {"wave_strength": 0.0, "aberration": 0.0, "impact": 0.0}
var _shake := 0.0
var _time := 0.0
var _music_db := 0.0
var _music_bus := -1
var _buying := false
var _closing := false
var _balance: HBoxContainer

# The pack
var _pack_root: Control
var _foil: Node2D = null            # the 3D pack (Pack3D), or null: the flat pictures below
var _pack_whole: TextureRect
var _pack_mat: ShaderMaterial
var _pack_glow: TextureRect
var _lean := Vector2.ZERO         # the room behind goes a little with the mouse
var _cat := {}                    # its cat (data/clips.json, "bg_pack"): it watches the pack, and gets a fright when that goes off
var _cat_f := 0.0                 # which of its frames
var _cat_was := -1
var _cat_sheet := ""              # (their picture, on its way)
var _strip: TextureRect
var _body: TextureRect
var _seam: TextureRect
var _sparks: CPUParticles2D
var _swipe: TextureRect
var _span := Vector2(0, PACK.x)     # the pack's visible left and right edges, in its own coordinates
var _tilt := Vector2.ZERO
var _shadow: TextureRect          # its shadow on the mat
var _at := TABLE                  # where its middle is, how far it lies down (1: flat), its spin there in degrees, its size
var _laid := 1.0
var _spin := 0.0
var _rest := 0.0                  # (the spin it came to rest with)
var _eager := false               # SPACE already, while it was still on its way
var _grow := 1.0
var _speed := Vector2.ZERO
var _knock := false
var _hold := ""                   # what a drag on it does: "", "tear" or "move"
var _grab := Vector2.ZERO         # where it was taken hold of
var _shook := 0.0
var _shook_way := 0.0
var _want := 0.0                  # how far they've pulled the strip (_tear follows, notch by notch)
var _from_tear := 0.0
var _pull_way := 0.0
var _lit := false                 # the room has lamps of its own
var _lamp := 0.0
var _lamp_t: Tween
var _swing := 0.0
var _swing_v := 0.0
var _turned := 0                  # cards turned over so far
var _peek := {}                   # the card they're lifting the edge of
var _peek_from := Vector2.ZERO
var _tear := 0.0
var _tear_dir := 1.0
var _tear_snd := 0.0
var _dragging := false
var _moved := 0.0
var _auto := false
var _hint: Label
var _hint_sub: Label

# The cards: {c, rarity, root, art, mat, aura, motes, home, rot, revealed, busy, lift, tilt, style, seed}
var _cards: Array = []
var _queue: Array = []
var _running := false
var _fast := false
var _skip_hold := false
var _reveal_btn: Button
var _bottom: Control

static var _tex := {}


static func open(parent: Control, pack_: Dictionary, data: Dictionary, currency_: String, from := Rect2()) -> Control:
	var o: Control = load("res://scripts/ui/pack_opening.gd").new()
	o.pack = pack_
	o.currency = currency_
	o.from_rect = from
	parent.add_child(o)
	o.start(data)
	return o


func _ready() -> void:
	size = UI.frame()
	_stand = Control.new()   # (all of it is laid out on 1920×1080: a phone's lower frame shows it smaller, in the middle)
	_stand.size = Vector2(1920, 1080)
	_stand.scale = Vector2.ONE * size.y / 1080.0
	_stand.position.x = 960.0 * (1.0 - _stand.scale.x)
	_stand.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_meta("finger_holds", true)   # (touch.gd: a finger resting on the pack has hold of it)
	_add = CanvasItemMaterial.new()
	_add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	if pack.get("color") is Color:
		_clan_col = pack.color
	_bg = ColorRect.new()
	_bg.size = size
	_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage_mat = ShaderMaterial.new()
	_stage_mat.shader = preload("res://shaders/pack_stage.gdshader")
	_stage_mat.set_shader_parameter("glow_color", _clan_col)
	_stage_mat.set_shader_parameter("glow", 0.0)
	_stage_mat.set_shader_parameter("rays", 0.0)
	var room := UI.tex("bg_pack.jpg")   # (the back of the stall, lit by the pack)
	if room:
		_stage_mat.set_shader_parameter("room", room)
		_stage_mat.set_shader_parameter("furnished", 1.0)
		var lamps := UI.tex("bg_pack_lamp.jpg")
		if lamps:
			_lit = true
			_stage_mat.set_shader_parameter("room_lamp", lamps)
		_cat_in()
	_bg.material = _stage_mat
	_bg.modulate.a = 0.0
	add_child(_bg)
	create_tween().tween_property(_bg, "modulate:a", 1.0, 0.35)
	_ambient()
	add_child(_stand)
	_layer = _full_layer(_stand)
	_ui = _full_layer(_stand)
	_zoom_host = _full_layer(self)
	var title := UI.label("%s  PACK" % str(pack.get("label", "")).to_upper(), 40, _clan_col.lightened(0.25), true)
	title.size = Vector2(1920, 56)
	title.position = Vector2(0, 26)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_ui.add_child(title)
	_balance = UI.purse(80)
	_ui.add_child(_balance)
	_refresh_balance()
	# Full-screen hit effects over everything (shaders/post.gdshader, as in the duel)
	var layer := CanvasLayer.new()
	layer.layer = 20
	add_child(layer)
	_post = ColorRect.new()
	_post.size = size
	_post.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_post_mat = ShaderMaterial.new()
	_post_mat.shader = preload("res://shaders/post.gdshader")
	_post.material = _post_mat
	_post.visible = false
	layer.add_child(_post)
	# The music steps back while a pack is open
	_music_bus = AudioServer.get_bus_index("Music")
	if _music_bus >= 0:
		_music_db = AudioServer.get_bus_volume_db(_music_bus)
		var bus := _music_bus
		create_tween().tween_method(func(v: float): AudioServer.set_bus_volume_db(bus, v), _music_db, _music_db - 10.0, 0.6)


## The stockroom's cat takes its place (not on a phone, which doesn't have it, nor with the battery saver on).
func _cat_in() -> void:
	const SHEET := "res://assets/film/bg_pack_q.webp"
	if Game.battery_saver() or not ResourceLoader.exists(SHEET):
		return
	var known: Dictionary = ClipList.of("bg_pack")
	var who: Array = known.get("stay", {}).get("who", [])
	if who.is_empty() or who[0].get("acts", []).size() < 2:
		return
	_cat = {"frames": who[0].frames, "calm": int(who[0].acts[0]), "of": known.of, "on": known.stay.sheet, "fps": float(known.stay.fps)}
	_cat_sheet = SHEET
	ResourceLoader.load_threaded_request(SHEET)


## It goes on with what it does.
func _cat_on_with(delta: float) -> void:
	if _cat_sheet != "":
		if ResourceLoader.load_threaded_get_status(_cat_sheet) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
		var sheet = ResourceLoader.load_threaded_get(_cat_sheet)
		_cat_sheet = ""
		if not ClipList.fits(sheet, [_cat.on[0], _cat.on[1]]):
			_cat = {}
			return
		_stage_mat.set_shader_parameter("cat", sheet)
	var before := _cat_f
	_cat_f += delta * _cat.fps
	if (before < _cat.calm and _cat_f >= _cat.calm) or _cat_f >= _cat.frames.size():
		_cat_f = 0.0
	var i := int(_cat_f)
	if i == _cat_was:
		return
	_cat_was = i
	var q: Array = _cat.frames[i]
	var of := Vector4(_cat.of[0], _cat.of[1], _cat.of[0], _cat.of[1])
	var on := Vector4(_cat.on[0], _cat.on[1], _cat.on[0], _cat.on[1])
	_stage_mat.set_shader_parameter("cat_at", Vector4(q[0], q[1], q[2], q[3]) / of)
	_stage_mat.set_shader_parameter("cat_from", Vector4(q[4], q[5], q[6], q[7]) / on)


## A bang: off the ground it goes.
func _cat_fright() -> void:
	if not _cat.is_empty():
		_cat_f = float(_cat.calm)


func _exit_tree() -> void:
	if _cat_sheet != "":   # (asked for, and not taken yet)
		ResourceLoader.load_threaded_get(_cat_sheet)
	if _music_bus >= 0:
		AudioServer.set_bus_volume_db(_music_bus, _music_db)


func _full_layer(on: Control) -> Control:
	var c := Control.new()
	c.size = on.size
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	on.add_child(c)
	return c


# ── A round: one pack ────────────────────────────────────────────────────────

func start(data: Dictionary) -> void:
	_result = data
	_best = 1
	for c in data.get("cardsReceived", []):
		_best = maxi(_best, int(c.get("rarity", 1)))
	_tease = UI.rarity_color(_best) if _best >= 3 else Color(1.0, 0.95, 0.85)
	_stage_mat.set_shader_parameter("ray_color", _tease)
	_stage_mat.set_shader_parameter("glow_color", _clan_col)
	_tear = 0.0
	_tear_snd = 0.0
	_auto = false
	_dragging = false
	_fast = false
	_hold = ""
	_want = 0.0
	_turned = 0
	_peek = {}
	_eager = false
	_phase = Phase.ENTER
	_stage_to(0.26 if _lit else 0.6, 0.04, 0.6)
	_lamp_to(0.9, 0.6)
	_build_pack()
	await _pack_entrance()
	if not is_inside_tree() or _phase != Phase.ENTER:
		return
	_phase = Phase.LYING
	if _eager:
		_pick_up(true)
		return
	_show_hint("PICK IT UP", "tap it, or drag it up" if Game.mobile() else "click it, or drag it up  ·  SPACE")


## The shop bought another one: clear the table and open it.
func next_pack(data: Dictionary) -> void:
	_buying = false
	await _clear_round()
	_refresh_balance()
	start(data)


func buy_failed() -> void:
	_buying = false


func _clear_round() -> void:
	_hide_hint()
	var gone: Array = []
	for k in _cards:
		gone.append(k.root)
		gone.append_array(k.get("labels", []))
	if _bottom:
		gone.append(_bottom)
	if _reveal_btn:
		gone.append(_reveal_btn)
	for n in gone:
		if is_instance_valid(n):
			n.create_tween().tween_property(n, "modulate:a", 0.0, 0.25)
	for k in _cards:
		k.root.create_tween().tween_property(k.root, "position:y", k.root.position.y + 140.0, 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	await get_tree().create_timer(0.27).timeout
	for n in gone:
		if is_instance_valid(n):
			n.queue_free()
	_cards.clear()
	_queue.clear()
	_bottom = null
	_reveal_btn = null


func _refresh_balance() -> void:
	UI.purse_show(_balance, int(Game.player.get("free_packs", 0)))


# ── The pack ─────────────────────────────────────────────────────────────────

func _build_pack() -> void:
	var tex: Texture2D = UI.tex(str(pack.get("image", "")))
	if tex == null:
		tex = CardDB.back()
	_pack_root = Control.new()
	_pack_root.size = PACK
	_pack_root.pivot_offset = PACK / 2
	_pack_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shadow = _soft(PACK * Vector2(0.98, 0.52))
	_layer.add_child(_shadow)
	_layer.add_child(_pack_root)
	_pack_glow = _glow(Color(_tease, 0.0), PACK * Vector2(1.7, 1.4))
	_pack_glow.position = PACK / 2 - _pack_glow.size / 2
	_pack_glow.pivot_offset = _pack_glow.size / 2
	_pack_root.add_child(_pack_glow)
	_pack_whole = UI.texture_rect(tex, PACK)
	_pack_mat = UI.card_material(PACK)
	_pack_whole.material = _pack_mat
	_pack_root.add_child(_pack_whole)
	# The two pieces it tears into: shown when the tear starts (the pack is flat by then)
	var ts := tex.get_size()
	var cut := roundf(ts.y * STRIP)
	var top := AtlasTexture.new()
	top.atlas = tex
	top.region = Rect2(0, 0, ts.x, cut)
	var low := AtlasTexture.new()
	low.atlas = tex
	low.region = Rect2(0, cut, ts.x, ts.y - cut)
	var sh := PACK.y * cut / ts.y
	_body = UI.texture_rect(low, Vector2(PACK.x, PACK.y - sh))
	_body.position = Vector2(0, sh)
	_body.pivot_offset = _body.size / 2
	_body.visible = false
	_pack_root.add_child(_body)
	_span = _visible_span(tex)
	# Light leaking from the seam (brighter as it tears)
	_seam = _glow(Color(_tease, 0.0), Vector2(_span.y - _span.x, 44), _line_tex())
	_seam.position = Vector2(_span.x, sh - 22)
	_pack_root.add_child(_seam)
	_strip = UI.texture_rect(top, Vector2(PACK.x, sh))
	_strip.visible = false
	_pack_root.add_child(_strip)
	# In real foil: the 3D pack takes the flat pictures' place (they stay, empty, for their sizes and places)
	_foil = Pack3D.make(tex, _clan_col, _tease, PACK.y, (_span.y - _span.x) / PACK.x / 2.0 * 1.06)
	if _foil:
		for n in [_pack_whole, _body, _strip]:
			n.texture = null
		_foil.position = PACK / 2
		_pack_root.add_child(_foil)
		_pack_root.move_child(_foil, _pack_whole.get_index())
	# A glint sliding along the seam: swipe here
	_swipe = _glow(Color(1, 1, 1, 0.0), Vector2(90, 90))
	_swipe.position = Vector2(_span.x - 45, sh - 45)
	_pack_root.add_child(_swipe)


## Where the pack's art actually is across its texture (packs can have empty space at the sides).
func _visible_span(tex: Texture2D) -> Vector2:
	var key := "span:%d" % tex.get_instance_id()
	if not _tex.has(key):
		var span := Vector2(PACK.x * 0.04, PACK.x * 0.96)
		var img := tex.get_image()
		if img and (not img.is_compressed() or img.decompress() == OK):
			var r := img.get_used_rect()
			if r.size.x > 0:
				span = Vector2(r.position.x + r.size.x * 0.03, r.end.x - r.size.x * 0.03) * PACK.x / img.get_width()
		_tex[key] = span
	return _tex[key]


func _pack_entrance() -> void:
	_rest = randf_range(-9.0, 9.0)
	_tilt = Vector2.ZERO
	_speed = Vector2.ZERO
	if from_rect.size.x > 0:
		# The first pack comes off the shop's shelf, over the table, and is slapped down on it
		var off: Vector2 = _stand.get_global_transform().affine_inverse() * from_rect.get_center()
		var small := from_rect.size.x / PACK.x / _stand.scale.x
		var over := Vector2(TABLE.x, 372)
		from_rect = Rect2()
		_spin = 0.0
		_put(off, 0.0, small)
		Sfx.play("whoosh", 0.75)
		if _foil:
			_foil.spin_in(0.62)
		var up := create_tween()
		up.tween_method(func(v: float): _put(off.lerp(over, v) - Vector2(0, sin(v * PI) * 60.0), 0.0, lerpf(small, 1.12, v)), 0.0, 1.0, 0.5).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		up.tween_interval(0.12)
		up.tween_callback(Sfx.play.bind("whoosh", 1.25, -5.0))
		up.tween_method(func(v: float):
			_spin = _rest * v
			_put(over.lerp(TABLE, v), minf(1.0, v * 1.25), lerpf(1.12, 1.0, v)), 0.0, 1.0, 0.16).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		await UI.ended(up)
		await _land(1.0)
	elif randf() < 0.5:
		# The next one's slid across the table, turning, and stops in front of you
		var way := 1.0 if randf() < 0.5 else -1.0
		var off := Vector2(TABLE.x + way * 1350.0, TABLE.y - 40.0)
		var turns := way * randf_range(300.0, 520.0)
		Sfx.play("slide", 1.0, -1.0)
		var along := create_tween()
		along.tween_method(func(v: float):
			_spin = lerpf(turns, _rest, v)
			_put(off.lerp(TABLE, v), 1.0), 0.0, 1.0, 0.85).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
		await get_tree().create_timer(0.42).timeout
		if not is_inside_tree():
			return
		Sfx.play("set", 0.8, -3.0)
		_swing_v += way * 0.9
		await UI.ended(along)
	else:
		# Or tossed: it comes over turning, and lands flat
		var off := Vector2(TABLE.x + randf_range(-520.0, 520.0), -380.0)
		var turns := randf_range(200.0, 340.0) * (1.0 if randf() < 0.5 else -1.0)
		Sfx.play("whoosh", 0.9)
		var down := create_tween()
		down.tween_method(func(v: float):
			_spin = lerpf(turns, _rest, v)
			_put(Vector2(lerpf(off.x, TABLE.x, v), lerpf(off.y, TABLE.y, v * v)), lerpf(0.35, 1.0, v), lerpf(1.5, 1.0, v)), 0.0, 1.0, 0.42)
		await UI.ended(down)
		await _land(0.75)


## Where the pack is: its middle, how far down it lies (1: flat on the mat, 0: facing you), its size.
func _put(at: Vector2, laid: float, grow := 1.0) -> void:
	_at = at
	_laid = laid
	_grow = grow
	_pose_pack()


func _pose_pack() -> void:
	if not is_instance_valid(_pack_root):
		return
	_pack_root.position = _at - PACK / 2
	_pack_root.scale = Vector2.ONE * lerpf(1.0, FAR, _laid) * _grow
	if _foil:
		_foil.turn.y = -LIE * _laid
		_foil.spin = _spin * _laid
		if _phase != Phase.TEARING:
			_foil.lean((_tilt + Vector2(sin(_time * 0.9), cos(_time * 1.3) * 0.5) * 5.0) * (1.0 - _laid))   # (never quite still in your hands: the light slides over it)
	else:
		_pack_mat.set_shader_parameter("y_rot", _tilt.x * (1.0 - _laid))
		_pack_mat.set_shader_parameter("x_rot", _tilt.y * (1.0 - _laid) - LIE * _laid)
		_pack_mat.set_shader_parameter("glare", clampf(_tilt.length() / 16.0, 0.0, 1.0) * (1.0 - _laid))
	_pack_glow.scale.y = lerpf(1.0, 0.62, _laid)
	var high := clampf((TABLE.y - _at.y) / (TABLE.y - STAGE.y), 0.0, 1.6)   # (the higher it is, the wider and fainter its shadow)
	_shadow.scale = Vector2.ONE * (FAR + 0.42 * high)
	_shadow.position = Vector2(_at.x, maxf(TABLE.y, _at.y)) - _shadow.size / 2 + Vector2(6, 14)
	_shadow.modulate.a = lerpf(0.85, 0.34, clampf(high, 0.0, 1.0)) * clampf(1.6 - high, 0.0, 1.0)


## It hits the table: a thud, dust, the lamps set swinging, and a little hop.
func _land(k: float) -> void:
	Sfx.play("slam", 1.15, -4.0 - 6.0 * (1.0 - k))
	Sfx.play("thump", 1.0, -3.0 - 6.0 * (1.0 - k))
	Sfx.play("karat", 1.7, -20.0)   # (the coins jump)
	Game.buzz(int(45 * k), 0.65 * k)
	_shake = maxf(_shake, 13.0 * k)
	_swing_v += (1.0 if randf() < 0.5 else -1.0) * 2.4 * k
	_puff(TABLE + Vector2(0, 24), PACK.x * FAR * 0.42, k)
	var hop := create_tween()
	hop.tween_method(func(v: float): _put(TABLE - Vector2(0, sin(v * PI) * 20.0 * k), 1.0 - 0.10 * k * sin(v * PI)), 0.0, 1.0, 0.13)
	hop.tween_callback(Sfx.play.bind("set", 0.9, -8.0))
	hop.tween_method(func(v: float): _put(TABLE - Vector2(0, sin(v * PI) * 5.0 * k), 1.0), 0.0, 1.0, 0.07)
	await UI.ended(hop)


## Dust out from under something, along the table.
func _puff(at: Vector2, wide: float, k: float) -> void:
	for way in [-1.0, 1.0]:
		var p := _emitter(Color(0.62, 0.54, 0.46, 0.16), int(22 * k) + 6, 0.95)
		p.texture = _soft_tex()
		p.scale_amount_min = 0.35 + 0.25 * k
		p.scale_amount_max = 0.8 + 0.6 * k
		p.position = at + Vector2(way * wide, 0)
		p.one_shot = true
		p.explosiveness = 1.0
		p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
		p.emission_rect_extents = Vector2(wide * 0.6, 34)
		p.direction = Vector2(way, -0.18)
		p.spread = 26.0
		p.initial_velocity_min = 90.0 * k
		p.initial_velocity_max = 330.0 * k
		p.gravity = Vector2(0, -30)
		p.damping_min = 260.0
		p.damping_max = 420.0
		_layer.add_child(p)
		_layer.move_child(p, 0)
		UI.later(p, 1.2, p.queue_free)


## Into your hands. then_tear: and it's torn open at once (SPACE does both).
func _pick_up(then_tear := false) -> void:
	if _phase != Phase.LYING:
		return
	_phase = Phase.READY
	Sfx.play("whoosh", 1.2, -9.0)
	Sfx.play("crinkle", randf_range(0.9, 1.1), -3.0)
	Game.buzz(20, 0.3)
	_lamp_to(0.55, 0.5)
	_stage_to(0.42 if _lit else 0.6, 0.10, 0.5)
	if then_tear:
		_hide_hint()
		await get_tree().create_timer(0.12 if _fast else 0.3).timeout
		if is_inside_tree():
			_auto_tear()
		return
	_show_hint("SWIPE ACROSS IT TO TEAR IT OPEN", "or tap it" if Game.mobile() else "or click it  ·  SPACE")
	# The swipe hint glides along the seam, again and again
	var s := _swipe.create_tween().set_loops()
	s.tween_property(_swipe, "modulate:a", 0.0, 0.25)
	s.tween_property(_swipe, "modulate:a", 0.9, 0.15)
	s.parallel().tween_property(_swipe, "position:x", _span.y - 45, 0.9).from(_span.x - 45).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	s.tween_property(_swipe, "modulate:a", 0.0, 0.2)
	s.tween_interval(0.45)


## Let go of low down: back on the table with it.
func _put_down() -> void:
	_phase = Phase.ENTER
	_hide_hint()
	_rest = randf_range(-9.0, 9.0)
	_spin = _rest
	var from := _at
	var t := create_tween()
	t.tween_method(func(v: float): _put(from.lerp(TABLE, v), v), 0.0, 1.0, 0.14).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	_swipe.modulate.a = 0.0
	_seam.modulate.a = 0.0
	await UI.ended(t)
	await _land(0.45)
	if is_inside_tree():
		_phase = Phase.LYING
		_show_hint("PICK IT UP", "tap it, or drag it up" if Game.mobile() else "click it, or drag it up  ·  SPACE")


func _process(delta: float) -> void:
	_time += delta
	var fx := Game.flash_level()   # (Settings → Screen Shake & Flashes)
	if _shake * fx > 0.15:
		_layer.position = Vector2(randf_range(-_shake, _shake), randf_range(-_shake, _shake)) * fx
		_shake *= exp(-delta * 7.0)
	else:
		_shake = 0.0
		_layer.position = Vector2.ZERO
	var m := (Game.pad.pointer(self) / size - Vector2(0.5, 0.5)).clamp(Vector2(-0.5, -0.5), Vector2(0.5, 0.5))
	_lean = _lean.lerp(m * 0.03, 1.0 - exp(-3.0 * delta))
	_stage_mat.set_shader_parameter("lean", _lean)
	if not _cat.is_empty():
		_cat_on_with(delta)
	for k in _fx:
		_post_mat.set_shader_parameter(k, _fx[k])
	_post.visible = _fx.values().any(func(x): return x > 0.002)
	if _phase == Phase.LYING:
		_idle_lying(delta)
	elif _phase == Phase.READY or _phase == Phase.TEARING:
		_idle_pack(delta)
	_idle_cards(delta)
	if _lit:   # (the lamps swing till they've had enough)
		_swing_v += (-_swing * 11.0 - _swing_v * 0.75) * minf(delta, 0.05)
		_swing = clampf(_swing + _swing_v * minf(delta, 0.05), -0.8, 0.8)
		_stage_mat.set_shader_parameter("swing", _swing)


## On the mat, waiting: light from under it, and one with something special in it won't lie still.
func _idle_lying(delta: float) -> void:
	var pulse := 0.5 + 0.5 * sin(_time * (2.5 + _best))
	var hot := _over_pack(_hand())
	var jump := 0.0
	if _best >= 4:
		jump = pow(maxf(0.0, sin(_time * 2.1)), 26.0)
		if jump > 0.5 and not _knock:
			Sfx.play("set", 0.75, -9.0)
			_swing_v += randf_range(-0.25, 0.25)
			_sparkle(TABLE + Vector2(randf_range(-110, 110), 10), _tease, 5, 0.4)
		_knock = jump > 0.5
	_spin = _rest + sin(_time * 75.0) * 1.8 * jump * (_best - 3)
	_put(TABLE - Vector2(0, 9.0 * jump * (_best - 3)), lerpf(_laid, 0.90 if hot else 1.0, 1.0 - exp(-10.0 * delta)))
	_pack_glow.modulate.a = lerpf(_pack_glow.modulate.a, 0.22 + 0.10 * _best + 0.14 * pulse + (0.1 if hot else 0.0), 1.0 - exp(-6.0 * delta))


## Where the mouse (or finger) is, on the table's 1920 × 1080.
func _hand() -> Vector2:
	return hand if hand != Vector2.INF else _stand.get_local_mouse_position()


func _over_pack(at: Vector2) -> bool:
	var half := PACK * lerpf(1.0, FAR, _laid) * Vector2(0.5, lerpf(0.5, 0.31, _laid))
	return Rect2(_at - half, half * 2.0).grow(34).has_point(at)


func _idle_pack(delta: float) -> void:
	var pulse := 0.5 + 0.5 * sin(_time * (2.5 + _best))
	var mouse := _hand()
	# It follows the hand that holds it, a little behind, and swings with the weight of it
	var to := STAGE + ((mouse - STAGE) * Vector2(0.045, 0.035)).clamp(Vector2(-40, -26), Vector2(40, 26)) + Vector2(0, sin(_time * 1.8) * 7.0)
	if _dragging and _hold == "move":
		to = STAGE + ((mouse - STAGE) * 0.62).clamp(Vector2(-420, -230), Vector2(420, 190))
	elif _phase == Phase.TEARING:
		to = STAGE + Vector2(_tear_dir * clampf(_want - _tear, 0.0, 0.3) * 130.0, 0)
	var was := _at
	_at = _at.lerp(to, 1.0 - exp(-(16.0 if _hold == "move" else 11.0) * delta))
	_speed = _speed.lerp((_at - was) / maxf(delta, 0.001), 1.0 - exp(-12.0 * delta))
	_laid = lerpf(_laid, 0.0, 1.0 - exp(-11.0 * delta))
	_grow = lerpf(_grow, 1.0, 1.0 - exp(-11.0 * delta))
	if _phase == Phase.READY:
		var m := ((mouse - STAGE) / (PACK * 0.6)).clamp(-Vector2.ONE, Vector2.ONE)
		var sway := (Vector2(_speed.x, -_speed.y) * 0.022).clamp(Vector2(-26, -26), Vector2(26, 26))
		_tilt = _tilt.lerp(Vector2(-m.x, m.y) * 16.0 * (0.4 if _hold == "move" else 1.0) + sway, 1.0 - exp(-9.0 * delta))
	_pose_pack()
	if _phase == Phase.READY:
		# Something special inside: the pack trembles now and then, and sparks spit from the seam
		if _best >= 4:
			var k := pow(maxf(0.0, sin(_time * 2.2)), 30.0)
			_pack_root.rotation = sin(_time * 70.0) * 0.025 * k * (_best - 3)
			if k > 0.7 and randf() < 0.25:
				_sparkle(_pack_root.position + Vector2(randf_range(_span.x, _span.y), _seam.position.y + 22), _tease, 3, 0.4)
		_pack_glow.modulate.a = 0.22 + 0.06 * _best + 0.12 * pulse
		_seam.modulate.a = (0.12 + 0.2 * pulse) * (1.0 if _best >= 3 else 0.5) * (1.0 - minf(1.0, _laid * 4.0))
	else:
		_pack_glow.modulate.a = 0.4 + 0.5 * _tear + 0.1 * pulse
		if not _auto:   # (torn as far as they've pulled, a notch at a time)
			var there := 1.0 if _want >= 0.97 else floorf(_want / NOTCH) * NOTCH
			if there > _tear:
				var v := lerpf(_tear, there, 1.0 - exp(-26.0 * delta))
				_tear_to(there if there - v < 0.004 else v)


# ── Tearing ──────────────────────────────────────────────────────────────────

func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		var at: Vector2 = _stand.get_transform().affine_inverse() * e.position
		if _phase in [Phase.LYING, Phase.READY, Phase.TEARING]:
			if e.pressed and _over_pack(at):
				_dragging = true
				_grab = at
				_from_tear = _tear
				_pull_way = 0.0
				_hold = ""
				_moved = 0.0
				_shook = 0.0
			elif not e.pressed and _dragging:
				_let_go(at)
		elif _phase == Phase.MOMENT and e.pressed:
			_skip_hold = true
	elif e is InputEventMouseMotion and _dragging and not _auto:
		_pulled(_stand.get_transform().affine_inverse() * e.position, e.relative / _stand.scale)


## The pack's dragged: sideways tears it, any other way moves it about (off the table, or up and down to hear what's in it).
func _pulled(at: Vector2, by: Vector2) -> void:
	_moved += by.length()
	if _hold == "" and _moved > 14.0:
		var way := at - _grab
		if _phase == Phase.TEARING or absf(way.x) > absf(way.y) * 0.8:
			_hold = "tear"
		else:
			_hold = "move"
		if _phase == Phase.LYING:
			_pick_up()
		if _hold == "tear" and _phase == Phase.READY:
			_begin_tear(signf(way.x))
		elif _phase == Phase.TEARING:
			_hide_hint()
	if _hold == "tear" and _phase == Phase.TEARING:
		if _pull_way == 0.0:
			_pull_way = signf(at.x - _grab.x)
		_want = clampf(maxf(_want, _from_tear + (at.x - _grab.x) * _pull_way / ((_span.y - _span.x) * 0.92)), 0.0, 1.0)
	elif _hold == "move" and _phase == Phase.READY:
		if signf(by.y) != _shook_way and absf(by.y) > 1.0:   # (it's going the other way now: the cards knock about inside)
			if _shook > 60.0:
				Sfx.play("set", randf_range(1.3, 1.7), -7.0)
				Sfx.play("crinkle", randf_range(1.1, 1.4), -5.0)
				Game.buzz(22, 0.35)
				_sparkle(_at + Vector2(randf_range(-90, 90), -PACK.y * 0.36), _tease, 4 + 3 * _best, 0.5)
			_shook = 0.0
			_shook_way = signf(by.y)
		_shook += absf(by.y)


func _let_go(at: Vector2) -> void:
	_dragging = false
	var did := _hold
	_hold = ""
	if _moved < 14.0:
		if _phase == Phase.LYING:
			_pick_up()
		else:
			_auto_tear()
	elif _phase == Phase.TEARING:
		if _want >= 0.7:
			_auto_tear()
		else:
			_show_hint("KEEP PULLING", "it stays where you leave it")
	elif did == "move" and _phase == Phase.READY and at.y > 740.0:
		_put_down()


func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo):
		return
	if _zoom_host.get_child_count() > 0:
		if e.keycode == KEY_ESCAPE:
			for z in _zoom_host.get_children():
				z.queue_free()
			get_viewport().set_input_as_handled()
		return
	match e.keycode:
		KEY_SPACE, KEY_ENTER, KEY_KP_ENTER:
			match _phase:
				Phase.ENTER:
					_eager = true
				Phase.LYING:
					_pick_up(true)
				Phase.READY, Phase.TEARING:
					_auto_tear()
				Phase.PICK:
					_reveal_next()
				Phase.MOMENT:
					_skip_hold = true
				Phase.DONE:
					_again()
		KEY_ESCAPE:
			if _phase == Phase.DONE:
				_close()
			elif _phase in [Phase.LYING, Phase.READY, Phase.TEARING]:
				_fast = true
				tear_now()
			else:
				_skip_hold = true
				reveal_all()
		_:
			return
	get_viewport().set_input_as_handled()


func _begin_tear(dir: float) -> void:
	_phase = Phase.TEARING
	_lamp_to(0.18, 0.6)
	_tear_dir = dir if dir != 0.0 else 1.0
	_pack_root.rotation = 0.0
	_pack_whole.visible = false
	_strip.visible = true
	_body.visible = true
	# The strip stays attached at the far end and peels up from where the tear started
	_strip.pivot_offset = Vector2(_span.y if _tear_dir > 0.0 else _span.x, _strip.size.y)
	_seam.size.x = 0.0
	_swipe.queue_free()
	_hide_hint()
	_sparks = _emitter(_tease, 26, 0.45)
	_sparks.position = Vector2(_span.x if _tear_dir > 0.0 else _span.y, _strip.size.y)
	_sparks.direction = Vector2(0, -1)
	_sparks.spread = 70.0
	_sparks.initial_velocity_min = 140.0
	_sparks.initial_velocity_max = 380.0
	_sparks.gravity = Vector2(0, 700)
	_pack_root.add_child(_sparks)
	Sfx.play("tear", 0.8)


func _tear_to(v: float) -> void:
	if _phase != Phase.TEARING:
		return
	_tear = clampf(v, _tear, 1.0)
	var w := _span.y - _span.x
	var head := _span.x + w * _tear if _tear_dir > 0.0 else _span.y - w * _tear
	_strip.rotation = _tear_dir * _tear * _tear * 0.4
	_strip.position.y = -_tear * 12.0
	_seam.size.x = w * _tear
	_seam.position.x = _span.x if _tear_dir > 0.0 else head
	_seam.modulate.a = 0.5 + 0.5 * _tear
	_sparks.position.x = head
	if _foil:
		_foil.tear(_tear, _tear_dir)
	_body.rotation = randf_range(-0.01, 0.01) * _tear
	_shake = maxf(_shake, 2.0 + 3.0 * _tear)
	_stage_mat.set_shader_parameter("rays", 0.12 + 0.6 * _tear)
	while _tear - _tear_snd >= 0.07:
		_tear_snd += 0.07
		Sfx.play("tear", randf_range(0.8, 0.95) + 0.55 * _tear, -3.0)   # (higher and higher)
		Game.buzz(16, 0.25 + 0.4 * _tear)
	if _tear >= 1.0:
		_finish_tear()


## A click (or SPACE): the tear runs the rest of the way by itself.
func _auto_tear() -> void:
	if _auto or not (_phase == Phase.READY or _phase == Phase.TEARING):
		return
	_auto = true
	_dragging = false
	if _phase == Phase.READY:
		_begin_tear(1.0)
	var t := create_tween()
	t.tween_method(_tear_to, _tear, 1.0, (0.12 if _fast else 0.2) + 0.4 * (1.0 - _tear)).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## Tears it open without waiting for the player (tests and the screen tour).
func tear_now() -> void:
	if _phase == Phase.LYING:
		_pick_up(true)
	elif _phase == Phase.ENTER:   # (still on its way)
		while is_inside_tree() and _phase == Phase.ENTER:
			await get_tree().process_frame
		if is_inside_tree():
			tear_now()
	else:
		_auto_tear()


func _finish_tear() -> void:
	_phase = Phase.OPENING
	_sparks.emitting = false
	Sfx.play("pack_open")
	if _foil:
		_foil.fling(_tear_dir)
	var fly := create_tween().set_parallel()
	fly.tween_property(_strip, "position", _strip.position + Vector2(_tear_dir * 360.0, -420.0), 0.75).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	fly.tween_property(_strip, "rotation", _tear_dir * 2.8, 0.75)
	fly.tween_property(_strip, "modulate:a", 0.0, 0.5).set_delay(0.25)
	_open_up()


## Light pours out of the open pack, it shakes harder and harder (longer for a better card), then bursts.
func _open_up() -> void:
	var mouth := _pack_root.position + Vector2(PACK.x / 2, _strip.size.y)
	var beam := _glow(Color(_tease, 0.0), Vector2((_span.y - _span.x) * 0.9, 1100), _beam_tex())
	beam.pivot_offset = Vector2(beam.size.x / 2, beam.size.y)
	beam.position = mouth - Vector2(beam.size.x / 2, beam.size.y)
	_layer.add_child(beam)
	_layer.move_child(beam, _pack_root.get_index())
	var build := 0.45 if _best <= 3 else 0.85 if _best == 4 else 1.2
	if _fast:
		build *= 0.4
	Sfx.play("charge", 1.2 / build, -4.0)
	var t := create_tween().set_parallel()
	t.tween_property(beam, "modulate:a", 0.95, build).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_property(beam, "scale:x", 1.25, build)
	t.tween_property(_pack_glow, "scale", Vector2.ONE * 1.5, build)
	t.tween_method(func(v: float):
		_shake = maxf(_shake, v)
		if _foil:
			_foil.swell((v - 3.0) / (3.0 + 4.0 * _best))
		_fx.aberration = v * 0.4
		_stage_mat.set_shader_parameter("rays", 0.7 + v * 0.03), 3.0, 6.0 + 4.0 * _best, build).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	await UI.ended(t)
	if not is_inside_tree():
		return
	# Burst
	Sfx.play("burst")
	Sfx.play("boom", 1.0, -3.0)
	_flash(Color.WHITE, 0.85, 0.45)
	_shockwave(mouth, 1.0)
	_pulse("aberration", 9.0, 0.5)
	_shake = maxf(_shake, 18.0)
	_ring(mouth, _tease, 60.0, 720.0, 0.65, 10.0)
	_ring(mouth, Color.WHITE, 30.0, 420.0, 0.45, 5.0)
	_confetti(mouth, [_clan_col, _tease, UI.GOLD, Color.WHITE], 110)
	_sparkle(mouth, _tease, 70)
	_stage_to(0.42 if _lit else 0.6, 0.12, 0.8)
	_lamp_to(0.7, 0.9)
	_swing_v += (1.0 if randf() < 0.5 else -1.0) * 2.6
	_cat_fright()
	Game.buzz(90, 1.0)
	if _foil:
		_foil.drop(_tear_dir)
	if _best >= 5:
		_totem_out(mouth)
	var away := create_tween().set_parallel()
	away.tween_property(_body, "position:y", _body.position.y + 320.0, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	away.tween_property(_body, "rotation", _tear_dir * 0.25, 0.55)
	away.tween_property(_pack_root, "modulate:a", 0.0, 0.45).set_delay(0.1)
	away.tween_property(_shadow, "modulate:a", 0.0, 0.4)
	away.tween_property(beam, "modulate:a", 0.0, 0.6)
	await get_tree().create_timer(0.08).timeout
	await _deal(mouth)
	if not is_inside_tree():
		return
	beam.queue_free()
	_pack_root.queue_free()
	_shadow.queue_free()
	_phase = Phase.PICK
	if _running:   # (a card is turning already)
		pass
	elif Game.mobile():
		_show_hint("TURN THEM OVER", "tap a card, or drag it up slowly for a peek")
	else:
		_show_hint("TURN THEM OVER", "click a card, or drag it up slowly for a peek  ·  SPACE turns the next one")
	_reveal_btn = UI.button("REVEAL ALL", reveal_all, Vector2(240, 56), UI.PURPLE)
	_reveal_btn.position = Vector2(1648, 996)
	_ui.add_child(_reveal_btn)


## A Legendary was inside: its clan's totem bursts out of the pack ahead of the cards, spinning, and is gone.
func _totem_out(mouth: Vector2) -> void:
	var clan := ""
	for c in _result.get("cardsReceived", []):
		if int(c.get("rarity", 1)) >= 5:
			clan = _clan_id(c)
	var totem: Node2D = Totem.make(clan, _tease, 760.0)
	if totem == null:
		return
	totem.position = mouth
	totem.scale = Vector2.ONE * 0.15
	_layer.add_child(totem)
	totem.whirl(2.0, 0.9)
	Sfx.play("whoosh", 0.55)
	var t := totem.create_tween()
	t.tween_property(totem, "scale", Vector2.ONE, 0.45 if not _fast else 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.parallel().tween_property(totem, "position", STAGE + Vector2(0, -40), 0.45 if not _fast else 0.25).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_interval(0.35 if not _fast else 0.1)
	t.tween_callback(func(): totem.leave(0.4))


## Whose totem a card brings (duel/totem.gd: a clan without one gets the street's crown).
func _clan_id(c: Dictionary) -> String:
	var tag := str(c.get("clanTag", c.get("clan_tag", "")))
	if tag in Totem.CLANS:
		return tag
	return str(CardDB.get_card(str(c.get("art_url", c.get("cardId", "")))).get("clanTag", tag)).to_lower()


# ── The cards ────────────────────────────────────────────────────────────────

## The cards fly out of the pack and land in a row on the mat, face down.
func _deal(from: Vector2) -> void:
	var cards: Array = _result.get("cardsReceived", [])
	var n := cards.size()
	var gap := minf(400.0, 1600.0 / maxf(1.0, n))
	for i in n:
		var off := i - (n - 1) / 2.0
		var home := Vector2(STAGE.x + off * gap, STAGE.y + absf(off) * 22.0)
		var k := _make_card(cards[i], home, off * 0.05)
		k.flat = Vector2(STAGE.x + off * gap * MAT.gap, MAT.y + absf(off) * 6.0)
		k.busy = true
		var root: Control = k.root
		var start := from - CARD / 2
		var end: Vector2 = k.flat - CARD / 2
		var peak := Vector2(lerpf(start.x, end.x, 0.5), minf(start.y, end.y) - 260.0)
		root.position = start
		root.scale = Vector2.ONE * 0.25
		root.rotation = randf_range(-1.4, 1.4)
		_lay(k, 0.0)
		var t := create_tween().set_parallel()
		t.tween_method(func(v: float): _lay(k, v), 0.0, 1.0, 0.4).set_delay(0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		t.tween_method(func(v: float): root.position = start.lerp(peak, v).lerp(peak.lerp(end, v), v), 0.0, 1.0, 0.55).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		t.tween_property(root, "scale", Vector2.ONE * float(MAT.size), 0.55).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(root, "rotation", float(k.rot) * 0.5, 0.55).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		Sfx.play("whoosh", 1.3 + i * 0.12, -7.0)
		UI.later(root, 0.52, func():
			Sfx.play("set", 1.0 + i * 0.06)
			Game.buzz(18, 0.3)
			_shake = maxf(_shake, 2.5)
			_puff(k.flat + Vector2(0, 10), CARD.x * MAT.size * 0.4, 0.4))
		UI.later(root, 0.56, func(): k.busy = false)
		await get_tree().create_timer(0.12).timeout
	await get_tree().create_timer(0.55).timeout


func _make_card(c: Dictionary, home: Vector2, rot: float) -> Dictionary:
	var r := clampi(int(c.get("rarity", 1)), 1, 5)
	var tag := str(c.get("clanTag", c.get("clan_tag", "")))
	var root := Control.new()
	root.size = CARD
	root.pivot_offset = CARD / 2
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	root.set_meta("finger_holds", true)
	_layer.add_child(root)
	var aura := _glow(Color(UI.rarity_color(r), AURA[r]), CARD * Vector2(1.9, 1.55))
	aura.position = CARD / 2 - aura.size / 2
	aura.pivot_offset = aura.size / 2
	root.add_child(aura)
	var shadow := TextureRect.new()
	shadow.texture = _soft_tex()
	shadow.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shadow.stretch_mode = TextureRect.STRETCH_SCALE
	shadow.size = CARD * 1.15
	shadow.position = CARD / 2 - shadow.size / 2 + Vector2(10, 26)
	shadow.pivot_offset = shadow.size / 2
	shadow.modulate = Color(0, 0, 0, 0.6)
	shadow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shadow)
	var rim := Panel.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0, 0, 0, 0)
	sb.set_corner_radius_all(14)
	sb.shadow_color = UI.rarity_color(r).lightened(0.15)
	sb.shadow_size = 14 + 8 * r
	rim.add_theme_stylebox_override("panel", sb)
	rim.size = CARD
	rim.material = _add
	rim.modulate.a = RIM[r]
	rim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(rim)
	var art := UI.texture_rect(CardDB.back(tag), CARD)
	var mat := UI.card_material(CARD)
	var style := CardDB.back_style(tag)
	if style != "":
		mat.set_shader_parameter(style, 1.0)
	art.material = mat
	root.add_child(art)
	var motes: CPUParticles2D = null
	if r >= 4:
		# Light rising off it
		motes = _emitter(UI.rarity_color(r), 18 if r == 4 else 30, 1.4)
		motes.one_shot = false
		motes.explosiveness = 0.0
		motes.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
		motes.emission_rect_extents = Vector2(CARD.x * 0.45, 10)
		motes.position = Vector2(CARD.x / 2, CARD.y * 0.85)
		motes.direction = Vector2.UP
		motes.spread = 10.0
		motes.gravity = Vector2(0, -60)
		motes.initial_velocity_min = 40.0
		motes.initial_velocity_max = 120.0
		motes.emitting = true
		root.add_child(motes)
	var k := {"c": c, "rarity": r, "root": root, "art": art, "mat": mat, "aura": aura, "motes": motes,
		"rim": rim, "home": home, "rot": rot, "revealed": false, "busy": false, "lift": 0.0, "tilt": Vector2.ZERO,
		"style": style, "seed": randf() * TAU, "labels": [], "shadow": shadow, "flat": home, "lie": 0.0, "pull": 0.0, "knock": false}
	root.gui_input.connect(_on_card_input.bind(k))
	root.mouse_entered.connect(func():
		if not k.revealed and not k.busy and _phase == Phase.PICK:
			Sfx.play("phase", 0.55 + 0.15 * r, -12.0))
	_cards.append(k)
	return k


func _on_card_input(e: InputEvent, k: Dictionary) -> void:
	if e is InputEventMouseMotion and _peek == k:
		_peeked(k)
		accept_event()
		return
	if e is InputEventMouseButton and not e.pressed and e.button_index == MOUSE_BUTTON_LEFT and _peek == k:
		_peek = {}
		if k.pull < 0.08 or k.pull > 0.6:
			_enqueue(k)
		else:   # (not yet)
			Sfx.play("set", 1.1, -4.0)
			create_tween().tween_method(func(v: float): k.pull = v, float(k.pull), 0.0, 0.12)
		accept_event()
		return
	if not (e is InputEventMouseButton and e.pressed):
		return
	if _phase == Phase.MOMENT:
		_skip_hold = true
	elif e.button_index == MOUSE_BUTTON_LEFT and not k.revealed:
		if _phase == Phase.PICK and not k.busy:
			_peek = k
			_peek_from = _hand()
	elif k.revealed:
		UI.card_zoom(_zoom_host, k.c)
	accept_event()


## Its near edge lifted off the mat, as far as it's pulled: light gets out. Past the top of it, over it goes.
func _peeked(k: Dictionary) -> void:
	var before: float = k.pull
	k.pull = clampf((_peek_from.y - _hand().y) / 170.0, 0.0, 1.0)
	if floorf(before * 5.0) < floorf(k.pull * 5.0):
		Sfx.play("phase", 0.6 + 0.12 * k.rarity + 0.5 * k.pull, -9.0)
		Game.buzz(14, 0.2 + 0.1 * k.rarity)
		if k.rarity >= 3:
			_sparkle(k.flat + Vector2(randf_range(-70, 70), 40), UI.rarity_color(k.rarity), 4 * k.rarity, 0.5)
	if k.pull >= 1.0:
		_peek = {}
		_enqueue(k)


## How far down a card lies: 1 flat on the mat, 0 facing you.
func _lay(k: Dictionary, lie: float) -> void:
	k.lie = lie
	k.mat.set_shader_parameter("x_rot", -LIE * lie + float(k.tilt.y) * (1.0 - lie))
	k.aura.scale = Vector2(1.0, lerpf(1.0, 0.6, lie))
	k.shadow.scale = Vector2(1.0, lerpf(1.0, 0.58, lie))
	k.rim.visible = lie < 0.4


## Up off the mat, to face you.
func _stand_up(k: Dictionary, secs: float) -> void:
	var root: Control = k.root
	var from := root.position
	var lie: float = k.lie
	var size_ := root.scale
	var turned := root.rotation
	if lie <= 0.0:
		return
	k.pull = 0.0
	Sfx.play("whoosh", 1.5, -13.0)
	var t := create_tween()
	t.tween_method(func(v: float):
		root.position = from.lerp(k.home - CARD / 2, v)
		root.scale = size_.lerp(Vector2.ONE, v)
		root.rotation = lerpf(turned, k.rot, v)
		_lay(k, lie * (1.0 - v)), 0.0, 1.0, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	await UI.ended(t)
	_lay(k, 0.0)


## Hover lift and tilt, auras breathing, card backs turning.
func _idle_cards(delta: float) -> void:
	var mouse := _hand()
	for k in _cards:
		if k.busy or not is_instance_valid(k.root):
			continue
		var root: Control = k.root
		var mat: ShaderMaterial = k.mat
		var r: int = k.rarity
		var hot: bool = _phase in [Phase.PICK, Phase.DONE] and _zoom_host.get_child_count() == 0 \
			and (Rect2(k.home - CARD / 2, CARD) if k.revealed else Rect2(k.flat - CARD * Vector2(0.35, 0.24), CARD * Vector2(0.70, 0.48))).has_point(mouse)
		if not k.revealed:
			_idle_flat(k, hot or _peek == k, delta)
			continue
		k.lift = lerpf(k.lift, -20.0 if hot else 0.0, 1.0 - exp(-14.0 * delta))
		root.position = k.home - CARD / 2 + Vector2(0, k.lift)
		root.scale = root.scale.lerp(Vector2.ONE * (1.06 if hot else 1.0), 1.0 - exp(-14.0 * delta))
		var target := Vector2.ZERO
		if hot:
			var m: Vector2 = ((mouse - k.home) / (CARD / 2)).clamp(-Vector2.ONE, Vector2.ONE)
			target = Vector2(-m.x, m.y) * 14.0
		k.tilt = k.tilt.lerp(target, 1.0 - exp(-12.0 * delta))
		mat.set_shader_parameter("y_rot", k.tilt.x)
		mat.set_shader_parameter("x_rot", k.tilt.y)
		mat.set_shader_parameter("glare", clampf(k.tilt.length() / 14.0, 0.0, 1.0))
		var aura: TextureRect = k.aura
		var base: float = AURA_SHOWN[r]
		var breath := 0.8 + 0.2 * sin(_time * (2.0 + r) + k.seed)
		aura.modulate.a = base * breath + (0.15 if hot else 0.0)
		var rim: Panel = k.rim
		rim.modulate.a = RIM_SHOWN[r] * breath + (0.2 if hot and r >= 2 else 0.0)


## A card still face down on the mat: its near edge comes up to the mouse, light gets out from under it, and an Epic won't lie still.
func _idle_flat(k: Dictionary, hot: bool, delta: float) -> void:
	var root: Control = k.root
	var r: int = k.rarity
	k.lift = lerpf(k.lift, 1.0 if hot else 0.0, 1.0 - exp(-14.0 * delta))
	var jump := 0.0
	if r >= 4:
		jump = pow(maxf(0.0, sin(_time * 2.3 + k.seed)), 26.0) * (r - 3)
		if jump > 0.5 and not k.knock:
			Sfx.play("set", 0.9, -13.0)
		k.knock = jump > 0.5
	var up: float = 0.13 * k.lift + 0.66 * k.pull
	_lay(k, lerpf(k.lie, 1.0 - up, 1.0 - exp(-20.0 * delta)))
	root.position = k.flat - CARD / 2 - Vector2(0, 10.0 * k.lift + 84.0 * k.pull + 8.0 * jump)
	root.scale = Vector2.ONE * (float(MAT.size) + 0.03 * k.lift + 0.12 * k.pull)
	root.rotation = k.rot * 0.5 + sin(_time * 70.0 + k.seed) * 0.022 * jump
	var breath := 0.8 + 0.2 * sin(_time * (2.0 + r) + k.seed)
	k.aura.modulate.a = minf(1.0, AURA[r] * breath + 0.15 * k.lift + (0.25 + 0.2 * r) * k.pull)
	if k.style != "":
		k.mat.set_shader_parameter("galaxy_angle", _time * {"galaxy": 0.4, "roulette": 0.5}.get(k.style, 1.6) + k.seed)
		k.mat.set_shader_parameter("galaxy_glow", 1.0 if hot else 0.0)


func _enqueue(k: Dictionary) -> void:
	if k.revealed or k.busy or _queue.has(k):
		return
	_queue.append(k)
	if not _running:
		_run_queue()


func _run_queue() -> void:
	_running = true
	while not _queue.is_empty() and is_inside_tree():
		await _reveal(_queue.pop_front())
	_running = false
	if is_inside_tree() and not _cards.is_empty() and _cards.all(func(x): return x.revealed):
		_summary()


func _reveal_next() -> void:
	var rest := _cards.filter(func(k): return not k.revealed and not k.busy and not _queue.has(k))
	if rest.is_empty():
		return
	rest.sort_custom(func(a, b): return a.rarity < b.rarity)
	_enqueue(rest[0])


## Turns over every card still face down, lowest rarity first, quicker than by hand.
func reveal_all() -> void:
	if _phase != Phase.PICK and _phase != Phase.MOMENT:
		return
	_fast = true
	var rest := _cards.filter(func(k): return not k.revealed and not k.busy and not _queue.has(k))
	rest.sort_custom(func(a, b): return a.rarity < b.rarity)
	_queue.append_array(rest)
	if _reveal_btn:
		_reveal_btn.disabled = true
	if not _running:
		_run_queue()


func _reveal(k: Dictionary) -> void:
	k.busy = true
	_hide_hint()
	var r: int = k.rarity
	if r >= 4:
		await _big_reveal(k)
	elif r == 3:
		await _rare_reveal(k)
	else:
		await _plain_reveal(k)
	if not is_inside_tree():
		return
	k.revealed = true
	k.busy = false
	_turned += 1
	_after_reveal(k)
	_last_one()
	await get_tree().create_timer(0.06 if _fast else 0.12).timeout


## One card left, and it's a good one: the lamps go down for it.
func _last_one() -> void:
	var left := _cards.filter(func(k): return not k.revealed)
	if left.size() != 1 or _cards.size() < 3 or _fast or left[0].rarity < 3 or left[0].busy or _queue.has(left[0]):
		return
	Sfx.play("heartbeat", 0.9, -5.0)
	Game.buzz_heart()
	_lamp_to(0.12, 0.6)
	_stage_to(0.34, 0.2, 0.6)
	_stage_mat.set_shader_parameter("glow_color", UI.rarity_color(left[0].rarity).lerp(_clan_col, 0.4))
	_show_hint("ONE LEFT", "")


## Turn the card over: edge-on, swap the back for the front, and swing round.
func _flip(k: Dictionary, half: float) -> void:
	var mat: ShaderMaterial = k.mat
	mat.set_shader_parameter("x_rot", 0.0)
	mat.set_shader_parameter("glare", 0.0)
	var t := create_tween()
	t.tween_method(func(d: float): mat.set_shader_parameter("y_rot", d), float(k.tilt.x), 90.0, half).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	t.tween_callback(_show_face.bind(k))
	t.tween_method(func(d: float): mat.set_shader_parameter("y_rot", d), -90.0, 0.0, half * 1.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	await UI.ended(t)
	k.tilt = Vector2.ZERO


func _show_face(k: Dictionary) -> void:
	var tex := UI.card_art(k.c)
	var art: TextureRect = k.art
	if tex:
		art.texture = tex
	var mat: ShaderMaterial = k.mat
	for style in CardDB.BACK_STYLES.values():   # (every clan back's animation off: the front is showing)
		mat.set_shader_parameter(style, 0.0)
	mat.set_shader_parameter("galaxy_glow", 0.0)
	UI.rarity_fx(mat, k.rarity, randf(), Game.anim_card(k.c))
	UI.cover_fx(mat, Game.cover_of(k.c), k.c)
	if k.motes:
		k.motes.emitting = false


## Common and Uncommon: a quick flip and a puff of light.
func _plain_reveal(k: Dictionary) -> void:
	var root: Control = k.root
	var col := UI.rarity_color(k.rarity)
	await _stand_up(k, 0.10 if _fast else 0.17)
	root.create_tween().tween_property(root, "scale", Vector2.ONE * 1.08, 0.08)
	await _flip(k, 0.07 if _fast else 0.1)
	Sfx.play("flip", 1.0 + 0.08 * _turned)   # (a step up each time)
	Game.buzz(22, 0.35)
	if k.rarity >= 2:
		Sfx.play("shimmer", 1.3, -8.0)
	_ring(k.home, Color(col, 0.7), 90.0, 260.0, 0.35, 4.0)
	_sparkle(k.home, col.lightened(0.3), 16 if k.rarity == 1 else 28, 0.7)
	root.create_tween().tween_property(root, "scale", Vector2.ONE, 0.2)


## Rare: it lifts, light rushes in, then it flips with a burst and "RARE".
func _rare_reveal(k: Dictionary) -> void:
	var root: Control = k.root
	var aura: TextureRect = k.aura
	var col := UI.rarity_color(3)
	var charge := 0.25 if _fast else 0.55
	await _stand_up(k, 0.12 if _fast else 0.2)
	Sfx.play("charge", 1.2 / charge, -6.0)
	_converge(k.home, col, 40, charge)
	var t := create_tween().set_parallel()
	t.tween_property(root, "position:y", root.position.y - 36.0, charge).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	t.tween_property(root, "scale", Vector2.ONE * 1.12, charge)
	t.tween_property(aura, "modulate:a", 1.0, charge)
	t.tween_property(aura, "scale", Vector2.ONE * 1.25, charge)
	t.tween_method(func(v: float): root.rotation = k.rot + sin(_time * 50.0) * 0.02 * v, 0.0, 1.0, charge)
	await UI.ended(t)
	root.rotation = k.rot
	await _flip(k, 0.07)
	Sfx.play("reveal_rare")
	Sfx.play("boom", 1.8, -12.0)
	_flash(col, 0.3, 0.3)
	_shockwave(k.home, 0.6)
	_pulse("aberration", 4.0, 0.35)
	_shake = maxf(_shake, 8.0)
	_swing_v += randf_range(-1.0, 1.0)
	Game.buzz(50, 0.7)
	_ring(k.home, col, 110.0, 540.0, 0.55, 7.0)
	_sparkle(k.home, col, 60)
	_pop_word("RARE", col, k.home + Vector2(0, -CARD.y / 2 - 70), 64)
	var s := create_tween().set_parallel()
	s.tween_property(root, "position:y", k.home.y - CARD.y / 2, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	s.tween_property(root, "scale", Vector2.ONE, 0.35)
	s.tween_property(aura, "scale", Vector2.ONE, 0.4)
	await UI.ended(s)


## Epic and Legendary: the rest of the table dims, the card takes centre stage and charges up
## (trembling harder and harder, light rushing in, the screen's edges pulsing), almost turns, snaps
## back, then turns with an impact frame, a shockwave, confetti and the word slamming in.
func _big_reveal(k: Dictionary) -> void:
	_phase = Phase.MOMENT
	_skip_hold = false
	var r: int = k.rarity
	var col := UI.rarity_color(r)
	var clan := _clan_of(k.c)
	var root: Control = k.root
	var aura: TextureRect = k.aura
	var mat: ShaderMaterial = k.mat
	var at := Vector2(960, 440)
	_layer.move_child(root, -1)
	var others := _cards.filter(func(x): return x != k)
	for o in others:
		for n in [o.root] + o.labels:
			n.create_tween().tween_property(n, "modulate", Color(0.3, 0.3, 0.36, 0.35 if n != o.root else 1.0), 0.35)
	_stage_mat.set_shader_parameter("ray_color", col)
	_stage_mat.set_shader_parameter("glow_color", col.lerp(clan, 0.4))
	_stage_to(0.9, 0.8, 0.5)
	_lamp_to(0.0, 0.4)
	Sfx.play("riser", 0.6)
	var totem: Node2D = null
	if r >= 5:   # (a Legendary: its clan's totem comes up behind it)
		totem = Totem.make(_clan_id(k.c), clan.lightened(0.1), 1300.0)
	if totem:
		totem.position = at
		totem.spin = 0.0
		_layer.add_child(totem)
		_layer.move_child(totem, root.get_index())
		totem.rise(1.2)
	var lie: float = k.lie
	k.pull = 0.0
	var up := create_tween().set_parallel()
	up.tween_method(func(v: float): _lay(k, v), lie, 0.0, 0.4).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	up.tween_property(root, "position", at - CARD / 2, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	up.tween_property(root, "scale", Vector2.ONE * 1.45, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	up.tween_property(root, "rotation", 0.0, 0.4)
	up.tween_property(aura, "modulate:a", 1.0, 0.5)
	await UI.ended(up)
	var charge := (1.3 if r == 4 else 1.8) * (0.4 if _fast else 1.0)
	Sfx.play("charge", 1.2 / charge, -2.0)
	if not _fast:
		Sfx.play("heartbeat", 1.0, -3.0)
	_converge(at, col, 90, charge)
	_converge(at, clan, 50, charge)
	var c := create_tween().set_parallel()
	c.tween_method(func(v: float):
		root.rotation = sin(_time * 55.0) * 0.03 * v
		_shake = maxf(_shake, 7.0 * v)
		_fx.aberration = 6.0 * v
		_stage_mat.set_shader_parameter("pulse", v * (0.6 + 0.4 * sin(_time * 18.0))), 0.0, 1.0, charge).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	c.tween_property(aura, "scale", Vector2.ONE * 1.5, charge)
	await UI.ended(c)
	root.rotation = 0.0
	if not _fast:
		# Fake-out: it almost turns, and snaps back
		var f := create_tween()
		var turn := func(d: float): mat.set_shader_parameter("y_rot", d)
		f.tween_method(turn, 0.0, 62.0, 0.16).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		f.tween_method(turn, 62.0, -12.0, 0.18).set_trans(Tween.TRANS_BACK)
		f.tween_method(turn, -12.0, 0.0, 0.1)
		Sfx.play("flip", 0.8)
		await UI.ended(f)
		await get_tree().create_timer(0.22).timeout
	k.tilt = Vector2.ZERO
	await _flip(k, 0.07)
	# Impact
	Sfx.play("reveal_epic" if r == 4 else "reveal_legendary")
	Sfx.play("boom", 0.9)
	_post_mat.set_shader_parameter("impact_tint", col.lightened(0.6))
	_pulse("impact", 1.0, 0.22)
	_flash(Color.WHITE, 0.9, 0.5)
	_shockwave(at, 1.3)
	_pulse("aberration", 12.0, 0.6)
	_shake = maxf(_shake, 24.0)
	_swing_v += (1.0 if randf() < 0.5 else -1.0) * 3.0
	Game.buzz(140, 1.0)
	_cat_fright()
	if totem:
		totem.knock(0.5)
	_stage_mat.set_shader_parameter("pulse", 0.0)
	_ring(at, col, 120.0, 900.0, 0.7, 12.0)
	_ring(at, clan, 80.0, 650.0, 0.6, 7.0)
	get_tree().create_timer(0.12).timeout.connect(func():
		if is_inside_tree():
			_ring(at, Color.WHITE, 60.0, 500.0, 0.5, 5.0))
	_confetti(at, [col, clan, UI.GOLD, Color.WHITE], 170)
	_sparkle(at, col, 90)
	if not Game.photosafe():   # (Photosensitive mode: no twinkling holo sweep)
		mat.set_shader_parameter("holo", 1.0)
		create_tween().tween_method(func(v: float): mat.set_shader_parameter("holo", v), 1.0, 0.0, 2.5)
	var words := _slam(str(BIG_WORD.get(r, "EPIC!")), col, clan, k.c)
	var hold := (1.8 if r == 4 else 2.4) * (0.35 if _fast else 1.0)
	var waited := 0.0
	while waited < hold and not _skip_hold and is_inside_tree():
		await get_tree().process_frame
		waited += get_process_delta_time()
	if not is_inside_tree():
		return
	if totem:
		totem.leave()
	# Back into the row
	var back := create_tween().set_parallel()
	back.tween_property(root, "position", k.home - CARD / 2, 0.4).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	back.tween_property(root, "scale", Vector2.ONE, 0.4)
	back.tween_property(root, "rotation", float(k.rot), 0.4)
	back.tween_property(aura, "scale", Vector2.ONE, 0.4)
	for o in others:
		for n in [o.root] + o.labels:
			back.tween_property(n, "modulate", Color.WHITE, 0.4)
	for w in words:
		back.tween_property(w, "modulate:a", 0.0, 0.3)
	await UI.ended(back)
	for w in words:
		w.queue_free()
	_stage_mat.set_shader_parameter("ray_color", _tease)
	_stage_mat.set_shader_parameter("glow_color", _clan_col)
	_stage_to(0.42 if _lit else 0.6, 0.12, 0.5)
	_lamp_to(0.7, 0.6)
	_phase = Phase.PICK


## Name and rarity under the card, and NEW (or how many they own now).
func _after_reveal(k: Dictionary) -> void:
	var r: int = k.rarity
	var col := UI.rarity_color(r)
	var home: Vector2 = k.home
	var name := UI.label(str(k.c.get("name", "?")).strip_edges(), 26, col.lightened(0.3), true)
	name.size = Vector2(380, 34)
	name.position = home + Vector2(-190, CARD.y / 2 + 16)
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var rl := UI.label(str(UI.RARITY_LABEL.get(r, "Common")).to_upper(), 17, col)
	rl.size = Vector2(380, 24)
	rl.position = name.position + Vector2(0, 36)
	rl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var labels: Array = [name, rl]
	if not k.c.get("isNew", false) and k.c.get("owned") != null:
		var own := UI.label("OWNED  ×%d" % int(k.c.owned), 15, UI.MUTED)
		own.size = Vector2(380, 22)
		own.position = rl.position + Vector2(0, 26)
		own.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		labels.append(own)
	labels.push_front(_shade(Rect2(name.position + Vector2(-30, -8), Vector2(440, 82 + (22 if labels.size() > 2 else 0)))))
	for l in labels:
		l.modulate.a = 0.0
		_ui.add_child(l)
		l.create_tween().tween_property(l, "modulate:a", 1.0, 0.25)
	k.labels = labels
	if Game.wants(str(k.c.get("art_url", k.c.get("cardId", "")))):   # (one you were after)
		_new_badge(k, "WANTED!", Color("e2362a"), Color.WHITE)
	elif k.c.get("isNew", false):
		_new_badge(k)


## A dark band that fades out at both ends, for words over the table (lit by any clan's colour).
func _shade(at: Rect2) -> TextureRect:
	var t := TextureRect.new()
	t.texture = _gradient_tex("shade", GradientTexture2D.FILL_LINEAR, Vector2(0, 0.5), Vector2(1, 0.5), 128, 4,
		[[0.0, 0.0], [0.22, 0.78], [0.78, 0.78], [1.0, 0.0]])
	t.self_modulate = Color(0.01, 0.01, 0.03)
	t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	t.stretch_mode = TextureRect.STRETCH_SCALE
	t.position = at.position
	t.size = at.size
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return t


## A gold NEW! ribbon pops onto the card's corner (a red WANTED! on one that's on your list).
func _new_badge(k: Dictionary, words := "NEW!", back := UI.GOLD, ink := Color("1a1200")) -> void:
	var root: Control = k.root
	var badge := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = back
	sb.set_corner_radius_all(6)
	sb.set_content_margin_all(6)
	sb.content_margin_left = 16
	sb.content_margin_right = 16
	sb.shadow_color = Color(back, 0.6)
	sb.shadow_size = 12
	badge.add_theme_stylebox_override("panel", sb)
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var l := UI.label(words, 26, ink, true)
	l.label_settings.outline_size = 0
	badge.add_child(l)
	root.add_child(badge)
	badge.reset_size()
	badge.pivot_offset = badge.size / 2
	badge.position = Vector2(-34, -42)   # (above its cost, not on it)
	badge.rotation = -0.22
	badge.scale = Vector2.ZERO
	var t := badge.create_tween()
	t.tween_property(badge, "scale", Vector2.ONE * 1.25, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(badge, "scale", Vector2.ONE, 0.12)
	var glint := badge.create_tween().set_loops()
	glint.tween_property(badge, "modulate", Color(1.35, 1.3, 1.1), 0.5)
	glint.tween_property(badge, "modulate", Color.WHITE, 0.5)
	Sfx.play("new_card")
	_sparkle(root.position + Vector2(20, 10), UI.GOLD, 24, 0.7)


# ── After the last card ──────────────────────────────────────────────────────

func _summary() -> void:
	if _phase == Phase.DONE:
		return
	_phase = Phase.DONE
	_hide_hint()
	_stage_mat.set_shader_parameter("glow_color", _clan_col)
	_lamp_to(0.85, 0.8)
	if _reveal_btn:
		_reveal_btn.visible = false
	_refresh_balance()
	_bottom = Control.new()
	_bottom.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui.add_child(_bottom)
	var fresh := 0
	for k in _cards:
		if k.c.get("isNew", false):
			fresh += 1
	var y := 868.0
	var col: Dictionary = _result.get("collection", {}) if _result.get("collection") is Dictionary else {}
	if int(col.get("total", 0)) > 0:
		_collection_bar(int(col.owned) - fresh, int(col.owned), int(col.total), fresh, y)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 24)
	_bottom.add_child(row)
	var cur := _pick_currency()
	if cur != "":
		var label: String = {"free": "🎁", "karat": "🪙"}.get(cur, "💼") + " OPEN ANOTHER  ·  %s" % ("FREE (%d LEFT)" % int(Game.player.get("free_packs", 0)) if cur == "free"
			else "%d KARAT" % COST.karat if cur == "karat" else "%d CB" % COST.contraband)
		var again := UI.button(label, _again, Vector2(560, 70), UI.GOLD)
		row.add_child(again)
		var pulse := again.create_tween().set_loops()
		pulse.tween_property(again, "modulate", Color(1.25, 1.2, 1.05), 0.6).set_trans(Tween.TRANS_SINE)
		pulse.tween_property(again, "modulate", Color.WHITE, 0.6).set_trans(Tween.TRANS_SINE)
	else:
		row.add_child(UI.button("GET CONTRABAND", func(): Game.go("contraband"), Vector2(400, 70), UI.PURPLE))
	row.add_child(UI.button("DONE", _close, Vector2(240, 70)))
	row.reset_size()
	row.position = Vector2(960 - row.size.x / 2, y + 86)
	_bottom.modulate.a = 0.0
	create_tween().tween_property(_bottom, "modulate:a", 1.0, 0.3)


## The clan's collection: the bar fills from before to after, ticking for each new card.
func _collection_bar(before: int, after: int, total: int, fresh: int, y: float) -> void:
	var w := 760.0
	var x := 960.0 - w / 2
	_bottom.add_child(_shade(Rect2(x - 220, y - 10, w + 440, 68)))
	var head := UI.label("%s COLLECTION" % str(pack.get("label", "")).to_upper(), 20, _clan_col.lightened(0.3), true)
	head.position = Vector2(x, y)
	_bottom.add_child(head)
	var count := UI.label("%d / %d" % [before, total], 20, Color.WHITE, true)
	count.size = Vector2(200, 28)
	count.position = Vector2(x + w - 200, y)
	count.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_bottom.add_child(count)
	var track := ColorRect.new()
	track.color = Color(1, 1, 1, 0.1)
	track.position = Vector2(x, y + 32)
	track.size = Vector2(w, 14)
	_bottom.add_child(track)
	var fill := ColorRect.new()
	fill.color = _clan_col
	fill.size = Vector2(w * before / maxf(1.0, total), 14)
	track.add_child(fill)
	if fresh <= 0:
		count.text = "%d / %d" % [after, total]
		return
	var plus := UI.label("+%d NEW" % fresh, 20, UI.GOLD, true)
	plus.position = Vector2(x + w + 18, y + 24)
	plus.modulate.a = 0.0
	_bottom.add_child(plus)
	var t := create_tween()
	t.tween_interval(0.3)
	for i in fresh:
		var n := before + i + 1
		t.tween_property(fill, "size:x", w * n / maxf(1.0, total), 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		t.tween_callback(func():
			count.text = "%d / %d" % [n, total]
			Sfx.play("click", 1.0 + 0.2 * i, -4.0))
	t.tween_property(plus, "modulate:a", 1.0, 0.2)
	if after >= total:
		t.tween_callback(func():
			_pop_word("COLLECTION COMPLETE!", UI.GOLD, Vector2(960, y - 40), 48)
			_confetti(Vector2(960, y), [_clan_col, UI.GOLD, Color.WHITE], 120)
			Sfx.play("victory"))


## Free packs first, then the currency they just used, then whatever they can afford ("" if none).
func _pick_currency() -> String:
	var can := {
		"free": int(Game.player.get("free_packs", 0)) > 0,
		"karat": int(Game.player.get("karat", 0)) >= COST.karat,
		"contraband": int(Game.player.get("contraband", 0)) >= COST.contraband,
	}
	for c in ["free", currency, "karat", "contraband"]:
		if can.get(c, false):
			return c
	return ""


func _again() -> void:
	if _phase != Phase.DONE or _buying:
		return
	var cur := _pick_currency()
	if cur == "":
		return
	_buying = true
	currency = cur
	Sfx.play("click")
	another.emit(cur)


func _close() -> void:
	if _closing:
		return
	_closing = true
	var t := create_tween()
	t.tween_property(self, "modulate:a", 0.0, 0.25)
	await UI.ended(t)
	closed.emit()
	queue_free()


# ── Words on screen ──────────────────────────────────────────────────────────

func _show_hint(text: String, sub: String) -> void:
	_hide_hint()
	_hint = UI.label(text, 30, Color.WHITE, true)
	_hint.size = Vector2(1920, 40)
	_hint.position = Vector2(0, 852)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint_sub = UI.label(sub, 18, Color(0.86, 0.87, 0.96))
	_hint_sub.size = Vector2(1920, 26)
	_hint_sub.position = Vector2(0, 894)
	_hint_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for l in [_hint, _hint_sub]:
		l.label_settings.outline_size = 8   # (over a table lit by any clan's colour)
		l.label_settings.outline_color = Color(0.0, 0.0, 0.03, 0.85)
		l.modulate.a = 0.0
		_ui.add_child(l)
		var t: Tween = l.create_tween()
		t.tween_property(l, "modulate:a", 1.0, 0.3)
	var breathe := _hint.create_tween().set_loops()
	breathe.tween_property(_hint, "modulate:a", 0.55, 0.9).set_delay(0.3)
	breathe.tween_property(_hint, "modulate:a", 1.0, 0.9)


func _hide_hint() -> void:
	for l in [_hint, _hint_sub]:
		if l and is_instance_valid(l):
			var t: Tween = l.create_tween()
			t.tween_property(l, "modulate:a", 0.0, 0.2)
			t.tween_callback(l.queue_free)
	_hint = null
	_hint_sub = null


## "RARE" pops up over a card and floats away.
func _pop_word(text: String, col: Color, at: Vector2, font_size: int) -> void:
	var l := UI.label(text, font_size, col.lightened(0.2), true)
	l.size = Vector2(900, font_size + 20)
	l.position = at - l.size / 2
	l.pivot_offset = l.size / 2
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.label_settings.outline_size = 8
	l.scale = Vector2.ONE * 2.2
	_ui.add_child(l)
	var t := l.create_tween()
	t.tween_property(l, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_interval(0.6)
	t.tween_property(l, "position:y", l.position.y - 40.0, 0.5)
	t.parallel().tween_property(l, "modulate:a", 0.0, 0.5)
	t.tween_callback(l.queue_free)


## EPIC! slams in under the card (with a clan-coloured echo behind it) and the card's clan and name.
func _slam(word: String, col: Color, clan: Color, c: Dictionary) -> Array:
	var y := 836.0
	var echo := UI.label(word, 140, Color(clan, 0.7), true)
	var main := UI.label(word, 140, col.lightened(0.35), true)
	for l in [echo, main]:
		l.size = Vector2(1920, 160)
		l.position = Vector2(0, y - 80)
		l.pivot_offset = l.size / 2
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.label_settings.outline_size = 14
		l.scale = Vector2.ONE * 2.6
		_ui.add_child(l)
	echo.position += Vector2(8, 6)
	var info := CardDB.get_card(str(c.get("art_url", c.get("cardId", ""))))
	var clan_name := str(info.get("clanName", ""))
	var name := str(c.get("name", "")).strip_edges().to_upper()
	var sub := UI.label(("%s  ·  %s" % [clan_name.to_upper(), name]) if clan_name != "" else name, 34, clan.lightened(0.35), true)
	sub.size = Vector2(1920, 44)
	sub.position = Vector2(0, y + 84)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.modulate.a = 0.0
	_ui.add_child(sub)
	var t := create_tween().set_parallel()
	t.tween_property(main, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(echo, "scale", Vector2.ONE * 1.04, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(sub, "modulate:a", 1.0, 0.3).set_delay(0.15)
	t.chain().tween_property(main, "scale", Vector2.ONE * 1.06, 2.0)
	return [echo, main, sub]


func _clan_of(c: Dictionary) -> Color:
	return CardDB.clan_color(str(CardDB.get_card(str(c.get("art_url", c.get("cardId", "")))).get("clanColor", "")), _clan_col)


# ── Effects ──────────────────────────────────────────────────────────────────

func _stage_to(glow: float, rays: float, secs: float) -> void:
	var g0: float = _stage_mat.get_shader_parameter("glow")
	var r0: float = _stage_mat.get_shader_parameter("rays")
	var t := create_tween().set_parallel()
	t.tween_method(func(v: float): _stage_mat.set_shader_parameter("glow", v), g0, glow, secs)
	t.tween_method(func(v: float): _stage_mat.set_shader_parameter("rays", v), r0, rays, secs)


## The room's own lamps, up or down.
func _lamp_to(v: float, secs: float) -> void:
	if not _lit:
		return
	if _lamp_t:
		_lamp_t.kill()
	_lamp_t = create_tween()
	_lamp_t.tween_method(func(x: float):
		_lamp = x
		_stage_mat.set_shader_parameter("lamp", x), _lamp, v, secs).set_trans(Tween.TRANS_SINE)


## A soft dark patch: something's shadow.
func _soft(sz: Vector2) -> TextureRect:
	var s := TextureRect.new()
	s.texture = _soft_tex()
	s.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	s.stretch_mode = TextureRect.STRETCH_SCALE
	s.size = sz * 1.45
	s.pivot_offset = s.size / 2
	s.modulate = Color(0, 0, 0, 0.0)
	s.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return s


## Spike a full-screen effect and let it fall back to zero.
func _pulse(param: String, peak: float, secs: float) -> void:
	_fx[param] = maxf(_fx[param], peak)
	create_tween().tween_method(func(x: float): _fx[param] = x, _fx[param], 0.0, secs).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


## A ripple of distortion racing out from a point.
func _shockwave(at: Vector2, strength: float) -> void:
	var vp := get_viewport()   # (global_canvas_transform: a phone's frame in the middle, widescreen.gd)
	var uv := (vp.global_canvas_transform * vp.get_canvas_transform() * (_stand.get_global_transform() * at)) / vp.get_visible_rect().size
	_post_mat.set_shader_parameter("wave_center", uv)
	_fx.wave_strength = strength
	var t := create_tween().set_parallel()
	t.tween_method(func(v: float): _post_mat.set_shader_parameter("wave_radius", v), 0.0, 1.3, 0.75).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_method(func(v: float): _fx.wave_strength = v, strength, 0.0, 0.75)


func _flash(col: Color, alpha: float, secs: float) -> void:
	var fx := Game.flash_level()
	if fx <= 0.0:
		return
	var r := ColorRect.new()
	r.color = Color(col, alpha * fx)
	r.size = size / _stand.scale
	r.position.x = -_stand.position.x / _stand.scale.x
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui.add_child(r)
	_ui.move_child(r, 0)
	var t := r.create_tween()
	t.tween_property(r, "color:a", 0.0, secs).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_callback(r.queue_free)


func _ring(at: Vector2, col: Color, r0: float, r1: float, secs: float, width: float) -> void:
	var ring := Control.new()
	ring.position = at
	ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ring.material = _add
	var st := {"r": r0, "a": 1.0}
	ring.draw.connect(func(): ring.draw_arc(Vector2.ZERO, st.r, 0.0, TAU, 96, Color(col, col.a * st.a), maxf(1.0, width * st.a), true))
	_layer.add_child(ring)
	var t := ring.create_tween()
	t.tween_method(func(v: float):
		st.r = lerpf(r0, r1, v)
		st.a = 1.0 - v
		ring.queue_redraw(), 0.0, 1.0, secs).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_callback(ring.queue_free)


## A one-shot burst of glowing dots.
func _emitter(col: Color, amount: int, life: float) -> CPUParticles2D:
	var p := CPUParticles2D.new()
	p.texture = _dot_tex()
	p.material = _add
	p.amount = amount
	p.lifetime = life
	p.one_shot = false
	p.explosiveness = 0.0
	p.scale_amount_min = 0.35
	p.scale_amount_max = 1.0
	var g := Gradient.new()
	g.set_color(0, col.lightened(0.5))
	g.set_color(1, Color(col, 0.0))
	p.color_ramp = g
	p.emitting = true
	return p


func _sparkle(at: Vector2, col: Color, amount: int, speed := 1.0) -> void:
	var p := _emitter(col, amount, 0.9)
	p.position = at
	p.one_shot = true
	p.explosiveness = 0.95
	p.spread = 180.0
	p.initial_velocity_min = 160.0 * speed
	p.initial_velocity_max = 560.0 * speed
	p.damping_min = 250.0
	p.damping_max = 450.0
	p.gravity = Vector2(0, 120)
	p.scale_amount_max = 1.3
	_layer.add_child(p)
	get_tree().create_timer(1.4).timeout.connect(p.queue_free)


## Light rushing in to a point from all around, for `secs`.
func _converge(at: Vector2, col: Color, amount: int, secs: float) -> void:
	var p := _emitter(col, amount, 0.55)
	p.position = at
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_SPHERE_SURFACE
	p.emission_sphere_radius = 360.0
	p.gravity = Vector2.ZERO
	p.radial_accel_min = -2500.0
	p.radial_accel_max = -2100.0
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.3, 0.85, 1.0])
	g.colors = PackedColorArray([Color(col, 0.0), col.lightened(0.4), col.lightened(0.6), Color(col, 0.0)])
	p.color_ramp = g
	_layer.add_child(p)
	UI.later(p, secs, func(): p.emitting = false)
	get_tree().create_timer(secs + 0.7).timeout.connect(p.queue_free)


func _confetti(at: Vector2, colors: Array, amount: int) -> void:
	var p := CPUParticles2D.new()
	p.texture = _confetti_tex()
	p.position = at
	p.amount = amount
	p.lifetime = 2.6
	p.one_shot = true
	p.explosiveness = 0.92
	p.direction = Vector2.UP
	p.spread = 80.0
	p.initial_velocity_min = 450.0
	p.initial_velocity_max = 1150.0
	p.gravity = Vector2(0, 1100)
	p.damping_min = 60.0
	p.damping_max = 160.0
	p.angle_min = -180.0
	p.angle_max = 180.0
	p.angular_velocity_min = -540.0
	p.angular_velocity_max = 540.0
	p.scale_amount_min = 0.7
	p.scale_amount_max = 1.4
	var pick := Gradient.new()
	pick.interpolation_mode = Gradient.GRADIENT_INTERPOLATE_CONSTANT
	var offs := PackedFloat32Array()
	var cols := PackedColorArray()
	for i in colors.size():
		offs.append(float(i) / colors.size())
		cols.append(colors[i])
	pick.offsets = offs
	pick.colors = cols
	p.color_initial_ramp = pick
	var fade := Gradient.new()
	fade.offsets = PackedFloat32Array([0.0, 0.75, 1.0])
	fade.colors = PackedColorArray([Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	p.color_ramp = fade
	p.emitting = true
	_layer.add_child(p)
	get_tree().create_timer(3.0).timeout.connect(p.queue_free)


## Motes of light drifting up through the dark, all the time.
func _ambient() -> void:
	var p := _emitter(Color(_clan_col, 0.45), 70, 9.0)
	p.position = Vector2(960, 1110)
	p.preprocess = 9.0
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(1000, 30)
	p.direction = Vector2.UP
	p.spread = 12.0
	p.gravity = Vector2.ZERO
	p.initial_velocity_min = 40.0
	p.initial_velocity_max = 130.0
	p.scale_amount_min = 0.2
	p.scale_amount_max = 0.7
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.2, 0.8, 1.0])
	g.colors = PackedColorArray([Color(1, 1, 1, 0), Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	p.color_ramp = g
	p.color = Color(_clan_col.lightened(0.3), 0.5)
	add_child(p)


## An additive glow: a soft light of this colour (alpha = brightness).
func _glow(col: Color, sz: Vector2, tex: Texture2D = null) -> TextureRect:
	var g := TextureRect.new()
	g.texture = tex if tex else _soft_tex()
	g.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	g.stretch_mode = TextureRect.STRETCH_SCALE
	g.size = sz
	g.pivot_offset = sz / 2
	g.modulate = col
	g.material = _add
	g.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return g


static func _gradient_tex(key: String, fill: int, from: Vector2, to: Vector2, w: int, h: int, stops: Array) -> Texture2D:
	if not _tex.has(key):
		var g := Gradient.new()
		var offs := PackedFloat32Array()
		var cols := PackedColorArray()
		for s in stops:
			offs.append(s[0])
			cols.append(Color(1, 1, 1, s[1]))
		g.offsets = offs
		g.colors = cols
		var t := GradientTexture2D.new()
		t.gradient = g
		t.fill = fill
		t.fill_from = from
		t.fill_to = to
		t.width = w
		t.height = h
		_tex[key] = t
	return _tex[key]


static func _soft_tex() -> Texture2D:
	return _gradient_tex("soft", GradientTexture2D.FILL_RADIAL, Vector2(0.5, 0.5), Vector2(1.0, 0.5), 128, 128, [[0.0, 1.0], [0.3, 0.4], [1.0, 0.0]])


static func _dot_tex() -> Texture2D:
	return _gradient_tex("dot", GradientTexture2D.FILL_RADIAL, Vector2(0.5, 0.5), Vector2(1.0, 0.5), 32, 32, [[0.0, 1.0], [0.25, 0.8], [1.0, 0.0]])


## Bright along its middle, fading up and down (the seam).
static func _line_tex() -> Texture2D:
	return _gradient_tex("line", GradientTexture2D.FILL_LINEAR, Vector2(0.5, 0.0), Vector2(0.5, 1.0), 8, 64, [[0.0, 0.0], [0.5, 1.0], [1.0, 0.0]])


## Brightest at the middle of its bottom edge, fading up and to the sides (the light out of the pack).
static func _beam_tex() -> Texture2D:
	return _gradient_tex("beam", GradientTexture2D.FILL_RADIAL, Vector2(0.5, 1.0), Vector2(0.5, 0.0), 64, 128, [[0.0, 1.0], [0.4, 0.3], [1.0, 0.0]])


static func _confetti_tex() -> Texture2D:
	if not _tex.has("confetti"):
		var img := Image.create(12, 7, false, Image.FORMAT_RGBA8)
		img.fill(Color.WHITE)
		_tex["confetti"] = ImageTexture.create_from_image(img)
	return _tex["confetti"]
