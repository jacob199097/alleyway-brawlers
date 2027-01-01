extends Screen
## STORY MODE: the city in 3D with six campaigns, one a clan (data/story.json; progress and what a mission pays:
## GET /api/story, backend/economy/story.js). Each clan's district lights up as more of its campaign is done.
## A campaign is a map of eight missions and two endings: one time through takes five of them, and the questions at the
## end of some pick the road (ui/cutscene.gd asks, the server keeps the way you went and everything you've ever done).
## A mission (its number is "chapter" in the data) is played alone (mp:cpu {story}, backend/socket/onlineMatch.js) or with someone: a friend, or whoever is
## looking (coop:queue / coop:invite with the boss "story-<clan>", backend/socket/coopMatch.js), with the deck the
## story lends or your own. Alone, the cutscene before the fight plays here; together, in the duel, for both of you.
## (Net opens this screen with Net.coop_join when joining someone; Game.story_at: the campaign to open on.)

const City := preload("res://scripts/ui/city_view.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const LeaderWon := preload("res://scripts/ui/leader_won.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const PREFIX := "story-"
const TILE := Vector2(286, 316)
const PANEL_X := 790.0
const PANEL_W := 1082.0
const NODE := Vector2(156, 96)         # a mission on the map
const MAP_X := 176.0                   # from one step to the next

static var _own_deck := false  # play with your own deck, not the lent one (kept while the game is open)

var _data := {}                # GET /api/story
var _city: Control
var _picture: TextureRect      # the chapter's arena, where there's no 3D
var _tiles: Control            # the six campaigns
var _open: Control             # the campaign being looked at
var _clan := ""
var _n := 1
var _waiting: Label
var _queue: Control
var _queue_since := 0.0
var _queue_clock: Label
var _queue_sent := {}
var _looking := {}     # what they're waiting for (asked for again if the connection drops)
var _refresh_in := 10.0
var _busy := false             # a match is on its way, or a cutscene is playing
var _spin: Label


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = ""               # (Esc: _unhandled_input below)
	var dark := ColorRect.new()
	dark.color = Color(0.012, 0.01, 0.03)
	dark.position = -Game.wide.margin
	dark.size = UI.frame() + Game.wide.margin * 2.0
	dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dark)
	_city = City.make()
	if _city:
		add_child(_city)
	else:
		_picture = TextureRect.new()
		_picture.size = UI.frame()
		_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_picture.modulate = Color(0.4, 0.4, 0.5)
		add_child(_picture)
		_show_arena("rooftop")
	var veil := TextureRect.new()   # (darker at the top and bottom, where the words are)
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.offsets = PackedFloat32Array([0.0, 0.22, 0.55, 1.0])
	g.gradient.colors = PackedColorArray([Color(0, 0, 0, 0.75), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.8)])
	g.fill_to = Vector2(0, 1)
	veil.texture = g
	veil.size = UI.frame()
	veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(veil)
	Game.sound.ambience("city_rain")
	UI.title(self, str(Cutscene.story().get("title", "STORY MODE")))
	UI.back_button(self, _back)
	if not needs_server("Story Mode"):
		return
	Net.connect_to_server()
	var spin := UI.spinner(self, UI.frame() / 2)
	await _load()
	spin.queue_free()
	if _data.is_empty():
		return
	_light_city()
	_build_tiles()
	_intro()
	var join: Dictionary = Net.coop_join
	Net.coop_join = {}
	var at: Dictionary = Game.story_at
	Game.story_at = {}
	if str(join.get("boss", "")).begins_with(PREFIX):   # (from the "join them" pop-up)
		_select(str(join.boss).trim_prefix(PREFIX), int(join.get("level", 1)))
		_quick_match()
	elif at.has("clan"):
		_select(str(at.clan), int(at.get("chapter", 0)))


func _load() -> void:
	var r := await Api.request("GET", "/api/story")
	if not is_inside_tree():
		return
	if not r.ok or not (r.data is Dictionary) or not (r.data.get("campaigns") is Array):
		UI.dialog(self, "STORY MODE", str(r.get("error", "Couldn't load the story. The server may need updating.")), [["BACK", func(): Game.go("fight_mode")]], UI.RED)
		return
	_data = r.data
	Cutscene.learn(_data.campaigns)


func _back() -> void:
	if _busy:
		return
	if _open:
		_close()
	else:
		Game.go("fight_mode")


## Esc: stop looking for a partner, back to the city, or out.
func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		var up := UI.dialog_open(self)
		if up:
			if up.has_meta("cancel"):
				(up.get_meta("cancel") as Callable).call()
		elif _queue:
			_stop_looking()
		else:
			_back()


func _process(delta: float) -> void:
	if not _queue_sent.is_empty() and Net.is_open:
		Net.send("coop:queue", _queue_sent)
		_looking = _queue_sent
		_queue_sent = {}
	elif _queue and not Net.is_open and not _looking.is_empty():   # (the server has forgotten them by the time they're back: asked again then)
		_queue_sent = _looking
	while not Net.coop_inbox.is_empty():
		var m: Array = Net.coop_inbox.pop_front()
		_on_message(m[0], m[1])
	if _queue and is_instance_valid(_queue_clock):
		var s := int(Time.get_unix_time_from_system() - _queue_since)
		_queue_clock.text = "%d:%02d" % [s / 60, s % 60]
	_refresh_in -= delta
	if _refresh_in <= 0.0 and not _data.is_empty():
		_refresh_in = 10.0
		_refresh_waiting()


func _refresh_waiting() -> void:
	var r := await Api.request("GET", "/api/story")
	if is_inside_tree() and r.ok and r.data is Dictionary:
		_data.waiting = r.data.get("waiting", {})
		_paint_waiting()


## (Net goes to this screen on coop:queue unless it's already showing)
func on_coop_queue() -> void:
	pass


func on_coop_looking(_who: Dictionary) -> void:
	_refresh_in = 0.0


