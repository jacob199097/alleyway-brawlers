extends Control
## Story Mode's cutscenes: a list of lines from data/story.json played over everything. They're filmed live on 3D sets,
## the people of the scene acting them out (stage_3d.gd), their lines typing out underneath; the stage directions
## between lines change the place, show the 3D city (city_3d.gd) over a clan's district, put its lights out, bring
## someone on, raise a totem or a title. Over the city, and wherever there are no 3D people (a phone, a missing model),
## the speakers' card art slides in on either side instead: the campaign's own clan left, everyone else right. A click, tap, key or pad button moves it along (once to
## finish the line, again for the next); SKIP or Esc ends it.
##   await Cutscene.play(host, lines, {"clan": "pirates", "heading": "NIGHT 4 · DEAD WATER", "title": "The Easiest Prize"})
## (No class_name: a patch can't add one. Use preload.)

signal finished

const Self := preload("res://scripts/ui/cutscene.gd")
const City := preload("res://scripts/ui/city_3d.gd")
const Stage := preload("res://scripts/ui/stage_3d.gd")
const Totem := preload("res://scripts/duel/totem.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const DATA := "res://data/story.json"
const FRAME := Vector2(1920, 1080)
const BAR := 104.0                      # the black bars' height
const CPS := 52.0                       # characters a second
const FACE := Vector2(640, 560)         # a speaker's picture
const FACE_Y := 236.0
const FACE_X := {"left": 96.0, "right": 1920.0 - 96.0 - 640.0}

static var _story := {}

var _lines: Array = []
var _clan := ""
var _col := Color.WHITE
var _m := Vector2.ZERO                  # how far the screen reaches past the frame (a wide phone)
var _pictures: Control                  # behind everyone: arenas, or the city
var _city: TextureRect
var _film: TextureRect                  # the 3D stage, or null
var _live := false                      # it's what's on screen now
var _shade: TextureRect
var _line := 0
var _stage: Control                     # the speakers, totems, titles
var _faces := {}                        # side -> {key, root}
var _talk: Control
var _name: Label
var _text: Label
var _more: Label
var _go := false                        # moved along
var _done := false
var _dark := false


static func story() -> Dictionary:
	if _story.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_story = d if d is Dictionary else {}
	return _story


static func campaign(clan: String) -> Dictionary:
	for c in story().get("campaigns", []):
		if str(c.clan) == clan:
			return c
	return {}


## A chapter (from 1), or {}.
static func chapter(clan: String, n: int) -> Dictionary:
	var list: Array = campaign(clan).get("chapters", [])
	return list[n - 1] if n >= 1 and n <= list.size() else {}


## The clan's colour, light enough to read by.
static func color_of(clan: String) -> Color:
	var c: Color = CardDB.clan(clan).get("color", Color("b388ff"))
	return Color.from_hsv(c.h, minf(c.s, 0.75), maxf(c.v, 0.95)) if c.get_luminance() < 0.3 else c


## Play lines over host and wait for the end. about: clan (whose campaign), heading and title (a card at the start),
## place (the arena it opens in, if the lines don't say).
static func play(host: Node, lines: Array, about := {}) -> void:
	if lines.is_empty() or DisplayServer.get_name() == "headless" and not about.get("test", false):
		return
	var c := Self.new()
	var first := str(lines[0])
	if about.get("place", "") != "" and not (first.begins_with("@bg") or first.begins_with("@city")):
		lines = ["@bg " + str(about.place)] + lines
	c._lines = lines
	c._clan = str(about.get("clan", ""))
	var layer := CanvasLayer.new()
	layer.layer = 60
	host.add_child(layer)
	layer.add_child(c)
	c._run(str(about.get("heading", "")), str(about.get("title", "")))
	await c.finished
	if is_instance_valid(layer):
		layer.queue_free()


## A chapter's cutscene: before its fight or after it.
static func play_chapter(host: Node, clan: String, n: int, part: String) -> void:
	var ch := chapter(clan, n)
	var c := campaign(clan)
	if ch.get(part) is Array:
		await play(host, ch[part], {"clan": clan, "place": str(ch.get("arena", "")), "title": str(ch.get("title", "")) if part == "before" else "",
			"heading": "NIGHT %d  ·  %s" % [int(c.get("night", 1)), str(c.get("title", "")).to_upper()]})


func _init() -> void:
	size = FRAME
	add_to_group("cutscene")   # (ui/chat_dock.gd keeps out of the way)
	mouse_filter = Control.MOUSE_FILTER_STOP


func _ready() -> void:
	theme = UI.theme()
	_col = color_of(_clan)
	_m = Game.wide.margin if Game.wide else Vector2.ZERO
	position = Vector2.ZERO
	var back := ColorRect.new()
	back.color = Color.BLACK
	back.position = -_m
	back.size = FRAME + _m * 2.0
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(back)
	_pictures = Control.new()
	_pictures.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_pictures)
	# Darker toward the bottom, where the words are
	var shade := TextureRect.new()
	_shade = shade
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.offsets = PackedFloat32Array([0.0, 0.5, 0.74, 1.0])
	g.gradient.colors = PackedColorArray([Color(0, 0, 0, 0.18), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.55), Color(0, 0, 0, 0.92)])
	g.fill_from = Vector2(0, 0)
	g.fill_to = Vector2(0, 1)
	shade.texture = g
	shade.position = -_m
	shade.size = FRAME + _m * 2.0
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(shade)
	_stage = Control.new()
	_stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_stage)
	for top in [true, false]:
		var b := ColorRect.new()
		b.color = Color.BLACK
		b.size = Vector2(FRAME.x + _m.x * 2.0, BAR + _m.y)
		b.position = Vector2(-_m.x, -_m.y if top else FRAME.y - BAR)
		b.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(b)
		var edge := ColorRect.new()
		edge.color = Color(_col, 0.75)
		edge.size = Vector2(b.size.x, 2)
		edge.position = Vector2(0, b.size.y - 2 if top else 0.0)
		edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(edge)
	_talk = Control.new()
	_talk.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_talk)
	_name = UI.label("", 34, Color.WHITE, true)
	_name.position = Vector2(260, 786)
	_name.label_settings.outline_color = Color(0, 0, 0, 0.92)
	_name.label_settings.outline_size = 10
	_name.size = Vector2(1400, 44)
	_talk.add_child(_name)
	_text = UI.label("", 34, Color.WHITE)
	_text.position = Vector2(260, 834)
	_text.size = Vector2(1400, 132)
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.label_settings.outline_color = Color(0, 0, 0, 0.9)
	_text.label_settings.outline_size = 8
	_talk.add_child(_text)
	_more = UI.label("▼", 24, _col)
	_more.position = Vector2(1680, 930)
	_more.modulate.a = 0.0
	_talk.add_child(_more)
	var bob := _more.create_tween().set_loops()
	bob.tween_property(_more, "position:y", 938.0, 0.45).set_trans(Tween.TRANS_SINE)
	bob.tween_property(_more, "position:y", 930.0, 0.45).set_trans(Tween.TRANS_SINE)
	var skip := UI.button("SKIP  ▶▶", _end, Vector2(170, 52), Color(1, 1, 1, 0.55))
	skip.focus_mode = Control.FOCUS_NONE
	skip.position = Vector2(1710, 1080 - BAR + 26)
	add_child(skip)
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.35)


