extends Node
## Leaders show the attacks they've taken (scripts/duel/leader_hurt.gd), and only those: Morale lost any other way, a direct attack
## or a brawl between others leaves them as they were. The real duel screen, told what happened.
## Run:  godot --headless --fixed-fps 60 --path godot res://tests/leader_marks_test.tscn

const Hurt := preload("res://scripts/duel/leader_hurt.gd")

var screen: Node
var _bad := 0


func _ready() -> void:
	Game.settings_held = true
	Game.settings.coach = false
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
	var d: DuelState = screen.duel
	_check(d != null and d.active == "player" and d.phase == "deployment", "the player's turn came")
	_check(d.sides.player.leader_state == "dormant" and d.sides.opponent.leader_state == "dormant", "both leaders are Dormant")

	# Morale lost: a direct attack, and by itself
	for side in ["player", "opponent"]:
		screen._leader_wear(side, 1.0)       # (the CPU may have had a go at it already)
	var them: CardView = _put("opponent", 1)
	var me: CardView = _put("player", 1)
	await screen._play({"type": "clash", "side": "opponent", "from": 1, "target": DuelState.DIRECT, "att": 2000, "def": 0, "vs": "DIRECT"})
	await screen._play({"type": "damage", "side": "player", "amount": 2000, "morale": 100})
	_check(_marks("player") == 0, "a direct attack and nearly no Morale left: no marks")
	await screen._play({"type": "clash", "side": "opponent", "from": 1, "target": 1, "att": 2000, "def": 500, "vs": "ATK"})
	_check(_marks("player") == 0, "somebody else beaten in a brawl: no marks")

	# Its Influence, hit and won back
	var full := int(d.sides.player.leader.influence_max)
	_check(full > 0, "a leader has Influence")
	await screen._play({"type": "leader_hit", "side": "player", "amount": full / 2, "influence": full - full / 2})
	var half := _marks("player")
	_check(half >= 3, "half its Influence gone: marked (%d)" % half)
	_check(_marks("opponent") == 0, "and the other side's isn't")
	await screen._play({"type": "heal", "side": "player", "amount": 500, "morale": 600})
	_check(_marks("player") == half, "Morale won back doesn't mend it")
	await screen._play({"type": "leader_heal", "side": "player", "amount": full / 2, "influence": full})
	_check(_marks("player") == 0, "Influence won back does")

	# On the field: attacked and holding, then beaten
	var card: Dictionary = d.sides.player.leader.duplicate(true)
	await screen._play({"type": "awaken", "side": "player", "slot": 3, "card": card})
	_check(_marks("player") == 0, "it takes the field as it was")
	await screen._play({"type": "clash", "side": "opponent", "from": 1, "target": 3, "att": 500, "def": 2000, "vs": "ATK"})
	_check(_marks("player") == 1, "an attack held off: one mark (%d)" % _marks("player"))
	await screen._play({"type": "clash", "side": "player", "from": 3, "target": 1, "att": 2000, "def": 500, "vs": "ATK"})
	_check(_marks("player") == 1, "its own attack leaves none")
	await screen._play({"type": "clash", "side": "opponent", "from": 1, "target": 3, "att": 3000, "def": 2000, "vs": "ATK"})
	_check(_marks("player") == 4, "beaten: three more (%d)" % _marks("player"))
	_check(is_instance_valid(them) and is_instance_valid(me), "the others are still there")
	print("leaders' marks: all good" if _bad == 0 else "%d wrong" % _bad)
	get_tree().quit(0 if _bad == 0 else 1)


## Somebody on the field, whoever: only for show.
func _put(side: String, slot: int) -> CardView:
	if screen.field[side].has(slot):
		return screen.field[side][slot]
	var c: Dictionary = {}
	for x in CardDB.all().values():
		if str(x.get("cardType", "")) == "gang_member":
			c = x.duplicate(true)
			break
	c.uid = 9000 + slot + (100 if side == "player" else 0)
	var v: CardView = screen._new_view(c, side, true)
	v.position = screen.slot_pos(side, slot)
	v.home = v.position
	screen.field[side][slot] = v
	return v


## The marks it shows on its card, and that its plate's picture has as many.
func _marks(side: String) -> int:
	var uid := int(screen._leader_seen[side].uid)
	var on: Array = [screen.leaders.get(side)] + screen.field[side].values()
	var n := -1
	for v in on:
		if v != null and is_instance_valid(v) and v.uid == uid:
			var m = v.face_material().get_shader_parameter("hurt_n")
			n = int(m) if m != null else 0
	var left := Hurt.marks(screen._leader_left[side])
	_check(n == left or (n == 0 and not ResourceLoader.exists(Hurt.SHEET)), "%s: its card shows what's been counted (%d, %d)" % [side, n, left])
	return left


func _check(right: bool, what: String) -> void:
	if not right:
		_bad += 1
		print("FAIL ", what)