func _on_message(name: String, data) -> void:
	if not data is Dictionary:
		return
	match name:
		"coop:queue":
			if _looking.is_empty():   # (still waiting from before this screen opened)
				_looking = {"boss": str(data.get("boss", "")), "level": int(data.get("level", 1))}
			var id := str(data.get("boss", ""))
			if not id.begins_with(PREFIX):   # (waiting for a Turf Defense partner)
				Game.go("turf_defense")
				return
			if not _data.is_empty():
				_select(id.trim_prefix(PREFIX), int(data.get("level", 1)))
			_show_queue(float(data.get("since", Time.get_unix_time_from_system() * 1000.0)) / 1000.0)
		"coop:left":
			_hide_queue()
			if str(data.get("reason", "")) != "":
				UI.dialog(self, "OUT OF THE QUEUE", str(data.reason), [["OK", func(): pass]], UI.RED)


## mp:start or coop:start: the duel opens.
func on_online_start(_start) -> void:
	Game.go("duel")


func on_online_error(message: String) -> void:
	_busy = false
	_hide_queue()
	_no_spin()
	UI.dialog(self, "CAN'T START", message, [["CLOSE", func(): pass]], UI.RED)


# ── The city and its campaigns ───────────────────────────────────────────────

func _progress(clan: String) -> Dictionary:
	for c in _data.get("campaigns", []):
		if str(c.clan) == clan:
			return c
	return {}


func _cleared(clan: String) -> int:
	return (_progress(clan).get("chapters", []) as Array).filter(func(c): return int(c.get("clears", 0)) > 0).size()


## The lights come back on as the story is told: each district by its campaign, the middle of town by all of them.
func _light_city() -> void:
	if _city == null:
		return
	var sum := 0.0
	var all: Array = _data.campaigns
	for c in all:
		var share := float(c.get("percent", 0)) / 100.0
		sum += share / all.size()
		_city.level(str(c.clan), 0.22 + 0.78 * share)
	_city.level(City.TOWN, 0.15 + 0.85 * sum)
	_city.focus("", 0.0)


func _build_tiles() -> void:
	_tiles = Control.new()
	_tiles.size = UI.frame()
	_tiles.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_tiles)
	var tag := UI.label(str(Cutscene.story().get("tagline", "")), 24, Color(0.82, 0.84, 0.95))
	tag.size = Vector2(1920, 32)
	tag.position = Vector2(0, UI.low(100, 80))
	tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_tiles.add_child(tag)
	var whole := int(_data.get("percent", 0))
	var sum := _bar(Vector2(560, 14), whole, UI.GOLD)
	sum.position = Vector2(680, UI.low(572, 426))
	_tiles.add_child(sum)
	var say := UI.label("THE WHOLE STORY  ·  %d%%" % whole, 24, UI.GOLD if whole >= 100 else Color.WHITE, true)
	say.size = Vector2(1920, 32)
	say.position = Vector2(0, UI.low(534, 388))
	say.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_tiles.add_child(say)
	var all: Array = _data.campaigns
	var gap := 18.0
	var x := 960.0 - (all.size() * (TILE.x + gap) - gap) / 2.0
	for i in all.size():
		_tiles.add_child(_tile(all[i], Vector2(x + i * (TILE.x + gap), UI.low(640, 456))))
	_paint_waiting()


func _tile(c: Dictionary, at: Vector2) -> Control:
	var clan := str(c.clan)
	var about := Cutscene.campaign(clan)
	var col := Cutscene.color_of(clan)
	var done: bool = c.get("finished", false)
	var p := Panel.new()
	p.position = at
	p.size = TILE
	p.pivot_offset = TILE / 2.0
	p.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var plain := UI.box(Color(0.03, 0.025, 0.06, 0.86), Color(col, 0.55), 2, 12)
	var lit := UI._glow(UI.box(Color(0.06, 0.04, 0.1, 0.94), col, 3, 12), col, 0.8)
	p.add_theme_stylebox_override("panel", plain)
	var em := UI.texture_rect(UI.clan_emblem(clan), Vector2(104, 104))
	em.position = Vector2((TILE.x - 104) / 2.0, 20)
	p.add_child(em)
	var rows := [["NIGHT %d  ·  %s" % [int(c.night), str(CardDB.clan(clan).get("name", clan)).to_upper()], 18, col, 134], [str(about.get("title", "")).to_upper(), 32, Color.WHITE, 158],
		["%d%%  ·  %s" % [int(c.get("percent", 0)), "EVERY ROAD TAKEN" if int(c.get("percent", 0)) >= 100 else "FINISHED, MORE TO SEE" if done else "%d OF %d MISSIONS" % [_cleared(clan), (c.chapters as Array).size()]], 18, UI.GOLD if done else UI.MUTED, 270]]
	for r in rows:
		var l := UI.label(r[0], r[1], r[2], true)
		l.size = Vector2(TILE.x - 20, 30)
		l.position = Vector2(10, r[3])
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		p.add_child(l)
	var much := _bar(Vector2(TILE.x - 56, 12), int(c.get("percent", 0)), UI.GOLD if done else col)
	much.position = Vector2(28, 246)
	p.add_child(much)
	var w := UI.label("", 16, Color("1a1200"), true)
	w.add_theme_stylebox_override("normal", UI.box(UI.GOLD, Color.WHITE, 1, 6))
	w.position = Vector2(12, 12)
	w.visible = false
	w.set_meta("waiting_for", clan)
	p.add_child(w)
	for n in p.get_children():
		n.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.mouse_entered.connect(func():
		Sfx.play("hover", 1.0, -10.0)
		p.add_theme_stylebox_override("panel", lit)
		p.create_tween().tween_property(p, "scale", Vector2.ONE * 1.04, 0.15).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		if _city and _open == null:
			_city.focus(clan, 1.8))
	p.mouse_exited.connect(func():
		p.add_theme_stylebox_override("panel", plain)
		p.create_tween().tween_property(p, "scale", Vector2.ONE, 0.15))
	p.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			Sfx.play("click")
			_select(clan, 0))
	return p


func _waiting_at(clan: String, n := 0) -> int:
	var out := 0
	var w: Dictionary = _data.get("waiting", {}) if _data.get("waiting") is Dictionary else {}
	for k in w:
		var p := str(k).split(":")
		if p[0] == clan and (n == 0 or p.size() > 1 and int(p[1]) == n):
			out += int(w[k])
	return out


