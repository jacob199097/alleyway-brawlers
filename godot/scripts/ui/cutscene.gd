extends Control
## Story Mode's cutscenes, told as comic pages: a list of lines from data/story.json drawn panel by panel over
## everything. Each line someone says is a panel of their card art (comic_panel.gd: inked, then coloured) and a balloon
## with a tail to their mouth (comic_balloon.gd); the narrator's go in yellow boxes; stage directions bring places
## (the painted city, data/comic.json), the lights going out, lettered sounds. A page fills, and turns.
## Some lines are questions ({"ask": ...}): a reply that only changes what's said next, which way the story goes ("go":
## the next mission) or how a campaign ends ("ending"). A click, tap, key or pad button moves it along (once to finish
## the lettering, again for the next); SKIP goes to the next question that matters, or the end.
##   var pick = await Cutscene.play(host, lines, {"clan": "pirates", "heading": "NIGHT 4 · DEAD WATER", "title": "The Easiest Prize"})
## pick: the mission (int) or ending (String) chosen, or null.
## Together (Story Mode's co-op, duel.gd _coop_comic) nobody is hurried: SKIP asks to skip, and it's over once both have
## (about.vote is told what you ask; partner() and over() are told what your partner and the server say).
## (No class_name: a patch can't add one. Use preload.)

signal finished

const Self := preload("res://scripts/ui/cutscene.gd")
const Panels := preload("res://scripts/ui/comic_panel.gd")
const Balloon := preload("res://scripts/ui/comic_balloon.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const LOUD := preload("res://fonts/Bangers-Regular.ttf")
const LETTERS := preload("res://fonts/ComicNeue-Bold.ttf")
const DATA := "res://data/story.json"
const COMIC := "res://data/comic.json"
const STAGE := "res://data/stage.json"
const CITY := "res://data/turf_city.json"
const FRAME := Vector2(1920, 1080)
const PAGE := Rect2(34, 28, 1852, 1024)
const GUTTER := 17.0
const INK := Color(0.03, 0.025, 0.05)
const DAY := Color("ece3cf")            # the paper
const NIGHT := Color("0b0a14")          # the paper with the city's lights out
const CARD_ART := Rect2(0.062, 0.127, 0.876, 0.432)   # the picture in a card, as parts of the card

static var _story := {}
static var _comic := {}
static var _sounds := {}
static var _spots := {}
static var paths := {}                  # clan -> the missions of the way you went this time round (learn)
static var done := {}                   # clan -> {mission number or ending, as text: true}: what you've finished before

var picked = null
var _lines: Array = []
var _clan := ""
var _foe := ""                          # the cover's
var _way: Array = []                    # the missions behind you
var _col := Color.WHITE
var _m := Vector2.ZERO                  # how far the screen reaches past the frame (a wide phone)
var _paper: ColorRect
var _book: Control                      # the page being read (and the one being turned)
var _page: Control
var _said_on: Control                   # what's lettered on it, over its panels
var _over: Control                      # lettering, questions
var _more: Label
var _go := false                        # moved along
var _done := false
var _skipping := false
var _dark := false
var _place := ""
var _inside := {}                       # place -> how many of its pictures have been used
var _seen := {}                         # who -> how often they've been drawn
var _pages := 0
var _ask_on := {}                       # the question being asked: {n, at, chosen, mark}
var _skip_btn: Button
var _skip_note: Label
var _to_fight := false                  # it opens a fight, which SKIP goes straight to
var _vote := Callable()                 # together: told whether you've asked to skip
var _asked := false                     # you have
var _with := ""                         # who's reading it with you
var _with_state := "read"               # and what they've said: read (still reading), skip, done


static func _json(path: String) -> Dictionary:
	var d = JSON.parse_string(FileAccess.get_file_as_string(path))
	return d if d is Dictionary else {}


static func story() -> Dictionary:
	if _story.is_empty():
		_story = _json(DATA)
	return _story


static func comic() -> Dictionary:
	if _comic.is_empty():
		_comic = _json(COMIC)
	return _comic


static func campaign(clan: String) -> Dictionary:
	for c in story().get("campaigns", []):
		if str(c.clan) == clan:
			return c
	return {}


## A mission by its number (from 1), or {}.
static func chapter(clan: String, n: int) -> Dictionary:
	var list: Array = campaign(clan).get("chapters", [])
	return list[n - 1] if n >= 1 and n <= list.size() else {}


## The clan's colour, light enough to read by.
## The card a campaign gives for finishing it (its "prize"), or "" (none, or it isn't in the game yet).
static func prize_of(clan: String) -> String:
	var id := str(campaign(clan).get("prize", ""))
	return "" if id == "" or CardDB.get_card(id).is_empty() else id


## The leader an ending of a clan's campaign wins (its "leaders"), or "" (none, or it isn't in the game yet).
static func leader_of(clan: String, ending: String) -> String:
	var id := str(campaign(clan).get("leaders", {}).get(ending, ""))
	return "" if id == "" or CardDB.get_card(id).is_empty() else id


## The ending that wins a leader: {campaign, ending (its id)}, or {}.
static func leader_from(id: String) -> Dictionary:
	for c in story().get("campaigns", []):
		for e in c.get("leaders", {}):
			if id != "" and str(c.leaders[e]) == id:
				return {"campaign": c, "ending": str(e)}
	return {}


## The campaign that's the only way to get a card (its prize, or the leader of one of its endings), or {}. (As shared/storyData.js.)
static func campaign_of(id: String) -> Dictionary:
	if id == "" or id in story().get("also_in_packs", []):
		return {}
	for c in story().get("campaigns", []):
		if str(c.get("prize", "")) == id:
			return c
	return leader_from(id).get("campaign", {})


static func color_of(clan: String) -> Color:
	var c: Color = CardDB.clan(clan).get("color", Color("b388ff"))
	return Color.from_hsv(c.h, minf(c.s, 0.75), maxf(c.v, 0.95)) if c.get_luminance() < 0.3 else c


static func card_of(key: String) -> String:
	return str((story().get("cast", {}).get(key, ["", ""]) as Array)[0])


## What the server says of your campaigns (GET /api/story).
static func learn(campaigns: Array) -> void:
	for c in campaigns:
		var been := {}
		for ch in c.get("chapters", []):
			if int(ch.get("clears", 0)) > 0:
				been[str(int(ch.chapter))] = true
		for e in c.get("endings", []):
			if e.get("seen", false):
				been[str(e.id)] = true
		done[str(c.clan)] = been
		paths[str(c.clan)] = c.run.get("path", []) if c.get("run") is Dictionary else []


## Tell the server what was chosen at the end of a mission (the next one, or an ending) → its answer: {run, percent,
## full, seen, achievements}, or {} if it couldn't be told (the story's map offers both roads again).
static func choose(clan: String, n: int, pick) -> Dictionary:
	var r: Dictionary = await Api.request("POST", "/api/story/choice", {"clan": clan, "chapter": n, "pick": pick})
	if not r.ok or not r.data is Dictionary:
		return {}
	if r.data.get("run") is Dictionary:
		paths[clan] = r.data.run.get("path", [])
	if pick is String:
		(done.get_or_add(clan, {}) as Dictionary)[pick] = true
	return r.data


## The missions behind you on the way to mission n.
static func way_to(clan: String, n: int) -> Array:
	var path: Array = paths.get(clan, [])
	var from: Array = chapter(clan, n).get("from", [])
	for i in range(path.size() - 1, -1, -1):
		if from.any(func(p): return int(p) == int(path[i])):
			return path.slice(0, i + 1) + [n]
	return [n]


## Play lines over host and wait for the end. about: clan (whose campaign), heading and title (a cover at the start),
## foe (who's on the cover), place (the arena it opens in, if the lines don't say), fight (it opens one: SKIP says so),
## vote and partner (read together: a Callable told true / false as you ask to skip, and your partner's name), asked
## (you want it skipped before it's begun).
static func play(host: Node, lines: Array, about := {}):
	if lines.is_empty() or DisplayServer.get_name() == "headless" and not about.get("test", false):
		return null
	var c := Self.new()
	var first := str(lines[0])
	if about.get("place", "") != "" and not (first.begins_with("@bg") or first.begins_with("@city")):
		lines = ["@bg " + str(about.place)] + lines
	c._lines = lines
	c._clan = str(about.get("clan", ""))
	c._foe = str(about.get("foe", ""))
	c._dark = about.get("dark", false)
	c._way = about.get("way", [])
	c._to_fight = about.get("fight", false)
	c._vote = about.get("vote", Callable())
	c._with = str(about.get("partner", ""))
	c._asked = about.get("asked", false)
	c._with_state = str(about.get("partner_state", "read"))
	var layer := CanvasLayer.new()
	layer.layer = 60
	host.add_child(layer)
	layer.add_child(c)
	c._run(str(about.get("heading", "")), str(about.get("title", "")))
	await c.finished
	var pick = c.picked if is_instance_valid(c) else null
	if is_instance_valid(layer):
		layer.queue_free()
	return pick


## A mission's cutscene: before its fight or after it. What was decided in it comes back (see play). more: the rest of
## play's about.
static func play_chapter(host: Node, clan: String, n: int, part: String, more := {}):
	var ch := chapter(clan, n)
	var c := campaign(clan)
	if not ch.get(part) is Array:
		return null
	return await play(host, ch[part], {"clan": clan, "way": way_to(clan, n), "place": str(ch.get("arena", "")), "title": str(ch.get("title", "")) if part == "before" else "",
		"foe": card_of(str(ch.get("foe", {}).get("who", ""))), "dark": int(c.get("night", 1)) > 1 or n > 1 or part == "after",
		"heading": "NIGHT %d  ·  %s" % [int(c.get("night", 1)), str(c.get("title", "")).to_upper()]}.merged(more))


func _init() -> void:
	size = FRAME
	add_to_group("cutscene")   # (ui/chat_dock.gd keeps out of the way)
	mouse_filter = Control.MOUSE_FILTER_STOP
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func _ready() -> void:
	theme = UI.theme()
	_col = color_of(_clan)
	_m = Game.wide.margin if Game.wide else Vector2.ZERO
	position = Vector2.ZERO
	_paper = ColorRect.new()
	_paper.color = NIGHT if _dark else DAY
	_paper.position = -_m
	_paper.size = FRAME + _m * 2.0
	_paper.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_paper)
	_book = _layer()
	_over = _layer()
	_over.z_index = 3                   # (over what's lettered on a page)
	_more = Label.new()
	_more.text = "▼"
	_more.add_theme_font_size_override("font_size", 30)
	_more.add_theme_color_override("font_color", UI.GOLD)
	_more.add_theme_color_override("font_outline_color", INK)
	_more.add_theme_constant_override("outline_size", 12)
	_more.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_more.visible = false
	add_child(_more)
	var wide := 330.0 if _to_fight else 150.0
	_skip_btn = UI.button("SKIP  ▶▶", _skip, Vector2(wide, 46), Color(1, 1, 1, 0.55))
	_skip_btn.focus_mode = Control.FOCUS_NONE
	_skip_btn.position = Vector2(1910 - wide, 1026) + Vector2(0, _m.y)
	_skip_btn.modulate.a = 0.9
	_skip_btn.z_index = 4
	add_child(_skip_btn)
	_skip_note = Label.new()            # (what your partner wants, beside it)
	_skip_note.add_theme_font_override("font", LOUD)
	_skip_note.add_theme_font_size_override("font_size", 27)
	_skip_note.add_theme_color_override("font_color", INK)
	var slip := StyleBoxFlat.new()
	slip.bg_color = UI.GOLD
	slip.border_color = INK
	slip.set_border_width_all(3)
	slip.skew = Vector2(0.16, 0)
	slip.content_margin_left = 16
	slip.content_margin_right = 16
	slip.anti_aliasing = true
	_skip_note.add_theme_stylebox_override("normal", slip)
	_skip_note.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_skip_note.z_index = 4
	_skip_note.visible = false
	add_child(_skip_note)
	_paint_skip()
	Net.clear_skip()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.3)


