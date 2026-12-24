extends Node
## The coach's tips in a new player's first matches (scripts/duel/coach.gd): each comes up when what it's about is
## on the table, once ever, one a turn. The real duel screen, with the cards put where each tip looks for them.
## Run:  godot --headless --fixed-fps 60 --path godot res://tests/coach_test.tscn

const Coach := preload("res://scripts/duel/coach.gd")

var screen: Node
var d: DuelState
var coach: Coach
var _ok := true


func _ready() -> void:
	Game.settings_held = true
	Game.settings.coach = true
	Game.settings.coach_seen = []
	screen = load("res://scenes/duel.tscn").instantiate()
	add_child(screen)
	for i in 3600:
		await get_tree().process_frame
		if screen.duel == null or screen._playing or screen.duel.active != "player":
			continue
		if screen.duel.pending.get("key", "") == "mulligan":
			screen._pick("keep")
		elif screen.duel.pending.is_empty() and screen.duel.phase == "deployment":
			break
	d = screen.duel
	_check(d != null and d.active == "player" and d.phase == "deployment", "the player's turn came")
	screen._coach = null   # (only the one asked here)
	screen._close_tip()
	Game.settings.coach_seen = []   # (the match's own coach has spoken up already)
	coach = Coach.new(screen)

	# Each on its own: the table it needs, and it comes up; an empty table has nothing to say
	_clear()
	_check(_ids().is_empty(), "an empty table: nothing to say %s" % [_ids()])
	_hand(func(c): return str(c.get("subtype", "")) == "heavy" and int(c.get("tributeCost", 1)) == 1)
	_check(not "heavy" in _ids(), "a Heavy with nobody to give up: not yet")
	_field(2, _plain)
	d.sides.player.authority = 15
	_check("heavy" in _ids(), "a Heavy they can play")
	_clear()
	_hand(func(c): return c.get("cardType") == "ambush")
	d.sides.player.authority = 15
	_check(_ids() == ["ambush"], "an Ambush in the hand %s" % [_ids()])
	_clear()
	_hand(func(c): return c.get("cardType") == "hustle" and int(c.authority) >= 3)
	_check(_ids() == ["hustle"], "a Hustle they can't afford %s" % [_ids()])
	_clear()
	_field(2, func(c): return str(c.get("subtype", "")) == "striver" and int(c.get("level", 1)) == 1 and c.get("promotesTo") is String)
	_check("striver" in _ids(), "a Striver on the street %s" % [_ids()])
	_clear()
	_field(2, func(c): return c.get("cardType") == "gang_member" and int(c.get("level", 1)) == 1 and (c.get("effects", []) as Array).any(func(e): return str(e.get("when", "")) == "activate" and str(e.get("do", "")) == "damage" and str(e.get("if", "")) == ""))
	d.sides.player.authority = 15
	_check("activate" in _ids(), "an ability ready %s" % [_ids()])
	_clear()
	_field(2, _plain).downed = true
	_check(_ids() == ["downed"], "one of theirs Downed %s" % [_ids()])
	_clear()
	_field(2, _plain).burn = {"amt": 200, "left": 3}
	_check(_ids() == ["status"], "one of theirs BURNING %s" % [_ids()])
	_clear()
	_field(2, _plain).attack = 500
	_field(2, _plain, "opponent").attack = 2500
	_check(_ids() == ["guard"], "outgunned %s" % [_ids()])
	_clear()
	for i in DuelState.HAND_LIMIT - 1:
		_hand(_plain)
	_check(_ids() == ["hand"], "a hand nearly full %s" % [_ids()])
	_clear()
	d.sides.player.leader.influence = 1
	_check(_ids() == ["influence"], "their leader worn down %s" % [_ids()])
	d.sides.player.leader.influence = d.sides.player.leader.influence_max
	d.turn = 5
	_check(_ids() == ["awaken"], "their leader still waiting on turn 5 %s" % [_ids()])

	# Told: one a turn, once ever, on the note over the card panel
	d.turn = 7
	_field(2, _plain).downed = true
	coach.update()
	_check(screen._tip_box != null and Game.settings.coach_seen == ["downed"], "the first is told %s" % [Game.settings.coach_seen])
	screen._close_tip()
	coach.update()
	_check(screen._tip_box == null, "one a turn")
	d.turn = 9
	coach.update()
	_check(Game.settings.coach_seen == ["downed", "awaken"], "the next one next turn %s" % [Game.settings.coach_seen])
	coach.update()
	screen._close_tip()
	d.turn = 11
	coach.update()
	_check(screen._tip_box == null and Game.settings.coach_seen.size() == 2, "and none twice")
	coach.hype(1, "D")
	_check(screen._tip_box == null, "D Hype: not yet")
	coach.hype(2, "C")
	_check(screen._tip_box != null and "hype" in Game.settings.coach_seen, "C Hype: what the meter is")
	Game.player = {"level": 8}
	_check(not Coach.wanted(), "from level 8, no more")
	Game.player = {"level": 1}
	Game.settings.coach = false
	_check(not Coach.wanted(), "nor with it switched off")
	print("coach: %s" % ("all good" if _ok else "FAILED"))
	get_tree().quit(0 if _ok else 1)


func _ids() -> Array:
	return coach._tips(d).map(func(t): return t[0])


func _clear() -> void:
	for side in ["player", "opponent"]:
		for s in 10:
			d.sides[side].field[s] = null
	d.sides.player.hand.clear()
	d.sides.player.gutter.clear()
	d.sides.player.authority = 1
	d.turn = 3
	for v in screen.hand.player:
		v.queue_free()
	screen.hand.player.clear()


## A character with nothing special about it.
func _plain(c: Dictionary) -> bool:
	return c.get("cardType") == "gang_member" and str(c.get("subtype", "")) == "brawler" and (c.get("effects", []) as Array).is_empty() and not c.get("token", false)


func _card(ok: Callable) -> Dictionary:
	for id in CardDB.all():
		if ok.call(CardDB.get_card(id)):
			return d.make_card(id)
	_check(false, "a card like that in the catalogue")
	return d.make_card(CardDB.all().keys()[0])


func _hand(ok: Callable) -> void:
	var c := _card(ok)
	d.sides.player.hand.append(c)
	screen.hand.player.append(screen._new_view(c, "player", true))


func _field(slot: int, ok: Callable, side := "player") -> Dictionary:
	var c := _card(ok)
	c.deployed_turn = 1
	c.position = "atk"
	c.face_down = false
	c.downed = false
	d.sides[side].field[slot] = c
	return c


func _check(ok: bool, what: String) -> void:
	print("  ok   " if ok else "  FAIL ", what)
	_ok = _ok and ok