func _paint_waiting() -> void:
	if _tiles:
		for l in _tiles.find_children("*", "Label", true, false):
			if l.has_meta("waiting_for"):
				var n := _waiting_at(l.get_meta("waiting_for"))
				l.text = " %d WAITING " % n
				l.visible = n > 0
	if _waiting and is_instance_valid(_waiting):
		var n := _waiting_at(_clan, _n)
		_waiting.text = " ⚑  %d WAITING: JOIN THEM! " % n
		_waiting.visible = n > 0


# ── A campaign ───────────────────────────────────────────────────────────────

## A bar filled so far, in tenths: a campaign's missions and endings.
func _bar(s: Vector2, percent: int, col: Color) -> Control:
	var b := Control.new()
	b.size = s
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var back := UI.box(Color(0, 0, 0, 0.75), Color(1, 1, 1, 0.28), 1, int(s.y / 2.0))
	var full := UI._glow(UI.box(col, col.lightened(0.4), 1, int(s.y / 2.0)), col, 0.5)
	b.draw.connect(func():
		b.draw_style_box(back, Rect2(Vector2.ZERO, s))
		if percent > 0:
			b.draw_style_box(full, Rect2(Vector2.ZERO, Vector2(maxf(s.y, s.x * clampf(percent / 100.0, 0.0, 1.0)), s.y)))
		for i in range(1, 10):
			b.draw_line(Vector2(s.x * i / 10.0, 2), Vector2(s.x * i / 10.0, s.y - 2), Color(0, 0, 0, 0.45), 2.0))
	return b


## The mission to play next: the one chosen, else one the way you've come leads to, else one you've never won.
func _next(c: Dictionary) -> int:
	var run: Dictionary = c.get("run", {}) if c.get("run") is Dictionary else {}
	var chapters: Array = c.chapters
	if run.get("next") != null:
		return int(run.next)
	var path: Array = run.get("path", [])
	var fresh := func(ch): return ch.get("unlocked", false) and int(ch.get("clears", 0)) == 0
	if not path.is_empty():
		if run.get("ending") == null:
			var on := chapters.filter(func(ch): return (ch.get("from", []) as Array).any(func(p): return int(p) == int(path[-1])))
			if on.is_empty():
				return int(path[-1])   # (won, but how it ends was never chosen)
			var unseen := on.filter(fresh)
			return int((unseen if not unseen.is_empty() else on)[0].chapter)
	for ch in chapters:
		if fresh.call(ch):
			return int(ch.chapter)
	return 1


## Open a campaign at a mission (0: the next one).
func _select(clan: String, n: int) -> void:
	var c := _progress(clan)
	if c.is_empty():
		return
	var chapters: Array = c.chapters
	if n < 1 or n > chapters.size():
		n = _next(c)
	var fresh := _open == null or _clan != clan
	_clan = clan
	_n = n
	_tiles.visible = false
	if _city and fresh:
		_city.focus(clan, 1.8, 1.0)
	elif _picture:
		_show_arena(str(Cutscene.chapter(clan, n).get("arena", "rooftop")))
	_build(fresh)


func _close() -> void:
	if _open:
		_open.queue_free()
		_open = null
	_waiting = null
	_tiles.visible = true
	_tiles.modulate.a = 0.0
	_tiles.create_tween().tween_property(_tiles, "modulate:a", 1.0, 0.25)
	if _city:
		_city.focus("", 1.8)
	Sfx.play("whoosh", 0.9, -10.0)


func _show_arena(id: String) -> void:
	var tex: Texture2D = UI.tex(str(ArenaRoulette.find(id).get("image", "")))
	if tex and _picture:
		_picture.texture = tex


