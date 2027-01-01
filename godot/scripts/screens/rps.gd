extends Screen
## Rock · Paper · Scissors decides who goes first; the winner picks. Against the CPU it runs
## here; against a player the server runs it (backend/socket/onlineMatch.js, mp:rps…) and this
## screen shows it, then mp:start opens the duel.

const NearDecks := preload("res://scripts/near/near_decks.gd")
const CHOICES := {
	"rock": {"glyph": "✊", "label": "ROCK", "color": Color("e07b39"), "beats": "scissors"},
	"paper": {"glyph": "✋", "label": "PAPER", "color": Color("4cc9f0"), "beats": "rock"},
	"scissors": {"glyph": "✌", "label": "SCISSORS", "color": Color("e63946"), "beats": "paper"},
}

var _round := 1
var _layer: Control
var _online := false      # against a player (the server decides)
var _queued := false      # met in the queue (not a friend's challenge): searching again makes sense
var _rps_id := ""
var _rival := "RIVAL"
var _record := ""         # your record against them ("RIVALS 5 – 3"), once you've met before
var _deadline := 0        # ms: when an unanswered pick or choice is made for you
var _countdown: Label
var _mine := ""
var _mine_box: Control
var _foe_box: Control
var _arena: Control = null   # the arena roulette (bottom right)
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const ARENA_AT := Vector2(1460, 784)


func _ready() -> void:
	UI.background(self, "arena_lobby.jpg" if UI.tex("arena_lobby.jpg") else "menu_background.jpg", 0.38)   # (the crowd waiting for a fight)
	Game.sound.ambience("crowd")
	_layer = Control.new()
	_layer.size = size
	add_child(_layer)
	_online = Game.duel_setup.get("online_rps", false)
	if not _online:
		back_to = "fight_mode"
		Game.duel_setup.arena = ArenaRoulette.random_id()
		_arena = ArenaRoulette.spin(self, str(Game.duel_setup.arena), ARENA_AT)
		_choose()
		return
	_text("SCISSORS · PAPER · ROCK", Vector2(0, 60), 56, UI.GOLD)
	_text("Getting ready…", Vector2(0, 140), 26, UI.MUTED)
	Net.closed.connect(_lost)
	Net.opened.connect(_found)


## Connected again: if the match started just before the connection went, it opens. (A method, not a loose function: those go on
## listening after the screen is gone.)
func _found() -> void:
	Net.send("mp:resync")


## The connection went: the server calls it off (their opponent goes back to searching).
func _lost() -> void:
	if UI.dialog_open(self):
		return
	_deadline = 0
	if _countdown and is_instance_valid(_countdown):
		_countdown.text = ""
	var ways := [["BACK", func(): Game.go("fight_mode"), UI.MUTED]]
	if _queued:
		ways.push_front(["SEARCH AGAIN", func(): Game.go("matchmaking")])
	UI.dialog(self, "MATCH CANCELLED", "The server is restarting for an update. Your match hadn't started yet." if Net.restarting()
		else "Your connection dropped before the match started.", ways, UI.RED)


## Net marks this screen as the place for mp:rps messages.
func on_rps() -> void:
	pass


func _process(_delta: float) -> void:
	if not _online:
		return
	while not Net.rps_inbox.is_empty():
		var msg: Array = Net.rps_inbox.pop_front()
		_on_rps_event(msg[0], msg[1] if msg[1] is Dictionary else {})
	if _countdown and is_instance_valid(_countdown) and _deadline > 0:
		_countdown.text = "%ds" % maxi(0, ceili((_deadline - Time.get_ticks_msec()) / 1000.0))