func _layer() -> Control:
	var c := Control.new()
	c.size = FRAME
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(c)
	return c


func _process(_d: float) -> void:
	if _more.visible:
		_more.scale = Vector2.ONE * (1.0 + 0.12 * sin(Time.get_ticks_msec() / 130.0))


func _gui_input(e: InputEvent) -> void:
	if (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or (e is InputEventScreenTouch and e.pressed):
		_go = true
		accept_event()


func _input(e: InputEvent) -> void:
	if _done or not e.is_pressed() or e.is_echo():
		return
	if e is InputEventKey:
		if e.keycode == KEY_ESCAPE:
			_skip()
		elif not _ask_on.is_empty() and (e.keycode in [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN]):
			_ask_move(-1 if e.keycode in [KEY_LEFT, KEY_UP] else 1)
		elif not _ask_on.is_empty() and e.keycode >= KEY_1 and e.keycode < KEY_1 + int(_ask_on.n):
			_ask_on.chosen = e.keycode - KEY_1
		elif e.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER, KEY_RIGHT]:
			_press()
		get_viewport().set_input_as_handled()   # (nothing under the cutscene hears the keyboard)
	elif e is InputEventJoypadButton:
		if e.button_index in [JOY_BUTTON_B, JOY_BUTTON_START]:
			_skip()
		elif e.button_index in [JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_DPAD_DOWN] and not _ask_on.is_empty():
			_ask_move(-1 if e.button_index in [JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_UP] else 1)
		elif e.button_index == JOY_BUTTON_A:
			_press()
		get_viewport().set_input_as_handled()


