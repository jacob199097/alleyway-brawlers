extends Screen
## STORY MODE: the city in 3D with six campaigns, one a clan, five chapters each (data/story.json; progress and what a
## chapter pays: GET /api/story, backend/economy/story.js). Each clan's district lights up as its campaign is finished.
## A chapter is played alone (mp:cpu {story}, backend/socket/onlineMatch.js) or with someone: a friend, or whoever is
## looking (coop:queue / coop:invite with the boss "story-<clan>", backend/socket/coopMatch.js), with the deck the
## story lends or your own. Alone, the cutscene before the fight plays here; together, in the duel, for both of you.
## (Net opens this screen with Net.coop_join when joining someone; Game.story_at: the campaign to open on.)

const City := preload("res://scripts/ui/city_3d.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const PREFIX := "story-"
const TILE := Vector2(286, 316)
const PANEL := Rect2(790, 128, 1082, 852)
const CHAPTER := Vector2(196, 128)

static var _own_deck := false  # play with your own deck, not the lent one (kept while the game is open)

var _data := {}                # GET /api/story
var _city: TextureRect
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
var _refresh_in := 10.0
var _busy := false             # a match is on its way, or a cutscene is playing
var _spin: Label


func _ready() -> void:
	back_to = ""               # (Esc: _unhandled_input below)
	var dark := ColorRect.new()
	dark.color = Color(0.012, 0.01, 0.03)
	dark.position = -Game.wide.margin
	dark.size = Vector2(1920, 1080) + Game.wide.margin * 2.0
	dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dark)
	_city = City.make()
	if _city:
		add_child(_city)
	else:
		_picture = TextureRect.new()
		_picture.size = Vector2(1920, 1080)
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
	veil.size = Vector2(1920, 1080)
	veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(veil)
	Game.sound.ambience("city_rain")
	UI.title(self, str(Cutscene.story().get("title", "STORY MODE")))
	UI.back_button(self, _back)
	if not needs_server("Story Mode"):
		return
	Net.connect_to_server()
	var spin := UI.spinner(self, Vector2(960, 540))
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
		_queue_sent = {}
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
		var share := float(_cleared(str(c.clan))) / maxf(1.0, (c.chapters as Array).size())
		sum += share / all.size()
		_city.level(str(c.clan), 0.22 + 0.78 * share)
	_city.level(City.TOWN, 0.15 + 0.85 * sum)
	_city.focus("", 0.0)


func _build_tiles() -> void:
	_tiles = Control.new()
	_tiles.size = Vector2(1920, 1080)
	_tiles.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_tiles)
	var tag := UI.label(str(Cutscene.story().get("tagline", "")), 24, Color(0.82, 0.84, 0.95))
	tag.size = Vector2(1920, 32)
	tag.position = Vector2(0, 100)
	tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_tiles.add_child(tag)
	var all: Array = _data.campaigns
	var gap := 18.0
	var x := 960.0 - (all.size() * (TILE.x + gap) - gap) / 2.0
	for i in all.size():
		_tiles.add_child(_tile(all[i], Vector2(x + i * (TILE.x + gap), 640)))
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
		["FINISHED" if done else "%d OF %d CHAPTERS" % [_cleared(clan), (c.chapters as Array).size()], 18, UI.GOLD if done else UI.MUTED, 264]]
	for r in rows:
		var l := UI.label(r[0], r[1], r[2], true)
		l.size = Vector2(TILE.x - 20, 30)
		l.position = Vector2(10, r[3])
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		p.add_child(l)
	# A light for each chapter: on once it's cleared
	var lamps := Control.new()
	lamps.mouse_filter = Control.MOUSE_FILTER_IGNORE
	lamps.position = Vector2(TILE.x / 2.0, 226)
	var chapters: Array = c.chapters
	lamps.draw.connect(func():
		for i in chapters.size():
			var o := Vector2((i - (chapters.size() - 1) / 2.0) * 36.0, 0)
			var on := int(chapters[i].get("clears", 0)) > 0
			if on:
				lamps.draw_circle(o, 15.0, Color(col, 0.28))
			lamps.draw_colored_polygon(PackedVector2Array([o + Vector2(0, -10), o + Vector2(10, 0), o + Vector2(0, 10), o + Vector2(-10, 0)]),
				(UI.GOLD if done else col.lightened(0.35)) if on else Color(1, 1, 1, 0.14)))
	p.add_child(lamps)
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
		_waiting.text = "⚑  %d PLAYER%s WAITING HERE: JOIN THEM!" % [n, "" if n == 1 else "S"] if n > 0 else ""