func _on_rps_event(name: String, d: Dictionary) -> void:
	match name:
		"mp:rps":
			_rps_id = str(d.get("rpsId", ""))
			_round = int(d.get("round", 1))
			_queued = str(d.get("mode", "")) in ["casual", "ranked"]
			var opp = d.get("opponent")
			if opp is Dictionary:
				_rival = str(opp.get("username", "RIVAL")).to_upper()
			var rec = d.get("rivalry")
			if rec is Dictionary:
				_record = "%s  %d – %d" % ["GRUDGE MATCH" if rec.get("grudge", false) else str(rec.get("tier", "")), int(rec.get("wins", 0)), int(rec.get("losses", 0))]
			_deadline = Time.get_ticks_msec() + int(d.get("secs", 15)) * 1000
			if _arena == null and d.get("arena") is String:   # (both players are in: the server's arena lands)
				_arena = ArenaRoulette.spin(self, str(d.arena), ARENA_AT, false, false, not str(d.get("mode", "")).contains("ranked"))   # (Ranked: scenery only)
			_choose()
		"mp:rps_result":
			if str(d.get("rpsId", "")) == _rps_id:
				_show_result(str(d.get("you", "rock")), str(d.get("opponent", "rock")), str(d.get("outcome", "draw")))
		"mp:rps_choose":
			_deadline = Time.get_ticks_msec() + int(d.get("secs", 10)) * 1000
			var row := HBoxContainer.new()
			row.add_theme_constant_override("separation", 40)
			row.position = Vector2(600, 900)
			row.add_child(UI.button("⚡  GO FIRST", _send_first.bind(true, row), Vector2(330, 72)))
			row.add_child(UI.button("🛡  GO SECOND", _send_first.bind(false, row), Vector2(330, 72), Color("9b59b6")))
			_layer.add_child(row)
			_countdown = _text("", Vector2(0, 990), 26, UI.MUTED)
		"mp:rps_decided":
			_deadline = 0
			var you_first: bool = d.get("first") == "you"
			_text("You go first!" if you_first else "%s goes first!" % _rival, Vector2(0, 990), 34, UI.BLUE if you_first else UI.RED)
		"mp:rps_cancel":
			_deadline = 0
			var requeued: bool = d.get("requeued", false)
			UI.dialog(self, "MATCH CANCELLED", str(d.get("message", "Your opponent left.")),
				[["OK", func(): Game.go("matchmaking" if requeued else "fight_mode")]], UI.RED)


func _send_first(go_first: bool, row: Control) -> void:
	Sfx.play("click")
	row.queue_free()
	Net.send("mp:rps_first", {"rpsId": _rps_id, "goFirst": go_first})


func _clear() -> void:
	for c in _layer.get_children():
		c.queue_free()


func _text(t: String, at: Vector2, font_size: int, color: Color) -> Label:
	var l := UI.label(t, font_size, color, true)
	l.size = Vector2(1920, font_size * 1.4)
	l.position = Vector2(0, at.y)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_layer.add_child(l)
	return l


func _choose() -> void:
	_clear()
	_text("SCISSORS · PAPER · ROCK", Vector2(0, 60), 56, UI.GOLD)
	var sub := "ROUND %d — DRAW! Throw again" % _round if _round > 1 else "Choose your throw to decide who goes first"
	if _online:
		sub = ("ROUND %d — DRAW! Throw again vs %s" % [_round, _rival]) if _round > 1 else "VS %s — the winner chooses who goes first" % _rival
	_text(sub, Vector2(0, 140), 26, UI.MUTED)
	if _record != "":
		_text(_record, Vector2(0, 184), 30, UI.RED if _record.begins_with("GRUDGE") else UI.GOLD)
	if _online:
		_countdown = _text("", Vector2(0, 800), 30, UI.GOLD)
	var keys := CHOICES.keys()
	for i in keys.size():
		var k: String = keys[i]
		var c: Dictionary = CHOICES[k]
		var b := Button.new()
		b.custom_minimum_size = Vector2(440, 520)
		b.position = Vector2(230 + i * 520, 250)
		b.add_theme_stylebox_override("normal", UI.box(Color(0.05, 0.05, 0.12, 0.92), c.color, 3, 14))
		b.add_theme_stylebox_override("hover", UI._glow(UI.box(Color(0.1, 0.1, 0.2, 0.95), Color(c.color.lightened(0.45), 1.0), 4, 14), c.color, 0.9))
		var g := _hand(k, Rect2(20, 26, 400, 360))
		b.add_child(g)
		b.mouse_entered.connect(func(): _swell(g, 1.07))
		b.mouse_exited.connect(func(): _swell(g, 1.0))
		var l := UI.label(c.label, 44, c.color, true)
		l.size = Vector2(440, 60)
		l.position = Vector2(0, 400)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.add_child(l)
		b.pressed.connect(_throw.bind(k))
		_layer.add_child(b)