func _press() -> void:
	if not _ask_on.is_empty() and int(_ask_on.at) >= 0:
		_ask_on.chosen = _ask_on.at
	else:
		_go = true


## What SKIP says: straight to the fight, or, together, who has asked for it.
func _paint_skip() -> void:
	if _skip_btn == null:
		return
	var alone := not _vote.is_valid() or _with_state == "done"   # (a partner who's read it isn't waiting for more)
	_skip_btn.text = "SKIP  ▶▶" if not _to_fight else "KEEP READING" if _asked and not alone else "SKIP TO THE FIGHT  ▶▶"
	var who := _with.to_upper() if _with != "" else "YOUR PARTNER"
	var note := ""
	if _vote.is_valid():
		if _asked and not alone:
			note = "SKIP 1/2  ·  WAITING FOR %s" % who
		elif _with_state == "skip":
			note = "%s WANTS TO SKIP  ·  1/2" % who
		elif _with_state == "done":
			note = "%s IS READY" % who
	var fresh := note != "" and note != _skip_note.text
	_skip_note.text = note
	_skip_note.visible = note != ""
	if note == "":
		return
	_skip_note.reset_size()
	var sz := _skip_note.get_combined_minimum_size()
	_skip_note.position = Vector2(_skip_btn.position.x - sz.x - 14.0, _skip_btn.position.y + (46.0 - sz.y) / 2.0)
	if fresh:
		_skip_note.pivot_offset = sz * Vector2(1.0, 0.5)
		_skip_note.scale = Vector2.ONE * 1.25
		_skip_note.create_tween().tween_property(_skip_note, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## Together: what your partner has said of it (read, skip or done).
func partner(state: String) -> void:
	if state == _with_state or _done:
		return
	_with_state = state
	if state == "skip":
		Sfx.play("turn_theirs", 1.2, -6.0)
	_paint_skip()


## Together: you've both had enough of it.
func over() -> void:
	_end()


## To the next question that changes the story, or the end. Together: asks for that (and again: takes it back).
func _skip() -> void:
	if _vote.is_valid():
		_asked = not _asked
		_paint_skip()
		_vote.call(_asked)
		return
	if not _ask_on.is_empty() and _ask_on.matters:
		return   # (this is it)
	_skipping = true
	_go = true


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
	if title != "":
		await _cover(heading, title)
	await _play(_lines)
	_end()


## Lines, up to each question and on from its answer.
func _play(all: Array) -> void:
	var lines := _settle(all)
	var i := 0
	while i < lines.size() and not _done:
		var j := i
		while j < lines.size() and not lines[j] is Dictionary:
			j += 1
		if j > i:
			await _tell(_beats(lines.slice(i, j)))
		if j < lines.size() and not _done:
			var pick: Dictionary = await _ask(lines[j])
			if pick.has("go"):
				picked = int(pick.go)
			elif pick.has("ending"):
				picked = str(pick.ending)
			var more: Array = pick.get("lines", [])
			if not pick.is_empty() and not pick.has("go") and not pick.has("ending"):   # (said aloud, by whose story it is)
				more = ["%s: %s" % [str(campaign(_clan).get("lead", "")), str(pick.text)]] + more
			if not more.is_empty():
				await _play(more)
		i = j + 1


## {"if": a mission, "then": lines, "else": lines}: what's said if you came that way.
func _settle(all: Array) -> Array:
	var out: Array = []
	for l in all:
		if l is Dictionary and l.has("if"):
			var yes := _way.any(func(n): return int(n) == int(l["if"]))
			out.append_array(_settle(l.get("then", []) if yes else l.get("else", [])))
		else:
			out.append(l)
	return out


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


# ── From lines to panels ─────────────────────────────────────────────────────

## Each panel's worth: {kind: person | place | city | pic | show | title, who / place / clan / card / words, items: [what
## happens in it: ["say", words], ["tell", words], ["do", what, with]]}.
func _beats(lines: Array) -> Array:
	var out: Array = []
	var now := {}
	for raw in lines:
		var line := str(raw)
		if line.begins_with("@"):
			var what := line.substr(1).get_slice(" ", 0)
			var arg := line.substr(line.find(" ") + 1) if " " in line else ""
			match what:
				"bg", "cut":
					now = {"kind": "place", "place": arg, "new": what == "bg", "items": []}
				"city":
					now = {"kind": "city", "clan": arg, "new": false, "items": []}
				"pic":
					now = {"kind": "pic", "card": arg, "items": []}
				"show":
					now = {"kind": "show", "who": arg, "page": true, "items": []}
				"title", "ending":
					if what == "ending":
						arg = str(campaign(_clan).get("endings", {}).get(str(picked), campaign(_clan).get("title", "")))
					if now.get("kind", "") == "city" and now.items.is_empty():   # (the title's page shows it)
						out.pop_back()
					now = {"kind": "title", "words": arg, "page": true, "items": []}
				_:
					if now.is_empty() or now.get("page", false):
						now = {"kind": "city", "clan": "all", "items": []}
						out.append(now)
					now.items.append(["do", what, arg])
					continue
			out.append(now)
			continue
		var tell := line.begins_with("> ")
		var key := "" if tell else line.get_slice(":", 0)
		var words := line.substr(2) if tell else line.substr(line.find(":") + 2)
		var said := 0
		var many := 0
		for it in now.get("items", []):
			if it[0] != "do":
				said += str(it[1]).length()
				many += 1
		var room := false
		if tell:
			room = not now.is_empty() and not now.get("page", false) and (many == 0 or many == 1 and said + words.length() < 200)
		else:
			room = str(now.get("who", "")) == key and not now.get("page", false) and many == 1 and said + words.length() < 170
		if not room:
			now = {"kind": "person", "who": key, "items": []} if not tell else {"kind": "place", "place": "", "new": false, "items": []}
			out.append(now)
		now.items.append(["tell" if tell else "say", words])
	return out


func _said(b: Dictionary) -> int:
	var n := 0
	for it in b.items:
		if it[0] != "do":
			n += str(it[1]).length()
	return n


## The panels shared out over pages: a page to themselves for the big ones, a fresh page for a fresh place, and no
## page left with a single panel if it can be helped.
func _share(beats: Array) -> Array:
	var runs: Array = [[]]
	for b in beats:
		if b.get("page", false):
			runs.append([b])
			runs.append([])
			continue
		if b.get("new", false) and runs[-1].size() >= 2:
			runs.append([])
		runs[-1].append(b)
	var out: Array = []
	for r in runs:
		if r.is_empty():
			continue
		var pages := ceili(r.size() / 4.0)
		if r.size() == 5 and r.filter(func(b): return _said(b) < 95).size() >= 3:
			pages = 1
		var at := 0
		for p in pages:
			var n := roundi(float(r.size() - at) / (pages - p))
			out.append(r.slice(at, at + n))
			at += n
	return out


## The panels' shapes for a page of beats: rows (or columns) of them, their edges a little off true.
func _layout(page: Array) -> Array:
	var n := page.size()
	var odd := _pages % 2 == 1
	var place_first: bool = page[0].kind in ["place", "city", "pic"] and _said(page[0]) < 170
	var short := func(i: int) -> bool: return _said(page[i]) < 95
	var rows: Array
	var turn := false
	match n:
		1: rows = [[0]]
		2:
			rows = [[0], [1]] if place_first else [[0, 1]]
		3:
			if place_first:
				rows = [[0], [1, 2]]
			else:
				turn = odd                 # (one tall, two beside it)
				rows = [[0], [1, 2]] if odd else [[0, 1], [2]]
		4:
			rows = [[0], [1, 2, 3]] if place_first and short.call(1) and short.call(2) and short.call(3) else [[0, 1], [2, 3]]
		_:
			rows = [[0, 1], [2, 3, 4]] if short.call(2) and short.call(3) and short.call(4) else [[0, 1, 2], [3, 4]]
	var area := Rect2(PAGE.position.y, PAGE.position.x, PAGE.size.y, PAGE.size.x) if turn else PAGE
	var shares: Array = []
	for r in rows:
		shares.append(0.86 if r.size() == 1 and rows.size() > 1 and place_first else 1.0)
	var polys := {}
	var sum := 0.0
	for s in shares:
		sum += s
	var y := area.position.y
	var lean := 0.0
	for k in rows.size():
		var h: float = area.size.y * shares[k] / sum
		var next := 0.0 if k == rows.size() - 1 else (18.0 if (_pages + k) % 2 == 0 else -18.0)
		var weights: Array = []
		var all := 0.0
		for i in rows[k]:
			var w := 1.0 + clampf(_said(page[i]) / 260.0, 0.0, 0.5)
			weights.append(w)
			all += w
		var x := area.position.x
		var slant := 0.0
		for c in rows[k].size():
			var w: float = area.size.x * weights[c] / all
			var last: bool = c == rows[k].size() - 1
			var s := 0.0 if last else (34.0 if (c + k + _pages) % 2 == 0 else -34.0)
			var g := GUTTER / 2.0
			var lx := 0.0 if c == 0 else g
			var rx := 0.0 if last else g
			var ty := 0.0 if k == 0 else g
			var by := 0.0 if k == rows.size() - 1 else g
			var mid := area.get_center().x
			var pts := PackedVector2Array()
			for q in [[x + lx + slant, y + ty, lean], [x + w - rx + s, y + ty, lean], [x + w - rx - s, y + h - by, next], [x + lx - slant, y + h - by, next]]:
				pts.append(Vector2(q[0], q[1] + q[2] * (q[0] - mid) / (area.size.x * 0.5)))
			if turn:
				for i in pts.size():
					pts[i] = Vector2(pts[i].y, pts[i].x)
			polys[rows[k][c]] = pts
			x += w
			slant = s
		y += h
		lean = next
	var out: Array = []
	for i in n:
		out.append(polys[i])
	return out


# ── Pictures ─────────────────────────────────────────────────────────────────

func _card_picture(card: String) -> Dictionary:
	var tex := CardDB.art(card)
	if tex == null:
		return {}
	var s := tex.get_size()
	return {"tex": tex, "window": Rect2(CARD_ART.position * s, CARD_ART.size * s), "face": comic().get("faces", {}).get(card, [])}


## Someone, in the next of their poses (shouting: the last, their wildest).
func _portrait(key: String, loud := false) -> Dictionary:
	var arts: Array = [card_of(key)] + (comic().get("poses", {}).get(key, []) as Array)
	var n := int(_seen.get(key, 0))
	_seen[key] = n + 1
	return _card_picture(str(arts[-1] if loud and arts.size() > 1 and n > 0 else arts[n % arts.size()]))


## The part of the painted city round an arena (all: the whole of it).
func _aerial(arena: String) -> Dictionary:
	if _spots.is_empty():
		_spots = _json(CITY)
	var tex := UI.tex(str(_spots.get("image", "turf_city.jpg")))
	if tex == null:
		return {}
	var full := tex.get_size()
	var spot: Array = _spots.get("anchors", {}).get(arena, [])
	if spot.is_empty():
		return {"tex": tex, "window": Rect2(Vector2.ZERO, full)}
	var k := full.x / UI.BACKDROP_W
	var size := Vector2(560, 330) * k * (float(spot[2]) if spot.size() > 2 else 1.0)
	var at := Vector2(spot[0], spot[1]) * k - size * Vector2(0.5, 0.55)
	return {"tex": tex, "window": Rect2(at.clamp(Vector2.ZERO, full - size), size)}


## A place: from above in the painted city first, then what's in it.
func _view(place: String, inside: bool) -> Dictionary:
	var pics: Array = comic().get("places", {}).get(place, [])
	var n := int(_inside.get(place, 0))
	var spot := _aerial(place) if (_json(CITY) if _spots.is_empty() else _spots).get("anchors", {}).has(place) else {}
	if not pics.is_empty() and (inside or n > 0 or spot.is_empty()):
		var p := str(pics[(n if inside or spot.is_empty() else n - 1) % pics.size()])
		_inside[place] = n + 1
		if p.begins_with("card_"):
			return _card_picture(p)
		var tex := UI.tex(p)
		if tex:
			return {"tex": tex, "window": Rect2(Vector2.ZERO, tex.get_size())}
	_inside[place] = n + 1
	return spot if not spot.is_empty() else _aerial("")


func _picture_of(b: Dictionary) -> Dictionary:
	match str(b.kind):
		"person":
			return _portrait(str(b.who), _loud(str(b.items[0][1])) if not b.items.is_empty() else false)
		"pic":
			return _card_picture(str(b.card))
		"city":
			return _aerial(str(comic().get("homes", {}).get(str(b.clan), "")))
		_:
			var where := str(b.place) if str(b.place) != "" else _place
			return _view(where, not b.get("new", false))


func _place_name(id: String) -> String:
	var own := str(comic().get("names", {}).get(id, ""))
	return own if own != "" else str(ArenaRoulette.find(id).get("name", ""))


static func _loud(words: String) -> bool:
	return words.ends_with("!") and words.length() < 90 or words == words.to_upper() and words.length() > 3


# ── The pages ────────────────────────────────────────────────────────────────

func _tell(beats: Array) -> void:
	for page in _share(beats):
		if _done:
			return
		if _skipping:
			_pass_over(page)
			continue
		await _turn()
		if page[0].get("page", false):
			if page[0].kind == "show":
				await _show(page[0])
			else:
				await _last_title(str(page[0].words))
			continue
		var shapes := _layout(page)
		for i in page.size():
			if _done or _skipping:
				_pass_over(page.slice(i))
				break
			await _beat(page[i], shapes[i])


## Skipped: only what stays true afterwards.
func _pass_over(beats: Array) -> void:
	for b in beats:
		if str(b.get("place", "")) != "":
			_place = str(b.place)
		for it in b.items:
			if it[0] == "do" and it[1] in ["dark", "lights"]:
				_dark = it[1] == "dark"
				_paper.color = NIGHT if _dark else DAY


## A fresh page: the old one slides off to the left.
func _turn() -> void:
	var old := _page
	_page = Control.new()
	_page.size = FRAME
	_page.pivot_offset = FRAME / 2.0
	_page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_page.set_meta("taken", [])
	_book.add_child(_page)
	_said_on = Control.new()
	_said_on.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_said_on.z_index = 1
	_page.add_child(_said_on)
	_pages += 1
	if old and is_instance_valid(old):
		Sfx.play("whoosh", 1.25, -11.0)
		var t := old.create_tween().set_parallel()
		t.tween_property(old, "position", Vector2(-FRAME.x - _m.x * 2.0 - 60.0, 26), 0.42).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		t.tween_property(old, "rotation", -0.045, 0.42).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		t.chain().tween_callback(old.queue_free)
		await get_tree().create_timer(0.36).timeout


func _beat(b: Dictionary, shape: PackedVector2Array) -> void:
	var who := str(b.get("who", ""))
	var clan := str(CardDB.get_card(card_of(who)).get("clan", "")) if who != "" else ""
	var ours := clan == _clan
	var loud: bool = who != "" and not b.items.is_empty() and _loud(str(b.items[0][1]))
	var wide := (shape[1].x - shape[0].x) / maxf(1.0, shape[3].y - shape[0].y)
	var near: float = 0.0 if who == "" else 0.85 if loud else [0.35, 0.7, 0.15, 0.55][(int(_seen.get(who, 0)) + _pages) % 4]
	var p: Node2D = Panels.make(shape, _picture_of(b), (0.27 if ours else 0.73) if who != "" and wide > 1.0 else 0.5, near)
	_page.add_child(p)
	b.panel = p
	p.enter(false, _dim(b))
	if _dark:
		p.border(Color("d9d2e6"), 0.0)
	Sfx.play("hover", 0.7, -9.0)
	for q in _page.get_children():
		if q != p and q.has_method("rush"):
			q.create_tween().tween_property(q, "modulate", Color(0.84, 0.84, 0.88), 0.3)
	if loud:
		p.rush()
		_shake(5.0)
	if b.kind == "place" and str(b.place) != "":
		_place = str(b.place)
		Game.sound.ambience(_sound_of(_place))
		if b.new and _place_name(_place) != "":
			_letter_place(p, _place_name(_place))
	_go = false
	await _wait(0.45)
	var words := 0
	for it in b.items:
		if _done or _skipping:
			return
		if it[0] == "do":
			await _direct(str(it[1]), str(it[2]), b)
		else:
			words += 1
			await _words(p, who if it[0] == "say" else "", str(it[1]), clan)
	if words == 0:
		_go = false
		await _wait(1.5)


func _dim(b: Dictionary) -> float:
	if not _dark:
		return 0.0
	return {"city": 0.85, "place": 0.62}.get(str(b.kind), 0.0)


func _sound_of(place: String) -> String:
	if _sounds.is_empty():
		_sounds = _json(STAGE).get("places", {"": {}})
	return str(_sounds.get(place, {}).get("sound", ""))


## Where it is, on a slip in the panel's corner.
func _letter_place(p: Node2D, words: String) -> void:
	var l := Label.new()
	l.text = "  %s  " % words.to_upper()
	l.add_theme_font_override("font", LOUD)
	l.add_theme_font_size_override("font_size", 34)
	l.add_theme_color_override("font_color", Color("fff6dc"))
	var s := StyleBoxFlat.new()
	s.bg_color = INK
	s.skew = Vector2(0.18, 0)
	s.set_content_margin_all(5)
	l.add_theme_stylebox_override("normal", s)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.position = Vector2(p.box.end.x - LOUD.get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 34).x - 44.0, p.box.end.y - 78.0)
	l.modulate.a = 0.0
	_said_on.add_child(l)
	(_page.get_meta("taken") as Array).append(Rect2(l.position, Vector2(p.box.end.x - l.position.x, 60)))
	l.create_tween().tween_property(l, "modulate:a", 1.0, 0.3).set_delay(0.4)


