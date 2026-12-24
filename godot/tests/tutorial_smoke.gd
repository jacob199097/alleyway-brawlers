extends Node
## Plays the tutorial start to finish through the duel screen: presses NEXT on reading steps, finds the allowed
## move on action steps, checks that off-lesson moves are refused and that a wrong answer leaves a question up,
## then lets the CPU finish the free-play part for the player.
## Run:  godot --headless --fixed-fps 60 --path godot res://tests/tutorial_smoke.tscn [-- --clan=<id>]
## --clan: as a player of that clan (its cards are the ones taught with); none: a player with no clan yet.

var screen: Node
var tut: Node


func _ready() -> void:
	Game.settings_held = true
	Game.settings.tutorial_done = false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--clan="):
			Game.player = {"chosen_clan": a.trim_prefix("--clan=")}
	Game.duel_setup = {"mode": "tutorial"}
	screen = load("res://scenes/duel.tscn").instantiate()
	add_child(screen)
	_run()


func _run() -> void:
	await get_tree().process_frame
	tut = screen._tutorial
	_check(tut != null, "tutorial started")
	print("taught with: ", tut.cards.keys().map(func(k): return "%s %s (%d)" % [k, tut.cards[k].name, tut.cards[k].authority]))
	print("rival Morale %d, leader %s, steps %d" % [screen.duel.sides.opponent.morale, screen.duel.sides.player.leader.name, tut.steps.size()])
	_check(tut.cards.has("hustle") and tut.cards.has("ambush"), "there's a Hustle and an Ambush to teach with")
	var frames := 0
	var refused_checked := false
	while tut.active and frames < 60 * 600:
		await get_tree().process_frame
		frames += 1
		if screen._playing or not screen._queue.is_empty():
			continue
		# The coach checks its step in the duel's own frame update: give it a couple of frames
		await get_tree().process_frame
		await get_tree().process_frame
		if screen._playing or not screen._queue.is_empty() or not tut.active:
			continue
		var st: Dictionary = tut.steps[tut.index]
		var d: DuelState = screen.duel
		if st.type == tut.INFO:
			_check_gate(st)
			_check(not st.has("mark") or st.mark.call().size != Vector2.ZERO, "step %d points at nothing" % (tut.index + 1))
			print("  step %d: info" % (tut.index + 1))
			tut._next.pressed.emit()
			await get_tree().process_frame
			continue
		var side: String = str(d.pending.get("side", d.active)) if not d.pending.is_empty() else d.active
		if st.type == tut.WAIT or side != "player":
			_check(_allowed(st).is_empty() or st.type != tut.WAIT, "step %d lets a move through while watching" % (tut.index + 1))
			continue
		_check_gate(st)
		if not refused_checked:
			refused_checked = true
			_check(not screen._act("player", {"kind": "next"}) or st.allow.call({"kind": "next"}), "off-lesson move is refused")
		var ok := _allowed(st)
		if ok.is_empty():
			continue
		# A wrong answer to a question: it stays up
		if ok[0].kind == "choose":
			for o in d.pending.get("options", []):
				if not st.allow.call({"kind": "choose", "option": str(o.id)}):
					screen._pick(str(o.id))
					_check(not d.pending.is_empty() and screen._menu != null, "step %d: the wrong answer '%s' closed the question" % [tut.index + 1, o.id])
					break
		var a: Dictionary = ok[0]
		print("  step %d: %s   [phase %s turn %d pending %s]" % [tut.index + 1, a, d.phase, d.turn, d.pending.get("key", "-")])
		var at: int = tut.index
		_check_offers(st, a)
		_check(screen._act("player", a), "allowed move accepted: %s (phase %s, turn %d, active %s, pending %s)" % [a, d.phase, d.turn, d.active, d.pending.get("key", "-")])
		# Let the animations play and the coach move on (some steps take several moves)
		for i in 600:
			await get_tree().process_frame
			frames += 1
			if tut.index != at or (i > 30 and not screen._playing and screen._queue.is_empty()):
				break
	_check(not tut._any_answer, "a question no step was about")
	_check(not tut.active, "lessons finished (stuck at step %d, turn %d, phase %s, pending %s)" % [tut.index + 1, screen.duel.turn, screen.duel.phase, screen.duel.pending.get("key", "-")])
	var left: Dictionary = screen.duel.sides
	print("lessons done at turn %d, rival Morale %d, yours %d, leader %s" % [screen.duel.turn, left.opponent.morale, left.player.morale, left.player.leader_state])
	_check(left.opponent.morale > 0 and left.player.leader_state == "awake", "the rival is still standing and your leader is awake")
	# Free play: the CPU plays the player's side too
	screen.ai_sides = ["player", "opponent"]
	screen._after_events()
	while screen.duel.winner == "" and frames < 60 * 1200:
		await get_tree().process_frame
		frames += 1
	print("Tutorial smoke: winner %s at turn %d, tutorial_done %s" % [screen.duel.winner, screen.duel.turn, Game.settings.tutorial_done])
	var ok: bool = screen.duel.winner != "" and Game.settings.tutorial_done
	get_tree().quit(0 if ok else 1)


