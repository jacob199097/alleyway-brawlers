extends Node
## Drives the duel screen like a player would (card menu → summon → slot, attack → target, a Hustle
## set face-down and then activated) against the CPU and checks the rules state follows.
## Run:  godot --headless --fixed-fps 60 --path godot res://tests/ui_smoke.tscn

var duel_screen: Node
var summons := 0
var attacks := 0
var prompts := {}
var set_slot := -1          # where the test's Hustle was set
var set_activated := false
var _done := false          # (it has ended the test itself)
var _failed := false        # a check failed: nothing after it may call the test passed
static var _tries := 0      # matches over before there was anything to see: another one is played
var set_broken := 0         # times the CPU destroyed it first (its deck can break face-down cards)


func _ready() -> void:
	tree_exiting.connect(_left)
	duel_screen = load("res://scenes/duel.tscn").instantiate()
	add_child(duel_screen)
	_watchdog()
	_run()
	if "--leave" in OS.get_cmdline_user_args():   # (tries the case itself: the match is left while the test waits)
		await get_tree().create_timer(4.0).timeout
		Game.go("post_match")


## The match ended while the test was waiting for something: the game goes on to the results, which frees this scene
## and everything in it that waits (the watchdog too), so nobody would be left to end the test. It ends here, with what it saw.
func _left() -> void:
	var tree := Engine.get_main_loop() as SceneTree
	if tree.root.is_queued_for_deletion() or _done or _failed:
		return
	print("UI smoke: the match ended first: summons %d, attacks %d, set Hustle activated %s, prompts answered %s" % [summons, attacks, set_activated, prompts])
	_end()


## Passed, if it has seen a character deployed and the set Hustle activated. A match can be lost before that (turn 6,
## with nothing to deploy in hand): then it plays another one, twice at most.
func _end() -> void:
	if _failed:
		return
	_done = true
	var tree := Engine.get_main_loop() as SceneTree
	if (summons < 1 or not set_activated) and _tries < 2:
		_tries += 1
		print("UI smoke: over too soon, another match")
		tree.change_scene_to_file.call_deferred("res://tests/ui_smoke.tscn")
		return
	tree.quit(0 if summons >= 1 and set_activated else 1)


## A test that waits on a state that never comes would hang until CI's timeout with nothing to go on: after
## WATCHDOG_SECS (real time) it prints where the duel is stuck and fails.
const WATCHDOG_SECS := 420.0


func _watchdog() -> void:
	var tree := Engine.get_main_loop() as SceneTree
	await tree.create_timer(WATCHDOG_SECS, true, false, true).timeout
	var d = duel_screen.get("duel") if is_instance_valid(duel_screen) else null
	if d == null:
		push_error("UI smoke stuck: no duel after %d s" % WATCHDOG_SECS)
	else:
		push_error("UI smoke stuck after %d s: turn %d, active %s, phase %s, winner '%s', pending %s, screen mode %s, playing %s, queue %d" % [
			WATCHDOG_SECS, d.turn, d.active, d.phase, d.winner, JSON.stringify(d.pending).left(400),
			str(duel_screen.get("_mode")), str(duel_screen.get("_playing")), (duel_screen.get("_queue") as Array).size() if duel_screen.get("_queue") is Array else -1])
	print("UI smoke: summons %d, attacks %d, prompts %s (stopped by the watchdog)" % [summons, attacks, prompts])
	_failed = true
	tree.quit(1)