func _gui_input(e: InputEvent) -> void:
	if (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or (e is InputEventScreenTouch and e.pressed):
		_go = true
		accept_event()


func _input(e: InputEvent) -> void:
	if _done or not e.is_pressed() or e.is_echo():
		return
	if e is InputEventKey:
		if e.keycode == KEY_ESCAPE:
			_end()
		elif e.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER, KEY_RIGHT]:
			_go = true
		get_viewport().set_input_as_handled()   # (nothing under the cutscene hears the keyboard)
	elif e is InputEventJoypadButton:
		if e.button_index in [JOY_BUTTON_B, JOY_BUTTON_START]:
			_end()
		elif e.button_index == JOY_BUTTON_A:
			_go = true
		get_viewport().set_input_as_handled()


func _end() -> void:
	if _done:
		return
	_done = true
	_go = true
	var t := create_tween()
	t.tween_property(self, "modulate:a", 0.0, 0.3)
	t.tween_callback(func(): finished.emit())


func _run(heading: String, title: String) -> void:
	if not is_node_ready():
		await ready
	Game.sound.ambience("")
	_music("clan_" + _clan)
	_set_up()
	if title != "":
		await _title_card(heading, title)
	for i in _lines.size():
		if _done:
			return
		_line = i
		var line := str(_lines[i])
		if line.begins_with("@"):
			await _direct(line.substr(1).get_slice(" ", 0), line.substr(line.find(" ") + 1) if " " in line else "")
		elif line.begins_with("> "):
			await _say("", line.substr(2))
		else:
			await _say(line.get_slice(":", 0), line.substr(line.find(":") + 2))
	_end()