func _build(fresh: bool) -> void:
	if _open:
		_open.queue_free()
	var root := Control.new()
	root.size = UI.frame()
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_open = root
	if _queue and is_instance_valid(_queue):
		move_child(_queue, -1)
	var about := Cutscene.campaign(_clan)
	var col := Cutscene.color_of(_clan)
	var state: Dictionary = _progress(_clan)
	var now: Dictionary = state.chapters[_n - 1]
	var ch := Cutscene.chapter(_clan, _n)
	# Whose story it is, over their district
	var left := VBoxContainer.new()
	left.position = Vector2(64, UI.low(150, 96))
	left.size = Vector2(660, 0)
	left.add_theme_constant_override("separation", 6)
	left.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(left)
	var shade := TextureRect.new()   # (the city's bright behind the words)
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
	g.gradient.colors = PackedColorArray([Color(0.01, 0.01, 0.04, 0.88), Color(0.01, 0.01, 0.04, 0.62), Color(0.01, 0.01, 0.04, 0.0)])
	g.fill = GradientTexture2D.FILL_RADIAL
	g.fill_from = Vector2(0.4, 0.45)
	g.fill_to = Vector2(1.0, 0.45)
	shade.texture = g
	shade.position = Vector2(-160, UI.low(40, -10))
	shade.size = Vector2(1040, 640)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_open.add_child(shade)
	_open.move_child(shade, 0)
	left.add_child(_line("NIGHT %d  ·  %s" % [int(about.get("night", 1)), str(CardDB.clan(_clan).get("name", _clan)).to_upper()], 24, col))
	var name_l := _line(str(about.get("title", "")).to_upper(), 84, Color.WHITE)
	name_l.label_settings.font = UI.font_of("title")
	name_l.label_settings.outline_color = Color(col.darkened(0.6), 0.9)
	name_l.label_settings.outline_size = 12
	left.add_child(name_l)
	var blurb := _line(str(about.get("blurb", "")), 24, Color(0.92, 0.92, 1.0), false)
	blurb.label_settings.outline_color = Color(0, 0, 0, 0.85)
	blurb.label_settings.outline_size = 8
	left.add_child(blurb)
	if state.get("finished", false):
		left.add_child(_line("★  CAMPAIGN FINISHED: YOU'RE THEIR CHAMPION", 22, UI.GOLD))
	# How much of it is done
	var much := int(state.get("percent", 0))
	var ends: Array = state.get("endings", [])
	left.add_child(_gap(6))
	left.add_child(_line("%d%% COMPLETE  ·  %d OF %d MISSIONS  ·  %d OF %d ENDINGS" % [much, _cleared(_clan), (state.chapters as Array).size(),
		ends.filter(func(e): return e.get("seen", false)).size(), ends.size()], 22, UI.GOLD if much >= 100 else Color.WHITE))
	var bar := _bar(Vector2(600, 18), much, UI.GOLD if much >= 100 else col)
	bar.custom_minimum_size = Vector2(600, 18)
	left.add_child(bar)
	var wins := _winnings(state)
	if wins:
		left.add_child(_gap(UI.low(10, 4)))
		left.add_child(wins)
	var run: Dictionary = state.get("run", {}) if state.get("run") is Dictionary else {}
	if not (run.get("path", []) as Array).is_empty() and (run.get("ending") != null or state.get("finished", false)):
		left.add_child(_gap(8))
		if much < 100 and not _low():   # (no room for it on a phone)
			left.add_child(_line("Go back to the start, or to any mission you've opened, and take a different road.", 20, Color(0.88, 0.88, 0.96), false))
		var again := UI.button("↺  START AGAIN", func(): _select(_clan, 1), Vector2(260, 52), col)
		again.add_theme_font_size_override("font_size", 22)
		again.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		again.mouse_filter = Control.MOUSE_FILTER_STOP
		left.add_child(again)
	# Its missions
	var p := Panel.new()
	p.position = Vector2(PANEL_X, UI.low(104, 86))
	p.size = Vector2(PANEL_W, UI.low(926, 768))
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.03, 0.02, 0.06, 0.7), Color(col, 0.7), 2, 14), col, 0.4))
	root.add_child(p)
	UI.glass(p, Color(0.03, 0.02, 0.06, 0.62), 10.0)
	p.add_child(_map(state, col))
	# The one picked: who's in the way, and where
	var foe: Dictionary = ch.get("foe", {})
	var card := str((Cutscene.story().get("cast", {}).get(str(foe.get("who", "")), ["", ""]) as Array)[0])
	var info: Dictionary = CardDB.get_card(card)
	var foe_col := Cutscene.color_of(str(info.get("clan", foe.get("clan", ""))))
	var c2: Dictionary = info.duplicate()
	c2.id = card
	c2.anim = true   # (the foe's own card moves, here and in the match: shared/turf.js bossAnimated)
	var art := CardTile.make(c2, (Vector2(262, 370) * UI.low(1.0, 0.87)).round())
	art.position = Vector2(34, UI.low(260, 224))
	art.pressed.connect(func(t): UI.card_zoom(self, t.card))
	art.zoomed.connect(func(t): UI.card_zoom(self, t.card))
	p.add_child(art)
	var x := UI.low(330, 286)
	var w := PANEL_W - x - 32.0
	var v := VBoxContainer.new()
	v.position = Vector2(x, UI.low(250, 212))
	v.size = Vector2(w, 0)
	v.add_theme_constant_override("separation", int(UI.low(5, 1)))
	v.name = "About"
	p.add_child(v)
	v.add_child(_line("MISSION %s  ·  %s" % [_code(state, _n), str(ArenaRoulette.find(str(ch.get("arena", ""))).get("name", "")).to_upper()], 20, col))
	var h := _line(str(ch.get("title", "")).to_upper(), 48, Color.WHITE)
	h.label_settings.font = UI.font_of("title")
	v.add_child(h)
	# Who, how they play, and what makes this fight its own
	var vs := HBoxContainer.new()
	vs.add_theme_constant_override("separation", 14)
	vs.add_child(UI.label("AGAINST %s" % str(foe.get("name", info.get("name", ""))).to_upper(), 26, foe_col, true))
	if str(foe.get("title", "")) != "":
		var t := UI.label(str(foe.title), 20, Color(0.85, 0.85, 0.95))
		t.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		vs.add_child(t)
	v.add_child(vs)
	var style := _style_of(ch)
	if style != "":
		v.add_child(_line(style, 18, Color(0.9, 0.9, 1.0), false))
	if ch.get("twist") is Dictionary:
		v.add_child(_gap(UI.low(4, 1)))
		var box := PanelContainer.new()
		var edge := UI.box(Color(0.10, 0.08, 0.02, 0.82), Color(UI.GOLD, 0.7), 2, 10)
		edge.content_margin_top = UI.low(8, 4)
		edge.content_margin_bottom = UI.low(9, 5)
		box.add_theme_stylebox_override("panel", edge)
		var bv := VBoxContainer.new()
		bv.add_theme_constant_override("separation", 1)
		box.add_child(bv)
		bv.add_child(_line("TWIST  ·  %s" % str(ch.twist.get("name", "")).to_upper(), 20, UI.GOLD))
		bv.add_child(_line(str(ch.twist.get("text", "")), 18, Color.WHITE, false))
		v.add_child(box)
		v.add_child(_gap(UI.low(4, 1)))
	var solo: Dictionary = now.get("solo", {}) if now.get("solo") is Dictionary else {}
	var coop: Dictionary = now.get("coop", {}) if now.get("coop") is Dictionary else {}
	v.add_child(_line("ALONE: %s" % _tough(solo), 18, UI.MUTED))
	v.add_child(_line("TOGETHER: %s" % _tough(coop), 18, UI.MUTED))
	var phases: Array = ch.get("phases", []) if ch.get("phases") is Array else []
	if not phases.is_empty():
		v.add_child(_line("ALONE, TURNS NASTIER: %s" % "  ·  ".join(phases.map(func(q): return str(q.get("label", "")).to_upper())), 18, foe_col.lightened(0.2)))
	var pay: Dictionary = now.get("reward", {}) if now.get("reward") is Dictionary else {}
	var cleared := int(now.get("clears", 0)) > 0
	# The deck, the ways to play, and the cutscenes again
	var open: bool = now.get("unlocked", false)
	var decks := HBoxContainer.new()
	decks.add_theme_constant_override("separation", 12)
	decks.position = Vector2(34, UI.low(658, 562))
	p.add_child(decks)
	var dl := UI.label("PLAY WITH", 18, UI.MUTED, true)
	dl.custom_minimum_size = Vector2(110, 52)
	dl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	decks.add_child(dl)
	for own in [false, true]:
		var b := UI.button("MY OWN DECK" if own else "THE STORY'S DECK", func():
			_own_deck = own
			_build(false), Vector2(238, 52), col if own == _own_deck else Color(1, 1, 1, 0.25))
		b.add_theme_font_size_override("font_size", 20)
		b.tooltip_text = "Your active deck, if it's %s's" % str(CardDB.clan(_clan).get("name", "this clan")) if own else "%s's starter deck, lent for the fight" % str(CardDB.clan(_clan).get("name", "The clan"))
		if own != _own_deck:
			b.modulate = Color(1, 1, 1, 0.65)
		decks.add_child(b)
	# The comic before a fight, or straight to it
	var comic: bool = Game.settings.get("story_comic", true)
	var cb := UI.button("OPENING COMIC: %s" % ("ON" if comic else "OFF"), func():
		Game.set_setting("story_comic", not comic)
		_build(false), Vector2(300, 52), col if comic else Color(1, 1, 1, 0.25))
	cb.add_theme_font_size_override("font_size", 20)
	cb.tooltip_text = "On: a fight opens with its comic (SKIP goes straight to it).\nOff: fights start at once. With a partner, the comic is skipped when you both want that."
	if not comic:
		cb.modulate = Color(1, 1, 1, 0.75)
	cb.position = Vector2(PANEL_W - 34 - 300, UI.low(658, 562))
	p.add_child(cb)
	var lock := "🔒  WIN MISSION %s FIRST" % " OR ".join((now.get("from", []) as Array).map(func(q): return _code(state, int(q))))
	var ways := [["FIGHT ALONE" if open else lock, _solo, 392.0, UI.GREEN], ["QUICK MATCH", _quick_match, 300.0, UI.GOLD], ["INVITE A FRIEND", _invite, 300.0, UI.BLUE]]
	var bx := 34.0
	for way in ways:
		var b := UI.button(way[0], way[1], Vector2(way[2], 78), way[3] if open else UI.MUTED)
		b.disabled = not open
		b.position = Vector2(bx, UI.low(734, 624))
		p.add_child(b)
		bx += way[2] + 11.0
	_waiting = UI.label("", 17, Color(0.08, 0.05, 0.0), true)   # (someone's looking for a partner here: a tag on QUICK MATCH)
	_waiting.add_theme_stylebox_override("normal", UI.box(UI.GOLD, Color.WHITE, 1, 5))
	_waiting.position = Vector2(34 + 392 + 11 + 10, UI.low(734, 624) - 14)
	_waiting.visible = false
	p.add_child(_waiting)
	# What it pays, once, and how you've done
	var foot := VBoxContainer.new()
	foot.add_theme_constant_override("separation", 1)
	foot.position = Vector2(36, UI.low(832, 704))
	foot.size = Vector2(490 if cleared else 1010, 0)
	p.add_child(foot)
	var last := int(now.get("step", 0)) == (Cutscene.story().get("rewards", []) as Array).size()
	var tries := int(now.get("attempts", 0))
	var rec := "Not fought yet" if tries == 0 else "%d win%s in %d fight%s" % [int(now.get("clears", 0)), "" if int(now.get("clears", 0)) == 1 else "s", tries, "" if tries == 1 else "s"]
	foot.add_child(_line("CLEARED  ✓" if cleared else "FIRST CLEAR:  %d XP  ·  %s%s" % [int(pay.get("xp", 0)), UI.reward_text(pay.merged({"free_packs": int(pay.get("packs", 0))})), "  ·  THE PRIZE CARD" if last and Cutscene.prize_of(_clan) != "" else ""], 22, UI.GREEN if cleared else UI.GOLD))
	if cleared:
		rec += "  ·  wins from here pay like a CPU match"
	elif last:
		rec += "  ·  winning this one makes their finisher gold when you win a match with them"
	foot.add_child(_line(rec, 16, UI.MUTED, false))
	if cleared:
		var again := HBoxContainer.new()
		again.add_theme_constant_override("separation", 10)
		again.position = Vector2(PANEL_W - 34 - 510, UI.low(838, 710))
		p.add_child(again)
		for part in [["WATCH THE OPENING", "before"], ["WATCH THE ENDING", "after"]]:
			var b := UI.button("▶  " + part[0], _watch.bind(part[1]), Vector2(250, 48), Color(1, 1, 1, 0.4))
			b.add_theme_font_size_override("font_size", 18)
			again.add_child(b)
	_paint_waiting()
	if fresh:
		for n in [left, p]:
			var to: float = n.position.x
			n.position.x += -50.0 if n == left else 50.0
			n.modulate.a = 0.0
			var t: Tween = n.create_tween().set_parallel()
			t.tween_property(n, "modulate:a", 1.0, 0.3).set_delay(0.15)
			t.tween_property(n, "position:x", to, 0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT).set_delay(0.15)