# ── Words ────────────────────────────────────────────────────────────────────

## A balloon (or, from nobody, a caption) in a panel: lettered, then waiting to be read.
func _words(p: Node2D, who: String, words: String, clan: String) -> void:
	var voice := str(comic().get("voices", {}).get(who, ""))
	var kind := "tell" if who == "" else voice if voice != "" else "shout" if _loud(words) else "say"
	var rect := _room(p, words, kind)
	var mouth := Vector2.INF
	if who != "" and p.face.size != Vector2.ZERO:
		mouth = p.face.position + p.face.size * Vector2(0.5, 0.74)
	var name := str((story().get("cast", {}).get(who, ["", ""]) as Array)[1]) if who != "" else ""
	var b: Control = Balloon.make(words, kind, name, color_of(clan), rect, mouth)
	_said_on.add_child(b)
	(_page.get_meta("taken") as Array).append(rect)
	b.pop()
	Sfx.play("hover", 0.8 + 0.5 * (absi(hash(who)) % 100) / 100.0, -8.0)
	_go = false
	var t := 0.0
	var beat := 0
	while not _done and is_inside_tree():
		if _go or b.letter(t):
			break
		await get_tree().process_frame
		t += get_process_delta_time()
		if who != "" and int(t * 14.0) != beat:   # (a soft tick as they talk, each at their own pitch)
			beat = int(t * 14.0)
			Sfx.play("hover", 0.8 + 0.5 * (absi(hash(who)) % 100) / 100.0, -18.0)
	b.letter(1000.0)
	if _done or _skipping:
		return
	_more.position = rect.end - Vector2(30, 22)
	_more.pivot_offset = Vector2(15, 20)
	_more.visible = true
	_go = false
	while not _go and not _done and is_inside_tree():
		await get_tree().process_frame
	_more.visible = false
	_go = false