## The 3D stage, if this computer has one, with everything the lines ask for on its way.
func _set_up() -> void:
	_film = Stage.make()
	if _film == null:
		return
	var places: Array = []
	var keys: Array = []
	for i in _lines.size():
		var l := str(_lines[i])
		if l.begins_with("@bg ") or l.begins_with("@cut "):
			places.append(l.get_slice(" ", 1))
			keys.append_array(_people(i + 1))
	_film.prepare(places, keys)
	if places.is_empty():
		_film.free()
		_film = null


## Who's in the scene that starts at line i: everyone who speaks or is shown before the picture changes (and whoever's
## only standing there: @with).
func _people(i: int) -> Array:
	var out: Array = []
	while i < _lines.size():
		var l := str(_lines[i])
		if l.get_slice(" ", 0) in ["@bg", "@cut", "@city", "@title", "@lights"]:
			break
		var k := l.get_slice(" ", 1) if l.begins_with("@show ") or l.begins_with("@with ") else "" if l.begins_with("@") or l.begins_with("> ") else l.get_slice(":", 0)
		if k != "" and not out.has(k):
			out.append(k)
		i += 1
	return out


func _exit_tree() -> void:
	if _film and _film.get_parent() == null:
		_film.free()


## Wait secs, or less if the player moves it along (or ends it).
func _wait(secs: float) -> void:
	var t := 0.0
	while t < secs and not _go and not _done and is_inside_tree():
		await get_tree().process_frame
		t += get_process_delta_time()


func _music(track: String) -> void:
	if Game.sound.has_track(track):
		Game.sound.music(track, 1.2)
	elif not track.begins_with("clan_"):
		Game.sound.music("", 1.2)


# ── Words ────────────────────────────────────────────────────────────────────

func _title_card(heading: String, title: String) -> void:
	_talk.visible = false
	var h := UI.label(heading, 30, _col, true)
	var t := UI.label(title.to_upper(), 104, Color.WHITE, true)
	t.label_settings.font = UI.font_of("title")
	for l in [h, t]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.size = Vector2(1920, 130)
		l.modulate.a = 0.0
		_stage.add_child(l)
	h.position = Vector2(0, 400)
	t.position = Vector2(0, 440)
	t.pivot_offset = Vector2(960, 65)
	t.scale = Vector2.ONE * 1.12
	Sfx.play("riser", 0.6, -8.0)
	var tw := create_tween().set_parallel()
	tw.tween_property(h, "modulate:a", 1.0, 0.5)
	tw.tween_property(t, "modulate:a", 1.0, 0.7)
	tw.tween_property(t, "scale", Vector2.ONE, 2.6).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_go = false
	await _wait(2.6)
	_go = false
	var out := create_tween().set_parallel()
	for l in [h, t]:
		out.tween_property(l, "modulate:a", 0.0, 0.35)
	out.chain().tween_callback(func():
		h.queue_free()
		t.queue_free())
	_talk.visible = true