# ── A campaign ───────────────────────────────────────────────────────────────

## Open a campaign at a chapter (0: the first open one not cleared yet, else the last).
func _select(clan: String, n: int) -> void:
	var c := _progress(clan)
	if c.is_empty():
		return
	var chapters: Array = c.chapters
	if n < 1 or n > chapters.size():
		n = chapters.size()
		for ch in chapters:
			if int(ch.get("clears", 0)) == 0:
				n = int(ch.chapter)
				break
	var fresh := _open == null or _clan != clan
	_clan = clan
	_n = n
	_tiles.visible = false
	if _city and fresh:
		_city.focus(clan, 1.8, 2.6)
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
	root.size = Vector2(1920, 1080)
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
	left.position = Vector2(64, 150)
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
	shade.position = Vector2(-160, 40)
	shade.size = Vector2(1040, 420)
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
	# Its chapters
	var p := Panel.new()
	p.position = PANEL.position
	p.size = PANEL.size
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.03, 0.02, 0.06, 0.7), Color(col, 0.7), 2, 14), col, 0.4))
	root.add_child(p)
	UI.glass(p, Color(0.03, 0.02, 0.06, 0.62), 10.0)
	var row := HBoxContainer.new()
	row.position = Vector2(24, 24)
	row.add_theme_constant_override("separation", 13)
	p.add_child(row)
	for s in state.chapters:
		row.add_child(_chapter_tab(s, col))
	# The one picked: who's in the way, and where
	var foe: Dictionary = ch.get("foe", {})
	var card := str((Cutscene.story().get("cast", {}).get(str(foe.get("who", "")), ["", ""]) as Array)[0])
	var info: Dictionary = CardDB.get_card(card)
	var foe_col := Cutscene.color_of(str(info.get("clan", foe.get("clan", ""))))
	var c2: Dictionary = info.duplicate()
	c2.id = card
	var art := CardTile.make(c2, Vector2(262, 370))
	art.position = Vector2(34, 186)
	art.pressed.connect(func(t): UI.card_zoom(self, t.card))
	art.zoomed.connect(func(t): UI.card_zoom(self, t.card))
	p.add_child(art)
	var x := 330.0
	var w := PANEL.size.x - x - 32.0
	var v := VBoxContainer.new()
	v.position = Vector2(x, 176)
	v.size = Vector2(w, 0)
	v.add_theme_constant_override("separation", 5)
	p.add_child(v)
	v.add_child(_line("CHAPTER %d  ·  %s" % [_n, str(ArenaRoulette.find(str(ch.get("arena", ""))).get("name", "")).to_upper()], 20, col))
	var h := _line(str(ch.get("title", "")).to_upper(), 48, Color.WHITE)
	h.label_settings.font = UI.font_of("title")
	v.add_child(h)
	v.add_child(_line("AGAINST %s" % str(foe.get("name", info.get("name", ""))).to_upper(), 26, foe_col))
	if str(foe.get("title", "")) != "":
		v.add_child(_line(str(foe.title), 20, Color(0.85, 0.85, 0.95), false))
	var solo: Dictionary = now.get("solo", {}) if now.get("solo") is Dictionary else {}
	var coop: Dictionary = now.get("coop", {}) if now.get("coop") is Dictionary else {}
	v.add_child(_gap(4))
	v.add_child(_line("ALONE: %d MORALE%s   ·   WITH A FRIEND: %d MORALE, +%d AUTHORITY A TURN" % [int(solo.get("morale", 0)),
		", +%d AUTHORITY A TURN" % int(solo.authority) if int(solo.get("authority", 0)) > 0 else "", int(coop.get("morale", 0)), int(coop.get("authority", 0))], 18, UI.MUTED))
	var phases: Array = ch.get("phases", []) if ch.get("phases") is Array else []
	if not phases.is_empty():
		v.add_child(_line("TURNS NASTIER: %s" % "  ·  ".join(phases.map(func(q): return str(q.get("label", "")).to_upper())), 18, foe_col.lightened(0.2)))
	v.add_child(_gap(6))
	# What it pays, once
	var pay: Dictionary = now.get("reward", {}) if now.get("reward") is Dictionary else {}
	var cleared := int(now.get("clears", 0)) > 0
	var box := PanelContainer.new()
	box.add_theme_stylebox_override("panel", UI.box(Color(0.02, 0.02, 0.05, 0.8), Color(UI.GOLD, 0.25 if cleared else 0.6), 2, 10))
	var bv := VBoxContainer.new()
	bv.add_theme_constant_override("separation", 2)
	box.add_child(bv)
	bv.add_child(_line("CLEARED  ✓" if cleared else "FIRST CLEAR", 18, UI.GREEN if cleared else UI.GOLD))
	bv.add_child(_line("Wins from here pay like a CPU match" if cleared else "%d XP  ·  %s" % [int(pay.get("xp", 0)), UI.reward_text(pay.merged({"free_packs": int(pay.get("packs", 0))}))], 24, UI.MUTED if cleared else Color.WHITE, not cleared))
	if not cleared and _n == (state.chapters as Array).size():
		bv.add_child(_line("…and their finisher turns gold when you win a match with them", 16, UI.MUTED, false))
	v.add_child(box)
	# The deck, the ways to play, and the cutscenes again
	var open: bool = now.get("unlocked", false)
	var decks := HBoxContainer.new()
	decks.add_theme_constant_override("separation", 12)
	decks.position = Vector2(34, 584)
	p.add_child(decks)
	var dl := UI.label("PLAY WITH", 18, UI.MUTED, true)
	dl.custom_minimum_size = Vector2(110, 52)
	dl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	decks.add_child(dl)
	for own in [false, true]:
		var b := UI.button("MY OWN DECK" if own else "THE STORY'S DECK", func():
			_own_deck = own
			_build(false), Vector2(250, 52), col if own == _own_deck else Color(1, 1, 1, 0.25))
		b.add_theme_font_size_override("font_size", 20)
		b.tooltip_text = "Your active deck, if it's %s's" % str(CardDB.clan(_clan).get("name", "this clan")) if own else "%s's starter deck, lent for the fight" % str(CardDB.clan(_clan).get("name", "The clan"))
		if own != _own_deck:
			b.modulate = Color(1, 1, 1, 0.65)
		decks.add_child(b)
	var lock := "🔒  FINISH CHAPTER %d FIRST" % (_n - 1)
	var ways := [["FIGHT ALONE" if open else lock, _solo, 392.0, UI.GREEN], ["QUICK MATCH", _quick_match, 300.0, UI.GOLD], ["INVITE A FRIEND", _invite, 300.0, UI.BLUE]]
	var bx := 34.0
	for way in ways:
		var b := UI.button(way[0], way[1], Vector2(way[2], 78), way[3] if open else UI.MUTED)
		b.disabled = not open
		b.position = Vector2(bx, 660)
		p.add_child(b)
		bx += way[2] + 11.0
	_waiting = UI.label("", 18, UI.GOLD, true)
	_waiting.position = Vector2(PANEL.size.x - 632, 596)
	_waiting.size = Vector2(600, 24)
	_waiting.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	p.add_child(_waiting)
	var tries := int(now.get("attempts", 0))
	var rec := UI.label("Not fought yet" if tries == 0 else "%d win%s in %d fight%s" % [int(now.get("clears", 0)), "" if int(now.get("clears", 0)) == 1 else "s", tries, "" if tries == 1 else "s"], 16, UI.MUTED)
	rec.position = Vector2(36, 774)
	p.add_child(rec)
	if cleared:
		var again := HBoxContainer.new()
		again.add_theme_constant_override("separation", 10)
		again.position = Vector2(PANEL.size.x - 34 - 510, 764)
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