## What a campaign gives: its prize card, for finishing it, and a leader for each of its two endings. Yours are ticked.
func _winnings(state: Dictionary) -> Control:
	var all: Array = []   # [card id, what it's for, whether it's yours]
	var prize := Cutscene.prize_of(_clan)
	if prize != "":
		all.append([prize, "PRIZE CARD", bool(state.get("finished", false))])
	var led := 0   # (leaders still to win)
	for e in state.get("endings", []):
		var id := Cutscene.leader_of(_clan, str(e.id))
		if id != "":
			led += 0 if e.get("seen", false) else 1
			all.append([id, str(e.title) if e.get("seen", false) else "AN ENDING", bool(e.get("seen", false))])
	if all.is_empty():
		return null
	var v := VBoxContainer.new()
	v.name = "Prize"
	v.add_theme_constant_override("separation", int(UI.low(8, 4)))
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 26)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(row)
	var side := (Vector2(146, 207) * UI.low(1.0, 0.8)).round()
	for i in all.size():
		var c: Dictionary = CardDB.get_card(all[i][0]).duplicate()
		c.id = all[i][0]
		c.anim = true
		var one := VBoxContainer.new()
		one.add_theme_constant_override("separation", 8)
		one.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var tile := CardTile.make(c, side)
		tile.rest_rotation = [-3.0, 2.0, -1.5][i % 3]
		tile.pressed.connect(func(t): UI.card_zoom(self, t.card))
		tile.zoomed.connect(func(t): UI.card_zoom(self, t.card))
		one.add_child(tile)
		var t := _line(("✓  " if all[i][2] else "") + str(all[i][1]).to_upper(), 16, UI.GREEN.lightened(0.25) if all[i][2] else UI.GOLD)
		t.custom_minimum_size.x = side.x
		t.size.x = side.x
		t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		t.label_settings.outline_color = Color(0, 0, 0, 0.85)
		t.label_settings.outline_size = 8
		one.add_child(t)
		row.add_child(one)
	var words: Array = ["Finish it for its prize card."] if prize != "" and not state.get("finished", false) else []
	if led > 0:
		words.append("Each of its two endings wins you a leader." if led > 1 else "Its other ending wins you another leader.")
	var said := _line("All of it is yours." if words.is_empty() else " ".join(words), 18, Color(0.9, 0.9, 1.0), false)
	said.label_settings.outline_color = Color(0, 0, 0, 0.85)
	said.label_settings.outline_size = 8
	v.add_child(said)
	return v


