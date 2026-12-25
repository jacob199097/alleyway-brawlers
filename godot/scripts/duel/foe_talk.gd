extends Node
## What a Story Mode foe or a Turf Defense boss has to say while you fight them: words only, a comic balloon by their
## plate (ui/comic_balloon.gd), never over the cards and never holding the match up. The lines are data ("lines" in
## data/story.json and data/bosses.json):
##   intro    said as the fight starts (when their entrance hasn't said them already)
##   chat     cards {card id: line}: as they play that card, face up; me: as they step in themselves (their own card, or
##            their leader awakened); ko: your character is KO'd; lost: one of theirs is; hit: you take damage; hurt: they
##            take a big blow; twist: their mission's twist happens; win / lose: a turn starts with them well ahead /
##            behind; finish: you're nearly out; idle: you're taking your time
##   low, player_out ...   say(): said for certain
## Each line once a match, one at a time, with a rest between.
## (No class_name: a patch can't add one. Use preload.)

const Balloon := preload("res://scripts/ui/comic_balloon.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const INK := Color(0.03, 0.025, 0.05)
const REST := 6.0          # seconds from one line to the next, at least (what matters most only waits a second)
const IDLE := 24.0         # seconds of nothing happening before they fill the silence
const IDLES := 3           # and how often in a match, at most
const MARGIN := 0.22       # ahead or behind: this much more of their Morale left than of yours
## How often each kind is answered (what isn't here always is), and what goes before what.
const CHANCE := {"ko": 0.5, "lost": 0.5, "hit": 0.5, "hurt": 0.8, "twist": 0.65, "win": 0.4, "lose": 0.6}
const MATTERS := {"say": 9, "intro": 8, "me": 7, "finish": 6, "cards": 5, "twist": 4, "hurt": 3, "win": 2, "lose": 2}
## And how long after the event it's said, so it answers what's on the board.
const AFTER := {"ko": 0.9, "lost": 0.9, "hit": 0.8, "hurt": 0.8, "twist": 0.7, "win": 1.2, "lose": 1.2, "finish": 1.2, "cards": 0.3, "me": 0.5}

var d: Node2D              # the duel screen (duel.gd)
var info: Dictionary       # them, as the server sent them
var color: Color
var side := "opponent"     # whose events are theirs: "boss" with a partner
var greet: Array = []      # what's still to say as it starts
var _shape := "say"
var _said := {}
var _next := {}            # the line waiting its turn: {text, matters, at, until}
var _t := 0.0              # real seconds, whatever the match's speed
var _tick := 0
var _rest := 0.0           # until when they keep quiet
var _busy := 0.0           # when something last happened
var _idles := 0
var _now: Control          # the balloon that's up
var _born := 0.0
var _gone := 0.0
var _last_kind := ""       # (for the tests)


func setup(duel: Node2D, who: Dictionary, colour: Color, theirs: String) -> void:
	name = "FoeTalk"
	d = duel
	info = who
	color = colour
	side = theirs
	var voices: Dictionary = Cutscene.comic().get("voices", {})   # (some don't speak like the rest of us)
	for key in voices:
		if Cutscene.card_of(key) == str(info.get("portrait", "")):
			_shape = str(voices[key])


func _lines() -> Dictionary:
	return info.get("lines", {}) if info.get("lines") is Dictionary else {}


func _chat() -> Dictionary:
	return _lines().get("chat", {}) if _lines().get("chat") is Dictionary else {}


## An event of the match, as it's about to be shown.
func hear(ev: Dictionary) -> void:
	_busy = _t
	if _over():
		return
	var theirs: bool = ev.get("side") == side
	match str(ev.type):
		"turn":
			_at_turn(theirs)
		"summon", "hustle", "ambush", "lasting", "equip", "promote", "flip", "awaken":
			var c: Dictionary = ev.get("card", {}) if ev.get("card") is Dictionary else {}
			if not theirs or c.is_empty():
				return
			var id := str(c.get("id", ""))
			if ev.type == "awaken" or id == str(info.get("portrait", "")):
				_pick("me")
			else:
				_pick("cards", id)
		"twist":
			_pick("twist")
		"ko":
			if not (ev.get("card", {}) as Dictionary).get("token", false):
				_pick("lost" if theirs else "ko")
		"damage":
			var left := int(ev.get("morale", 0))
			var most: float = d._max_morale(str(ev.side))
			if left <= 0:
				return
			if theirs:
				if float(ev.get("amount", 0)) >= most * 0.08:
					_pick("hurt")
			elif left < most * 0.25:
				_pick("finish")
			else:
				_pick("hit")


func _at_turn(theirs: bool) -> void:
	if not greet.is_empty() and (theirs or greet.size() > 1 or (_lines().get("intro", []) as Array).size() < 2):
		_queue(str(greet.pop_front()), "intro", 1.0, 12.0)   # (the first as the fight starts, the second on their own first turn)
		return
	var gap := _share(side) - _yours()
	if gap > MARGIN:
		_pick("win")
	elif gap < -MARGIN:
		_pick("lose")


## How much of their Morale someone has left, as shown (0 to 1).
func _share(who: String) -> float:
	return float((d._panels.get(who, {}) as Dictionary).get("shown", 0.0)) / d._max_morale(who)


func _yours() -> float:
	return maxf(_share("player"), _share("ally")) if side == "boss" else _share("player")


## One of the lines for this moment that hasn't been said, if they feel like it.
func _pick(kind: String, key := "") -> void:
	var from = _chat().get(kind)
	if from is Dictionary:
		from = from.get(key)
	var all: Array = (from if from is Array else [from]).filter(func(l): return l is String and l != "" and not _said.has(l))
	if all.is_empty() or randf() > float(CHANCE.get(kind, 1.0)):
		return
	_queue(str(all.pick_random()), kind, float(AFTER.get(kind, 0.4)), 4.0 if kind != "finish" and kind != "me" else 9.0)


func _queue(text: String, kind: String, after: float, keep: float) -> void:
	var much := int(MATTERS.get(kind, 1))
	if not _next.is_empty() and int(_next.matters) > much:
		return
	_next = {"text": text, "kind": kind, "matters": much, "at": _t + after, "until": _t + after + keep}


## Something they say for certain (their Morale running low, one of you going down).
func say(text: String) -> void:
	_queue(text, "say", 0.2, 12.0)


## Not another word for now (a big moment of their own is starting).
func hush() -> void:
	_next = {}
	_close(0.15)
	_rest = _t + 3.0


func _over() -> bool:
	return d._mode == "over" or d.duel == null or str(d.duel.winner) != ""


func _process(_delta: float) -> void:
	var tick := Time.get_ticks_msec()
	_t += clampf((tick - _tick) / 1000.0, 0.0, 0.25)   # (a hitch, or a phone asleep, doesn't use up what they're saying)
	_tick = tick
	if _now and is_instance_valid(_now):
		_now.get_meta("balloon").letter(_t - _born)
		if _t >= _gone or _over():
			_close()
	if _over():
		_next = {}
		return
	if _next.is_empty():
		if _t - _busy > IDLE and _idles < IDLES and _t >= _rest and not d._playing and d.duel.active == "player":
			_busy = _t
			_idles += 1
			_pick("idle")
		return
	if _t > float(_next.until):
		_next = {}
	elif _t >= float(_next.at) and _t >= _rest - (REST - 1.0 if int(_next.matters) >= 5 else 0.0) and _now == null:
		var l := _next
		_next = {}
		_speak(str(l.text), str(l.kind))


func _close(secs := 0.3) -> void:
	var b := _now
	_now = null
	if b == null or not is_instance_valid(b):
		return
	_rest = _t + REST
	var t := b.create_tween().set_parallel()
	t.tween_property(b, "modulate:a", 0.0, secs)
	t.tween_property(b, "scale", Vector2.ONE * 0.92, secs)
	t.chain().tween_callback(b.queue_free)


## Where it goes: under their plate alone; with a partner in the gap right of the boss's plate, their face beside it.
## Neither is over a card, and nothing in it takes clicks.
func _speak(text: String, kind: String) -> void:
	_said[text] = true
	_last_kind = kind
	var phone := Game.mobile()
	var letters := 25 if phone else 21
	var shape := shape_of(text, _shape)
	var root := Control.new()
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.z_index = 39
	d.ui.add_child(root)
	d.ui.move_child(root, d.overlay.get_index())   # (dimmed with the rest behind a panel's veil)
	var right: float = 1896.0 + d._right
	var top := 252.0
	var left := 1566.0
	var mouth := Vector2(1700.0 + d._right, 214.0)
	if side == "boss":
		left = 1420.0
		var face := _face(96.0)
		face.position = Vector2(left, top - 6.0)
		root.add_child(face)
		left += 112.0
		mouth = Vector2(left - 40.0, top + 52.0)
	var sz := size_of(text, shape, letters, minf(right - left, 470.0))
	var at := Vector2(left if side == "boss" else right - sz.x, top)
	var b: Control = Balloon.make(text, shape, str(info.get("short", info.get("name", ""))), color, Rect2(at, sz), mouth, letters)
	root.add_child(b)
	root.set_meta("balloon", b)
	root.pivot_offset = mouth
	root.scale = Vector2.ONE * 0.3
	root.modulate.a = 0.0
	var t := root.create_tween().set_parallel()
	t.tween_property(root, "modulate:a", 1.0, 0.1)
	t.tween_property(root, "scale", Vector2.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.play("hover", 0.7 + 0.5 * (absi(hash(str(info.get("name", "")))) % 100) / 100.0, -7.0)
	_now = root
	_born = _t
	_gone = _t + 1.8 + text.length() / 17.0


static func shape_of(text: String, voice: String) -> String:
	return "shout" if voice == "say" and Cutscene._loud(text) else voice


## How big its balloon is, at most so wide: as narrow as keeps it to three lines, so a short one is a small balloon.
static func size_of(text: String, shape: String, letters: int, widest: float) -> Vector2:
	var pad: Vector2 = Balloon.padding(shape) * letters / float(Balloon.TYPE)
	var room := widest - pad.x * 2.0
	var w := room
	var tries := 150.0
	for word in text.to_upper().split(" "):   # (never narrower than its longest word)
		tries = maxf(tries, Balloon.LETTERS.get_string_size(word, HORIZONTAL_ALIGNMENT_LEFT, -1, letters).x + 8.0)
	while tries < room:
		if Balloon.measure(text, tries, shape, letters).y <= letters * 3.6 + pad.y * 2.0:
			w = tries
			break
		tries += 20.0
	var sz: Vector2 = Balloon.measure(text, w, shape, letters)
	return Vector2(maxf(sz.x, 150.0), sz.y)


## Their face in a small panel of its own, inked like the comic's.
func _face(size: float) -> Control:
	var p := Panel.new()
	var s := StyleBoxFlat.new()
	s.bg_color = color.darkened(0.35)
	s.border_color = INK
	s.set_border_width_all(4)
	s.shadow_color = Color(INK, 0.55)
	s.shadow_size = 1
	s.shadow_offset = Vector2(5, 6)
	s.anti_aliasing = true
	p.add_theme_stylebox_override("panel", s)
	p.size = Vector2(size, size)
	p.pivot_offset = p.size / 2.0
	p.rotation = -0.04
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var pic := UI.texture_rect(UI.card_crop(str(info.get("portrait", ""))), Vector2(size - 8, size - 8), true)
	pic.position = Vector2(4, 4)
	p.add_child(pic)
	return p