func _throw(mine: String) -> void:
	Sfx.play("click")
	if _online:
		_mine = mine
		_deadline = 0
		Net.send("mp:rps_pick", {"rpsId": _rps_id, "pick": mine})
		_clear()
		_text("VS", Vector2(0, 430), 80, Color(1, 1, 1, 0.7))
		_reveal(mine, Vector2(360, 260), "YOU", UI.BLUE, true)
		_foe_box = _reveal(mine, Vector2(1100, 260), _rival.left(14), UI.RED, false)
		_text("Waiting for %s…" % _rival, Vector2(0, 790), 30, UI.MUTED)
		return
	var cpu: String = CHOICES.keys().pick_random()
	_clear()
	_text("VS", Vector2(0, 430), 80, Color(1, 1, 1, 0.7))
	_reveal(mine, Vector2(360, 260), "YOU", UI.BLUE, true)
	var foe: String = str(NearDecks.rival_profile(Game.duel_setup.rival).username) if Game.duel_setup.get("rival") is Dictionary else "CPU"   # (who plays their deck)
	var cpu_box := _reveal(cpu, Vector2(1100, 260), foe.to_upper(), UI.RED, false)
	await get_tree().create_timer(0.6).timeout
	await _open(cpu_box, cpu)
	Sfx.play("hit")
	_settle("draw" if mine == cpu else "win" if CHOICES[mine].beats == cpu else "loss", cpu_box)
	await get_tree().create_timer(0.4).timeout
	if mine == cpu:
		_text("DRAW!", Vector2(0, 820), 64, UI.GOLD)
		await get_tree().create_timer(1.4).timeout
		_round += 1
		_choose()
	elif CHOICES[mine].beats == cpu:
		_text("YOU WIN!", Vector2(0, 790), 64, UI.BLUE)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 40)
		row.position = Vector2(600, 900)
		row.add_child(UI.button("⚡  GO FIRST", _launch.bind("player"), Vector2(330, 72)))
		row.add_child(UI.button("🛡  GO SECOND", _launch.bind("opponent"), Vector2(330, 72), Color("9b59b6")))
		_layer.add_child(row)
	else:
		var first := ["player", "opponent"].pick_random() as String
		_text("%s WINS!" % foe.to_upper(), Vector2(0, 790), 64, UI.RED)
		_text("%s chooses to go %s!" % [foe, "second" if first == "player" else "first"], Vector2(0, 880), 30, UI.RED)
		await get_tree().create_timer(1.8).timeout
		_launch(first)


## Online: the server's result (a pick made for you if the time ran out).
func _show_result(mine: String, theirs: String, outcome: String) -> void:
	if _mine != mine or _foe_box == null or not is_instance_valid(_foe_box):
		_clear()
		_text("VS", Vector2(0, 430), 80, Color(1, 1, 1, 0.7))
		_reveal(mine, Vector2(360, 260), "YOU", UI.BLUE, true)
		_foe_box = _reveal(mine, Vector2(1100, 260), _rival.left(14), UI.RED, false)
	_mine = ""
	for c in _layer.get_children():
		if c is Label and c.text.begins_with("Waiting for"):
			c.queue_free()
	await _open(_foe_box, theirs)
	Sfx.play("hit")
	_settle(outcome, _foe_box)
	match outcome:
		"draw":
			_text("DRAW!", Vector2(0, 820), 64, UI.GOLD)
		"win":
			_text("YOU WIN!", Vector2(0, 790), 64, UI.BLUE)
		_:
			_text("%s WINS!" % _rival, Vector2(0, 790), 64, UI.RED)
			_text("%s is choosing who goes first…" % _rival, Vector2(0, 880), 30, UI.RED)