## How a mission's foe plays: the line on their deck (data/story.json "decks").
func _style_of(ch: Dictionary) -> String:
	var foe: Dictionary = ch.get("foe", {})
	var decks: Dictionary = Cutscene.story().get("decks", {})
	return str((decks.get(str(foe.get("deck", foe.get("who", ""))), {}) as Dictionary).get("style", ""))


## What a foe has: "9500 MORALE, +2 AUTHORITY, +1 CARD A TURN".
func _tough(f: Dictionary) -> String:
	var more: Array = []
	if int(f.get("authority", 0)) > 0:
		more.append("+%d AUTHORITY" % int(f.authority))
	if int(f.get("draw", 0)) > 0:
		more.append("+%d CARD%s" % [int(f.draw), "" if int(f.draw) == 1 else "S"])
	return "%d MORALE%s" % [int(f.get("morale", 0)), ", %s A TURN" % ", ".join(more) if not more.is_empty() else ""]


func _line(text: String, font: int, color: Color, heading := true) -> Label:
	var l := UI.label(text, font, color, heading)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _gap(h: float) -> Control:
	var c := Control.new()
	c.custom_minimum_size.y = h
	return c


## Where a mission is on the map: its step across, and the road it's on (0 the upper, 1 the lower, 0.5 where they meet).
func _spot(state: Dictionary, n: int) -> Vector2:
	var step := int(state.chapters[n - 1].get("step", n))
	var beside: Array = state.chapters.filter(func(c): return int(c.get("step", 0)) == step).map(func(c): return int(c.chapter))
	return Vector2(step - 1, 0.5 if beside.size() < 2 else float(beside.find(n)))


## What a mission is called on the map: 1, 2A, 2B, 3A...
func _code(state: Dictionary, n: int) -> String:
	var at := _spot(state, n)
	return "%d%s" % [int(at.x) + 1, "" if at.y == 0.5 else "AB"[int(at.y)]]


## The campaign's roads: the missions a step apart, a line for each way on, the way you've come lit up, and the endings.
func _map(state: Dictionary, col: Color) -> Control:
	var down := UI.low(112, 102)   # (from the upper road to the lower)
	var m := Control.new()
	m.position = Vector2(24, UI.low(20, 14))
	m.size = Vector2(PANEL_W - 48, down + NODE.y)
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var run: Dictionary = state.get("run", {}) if state.get("run") is Dictionary else {}
	var path: Array = (run.get("path", []) as Array).map(func(n): return int(n))
	var next := int(run.next) if run.get("next") != null else 0
	var at := func(n: int) -> Vector2: return _spot(state, n) * Vector2(MAP_X, down)
	var ends: Array = state.get("endings", [])
	var steps := (Cutscene.story().get("rewards", []) as Array).size()
	var lines := Control.new()
	lines.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.add_child(lines)
	lines.draw.connect(func():
		var way := func(a: Vector2, b: Vector2, lit: bool, open: bool):
			var pts := PackedVector2Array()
			for i in 17:
				var t := i / 16.0
				pts.append(Vector2(lerpf(a.x, b.x, t), lerpf(a.y, b.y, smoothstep(0.0, 1.0, t))))
			if lit:
				lines.draw_polyline(pts, Color(UI.GOLD, 0.25), 12.0, true)
			lines.draw_polyline(pts, UI.GOLD if lit else Color(1, 1, 1, 0.5 if open else 0.16), 5.0 if lit else 3.0, true)
		for c in state.chapters:
			var n := int(c.chapter)
			for f in c.get("from", []):
				var i := path.find(int(f))
				var lit: bool = i >= 0 and (path[i + 1] == n if i < path.size() - 1 else next == n)
				way.call(at.call(int(f)) + Vector2(NODE.x - 4, NODE.y / 2.0), at.call(n) + Vector2(4, NODE.y / 2.0), lit, int(state.chapters[int(f) - 1].get("clears", 0)) > 0)
		for i in ends.size():
			way.call(Vector2(MAP_X * (steps - 1) + NODE.x - 4, down / 2.0 + NODE.y / 2.0), Vector2(MAP_X * steps + 4, down * i + NODE.y / 2.0),
				str(run.get("ending", "")) == str(ends[i].id), ends[i].get("seen", false)))
	for c in state.chapters:
		var b := _mission(c, col, _code(state, int(c.chapter)), int(c.chapter) == next, int(c.chapter) in path)
		b.position = at.call(int(c.chapter))
		m.add_child(b)
	for i in ends.size():
		m.add_child(_ending(ends[i], Vector2(MAP_X * steps, down * i)))
	return m