## Raise a prompt for the player and answer it through the on-screen buttons.
func _prompt_check() -> void:
	for i in 300:
		if duel_screen.get("duel") != null:
			break
		await get_tree().process_frame
	if duel_screen.get("duel") == null:
		push_error("UI smoke failed: the duel screen didn't load")
		_failed = true
		get_tree().quit(1)
		return
	var d: DuelState = duel_screen.duel
	while duel_screen._playing or d.active != "player" or d.phase != "deployment" or not d.pending.is_empty():
		# The opening-hand (mulligan) prompt comes first: answer it through its buttons
		if not duel_screen._playing and d.pending.get("side") == "player" and duel_screen._mode == "choose":
			prompts[d.pending.key] = prompts.get(d.pending.key, 0) + 1
			_button_named(duel_screen._menu, "KEEP THIS HAND").pressed.emit()   # (the hand's cards are buttons too: they only show the card)
		await get_tree().process_frame
	var answered: Array = []
	d._ask("player", "test", "Pick one", {}, [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
		func(o): answered.append(o))
	d._flush_asks()
	duel_screen._queue.append_array(d.take_events())
	duel_screen._pump()
	while duel_screen._playing:
		await get_tree().process_frame
	_check(duel_screen._mode == "choose", "prompt panel shown")
	# A free-for-all's boards are smaller, and a new card takes its board's size: in the hand it's full size
	for v in duel_screen.hand.player:
		v.board_base = duel_screen.FFA_CARD_K
	duel_screen._layout_hand("player")
	_check(duel_screen.hand.player.size() > 0 and duel_screen.hand.player.all(func(v): return is_equal_approx(v.board_scale, 1.0)), "hand cards are full size whatever their board's is")
	_first_enabled_button(duel_screen._menu).pressed.emit()
	_check(answered == ["a"], "prompt answer reaches the rules")
	_check(d.pending.is_empty(), "prompt cleared")
	prompts["test"] = prompts.get("test", 0) + 1


## A card SILENCED for as long as it stays on the field: its badge's ring is whole, and no number of turns is shown (it
## was cut into a million arcs, one per turn "left", every frame: the match froze).
func _for_good_check() -> void:
	var v: CardView = duel_screen.hand.player[0]
	var was := [v.card, v.statuses]
	v.card = v.card.duplicate(true)
	v.card.silence_until = DuelState.FOREVER
	v.statuses = ["silence"]
	var from := Time.get_ticks_msec()
	for i in 3:
		await get_tree().process_frame
	_check(Time.get_ticks_msec() - from < 1500, "a card SILENCED for good is drawn at once (3 frames took %d ms)" % (Time.get_ticks_msec() - from))
	_check(CardView.turn_now > 0 and CardView.status_turns(v.card, "silence") == 0 and CardView.status_words(v.card, "silence") == CardView.STATUS_STYLE.silence[2],
		"SILENCED for good shows no turns (%s)" % CardView.status_words(v.card, "silence"))
	v.card = was[0]
	v.statuses = was[1]


## A Hustle (Supernova Run) drawn, then SET FACE DOWN from its menu into a back-row slot; with the
## Authority, it can be activated straight away.
func _set_hustle() -> void:
	var d: DuelState = duel_screen.duel
	d.sides.player.deck.append(d.make_card("card_nebu_010"))
	d._draw("player")
	duel_screen._queue.append_array(d.take_events())
	duel_screen._pump()
	while duel_screen._playing:
		await get_tree().process_frame
	var v: CardView = null
	for x in duel_screen.hand.player:
		if x.card.id == "card_nebu_010":
			v = x
	_check(v != null, "the Hustle is in the hand")
	if set_broken == 0:
		# Dragged onto the board: it asks, ACTIVATE or SET FACE DOWN (or CANCEL)
		duel_screen._press = v
		duel_screen._dragging = true
		duel_screen._end_drag()
		_check(duel_screen._mode == "menu", "dropping a Hustle on the board asks what to do")
		var drop_set := _button_named(duel_screen._menu, "SET FACE DOWN")
		_check(drop_set != null and _button_named(duel_screen._menu, "CANCEL") != null, "SET FACE DOWN and CANCEL when it's dropped")
		drop_set.pressed.emit()
		set_slot = -1
		for s in DuelState.BACK:
			var x = d.sides.player.field[s]
			if x != null and x.id == "card_nebu_010":
				set_slot = s
		_check(set_slot >= 0, "dropped, then set in the back row")
	else:
		# (set again from its menu in the hand: SET FACE DOWN, then a slot)
		duel_screen._open_hand_menu(v)
		var set_btn := _button_named(duel_screen._menu, "SET FACE DOWN")
		_check(set_btn != null, "SET FACE DOWN in a Hustle's menu")
		set_btn.pressed.emit()
		_check(duel_screen._mode == "place", "slot choice after SET FACE DOWN")
		var key: String = duel_screen._valid.keys()[0]
		set_slot = int(key.split(":")[1])
		_check(set_slot in DuelState.BACK, "a back-row slot")
		duel_screen._place(set_slot)
	var c = d.sides.player.field[set_slot]
	_check(c != null and c.id == "card_nebu_010" and c.face_down, "the Hustle is set face-down")
	while duel_screen._playing:
		await get_tree().process_frame
	duel_screen._on_field_click(set_slot)
	_check(duel_screen._mode == "menu" and (_button_named(duel_screen._menu, "ACTIVATE") != null) == d.can_hustle("player", c),
		"ACTIVATE offered whenever it can be activated, the turn it was set too")
	duel_screen._cancel_and_refresh()


## Click the set Hustle, ACTIVATE it (once it can be).
func _try_activate_set() -> bool:
	if set_activated or set_slot < 0:
		return false
	var c = duel_screen.duel.sides.player.field[set_slot]
	if c == null or c.get("id") != "card_nebu_010" or not c.get("face_down", false):
		set_slot = -1   # destroyed: another one is set next
		set_broken += 1
		return false
	if not duel_screen._set_ready(set_slot):
		return false
	duel_screen._on_field_click(set_slot)
	var btn := _button_named(duel_screen._menu, "ACTIVATE")
	_check(btn != null, "ACTIVATE in a set Hustle's menu")
	btn.pressed.emit()
	_check(duel_screen.duel.sides.player.field[set_slot] == null, "the activated Hustle left the back row")
	set_activated = true
	return true


func _run() -> void:
	await _prompt_check()
	await _for_good_check()
	# The duel's sound: its music (your clan's theme, or the plain duel track for a clan without one), the
	# street ambience, the stingers and the neon buzz have recordings
	var theme: String = "clan_" + str(duel_screen._clan_of("player"))
	var music: String = theme if Game.sound.has_track(theme) else "duel"
	_check(Game.sound.current() == music, "the duel music is %s (got %s)" % [music, Game.sound.current()])
	for name in ["music_duel", "music_duel_tense", "amb_city_rain", "phase_brawl", "turn_yours", "neon_buzz", "music_victory"]:
		_check(not Sfx.streams(name).is_empty(), "a recording of " + name)
	await _set_hustle()
	var frames := 0
	var started := Time.get_ticks_msec()
	var noted := 0
	# (also stops after 8 minutes: a long match at the ~145 frames a second it runs at headless would pass
	# GitHub's 10-minute limit before the frame count)
	while frames < 60 * 1800 and Time.get_ticks_msec() - started < 480000 and (summons < 6 or attacks < 6 or not set_activated):
		await get_tree().process_frame
		frames += 1
		var d: DuelState = duel_screen.duel
		# On GitHub, a note every minute (its log needs a login; a "::notice::" line becomes an annotation anyone can read)
		if OS.get_environment("GITHUB_ACTIONS") == "true" and Time.get_ticks_msec() - started > (noted + 1) * 60000:
			noted += 1
			print("::notice title=UI smoke::%d min: %d frames, turn %d, summons %d, attacks %d, playing %s, mode %s, music %s" % [noted, frames,
				d.turn if d != null else -1, summons, attacks, duel_screen._playing, duel_screen._mode, Game.sound.current()])
		if d == null or d.winner != "":
			break
		if duel_screen._playing:
			continue
		if not d.pending.is_empty() and d.pending.side == "player":
			if d.pending.kind == "discard":
				_check(duel_screen._mode == "discard", "discard prompt shown")
				var v: CardView = duel_screen.hand.player[0]
				duel_screen._act("player", {"kind": "discard", "uid": v.uid})
			else:
				_check(duel_screen._mode == "choose", "effect prompt shown")
				prompts[d.pending.key] = prompts.get(d.pending.key, 0) + 1
				if not duel_screen._valid.is_empty():
					# A target on the field: click the first glowing card, as a player would
					var key: String = duel_screen._valid.keys()[0]
					var parts := key.split(":")
					_check(duel_screen._choose_at(duel_screen.slot_pos(parts[0], int(parts[1]))), "clicking a glowing card answers the prompt")
					if d.pending.get("key", "") == "awaken" and duel_screen._replacing != "":   # (a lane that's taken asks once more)
						_check(duel_screen._choose_at(duel_screen.slot_pos(parts[0], int(parts[1]))) and duel_screen._replacing != "", "a second click makes room for the leader")
				else:
					var btn := _first_enabled_button(duel_screen._menu)
					_check(btn != null, "prompt has buttons")
					btn.pressed.emit()
			continue
		if d.active != "player":
			continue
		if duel_screen._mode != "idle":
			continue
		match d.phase:
			"deployment":
				if not set_activated and set_slot < 0 and set_broken > 0:
					await _set_hustle()   # (the last one was destroyed before it could be activated)
				elif not _try_activate_set() and not _try_summon():
					duel_screen._on_next()
			"brawl":
				if not _try_attack():
					duel_screen._on_next()
			_:
				duel_screen._on_next()
	await _keyword_fx()
	print("UI smoke: summons %d, attacks %d, set Hustle activated %s (destroyed first %d times), turn %d, prompts answered %s" % [
		summons, attacks, set_activated, set_broken, duel_screen.duel.turn if is_instance_valid(duel_screen) else -1, prompts])
	# (it goes by the main loop, not get_tree(): a match that ends while this waits takes the game to the post-match
	# screen, which frees this scene, and get_tree() is then null: the process would never quit)
	_end()


## The new keywords' moments (BRACE, RECKLESS, RALLY, HEIST, ECHO, DEBT, a CONFUSED attacker) played on the
## screen, and their statuses' looks (CORRODE, CONFUSE, TAUNT, SHROUD) on a card: the screen gets through them.
func _keyword_fx() -> void:
	var d: DuelState = duel_screen.duel
	var tree := Engine.get_main_loop() as SceneTree
	while is_instance_valid(duel_screen) and duel_screen._playing and d.winner == "":
		await tree.process_frame
	if d.winner != "" or not is_inside_tree():
		print("UI smoke: keyword effects skipped (the match is over)")
		return
	if duel_screen.field.player.keys().filter(func(s): return int(s) < 5).is_empty():   # (none of yours left: one comes in)
		var lane: int = d._empty_lane("player")
		var pile: Array = (d.sides.player.hand + d.sides.player.gutter + d.sides.player.deck).filter(func(x): return x.get("cardType") == "gang_member")
		if lane >= 0 and not pile.is_empty():
			d.sides.player.field[lane] = pile[0]
			d._emit("summon", {"side": "player", "slot": lane, "card": pile[0].duplicate(true)})
			duel_screen._queue.append_array(d.take_events())
			duel_screen._pump()
			while duel_screen._playing:
				await get_tree().process_frame
	var mine: Array = duel_screen.field.player.keys().filter(func(s): return int(s) < 5)
	var theirs: Array = duel_screen.field.opponent.keys().filter(func(s): return int(s) < 5)
	_check(not mine.is_empty(), "a card of yours on the field for the keyword effects")
	if mine.is_empty():
		return
	var a: int = mine[0]
	var t: int = theirs[0] if not theirs.is_empty() else a
	var card: Dictionary = duel_screen.field.player[a].card
	var own: Array = card.get("effects", [])
	card["effects"] = own + [{"when": "rescue", "do": "heal", "amount": 100}]   # (RESCUES are only shown to a side that goes by them)
	_check(duel_screen._counts_rescues("player"), "a side with a card that goes by RESCUES counts them")
	for ev in [["confused", {"side": "player", "from": a, "target": t, "card": card}],
			["brace", {"side": "opponent", "slot": t, "from_side": "player", "from": a, "amount": 300}],
			["reckless", {"side": "player", "slot": a, "amount": 500}],
			["rescue", {"side": "player", "slot": a, "card": card, "n": 2}],
			["rally", {"side": "player", "slot": a, "slots": mine, "amount": 300}],
			["heist", {"side": "player", "slot": a, "amount": 1}],
			["echo", {"side": "player", "slot": a, "card": card}],
			["echo", {"side": "player", "slot": -10, "card": card}],
			["debt", {"side": "opponent", "amount": 2}],
			["combo", {"side": "player", "slot": a, "n": 3, "card": card}],
			["combo", {"side": "player", "slot": -10, "n": 2, "card": card}],
			["negated", {"side": "player", "slot": a, "card": card, "target_side": "opponent", "target": t, "target_card": card}],
			["negated", {"side": "opponent", "slot": t, "card": card, "target_side": "player", "target": -10, "target_card": card}]]:
		d._emit(ev[0], ev[1])   # (as the rules send them)
	duel_screen._queue.append_array(d.take_events())
	duel_screen._pump()
	var frames := 0
	while duel_screen._playing and frames < 1200:
		await get_tree().process_frame
		frames += 1
	card["effects"] = own
	_check(not duel_screen._playing, "the new keywords' effects play through (%d frames)" % frames)
	var v: CardView = duel_screen.field.player[a]
	v.statuses = v.statuses + ["corrode", "confuse", "taunt", "shroud"]
	for i in 30:
		await get_tree().process_frame
	_check(is_instance_valid(v), "a card shows CORRODE, CONFUSE, TAUNT and SHROUD")
	v.statuses = v.statuses.filter(func(k): return not k in ["corrode", "confuse", "taunt", "shroud"])


func _try_summon() -> bool:
	for v in duel_screen.hand.player:
		if v.card.cardType != "gang_member" or not duel_screen._playable(v.card):
			continue
		duel_screen._open_hand_menu(v)
		_check(duel_screen._mode == "menu", "menu opens")
		var btn := _first_enabled_button(duel_screen._menu)
		_check(btn != null, "menu has an enabled option")
		btn.pressed.emit()
		_check(duel_screen._mode == "place", "slot choice after SUMMON")
		var key: String = duel_screen._valid.keys()[0]
		var slot := int(key.split(":")[1])
		duel_screen._place(slot)
		_check(duel_screen.duel.sides.player.field[slot] != null, "card is on the field")
		summons += 1
		return true
	return false


func _try_attack() -> bool:
	for slot in duel_screen.field.player:
		if not duel_screen.duel.can_attack_with("player", slot):
			continue
		var targets: Array = duel_screen.duel.attack_targets("player")
		duel_screen._on_field_click(slot)
		if duel_screen._mode == "menu":   # a card with an Activate ability asks: ATTACK or the ability
			var atk := _button_named(duel_screen._menu, "ATTACK")
			_check(atk != null, "ATTACK in the card's menu")
			atk.pressed.emit()
		_check(duel_screen._mode == "target", "targeting mode")
		var acted := true
		var picked := -99
		if duel_screen._direct_btn:
			duel_screen._direct_btn.pressed.emit()
		else:
			var key: String = duel_screen._valid.keys()[0]
			duel_screen._cancel_interaction()
			picked = int(key.split(":")[1])
			acted = duel_screen._act("player", {"kind": "attack", "from": slot, "target": picked})
		# The rules must accept the attack. (Checking has_attacked isn't enough: Hunter Lv.3, a card that
		# attacks twice each turn or one that gained an extra attack may attack again.)
		var c = duel_screen.duel.sides.player.field[slot]
		var again: bool = c != null and (c.get("effectKey") == "hunter_lv3" or int(c.get("second_attack", 0)) == duel_screen.duel.turn \
				or int(c.get("again_turn", 0)) == duel_screen.duel.turn)
		_check(acted and (c == null or c.has_attacked or again),
			"attack resolved (slot %d -> %d, acted %s, targets %s, card %s)" % [slot, picked, acted, targets, duel_screen.duel.sides.player.field[slot]])
		attacks += 1
		return true
	return false


func _button_named(n: Node, text: String) -> Button:
	if n is Button and not n.disabled and n.text.strip_edges().begins_with(text):
		return n
	for c in n.get_children():
		var b := _button_named(c, text)
		if b:
			return b
	return null


func _first_enabled_button(n: Node) -> BaseButton:
	if n is BaseButton and not n.disabled:   # (a card in a search's card picker too)
		return n
	for c in n.get_children():
		var b := _first_enabled_button(c)
		if b:
			return b
	return null


func _check(ok: bool, what: String) -> void:
	if not ok:
		push_error("UI smoke failed: " + what)
		_failed = true
		get_tree().quit(1)