func _line(text: String, font: int, color: Color, heading := true) -> Label:
	var l := UI.label(text, font, color, heading)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _gap(h: float) -> Control:
	var c := Control.new()
	c.custom_minimum_size.y = h
	return c


func _chapter_tab(s: Dictionary, col: Color) -> Button:
	var n := int(s.chapter)
	var ch := Cutscene.chapter(_clan, n)
	var open: bool = s.get("unlocked", false)
	var done := int(s.get("clears", 0)) > 0
	var on := n == _n
	var b := Button.new()
	b.custom_minimum_size = CHAPTER
	b.clip_contents = true
	b.add_theme_stylebox_override("normal", UI.box(Color(col.darkened(0.7), 0.95) if on else Color(0.05, 0.05, 0.1, 0.9), col if on else Color(1, 1, 1, 0.3 if open else 0.12), 3 if on else 2, 10))
	b.add_theme_stylebox_override("hover", UI.box(Color(col.darkened(0.6), 0.95), col, 3, 10))
	b.add_theme_stylebox_override("pressed", UI.box(Color(col.darkened(0.75), 0.95), col, 3, 10))
	# (its arena behind the words)
	var thumb := UI.tex("arena_thumbs/" + str(ArenaRoulette.find(str(ch.get("arena", ""))).get("image", "")))
	if thumb:
		var t := UI.texture_rect(thumb, CHAPTER - Vector2(8, 8), true)
		t.position = Vector2(4, 4)
		t.modulate = Color(1, 1, 1, 0.5 if on else 0.28) if open else Color(0.5, 0.5, 0.5, 0.16)
		b.add_child(t)
	var head := UI.label("%d%s" % [n, "  ✓" if done else "" if open else "  🔒"], 24, UI.GREEN.lightened(0.3) if done else (Color.WHITE if open else UI.MUTED), true)
	head.position = Vector2(12, 6)
	b.add_child(head)
	var l := _line(str(ch.get("title", "")), 20, Color.WHITE if open else Color(1, 1, 1, 0.45))
	l.label_settings.outline_color = Color(0, 0, 0, 0.85)
	l.label_settings.outline_size = 6
	l.position = Vector2(12, 44)
	l.size = Vector2(CHAPTER.x - 24, 74)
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
	await _play_cutscene(part)
	_busy = false
	Game.sound.music("menu", 1.2)
	Game.sound.ambience("city_rain")