## An ending: its name once it's been seen, over the leader it wins.
func _ending(e: Dictionary, at: Vector2) -> Control:
	var seen: bool = e.get("seen", false)
	var p := Panel.new()
	p.position = at
	p.size = Vector2(PANEL_W - 48 - at.x, NODE.y)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("panel", UI.box(Color(0.12, 0.09, 0.02, 0.92) if seen else Color(0.04, 0.04, 0.08, 0.85), Color(UI.GOLD, 0.9) if seen else Color(1, 1, 1, 0.18), 2, 10))
	var led := Cutscene.leader_of(_clan, str(e.id))
	var face := UI.card_crop(led) if led != "" else null
	if face:
		var t := UI.texture_rect(face, p.size - Vector2(8, 8), true)
		t.position = Vector2(4, 4)
		t.mouse_filter = Control.MOUSE_FILTER_IGNORE
		t.modulate = Color(1, 1, 1, 0.42) if seen else Color(0.5, 0.5, 0.6, 0.2)
		p.add_child(t)
	for r in [["ENDING  ✓" if seen else "ENDING", 16, UI.GOLD if seen else UI.MUTED, 6, 22], [str(e.title) if seen else "?", 20 if seen else 38, Color.WHITE if seen else Color(1, 1, 1, 0.35), 28, 62]]:
		var l := _line(r[0], r[1], r[2])
		l.position = Vector2(8, r[3])
		l.size = Vector2(p.size.x - 16, r[4])
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		p.add_child(l)
	return p


## A mission on the map. next: the one chosen to go on with; walked: on the way you've come this time.
func _mission(s: Dictionary, col: Color, code: String, next: bool, walked: bool) -> Button:
	var n := int(s.chapter)
	var ch := Cutscene.chapter(_clan, n)
	var open: bool = s.get("unlocked", false)
	var done := int(s.get("clears", 0)) > 0
	var on := n == _n
	var b := Button.new()
	b.custom_minimum_size = NODE
	b.size = NODE
	b.clip_contents = true
	b.add_theme_stylebox_override("normal", UI.box(Color(col.darkened(0.7), 0.95) if on else Color(0.05, 0.05, 0.1, 0.9), col if on else UI.GOLD if next or walked else Color(1, 1, 1, 0.3 if open else 0.12), 3 if on else 2, 10))
	b.add_theme_stylebox_override("hover", UI.box(Color(col.darkened(0.6), 0.95), col, 3, 10))
	b.add_theme_stylebox_override("pressed", UI.box(Color(col.darkened(0.75), 0.95), col, 3, 10))
	# (its arena behind the words)
	var thumb := UI.tex("arena_thumbs/" + str(ArenaRoulette.find(str(ch.get("arena", ""))).get("image", "")))
	if thumb:
		var t := UI.texture_rect(thumb, NODE - Vector2(8, 8), true)
		t.position = Vector2(4, 4)
		t.modulate = Color(1, 1, 1, 0.5 if on else 0.28) if open else Color(0.5, 0.5, 0.5, 0.16)
		b.add_child(t)
	var head := UI.label("%s%s" % [code, "  ✓" if done else ""], 22, UI.GREEN.lightened(0.3) if done else (Color.WHITE if open else UI.MUTED), true)
	head.position = Vector2(10, 4)
	if next:
		var tag := UI.label(" NEXT ", 16, Color("1a1200"), true)
		tag.add_theme_stylebox_override("normal", UI.box(UI.GOLD, Color.WHITE, 1, 5))
		tag.position = Vector2(NODE.x - 58, 6)
		b.add_child(tag)
	b.add_child(head)
	if not open and not done:
		var lock := UI.icon("lock", 28)
		if lock:
			lock.position = Vector2(NODE.x - 38, 6)
			lock.modulate = Color(1, 1, 1, 0.75)
			b.add_child(lock)
	var l := _line(str(ch.get("title", "")), 18, Color.WHITE if open else Color(1, 1, 1, 0.45))
	l.label_settings.outline_color = Color(0, 0, 0, 0.85)
	l.label_settings.outline_size = 6
	l.position = Vector2(10, 32)
	l.size = Vector2(NODE.x - 18, 58)
	l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	b.add_child(l)
	for c in b.get_children():
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.pressed.connect(func():
		Sfx.play("click")
		_select(_clan, n))
	UI.juice(b)
	return b


# ── Playing it ───────────────────────────────────────────────────────────────

func _watch(part: String) -> void:
	if _busy:
		return
	_busy = true
	var clan := _clan
	var pick = await _play_cutscene(part)
	Game.sound.music("menu", 1.2)
	Game.sound.ambience("city_rain")
	if pick != null and is_inside_tree():   # (another road, or the other ending)
		var kept: Dictionary = await Cutscene.choose(clan, _n, pick)
		if not is_inside_tree():
			return
		if kept.is_empty():
			UI.toast(self, "Couldn't save your choice. Watch the ending again to make it.", UI.RED)
		else:
			if kept.get("leader") is String:   # (the leader that ending wins)
				await LeaderWon.reveal(self, kept.leader, str(Cutscene.campaign(clan).get("endings", {}).get(str(pick), "")))
				if not is_inside_tree():
					return
			Net.show_achievements(kept.get("achievements", []))
			await _load()
			if is_inside_tree() and not _data.is_empty():
				_light_city()
				_tiles.queue_free()
				_build_tiles()
				_tiles.visible = false
				_select(clan, pick if pick is int else _n)
	_busy = false


func _play_cutscene(part: String):
	return await Cutscene.play_chapter(self, _clan, _n, part)


