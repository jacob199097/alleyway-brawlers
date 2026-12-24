extends RefCounted
## The coach's tips in a new player's first matches (1v1, until level LEVELS): what the tutorial leaves out,
## said when it first matters (a Heavy they can afford, an ability glowing teal, a character of theirs Downed...).
## Each once per device, one a turn at most, in the note over the card panel (duel.gd _tip_panel), with a ring on
## the card it's about. Off in Settings (Gameplay): settings.coach; the ones already told: settings.coach_seen.
## duel.gd asks for one whenever it's the player's move (update) and when the crowd's Hype rises (hype).

const LEVELS := 8
const Keywords := preload("res://scripts/keywords.gd")

var screen: Node       # duel.gd
var _told_turn := -1   # one a turn


func _init(duel_screen: Node) -> void:
	screen = duel_screen


static func wanted() -> bool:
	return bool(Game.settings.get("coach", true)) and int(Game.player.get("level", 1)) < LEVELS


## The player's move: is there something worth telling them?
func update() -> void:
	var d: DuelState = screen.duel
	if d.turn == _told_turn or screen._tip_box != null or not d.pending.is_empty() or d.active != "player":
		return
	for t in _tips(d):
		if not _seen(t[0]) and _tell(t):
			return


## The crowd's Hype reached a rank (from C: by then it's worth knowing what it is).
func hype(rank: int, letter: String) -> void:
	if rank < 2 or _seen("hype") or screen._tip_box != null:
		return
	_tell(["hype", "THE CROWD", "They like that! The meter is your Hype: %s now, S at best. Big hits, KOs, combos and Ambushes raise it, and it cools at the end of your turn. The best rank you reach pays extra Karat after the match." % letter, null])


func _seen(id: String) -> bool:
	return id in (Game.settings.get("coach_seen", []) as Array)


func _tell(t: Array) -> bool:
	_told_turn = screen.duel.turn
	Game.set_setting("coach_seen", (Game.settings.get("coach_seen", []) as Array) + [t[0]])
	screen._tip_panel("COACH  ·  " + str(t[1]), UI.touch_words(str(t[2])), UI.GOLD)
	if t[3] is Node2D and is_instance_valid(t[3]):
		for i in 3:
			screen.get_tree().create_timer(0.1 + i * 0.45).timeout.connect(func():
				if is_instance_valid(t[3]) and is_instance_valid(screen):
					screen._ring(t[3].position, UI.GOLD, 1.0))
	return true


## Everything there is to say right now, what matters most first: [id, heading, text, the card it's about].
func _tips(d: DuelState) -> Array:
	var out: Array = []
	var me: Dictionary = d.sides.player
	var deploy := d.can_deploy_now("player")
	var fighters: Array = DuelState.FRONT.filter(func(s): return me.field[s] != null)
	for v in screen.hand.player:
		var c: Dictionary = v.card
		var n := DuelState.tributes_for(c)
		if n > 0 and deploy and d.cost_of("player", c) <= int(me.authority) and fighters.size() >= n:
			out.append(["heavy", "HEAVIES", "%s is a Heavy. It costs Authority and %s: they go to the Gutter, and it takes one of their lanes. The biggest hitters all work like this, so give up your weakest or a Downed one." % [
				c.name, "one of your characters" if n == 1 else "%d of your characters" % n], v])
	for s in fighters:
		if not d.activations("player", s).is_empty():
			out.append(["activate", "ABILITIES", "%s is glowing teal: it has an ability ready. Click it and choose ACTIVATE. You can use it once every turn." % me.field[s].name, screen.field.player.get(s)])
	if screen._gutter_glow:
		out.append(["gutter", "THE GUTTER", "Your Gutter is glowing teal: a card in there still has something to give. Click the Gutter, then USE under the card.", null])
	for s in fighters:
		var c: Dictionary = me.field[s]
		if c.downed:
			out.append(["downed", "DOWNED", "%s is down: on its side, its effects off, and one more hit is a K.O. It gets back up by itself after a full round, so give them something else to worry about." % c.name, screen.field.player.get(s)])
	for s in fighters:
		for kw in d.statuses(me.field[s]):
			var what: Array = Keywords.LIST.get(str(kw).to_upper(), [])
			if not what.is_empty() and not str(kw) in ["taunt", "shroud", "flying", "shield", "equip"]:
				out.append(["status", str(kw).to_upper(), "%s: %s\n\nHover any card to read what's on it." % [me.field[s].name, what[1]], screen.field.player.get(s)])
				break
	if deploy:
		var mine := _best(d, "player")
		var theirs := _best(d, "opponent")
		var weak: Array = fighters.filter(func(s): return d.can_change_position("player", s) and me.field[s].position == "atk")
		if theirs > mine and not weak.is_empty():
			out.append(["guard", "OUTGUNNED?", "Their %d ATK beats anything you have. Click a character and CHANGE TO DEF: they'd have to beat its DEF, and you lose no Morale if it falls." % theirs, screen.field.player.get(weak[0])])
	for s in fighters:
		var c: Dictionary = me.field[s]
		if str(c.get("subtype", "")) == "striver" and not c.face_down and c.get("promotesTo") is String and str(c.promotesTo) != "":
			out.append(["striver", "STRIVERS", "%s can climb. Its card says what makes it PROMOTE: do that, and its next level steps out of your Hideout and takes its place." % c.name, screen.field.player.get(s)])
	for v in screen.hand.player:
		if str(v.card.get("cardType", "")) == "ambush" and DuelState.BACK.any(func(s): return d.can_set("player", v.card, s)):
			out.append(["ambush", "AMBUSHES", "%s is an Ambush. Set it face-down before you end your turn: when they attack, you choose whether to spring it." % v.card.name, v])
		elif str(v.card.get("cardType", "")) == "hustle" and int(me.authority) < d.cost_of("player", v.card) and DuelState.BACK.any(func(s): return d.can_set("player", v.card, s)):
			out.append(["hustle", "SET IT DOWN", "Can't afford %s yet? A Hustle can be set face-down for free, and paid for on the turn you use it." % v.card.name, v])
	if me.hand.size() >= DuelState.HAND_LIMIT - 1:
		out.append(["hand", "A FULL HAND", "You can keep %d cards. Any more than that go to the Gutter when your turn ends, so spend some." % DuelState.HAND_LIMIT, null])
	var l = me.get("leader")
	if l is Dictionary and str(me.leader_state) == "dormant":
		if int(l.influence) * 2 <= int(l.get("influence_max", l.influence)):
			out.append(["influence", "YOUR LEADER", "They're wearing %s down. At 0 Influence it's out for good. Keep them busy elsewhere, or get it Awakened first." % l.name, screen.leaders.get("player")])
		elif d.turn >= 5:
			out.append(["awaken", "YOUR LEADER", "%s is still waiting. Hover it: the card says what makes it AWAKEN. Aim for that, and it joins the fight at full strength." % l.name, screen.leaders.get("player")])
	return out


## The highest ATK a side has standing.
func _best(d: DuelState, side: String) -> int:
	var best := 0
	for s in DuelState.FRONT:
		var c = d.sides[side].field[s]
		if c != null and not c.downed and not c.face_down:
			best = maxi(best, int(c.attack))
	return best