## key: who speaks (story.json cast), or "" for the narrator.
func _say(key: String, words: String) -> void:
	var cast: Array = story().get("cast", {}).get(key, ["", ""])
	var clan := str(CardDB.get_card(str(cast[0])).get("clan", ""))
	var col := color_of(clan) if key != "" else Color(0.82, 0.84, 0.95)
	_name.text = str(cast[1]).to_upper()
	_name.label_settings.font_color = col
	_text.text = words
	_text.label_settings.font_color = Color.WHITE if key != "" else col
	if _live:
		if key != "":
			_film.speak(key, words)
		else:
			_film.narrate()
		_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	elif key != "":
		var side := "left" if clan == _clan else "right"
		_face(side, key, str(cast[0]), col)
		_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT if side == "left" else HORIZONTAL_ALIGNMENT_RIGHT
		_text.horizontal_alignment = _name.horizontal_alignment
		_light(side)
	else:
		_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_light("")
	_text.visible_ratio = 0.0
	_more.modulate.a = 0.0
	_go = false
	var shown := 0.0
	var tick := 0
	var last := -1
	while shown < words.length() and not _done and is_inside_tree():
		if _go:
			break
		await get_tree().process_frame
		var at := clampi(int(shown), 0, words.length() - 1)
		if _live and at != last:
			_film.letter(words[at])
			last = at
		shown += get_process_delta_time() * CPS * (0.28 if words[at] in [".", "?", "!", ","] else 1.0)
		_text.visible_ratio = clampf(shown / words.length(), 0.0, 1.0)
		if key != "" and int(shown) / 3 != tick:   # (a soft tick as they talk, each at their own pitch)
			tick = int(shown) / 3
			Sfx.play("hover", 0.8 + 0.5 * (absi(hash(key)) % 100) / 100.0, -16.0)
	if _done:
		return
	_text.visible_ratio = 1.0
	_more.modulate.a = 1.0
	if _live:
		_film.hush()
	_go = false
	while not _go and not _done and is_inside_tree():
		await get_tree().process_frame
	_go = false


# ── The people ───────────────────────────────────────────────────────────────

func _face(side: String, key: String, card: String, col: Color) -> void:
	var was: Dictionary = _faces.get(side, {})
	if was.get("key", "") == key:
		return
	var from := -1.0 if side == "left" else 1.0
	if not was.is_empty():
		_leave(side)
	var art := CardDB.art(card)
	if art == null:
		return
	var root := Control.new()
	root.size = FACE
	root.pivot_offset = FACE * Vector2(0.5, 1.0)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# A slanted panel: their colour glowing round it, their art in it
	var lean := 46.0 * -from
	var shape := PackedVector2Array([Vector2(maxf(lean, 0.0), 0), Vector2(FACE.x + minf(lean, 0.0), 0), Vector2(FACE.x - maxf(lean, 0.0), FACE.y), Vector2(-minf(lean, 0.0), FACE.y)])
	var glow := Sprite2D.new()
	glow.texture = Totem.glow()
	glow.position = FACE / 2.0
	glow.scale = Vector2(FACE.x, FACE.y) * 2.1 / 256.0
	glow.modulate = Color(col, 0.4)
	var add := CanvasItemMaterial.new()
	add.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	glow.material = add
	root.add_child(glow)
	var pic := Polygon2D.new()
	pic.polygon = shape
	pic.texture = art
	var s := art.get_size()   # (the art's window in the card's frame)
	var win := Rect2(s.x * 0.12, s.y * 0.135, s.x * 0.76, s.x * 0.76 * FACE.y / FACE.x)
	var uv := PackedVector2Array()
	for p in shape:
		uv.append(win.position + p / FACE * win.size)
	pic.uv = uv
	root.add_child(pic)
	var line := Line2D.new()
	line.points = shape
	line.closed = true
	line.width = 4.0
	line.default_color = col
	line.antialiased = true
	root.add_child(line)
	root.position = Vector2(FACE_X[side] + from * 420.0, FACE_Y)
	root.modulate.a = 0.0
	_stage.add_child(root)
	_faces[side] = {"key": key, "root": root}
	Sfx.play("whoosh", 1.2, -12.0)
	var t := root.create_tween().set_parallel()
	t.tween_property(root, "position:x", FACE_X[side], 0.42).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(root, "modulate:a", 1.0, 0.2)