## Your own deck checked before anyone waits for it: it needs 40 cards, and this campaign's clan.
func _deck_ready() -> bool:
	if not _own_deck:
		return true
	_spin = UI.spinner(self, Vector2(1330, UI.frame().y - 70), "CHECKING YOUR DECK…")
	var deck := await Game.load_duel_deck()
	_no_spin()
	if not is_inside_tree():
		return false
	var why := str(deck.get("error", ""))
	if why == "" and str(CardDB.get_card(str(deck.get("leader", ""))).get("clan", _clan)) != _clan:
		why = "Your active deck is another clan's. This is %s's story: pick the story's deck, or make a deck of theirs the active one." % str(CardDB.clan(_clan).get("name", "their"))
	if why == "":
		return true
	UI.dialog(self, "CAN'T START", why, [["DECK EDITOR", func(): Game.go("deck_builder"), UI.BLUE], ["CLOSE", func(): pass]], UI.RED)
	return false


func _no_spin() -> void:
	if _spin and is_instance_valid(_spin):
		_spin.queue_free()
	_spin = null


func _solo() -> void:
	if _busy or _queue:
		return
	_busy = true
	if not await _deck_ready():
		_busy = false
		return
	if Game.settings.get("story_comic", true):
		await Cutscene.play_chapter(self, _clan, _n, "before", {"fight": true})
	if not is_inside_tree():
		return
	_spin = UI.spinner(self, Vector2(1330, UI.frame().y - 70), "STARTING…")
	var why := await Game.request_cpu_match(false, "normal", false, "", false, {"campaign": _clan, "chapter": _n, "deck": "mine" if _own_deck else "story"})
	if why != "":
		on_online_error(why)
		return
	await get_tree().create_timer(12.0).timeout
	if is_inside_tree() and _busy:
		on_online_error("The server didn't start the match. Try again in a moment.")


func _asked() -> Dictionary:
	return {"boss": PREFIX + _clan, "level": _n, "deck": "mine" if _own_deck else "story"}


func _quick_match() -> void:
	if _busy or _queue or not await _deck_ready():
		return
	Sfx.play("ambush", 1.1, -4.0)
	_queue_sent = _asked()
	_show_queue(Time.get_unix_time_from_system())


## Play it with a friend who's online: they get an invite (net.gd), and accepting starts it for both.
func _invite() -> void:
	if _busy or _queue or not await _deck_ready():
		return
	_spin = UI.spinner(self, Vector2(1330, UI.frame().y - 70), "LOOKING FOR FRIENDS…")
	var r := await Api.request("GET", "/api/social/friends")
	_no_spin()
	if not is_inside_tree():
		return
	if not r.ok or not r.data is Array:
		UI.toast(self, r.error if not r.ok else "Couldn't load your friends.", UI.RED)
		return
	var free: Array = r.data.filter(func(f): return f is Dictionary and f.get("status") != "pending" and f.get("is_online", false) and not f.get("in_match", false))
	if free.is_empty():
		UI.dialog(self, "INVITE A FRIEND", "None of your friends are online and free right now. Add friends in Social, or try QUICK MATCH.", [["OK", func(): pass]], UI.BLUE)
		return
	var what := _asked()
	var buttons: Array = []
	for f in free.slice(0, 4):   # (one row of buttons)
		var who := str(f.get("friend_username", "?"))
		var id := str(f.get("friend_id", ""))
		buttons.append([who.to_upper(), func():
			if Net.send("coop:invite", what.merged({"targetPlayerId": id})):
				Sfx.play("ambush", 1.1, -4.0)
				UI.toast(self, "Invite sent to %s: waiting for them to accept." % who, UI.GOLD)
			else:
				UI.toast(self, "Not connected to the server.", UI.RED), UI.BLUE])
	buttons.append(["CANCEL", func(): pass])
	UI.dialog(self, "INVITE A FRIEND", "Who's beside you in “%s”? It counts for them too, even if they haven't got this far." % str(Cutscene.chapter(_clan, _n).get("title", "")), buttons, UI.BLUE)


## Waiting for a partner: over the dark city, a clock counting up.
func _show_queue(since: float) -> void:
	_queue_since = since
	if _queue and is_instance_valid(_queue):
		return
	var col := Cutscene.color_of(_clan) if _clan != "" else UI.GOLD
	var root := ColorRect.new()
	root.size = UI.frame()
	root.color = Color(0, 0, 0, 0.8)
	add_child(root)
	_queue = root
	var ring := Control.new()
	var up := UI.low(0, 160)
	ring.position = Vector2(960, 400 - up)
	root.add_child(ring)
	var ang := [0.0]
	ring.draw.connect(func():
		for k in 3:
			ring.draw_arc(Vector2.ZERO, 130.0 + k * 30.0, 0.0, TAU, 96, Color(col, 0.2 - k * 0.05), 2.0, true)
		ring.draw_arc(Vector2.ZERO, 138.0, ang[0], ang[0] + 1.2, 48, Color(col, 0.9), 6.0, true))
	ring.create_tween().set_loops().tween_method(func(a: float):
		ang[0] = a
		ring.queue_redraw(), 0.0, TAU, 2.2)
	var em := UI.texture_rect(UI.clan_emblem(_clan), Vector2(190, 190))
	em.position = Vector2(865, 305 - up)
	root.add_child(em)
	for r in [["LOOKING FOR A PARTNER", 44, Color.WHITE, 630], ["%s  ·  %s" % [str(Cutscene.campaign(_clan).get("title", "")).to_upper(), str(Cutscene.chapter(_clan, _n).get("title", "")).to_upper()], 24, col, 692],
			["0:00", 40, UI.GOLD, 738], ["Everyone online gets a pop-up to join you. It counts in both your campaigns, whether or not they've got this far.", 18, UI.MUTED, 800]]:
		var l := UI.label(r[0], r[1], r[2], r[1] > 18)
		l.size = Vector2(1920, 50)
		l.position = Vector2(0, r[3] - up)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		root.add_child(l)
		if r[0] == "0:00":
			_queue_clock = l
	var stop := UI.button("STOP LOOKING", _stop_looking, Vector2(300, 64), UI.RED)
	stop.position = Vector2(810, 870 - up)
	root.add_child(stop)
	UI.pop_open(em, root)


func _stop_looking() -> void:
	Net.send("coop:leave")
	_hide_queue()


func _hide_queue() -> void:
	_queue_sent = {}
	_looking = {}
	if _queue and is_instance_valid(_queue):
		UI.pop_close(_queue)
	_queue = null