## The best place in a panel for these words: off the speaker's face and everything lettered so far, high before low.
func _room(p: Node2D, words: String, kind: String) -> Rect2:
	var taken: Array = _page.get_meta("taken")
	var inside: Rect2 = p.box.grow(10.0 if kind != "tell" else -16.0)
	inside = inside.intersection(Rect2(Vector2(12, 14), FRAME - Vector2(24, 30)))
	var pad := Balloon.padding(kind) * 2.0
	var best := Rect2()
	var least := INF
	for w in ([240.0, 310.0, 390.0, 480.0, 580.0] if kind != "tell" else [330.0, 460.0, 620.0, 800.0]):
		var s := Balloon.measure(words, minf(w, inside.size.x - pad.x), kind)
		var shape_cost := absf(log(s.x / s.y / 1.9)) * 9000.0
		for ix in 5:
			for iy in 5:
				var at := inside.position + (inside.size - s).max(Vector2.ZERO) * Vector2(ix / 4.0, iy / 4.0)
				var r := Rect2(at, s)
				var cost := shape_cost + iy * 2600.0 + (900.0 if ix in [1, 2, 3] else 0.0)
				if p.face.size != Vector2.ZERO:
					cost += r.intersection(p.face.grow(14.0)).get_area() * 9.0
					cost += r.get_center().distance_to(p.face.get_center()) * 6.0
				for q in taken:
					cost += r.intersection((q as Rect2).grow(10.0)).get_area() * 30.0
				cost += maxf(0.0, s.y - inside.size.y) * 4000.0
				if cost < least:
					least = cost
					best = r
	return best