func _reveal(choice: String, at: Vector2, who: String, accent: Color, show: bool) -> Control:
	var c: Dictionary = CHOICES[choice]
	var p := Panel.new()
	p.position = at
	p.size = Vector2(460, 460)
	p.add_theme_stylebox_override("panel", UI.box(Color(0.05, 0.05, 0.12, 0.92), c.color if show else accent, 3, 14))
	_layer.add_child(p)
	var w := UI.label(who, 36, accent, true)
	w.size = Vector2(460, 50)
	w.position = Vector2(0, 20)
	w.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	p.add_child(w)
	var g := _hand(choice if show else "rock", Rect2(20, 84, 420, 350), not show)
	p.add_child(g)
	p.set_meta("hand", g)
	if show:
		_mine_box = p
		return p
	g.modulate = Color(0.10, 0.10, 0.17)   # (a fist in the dark, shaking, until it opens)
	var q := UI.label("?", 110, Color.WHITE, true)
	q.size = Vector2(460, 270)
	q.position = Vector2(0, 90)
	q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	q.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	p.add_child(q)
	p.set_meta("asks", q)
	var shake := g.create_tween().set_loops()
	shake.tween_property(g, "position:y", 60.0, 0.16).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	shake.tween_property(g, "position:y", 92.0, 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	p.set_meta("shake", shake)
	return p


## A throw as its glove (modelled in Blender: tools/blender/render_icons.py), or its sign where there's no picture. foe: turned to face yours.
func _hand(choice: String, at: Rect2, foe := false) -> Control:
	var g: Control = UI.icon(choice, at.size.y)
	if g:
		g.flip_h = foe
	else:
		g = UI.label(CHOICES[choice].glyph, 180, CHOICES[choice].color, false)
		g.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		g.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	g.mouse_filter = Control.MOUSE_FILTER_IGNORE
	g.position = at.position
	g.size = at.size
	g.pivot_offset = at.size / 2
	return g


func _swell(g: Control, to: float) -> void:
	if is_instance_valid(g):
		g.create_tween().tween_property(g, "scale", Vector2.ONE * to, 0.14).set_trans(Tween.TRANS_SINE)


## The other's fist opens into what they threw.
func _open(box: Control, choice: String) -> void:
	var fist: Control = box.get_meta("hand")
	(box.get_meta("shake") as Tween).kill()
	(box.get_meta("asks") as Control).queue_free()
	var t := box.create_tween()
	t.tween_property(fist, "scale:x", 0.0, 0.12)
	await UI.ended(t)
	var g := _hand(choice, Rect2(20, 84, 420, 350), true)
	g.scale.x = 0.0
	box.add_child(g)
	box.set_meta("hand", g)
	fist.queue_free()
	t = box.create_tween()
	t.tween_property(g, "scale:x", 1.0, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	await UI.ended(t)


## The hand that won swells, the one that lost sinks back into the dark.
func _settle(outcome: String, foe_box: Control) -> void:
	if outcome == "draw" or not is_instance_valid(_mine_box):
		return
	var hands: Array = [_mine_box.get_meta("hand"), foe_box.get_meta("hand")]
	if outcome != "win":
		hands.reverse()
	var t := create_tween().set_parallel()
	t.tween_property(hands[0], "scale", Vector2.ONE * 1.14, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(hands[1], "scale", Vector2.ONE * 0.84, 0.3).set_trans(Tween.TRANS_SINE)
	t.tween_property(hands[1], "modulate", Color(0.42, 0.42, 0.52), 0.3)


func _launch(first: String) -> void:
	Game.duel_setup.first = first
	if _arena and is_instance_valid(_arena) and not _arena.done:
		await _arena.landed
	Game.go("duel")