## Every move the player could try right now, right or wrong.
func _every_move() -> Array:
	var d: DuelState = screen.duel
	var out: Array = [{"kind": "next"}, {"kind": "choose", "option": "keep"}, {"kind": "choose", "option": "mulligan"}]
	for c in d.sides.player.hand:
		out.append({"kind": "hustle", "uid": c.uid})
		out.append({"kind": "discard", "uid": c.uid})
		for slot in range(10):
			out.append({"kind": "summon", "uid": c.uid, "slot": slot, "position": "atk"})
			out.append({"kind": "summon", "uid": c.uid, "slot": slot, "position": "def"})
			out.append({"kind": "set", "uid": c.uid, "slot": slot})
	for slot in range(10):
		for k in ["position", "promote", "flip", "activate", "ability"]:
			out.append({"kind": k, "slot": slot})
		for t in range(10) + [DuelState.DIRECT, DuelState.LEADER]:
			out.append({"kind": "attack", "from": slot, "target": t})
	for o in d.pending.get("options", []):
		out.append({"kind": "choose", "option": str(o.id)})
	return out


## The moves this step lets through that the rules allow too.
func _allowed(st: Dictionary) -> Array:
	if st.type != tut.DO:
		return []
	var d: DuelState = screen.duel
	return _every_move().filter(func(a):
		if not st.allow.call(a):
			return false
		match a.kind:
			"summon": return d.pending.is_empty() and _hand(a.uid) != null and d.can_summon("player", _hand(a.uid), a.slot)
			"set": return d.pending.is_empty() and _hand(a.uid) != null and d.can_set("player", _hand(a.uid), a.slot)
			"hustle": return d.pending.is_empty() and _hand(a.uid) != null and d.can_hustle("player", _hand(a.uid))
			"attack": return d.pending.is_empty() and d.sides.player.field[a.from] != null and not d.sides.player.field[a.from].has_attacked and a.target in d.attack_targets("player", "", a.from)
			"choose": return d.pending.get("options", []).any(func(o): return str(o.id) == str(a.option))
		return d.pending.is_empty())


func _hand(uid: int):
	for c in screen.duel.sides.player.hand:
		if c.uid == uid:
			return c
	return null


## The coach lets through only the move it asks for: nothing on a reading or watching step, and on an
## action step one kind of move with one card (any free lane for a summon), never in DEF or face-down.
func _check_gate(st: Dictionary) -> void:
	var ok: Array = _every_move().filter(func(a): return st.type == tut.DO and st.allow.call(a))
	if st.type != tut.DO:
		_check(ok.is_empty(), "step %d (%s) lets a move through: %s" % [tut.index + 1, st.type, ok.slice(0, 1)])
		_check(not screen._act("player", {"kind": "next"}), "step %d: END TURN went through while reading" % (tut.index + 1))
		return
	_check(not _allowed(st).is_empty(), "step %d: the asked-for move isn't allowed" % (tut.index + 1))
	var first: Dictionary = ok[0]
	for a in ok:
		_check(a.kind == first.kind and (st.get("free", false) or a.get("uid") == first.get("uid") and a.get("from") == first.get("from")
			and a.get("target") == first.get("target") and a.get("option") == first.get("option")),
			"step %d allows more than one move: %s and %s" % [tut.index + 1, first, a])
		_check(a.get("position", "atk") == "atk" and (a.kind != "set" or _hand(a.uid).cardType == "ambush"), "step %d allows a DEF / face-down play: %s" % [tut.index + 1, a])


## What the screen offers matches: END TURN is only lit when it's the move, and on a summon step the
## card's menu has SUMMON · ATK and nothing else (no DEF, no SET), while other cards open no menu.
func _check_offers(st: Dictionary, a: Dictionary) -> void:
	var lit: bool = not screen._ui.next.disabled
	_check(lit == (a.kind == "next"), "step %d: END TURN is %s" % [tut.index + 1, "lit" if lit else "greyed out"])
	if a.kind == "choose":   # (the question is up, with the answer the coach asks for on it)
		var offered: bool = screen._menu != null and is_instance_valid(screen._menu) and (not screen._valid.is_empty()
			or screen._menu.find_children("*", "Button", true, false).any(func(b): return b.visible and not b.disabled))
		_check(offered, "step %d: the question has no answer to press (%s)" % [tut.index + 1, screen.duel.pending.get("key", "")])
	if a.kind != "summon":
		return
	for v in screen.hand.player:
		screen._open_hand_menu(v)
		var menu = screen._menu
		var labels: Array = []
		if menu and is_instance_valid(menu):
			for b in menu.find_children("*", "Button", true, false):
				labels.append(b.text)
		screen._cancel_interaction()
		screen._layout_hand("player")
		if v.uid == int(a.uid):
			_check(labels.size() == 2 and str(labels[0]).begins_with("SUMMON  ·  ATK") and labels[1] == "CANCEL",
				"step %d: the card's menu offers %s" % [tut.index + 1, labels])
		else:
			_check(labels.is_empty(), "step %d: another card opened a menu: %s" % [tut.index + 1, labels])


func _check(ok: bool, what: String) -> void:
	if not ok:
		push_error("Tutorial smoke failed: " + what)
		get_tree().quit(1)