func _leave(side: String) -> void:
	var f: Dictionary = _faces.get(side, {})
	_faces.erase(side)
	if f.is_empty() or not is_instance_valid(f.root):
		return
	var t: Tween = f.root.create_tween().set_parallel()
	t.tween_property(f.root, "position:x", f.root.position.x + (-260.0 if side == "left" else 260.0), 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_property(f.root, "modulate:a", 0.0, 0.22)
	t.chain().tween_callback(f.root.queue_free)


## Whoever is talking is lit; the other one waits in the shade.
func _light(side: String) -> void:
	for k in _faces:
		var on: bool = k == side
		var r: Control = _faces[k].root
		var t := r.create_tween().set_parallel()
		t.tween_property(r, "self_modulate", Color.WHITE, 0.01)
		t.tween_property(r, "modulate", Color.WHITE if on else Color(0.34, 0.34, 0.42), 0.22)
		t.tween_property(r, "scale", Vector2.ONE * (1.0 if on else 0.94), 0.3).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _clear_faces() -> void:
	for side in _faces.keys():
		_leave(side)


# ── Stage directions ─────────────────────────────────────────────────────────

func _direct(what: String, arg: String) -> void:
	match what:
		"bg", "cut":          # (cut: straight there, no fade)
			_clear_faces()
			_words("", "")
			var keys := _people(_line + 1)
			while _film and not _film.loaded(arg, keys) and not _done and is_inside_tree():
				await get_tree().process_frame
			_live = _film != null and _film.has_all(arg, keys)
			_shade.modulate.a = 0.85 if _live else 1.0       # (filmed: the set has its own dark)
			if _live:
				_film.go(arg, keys, keys.filter(func(k): return str(CardDB.get_card(str(story().cast.get(k, [""])[0])).get("clan", "")) == _clan))
				_show_picture(_film, what == "cut")
				Game.sound.ambience(str(Stage.data().places.get(arg, {}).get("sound", "")))
				if _dark:
					_film.dark(true, 0.0)
				await _wait(1.5 if what == "bg" else 0.25)
			else:
				_show_picture(_arena(str(Stage.data().places.get(arg, {}).get("like", arg))))
				await _wait(0.5)
		"city":
			_clear_faces()
			_live = false
			_shade.modulate.a = 1.0
			Game.sound.ambience("")
			if _city == null:
				_city = City.make()
				if _city:
					if _dark:
						_city.light("all", false, 0.0)
						_city.stars(0.0, 0.0)
						if _clan_has_hole():
							_city.hole(true, 0.1)
					_city.focus("all" if arg != "all" else "", 0.0)
			if _city == null:   # (no 3D here: the rooftop over the city)
				_show_picture(_arena("rooftop"))
			else:
				_show_picture(_city)
				_city.focus(arg, 2.4)
			_words("", "")
			await _wait(1.6)
		"light":              # (one district's power back, the rest still dark)
			if _city and not _live:
				_city.light(arg, true, 0.5)
				_city.shake(0.4)
				Sfx.play("neon_buzz", 1.1)
				Sfx.play("boom", 0.9, -5.0)
				await _wait(1.3)
		"with":
			pass              # (someone there who doesn't speak: _people)
		"dark":
			_dark = true
			Sfx.play("neon_buzz", 0.6)
			if _live:
				_film.dark(true)
				_film.shake(0.6)
			elif _city:
				_city.light("all", false, 1.6)
				_city.stars(0.0, 2.5)
				if _clan_has_hole():
					_city.hole(true)
				_city.shake(0.6)
			else:
				_pictures.create_tween().tween_property(_pictures, "modulate", Color(0.22, 0.22, 0.34), 1.2)
			_words("", "")
			Sfx.play("boom", 0.5, -4.0)
			await _wait(1.9)
		"lights":
			_dark = false
			_clear_faces()
			_words("", "")
			_pictures.create_tween().tween_property(_pictures, "modulate", Color.WHITE, 0.8)
			if _live and _city == null:
				_film.dark(false)
			elif _city:
				_live = false
				_show_picture(_city)
				_city.focus("", 1.6)
				_city.light("all", true, 1.8)
				_city.stars(1.0)
				_city.hole(false, 2.2)
			Sfx.play("riser", 1.0)
			await _wait(2.4)
		"totem":
			_totem(arg)
			await _wait(1.6)
		"show":
			await _show(arg)
		"shake":
			if _live:
				_film.shake(1.4)
			elif _city:
				_city.shake(1.4)
			_shake()
			Sfx.play("boom", 0.7)
			await _wait(0.5)
		"flash":
			_flash()
			await _wait(0.3)
		"sfx":
			Sfx.play(arg)
		"music":
			_music(arg)
		"title":
			await _last_title(arg)


## Only the story's last night shows what's in the sky.
func _clan_has_hole() -> bool:
	return int(campaign(_clan).get("night", 0)) == (story().get("campaigns", []) as Array).size()


func _words(who: String, words: String) -> void:
	_name.text = who
	_text.text = words
	_more.modulate.a = 0.0


func _arena(id: String) -> TextureRect:
	var info: Dictionary = ArenaRoulette.find(id)
	var tex: Texture2D = UI.tex(str(info.get("image", "arena_1v1.jpg")))
	if tex == null:
		return null
	var r := UI.texture_rect(tex, FRAME + _m * 2.0, true)
	r.position = -_m
	r.modulate = Color(0.72, 0.72, 0.8)
	r.pivot_offset = r.size / 2.0
	r.scale = Vector2.ONE * 1.12   # (a slow push in)
	r.create_tween().tween_property(r, "scale", Vector2.ONE * 1.02, 24.0).set_trans(Tween.TRANS_SINE)
	return r


## Cross-fade to a new picture (the city is kept; an arena's is let go once it's covered).
func _show_picture(p: Control, at_once := false) -> void:
	if p == null:
		return
	var was: Array = _pictures.get_children()
	if p.get_parent() == _pictures:
		if was[-1] == p:
			return
		_pictures.move_child(p, -1)
		was.erase(p)
	else:
		_pictures.add_child(p)
	p.visible = true
	p.modulate.a = 0.0
	if p.has_meta("fade") and p.get_meta("fade").is_valid():
		p.get_meta("fade").kill()
	var t := p.create_tween()
	p.set_meta("fade", t)
	t.tween_property(p, "modulate:a", 1.0, 0.02 if at_once else 0.7)
	t.tween_callback(func():
		if p != _pictures.get_child(-1):      # (something else has come up over it since)
			return
		for o in was:
			if is_instance_valid(o) and o != p:
				if o == _city or o == _film:
					o.visible = false
				else:
					o.queue_free())


func _totem(clan: String) -> void:
	var t: Node2D = Totem.make(clan, color_of(clan), 720.0)
	if t == null:
		return
	t.position = Vector2(960, 430)
	_stage.add_child(t)
	t.rise(0.7)
	get_tree().create_timer(3.2).timeout.connect(func():
		if is_instance_valid(t):
			t.leave(0.5))


## Someone's entrance: their whole card, large, their name slamming in under it.
func _show(key: String) -> void:
	_clear_faces()
	_words("", "")
	var cast: Array = story().get("cast", {}).get(key, ["", ""])
	var clan := str(CardDB.get_card(str(cast[0])).get("clan", ""))
	var col := color_of(clan)
	var here: bool = _live and _film.reveal(key)     # (in person, on the stage)
	var t: Node2D = null if here else Totem.make(clan, col, 900.0)
	if t:
		t.position = Vector2(960, 420)
		_stage.add_child(t)
		t.rise(0.4)
	var art := UI.texture_rect(null if here else CardDB.art(str(cast[0])), Vector2(382, 540))
	art.position = Vector2(960 - 191, 130)
	art.pivot_offset = art.size / 2.0
	art.scale = Vector2.ONE * 1.9
	art.modulate.a = 0.0
	_stage.add_child(art)
	var l := UI.label(str(cast[1]).to_upper(), 92, Color.WHITE, true)
	l.label_settings.font = UI.font_of("title")
	l.label_settings.outline_color = Color(col.darkened(0.6), 0.95)
	l.label_settings.outline_size = 16
	l.size = Vector2(1920, 120)
	l.position = Vector2(0, 700)
	l.pivot_offset = Vector2(960, 60)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.modulate.a = 0.0
	_stage.add_child(l)
	Sfx.play("riser", 0.8, -4.0)
	var a := create_tween().set_parallel()
	a.tween_property(art, "scale", Vector2.ONE, 1.3 if here else 0.32).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_IN)
	a.tween_property(art, "modulate:a", 1.0, 0.2)
	a.chain().tween_callback(func():
		Sfx.play("slam", 0.7)
		_shake()
		l.scale = Vector2.ONE * 1.6
		var n := l.create_tween().set_parallel()
		n.tween_property(l, "modulate:a", 1.0, 0.1)
		n.tween_property(l, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
	_go = false
	await _wait(2.8)
	_go = false
	a.kill()                  # (moved along early: the name never slams in)
	if t:
		t.leave(0.3)
	var out := create_tween().set_parallel()
	for n in [art, l]:
		out.tween_property(n, "modulate:a", 0.0, 0.3)
	out.chain().tween_callback(func():
		art.queue_free()
		l.queue_free())
	await _wait(0.3)


## The campaign's name as its last picture fades.
func _last_title(words: String) -> void:
	_clear_faces()
	_words("", "")
	var l := UI.label(words, 128, Color.WHITE, true)
	l.label_settings.font = UI.font_of("title")
	l.label_settings.outline_color = Color(_col, 0.8)
	l.label_settings.outline_size = 14
	l.size = Vector2(1920, 170)
	l.position = Vector2(0, 430)
	l.pivot_offset = Vector2(960, 85)
	l.scale = Vector2.ONE * 1.5
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.modulate.a = 0.0
	_stage.add_child(l)
	Sfx.play("slam", 0.6)
	_totem(_clan)
	_stage.move_child(l, -1)
	var t := create_tween().set_parallel()
	t.tween_property(l, "modulate:a", 1.0, 0.25)
	t.tween_property(l, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	_go = false
	await _wait(4.0)


func _shake() -> void:
	var f: float = Game.flash_level()
	if f <= 0.0:
		return
	var t := create_tween()
	for i in 8:
		var k := 16.0 * f * (1.0 - i / 8.0)
		t.tween_property(_pictures, "position", Vector2(randf_range(-k, k), randf_range(-k, k)), 0.035)
	t.tween_property(_pictures, "position", Vector2.ZERO, 0.04)


func _flash() -> void:
	var f: float = Game.flash_level()
	if f <= 0.0:
		return
	var r := ColorRect.new()
	r.color = Color(1, 0.96, 0.88, 0.85 * f)
	r.position = -_m
	r.size = FRAME + _m * 2.0
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.add_child(r)
	var t := r.create_tween()
	t.tween_property(r, "color:a", 0.0, 0.5)
	t.tween_callback(r.queue_free)