## A sound, lettered large across a panel.
func _boom(what: String, about: Rect2, colour := UI.GOLD) -> void:
	var words := str(comic().get("sfx", {}).get(what, ""))
	if words == "":
		return
	var l := Label.new()
	l.text = words
	l.add_theme_font_override("font", LOUD)
	var tall := clampi(int(about.size.x / words.length() * 1.7), 70, 210)
	l.add_theme_font_size_override("font_size", tall)
	l.add_theme_color_override("font_color", colour)
	l.add_theme_color_override("font_outline_color", INK)
	l.add_theme_constant_override("outline_size", int(tall * 0.24))
	l.add_theme_color_override("font_shadow_color", Color("c4122f"))
	l.add_theme_constant_override("shadow_offset_x", int(tall * 0.05))
	l.add_theme_constant_override("shadow_offset_y", int(tall * 0.07))
	l.add_theme_constant_override("shadow_outline_size", int(tall * 0.24))
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var s := LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall)
	l.size = s
	l.pivot_offset = s / 2.0
	l.position = about.get_center() - s / 2.0
	l.rotation = -0.11
	_said_on.add_child(l)
	l.scale = Vector2.ONE * 2.2
	l.modulate.a = 0.0
	var t := l.create_tween().set_parallel()
	t.tween_property(l, "modulate:a", 1.0, 0.07)
	t.tween_property(l, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


# ── Stage directions ─────────────────────────────────────────────────────────

func _direct(what: String, arg: String, b: Dictionary) -> void:
	var p: Node2D = b.panel
	var free: Rect2 = p.box
	for q in _page.get_meta("taken"):   # (under whatever's lettered at the top)
		var r: Rect2 = q
		if p.box.intersects(r) and r.position.y < p.box.get_center().y and r.end.y > free.position.y:
			free = Rect2(p.box.position.x, r.end.y, p.box.size.x, maxf(120.0, p.box.end.y - r.end.y))
	match what:
		"dark":
			_dark = true
			_boom("dark", free, Color("cfd6ff"))
			Sfx.play("neon_buzz", 0.6)
			Sfx.play("boom", 0.5, -4.0)
			_shake(9.0)
			_paper.create_tween().tween_property(_paper, "color", NIGHT, 0.5)
			for q in _page.get_children():
				if q.has_method("set_dark"):
					q.set_dark(1.0, 0.35)
					q.border(Color("d9d2e6"))
			await _wait(1.3)
		"lights":
			_dark = false
			_boom("lights", free, UI.GOLD)
			Sfx.play("riser", 1.0)
			_paper.create_tween().tween_property(_paper, "color", DAY, 0.9)
			for q in _page.get_children():
				if q.has_method("light_up"):
					q.light_up()
					q.border(INK)
			_flash()
			await _wait(1.8)
		"light":              # (one district's power back, the rest still dark)
			p.light_up()
			_boom("light", free, color_of(arg))
			_shake(6.0)
			Sfx.play("neon_buzz", 1.1)
			Sfx.play("boom", 0.9, -5.0)
			await _wait(1.0)
		"shake":
			_boom("shake", free)
			_shake(20.0)
			Sfx.play("boom", 0.7)
			await _wait(0.8)
		"flash":
			_boom("flash", free, Color("ff8a2a"))
			_flash()
			await _wait(0.5)
		"sfx":
			_boom(arg, free, Color("9fe8ff"))
			Sfx.play(arg)
			await _wait(0.5)
		"music":
			_music(arg)
	_go = false


## Lettering straight onto the picture, outlined twice.
func _big(words: String, tall: int, colour: Color, under: Color) -> Label:
	var l := Label.new()
	l.text = words
	l.add_theme_font_override("font", LOUD)
	l.add_theme_font_size_override("font_size", tall)
	l.add_theme_color_override("font_color", colour)
	l.add_theme_color_override("font_outline_color", INK)
	l.add_theme_constant_override("outline_size", int(tall * 0.2))
	l.add_theme_color_override("font_shadow_color", under)
	l.add_theme_constant_override("shadow_offset_x", int(tall * 0.045))
	l.add_theme_constant_override("shadow_offset_y", int(tall * 0.06))
	l.add_theme_constant_override("shadow_outline_size", int(tall * 0.2))
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var s := LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall)
	l.size = s
	l.pivot_offset = s / 2.0
	return l


func _fit(words: String, tall: int, wide: float) -> int:
	return mini(tall, int(tall * wide / maxf(1.0, LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall).x)))


func _whole() -> PackedVector2Array:
	return PackedVector2Array([PAGE.position, Vector2(PAGE.end.x, PAGE.position.y), PAGE.end, Vector2(PAGE.position.x, PAGE.end.y)])