func _play_cutscene(part: String) -> void:
	await Cutscene.play_chapter(self, _clan, _n, part)


## Your own deck checked before anyone waits for it: it needs 40 cards, and this campaign's clan.
func _deck_ready() -> bool:
	if not _own_deck:
		return true
	_spin = UI.spinner(self, Vector2(1330, 1010), "CHECKING YOUR DECK…")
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
	await _play_cutscene("before")
	if not is_inside_tree():
		return
	_spin = UI.spinner(self, Vector2(1330, 1010), "STARTING…")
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
	_spin = UI.spinner(self, Vector2(1330, 1010), "LOOKING FOR FRIENDS…")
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
	UI.dialog(self, "INVITE A FRIEND", "Who's beside you in “%s”? They can help even if they haven't got this far." % str(Cutscene.chapter(_clan, _n).get("title", "")), buttons, UI.BLUE)


## Waiting for a partner: over the dark city, a clock counting up.
func _show_queue(since: float) -> void:
	_queue_since = since
	if _queue and is_instance_valid(_queue):
		return
	var col := Cutscene.color_of(_clan) if _clan != "" else UI.GOLD
	var root := ColorRect.new()
	root.size = Vector2(1920, 1080)
	root.color = Color(0, 0, 0, 0.8)
	add_child(root)
	_queue = root
	var ring := Control.new()
	ring.position = Vector2(960, 400)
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
	em.position = Vector2(865, 305)
	root.add_child(em)
	for r in [["LOOKING FOR A PARTNER", 44, Color.WHITE, 630], ["%s  ·  %s" % [str(Cutscene.campaign(_clan).get("title", "")).to_upper(), str(Cutscene.chapter(_clan, _n).get("title", "")).to_upper()], 24, col, 692],
			["0:00", 40, UI.GOLD, 738], ["Everyone online gets a pop-up to join you, whether or not they've got this far.", 18, UI.MUTED, 800]]:
		var l := UI.label(r[0], r[1], r[2], r[1] > 18)
		l.size = Vector2(1920, 50)
		l.position = Vector2(0, r[3])
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		root.add_child(l)
		if r[0] == "0:00":
			_queue_clock = l
	var stop := UI.button("STOP LOOKING", _stop_looking, Vector2(300, 64), UI.RED)
	stop.position = Vector2(810, 870)
	root.add_child(stop)
	UI.pop_open(em, root)


func _stop_looking() -> void:
	Net.send("coop:leave")
	_hide_queue()


func _hide_queue() -> void:
	_queue_sent = {}
	if _queue and is_instance_valid(_queue):
		UI.pop_close(_queue)
	_queue = null