## Someone's entrance: a page to themselves, their name slamming in across it.
func _show(b: Dictionary) -> void:
	var key := str(b.who)
	var cast: Array = story().get("cast", {}).get(key, ["", ""])
	var col := color_of(str(CardDB.get_card(str(cast[0])).get("clan", "")))
	var p: Node2D = Panels.make(_whole(), _portrait(key), 0.5, 0.0)
	_page.add_child(p)
	p.enter()
	if _dark:
		p.border(Color("d9d2e6"), 0.0)
	Sfx.play("riser", 0.8, -4.0)
	_go = false
	await _wait(0.8)
	var words := str(cast[1]).to_upper()
	var l := _big(words, _fit(words, 230, 1500), Color.WHITE, col)
	l.position = Vector2(960, 880) - l.size / 2.0
	l.rotation = -0.04
	_page.add_child(l)
	l.scale = Vector2.ONE * 1.9
	l.create_tween().tween_property(l, "scale", Vector2.ONE, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.play("slam", 0.7)
	p.rush(0.8)
	_shake(18.0)
	_go = false
	await _wait(2.6)
	_go = false


## The first page of a mission: the comic's cover.
func _cover(heading: String, title: String) -> void:
	await _turn()
	var pic := _card_picture(_foe)
	if pic.is_empty():
		pic = _aerial("")
	var p: Node2D = Panels.make(_whole(), pic, 0.72, 0.6)
	_page.add_child(p)
	p.enter()
	if _dark:
		p.border(Color("d9d2e6"), 0.0)
	var name := str(story().get("title", "")).to_upper()
	var top := Control.new()           # (its last word large, whatever's before it over that)
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var main := _big(name.get_slice(" ", name.get_slice_count(" ") - 1), 210, _col.lightened(0.15), Color.WHITE)
	var lead := _big(name.trim_suffix(main.text).strip_edges(), 92, Color.WHITE, Color(INK, 0.0))
	lead.position = Vector2(14, 0)
	main.position = Vector2(0, 62)
	top.add_child(main)
	top.add_child(lead)
	top.position = Vector2(84, 40)
	_page.add_child(top)
	# The clan's emblem and which night it is, straight on the picture: inked round the edge, with a drop of shadow
	var box := Control.new()
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.position = Vector2(100, 366)
	box.size = Vector2(190, 260)
	box.pivot_offset = box.size / 2.0
	_page.add_child(box)
	for look in [[Vector2(9, 11), 190.0, Color(INK, 0.55)], [Vector2.ZERO, 194.0, INK], [Vector2.ZERO, 178.0, Color.WHITE]]:
		var em := UI.texture_rect(UI.clan_emblem(_clan), Vector2(look[1], look[1]))
		em.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		em.position = Vector2(95, 97) - Vector2(look[1], look[1]) / 2.0 + look[0]
		em.modulate = look[2]
		box.add_child(em)
	var night := _big(heading.get_slice("  ·  ", 0), 58, Color.WHITE, Color(INK, 0.0))
	night.position = Vector2(95 - night.size.x / 2.0, 186)
	box.add_child(night)
	# The story's name on a banner
	var words := title.to_upper()
	var tall := _fit(words, 120, 1240)
	var band := Panel.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color("ffd94a")
	s.border_color = INK
	s.set_border_width_all(7)
	s.skew = Vector2(0.12, 0)
	band.add_theme_stylebox_override("panel", s)
	band.size = Vector2(LOUD.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall).x + 110.0, tall * 1.28)
	band.position = Vector2(100, 960 - band.size.y)
	band.pivot_offset = Vector2(0, band.size.y)
	band.rotation = -0.03
	band.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_page.add_child(band)
	var t := Label.new()
	t.text = words
	t.add_theme_font_override("font", LOUD)
	t.add_theme_font_size_override("font_size", tall)
	t.add_theme_color_override("font_color", INK)
	t.size = band.size
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	band.add_child(t)
	var sub := _big(heading.get_slice("  ·  ", 1), 52, Color.WHITE, Color(INK, 0.0))
	sub.position = Vector2(130, 968)
	_page.add_child(sub)
	Sfx.play("riser", 0.6, -8.0)
	for n in [top, box, band, sub]:
		n.modulate.a = 0.0
	var tw := create_tween()
	for n in [top, box, band, sub]:
		tw.tween_callback(func():
			Sfx.play("hover", 0.6, -4.0)
			n.modulate.a = 1.0
			n.scale = Vector2.ONE * 1.25
			n.create_tween().tween_property(n, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
		tw.tween_interval(0.22)
	_go = false
	await _wait(3.6)
	tw.kill()
	_go = false


## The campaign's name (or its ending's) over the whole city, as its last page.
func _last_title(words: String) -> void:
	var p: Node2D = Panels.make(_whole(), _aerial("") if not _dark else _aerial(str(comic().get("homes", {}).get(_clan, ""))), 0.5, 0.0)
	_page.add_child(p)
	p.enter(true, 0.75 if _dark else 0.0)
	if _dark:
		p.border(Color("d9d2e6"), 0.0)
	var l := _big(words.to_upper(), _fit(words.to_upper(), 230, 1560), Color.WHITE, _col)
	l.position = Vector2(960, 500) - l.size / 2.0
	l.rotation = -0.035
	l.scale = Vector2.ONE * 1.7
	_page.add_child(l)
	var fin := _big("THE END" if not _dark else "TO BE CONTINUED…", 64, UI.GOLD, Color(INK, 0.0))
	fin.position = Vector2(960, 690) - fin.size / 2.0
	fin.modulate.a = 0.0
	_page.add_child(fin)
	Sfx.play("slam", 0.6)
	_shake(12.0)
	l.create_tween().tween_property(l, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	fin.create_tween().tween_property(fin, "modulate:a", 1.0, 0.5).set_delay(0.9)
	_go = false
	await _wait(5.0)
	_go = false


# ── Questions ────────────────────────────────────────────────────────────────

## q: {"ask": the question, "options": [{"text", and "go": a mission, "ending": its id, or just "lines": what follows}]}.
## The option chosen comes back ({}: skipped, and it didn't matter).
func _ask(q: Dictionary) -> Dictionary:
	var options: Array = q.get("options", [])
	var matters := options.any(func(o): return o.has("go") or o.has("ending"))
	if options.is_empty() or _done or _skipping and not matters:
		return {}
	_skipping = false
	_ask_on = {"n": options.size(), "at": -1, "chosen": -1, "matters": matters, "mark": func(_i): pass}
	var root := Control.new()
	root.size = FRAME
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_over.add_child(root)
	if matters:
		_ask_roads(root, str(q.ask), options)
	else:
		_ask_reply(root, str(q.ask), options)
	_go = false
	while int(_ask_on.chosen) < 0 and not _done and is_inside_tree() and not (_skipping and not matters):
		await get_tree().process_frame
	var n := int(_ask_on.chosen)
	(_ask_on.mark as Callable).call(n)
	_ask_on = {}
	if n >= 0:
		Sfx.play("slam" if matters else "click", 0.9)
		if matters:
			_shake(10.0)
			_go = false
			await _wait(0.75)
	if is_instance_valid(root):
		var t := root.create_tween()
		t.tween_property(root, "modulate:a", 0.0, 0.2)
		t.tween_callback(root.queue_free)
	_go = false
	return options[n] if n >= 0 else {}


func _ask_move(by: int) -> void:
	_ask_on.at = posmod(int(_ask_on.at) + by, int(_ask_on.n)) if int(_ask_on.at) >= 0 else (0 if by > 0 else int(_ask_on.n) - 1)
	(_ask_on.mark as Callable).call(int(_ask_on.at))
	Sfx.play("hover", 1.0, -8.0)


## What to say: the answers as balloons over the page.
func _ask_reply(root: Control, ask: String, options: Array) -> void:
	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.015, 0.04, 0.82)
	shade.position = -_m
	shade.size = FRAME + _m * 2.0
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shade)
	var head := _big(ask.to_upper(), _fit(ask.to_upper(), 74, 1600), UI.GOLD, Color(INK, 0.0))
	root.add_child(head)
	var y := 540.0 - options.size() * 74.0
	head.position = Vector2(960 - head.size.x / 2.0, y - 120.0)
	var made: Array = []
	for i in options.size():
		var words := str(options[i].text)
		var s := Balloon.measure(words, 900.0)
		var b := _hot(Rect2(Vector2(960, y + i * 148.0) - Vector2(s.x / 2.0 - (46.0 if i % 2 else -46.0), 0), s), i)
		var f: Control = Balloon.make(words, "say", "", _col, Rect2(Vector2.ZERO, s))
		f.letter(1000.0)
		b.add_child(f)
		root.add_child(b)
		made.append(b)
		b.scale = Vector2.ONE * 0.7
		b.create_tween().tween_property(b, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT).set_delay(i * 0.07)
	_ask_on.mark = func(n: int):
		for i in made.size():
			made[i].create_tween().tween_property(made[i], "scale", Vector2.ONE * (1.09 if i == n else 1.0), 0.12)
			made[i].modulate = Color.WHITE if i == n or n < 0 else Color(0.62, 0.62, 0.7)


## Which way to go: a page split between the roads, who's waiting down each of them, and whether you've been.
func _ask_roads(root: Control, ask: String, options: Array) -> void:
	var back := ColorRect.new()
	back.color = _paper.color
	back.position = -_m
	back.size = FRAME + _m * 2.0
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(back)
	root.modulate.a = 0.0
	root.create_tween().tween_property(root, "modulate:a", 1.0, 0.25)
	var panels: Array = []
	var n := options.size()
	var top := 176.0
	var wide := PAGE.size.x / n
	var been: Dictionary = done.get(_clan, {})
	for i in n:
		var o: Dictionary = options[i]
		var x := PAGE.position.x + i * wide
		var l := 0.0 if i == 0 else 60.0
		var r := 0.0 if i == n - 1 else 60.0
		var g := GUTTER / 2.0
		var shape := PackedVector2Array([Vector2(x + l + (g if i else 0.0), top), Vector2(x + wide + r - (g if i < n - 1 else 0.0), top),
			Vector2(x + wide - r - (g if i < n - 1 else 0.0), PAGE.end.y), Vector2(x - l + (g if i else 0.0), PAGE.end.y)])
		var there := chapter(_clan, int(o.get("go", 0)))
		var foe := str(there.get("foe", {}).get("who", ""))
		var card := str(o.get("pic", card_of(foe)))
		var p: Node2D = Panels.make(shape, _card_picture(card), 0.5, 0.0)
		root.add_child(p)
		p.enter(false, 0.0)
		if _dark:
			p.border(Color("d9d2e6"), 0.0)
		panels.append(p)
		var hot := _hot(Rect2(Vector2(x + 40, top), Vector2(wide - 80, PAGE.end.y - top)), i)
		root.add_child(hot)
		# What it is, on a slip across the bottom of its panel
		var words := str(o.text)
		var s := Balloon.measure(words, wide - 260.0, "tell") + Vector2(20, 0)
		var at := Vector2(x + wide / 2.0 - s.x / 2.0 - 20.0, PAGE.end.y - 120.0 - s.y)
		var slip: Control = Balloon.make(words, "tell", "", _col, Rect2(at, s))
		slip.letter(1000.0)
		root.add_child(slip)
		var info: Dictionary = CardDB.get_card(card_of(foe))
		var low := "" if there.is_empty() else "VS %s" % str(there.foe.get("name", info.get("name", ""))).to_upper()
		if low != "":
			var v := _big(low, _fit(low, 62, wide - 200.0), Color.WHITE, color_of(str(info.get("clan", ""))))
			v.position = Vector2(x + wide / 2.0 - v.size.x / 2.0 - 30.0, PAGE.end.y - 98.0)
			root.add_child(v)
		var known: bool = been.has(str(o.get("go", o.get("ending", ""))))
		var tag := _big(("ALREADY SEEN" if known else "NOT SEEN YET") if o.has("ending") else "ALREADY PLAYED" if known else "NOT PLAYED YET", 34, Color("b9b4c8") if known else UI.GOLD, Color(INK, 0.0))
		tag.position = Vector2(x + wide / 2.0 - tag.size.x / 2.0 + 20.0, at.y - 58.0)
		root.add_child(tag)
	var head := _big(ask.to_upper(), _fit(ask.to_upper(), 104, 1700), Color.WHITE if _dark else UI.GOLD, _col)
	head.position = Vector2(960 - head.size.x / 2.0, 34)
	root.add_child(head)
	Sfx.play("riser", 1.1, -6.0)
	_ask_on.mark = func(k: int):
		for i in panels.size():
			panels[i].set_dark(0.0 if i == k or k < 0 else 0.8, 0.18)
			panels[i].rush(0.7 if i == k else 0.0)


## Somewhere to click for option i.
func _hot(rect: Rect2, i: int) -> Control:
	var b := Control.new()
	b.position = rect.position
	b.size = rect.size
	b.pivot_offset = rect.size / 2.0
	b.mouse_filter = Control.MOUSE_FILTER_STOP
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	b.mouse_entered.connect(func():
		if not _ask_on.is_empty() and int(_ask_on.at) != i:
			_ask_on.at = i
			(_ask_on.mark as Callable).call(i)
			Sfx.play("hover", 1.0, -8.0))
	b.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and not _ask_on.is_empty():
			_ask_on.chosen = i
			b.accept_event())
	return b


func _shake(power := 16.0) -> void:
	var f: float = Game.flash_level()
	if f <= 0.0:
		return
	var t := create_tween()
	for i in 8:
		var k := power * f * (1.0 - i / 8.0)
		t.tween_property(_book, "position", Vector2(randf_range(-k, k), randf_range(-k, k)), 0.035)
	t.tween_property(_book, "position", Vector2.ZERO, 0.04)


func _flash() -> void:
	var f: float = Game.flash_level()
	if f <= 0.0:
		return
	var r := ColorRect.new()
	r.color = Color(1, 0.96, 0.88, 0.85 * f)
	r.position = -_m
	r.size = FRAME + _m * 2.0
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_over.add_child(r)
	var t := r.create_tween()
	t.tween_property(r, "color:a", 0.0, 0.5)
	t.tween_callback(r.queue_free)
