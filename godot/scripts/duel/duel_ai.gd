class_name DuelAI
extends RefCounted
## CPU player. choose() returns the next action for DuelState.do_action(), one at a time,
## so the screen can animate each step.

const SLOT_ORDER := [2, 1, 3, 0, 4]   # deploy toward the middle first
const NO_TARGET := -99


## The starter decks used until the client loads real decks from the server
## (same as _buildTestDeck in DuelScene.js: Lv.1 characters plus all Hustle/Ambush cards).
static func test_setup() -> Dictionary:
	var base: Array = []
	var hideout: Array = []
	var leader := ""
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if c.get("token", false):   # (made only by effects)
			continue
		match c.cardType:
			"leader":
				if leader == "":
					leader = id
			"gang_member":
				if int(c.level) == 1:
					base.append(id)
				else:   # (two of each, like the deck: a Striver can't promote without its next level waiting)
					hideout.append_array([id, id])
			_:
				base.append(id)
	var deck: Array = []
	for i in 2:
		deck.append_array(base)
	return {
		"decks": {"player": deck.duplicate(), "opponent": deck.duplicate()},
		"hideouts": {"player": hideout.duplicate(), "opponent": hideout.duplicate()},
		"leaders": {"player": leader, "opponent": leader},
	}

## Difficulty (same as DuelAI.js): "easy" misses attacks, picks the first target that works, deploys by
## raw strength and never sacrifices; "normal" deploys (or stands up) attackers that can beat something
## this turn, attacks leaders to fulfil a Striver's promotion, takes even trades when it's behind and pays
## an Activate ability's sacrifice with a Downed character; "hard" also sacrifices more readily, takes even
## trades that cost it the weaker card, keeps its Ambushes for attacks that would hurt, picks the best
## attack of all and braces before its turn ends.
const LEVELS := ["easy", "normal", "hard"]


static func choose(d: DuelState, side: String, level := "normal") -> Dictionary:
	if d.winner != "":
		return {}
	if not d.pending.is_empty():
		if d.pending.side != side:
			return {}
		if d.pending.kind == "discard":
			return {"kind": "discard", "uid": _weakest(d.sides[side].hand).uid}
		if level == "hard" and d.pending.get("key") == "ambush" and d.pending.options.any(func(o): return o.id == "no") \
				and not _attack_hurts(d, side):
			return {"kind": "choose", "option": "no"}   # this attack fails anyway: keep the Ambush
		if d.pending.get("key") == "mulligan" and level != "easy":
			return {"kind": "choose", "option": _redraw(d.sides[side].hand)}
		# Prompts list their options best-first for the deciding side
		return {"kind": "choose", "option": d.pending.options[0].id}
	if d.active != side:
		return {}
	for b in DuelState.BACK:   # (a Continuous Ambush: on as soon as it can be)
		if d.can_flip(side, b):
			return {"kind": "flip", "slot": b}
	var a := {}
	match d.phase:
		"deployment":
			a = _deploy(d, side, level)
		"brawl":
			a = _brawl(d, side, level)
		"regroup":
			if level == "hard":
				a = _brace(d, side)
	return a if not a.is_empty() else {"kind": "next"}


## The opening hand: what costs 4 Authority or more goes back for something to play in the first turns; with no character
## for 2 or less, 3 and up. (Tried over 100,000 matches: it wins more than keeping them or than sending back only the
## dearest, and keeps the clans even.) Same as redraw in DuelAI.js.
static func _redraw(hand: Array) -> String:
	var early: bool = hand.any(func(c): return c.cardType == "gang_member" and int(c.authority) <= 2)
	var back: Array = hand.filter(func(c): return int(c.authority) >= (4 if early else 3))
	return "keep" if back.is_empty() else "redraw:" + ",".join(back.map(func(c): return str(int(c.uid))))


## Hard, before ending its turn: characters in ATK that would lose to an enemy that can attack
## next turn switch to DEF, so a lost brawl costs no Morale. Same as brace in DuelAI.js.
static func _brace(d: DuelState, side: String) -> Dictionary:
	var danger := 0
	for foe in d.foes_of(side):
		for e in d.characters(foe):
			if not e.card.downed and not e.card.get("face_down", false):
				danger = maxi(danger, int(e.card.attack))
	for slot in DuelState.FRONT:
		var c = d.card_at(side, slot)
		if c != null and c.position == "atk" and c.get("cardType") != "leader" and danger > int(c.attack) and d.can_change_position(side, slot):
			return {"kind": "position", "slot": slot}
	return {}


## A Hustle whose effects only take cards (PLUNDER from a hand, deck or Gutter) or SILENCE, so it does
## nothing for the board this turn (cardsOnly in DuelAI.js).
static func _cards_only(c: Dictionary) -> bool:
	var effects: Array = c.get("effects", []) if c.get("effects") is Array else []
	if effects.is_empty():
		return false
	for e in effects:
		var what := str(e.get("do", ""))
		if not ((what == "plunder" and str(e.get("from", "")) != "field") or what == "silence"):
			return false
	return true


static func _deploy(d: DuelState, side: String, level: String) -> Dictionary:
	var s: Dictionary = d.sides[side]
	for slot in DuelState.FRONT:
		if d.can_promote(side, slot):
			return {"kind": "promote", "slot": slot}
	var act := _activation(d, side, level)
	if not act.is_empty():
		return act
	# A Hustle that only takes cards or SILENCEs waits while a character could take an empty lane (board first)
	var lanes: Array = SLOT_ORDER.filter(func(i): return s.field[i] == null)
	var deployable := false
	if not lanes.is_empty():
		for h in s.hand:
			if d.can_summon(side, h, lanes[0]):
				deployable = true
				break
	for c in s.hand:
		if d.can_hustle(side, c) and _hustle_useful(d, side, c) and not (deployable and level != "easy" and _cards_only(c)):
			return {"kind": "hustle", "uid": c.uid}
	# A Hustle it set on an earlier turn, once it would do something
	for slot in DuelState.BACK:
		var c = s.field[slot]
		if d.set_hustle_slot(side, c) == slot and d.can_hustle(side, c) and _hustle_useful(d, side, c):
			return {"kind": "hustle", "uid": c.uid}
	var threat := _threat(d, side)
	if level != "easy":
		# Stand up a defender that now out-muscles everything the opponent shows, or that can beat
		# something this turn (or fulfil its promotion by attacking a leader)
		var back := _behind(d, side)
		for e in d.characters(side):
			var c: Dictionary = e.card
			if c.position == "def" and d.can_change_position(side, e.slot) \
					and (c.attack > threat or _has_prey(d, side, int(c.attack), back) or _leader_promotion(d, side, c)):
				return {"kind": "position", "slot": e.slot}

		# A Heavy is worth a sacrifice when it's clearly worth more than the characters we'd give up
		var heavy = null
		for c in s.hand:
			if DuelState.needs_tribute(c) and d.can_summon_somewhere(side, c) and (heavy == null or _deploy_value(c) > _deploy_value(heavy)):
				heavy = c
		if heavy != null:
			# Its sacrifices: the characters least worth keeping (ties: the leftmost lane)
			var n := DuelState.tributes_for(heavy)
			var fodder: Array = d.characters(side).filter(func(e): return d.can_sacrifice(side, e.slot)) 				.map(func(e): return {"slot": e.slot, "v": _keep_value(e.card)})
			fodder.sort_custom(func(x, y): return x.v < y.v or (x.v == y.v and x.slot < y.slot))
			fodder = fodder.slice(0, n)
			var given := 0
			for f in fodder:
				given += int(f.v)
			var margin := 300 if level == "hard" else 600
			if fodder.size() == n and _deploy_value(heavy) >= given + margin:
				return {"kind": "summon", "uid": heavy.uid, "slot": fodder[0].slot, "tributes": fodder.map(func(f): return f.slot),
					"position": _deploy_position(d, side, heavy, threat, level)}

	var free := SLOT_ORDER.filter(func(i): return s.field[i] == null)
	if not free.is_empty():
		var best = null
		for c in s.hand:
			if d.can_summon(side, c, free[0]):
				if level == "easy":
					best = c
					break
				if best == null or _deploy_value(c) > _deploy_value(best):
					best = c
		if best != null:
			return {"kind": "summon", "uid": best.uid, "slot": free[0], "position": _deploy_position(d, side, best, threat, level)}
	elif level != "easy":
		# Front row full: deploy over the character least worth keeping, for a clearly stronger one
		# (a Downed one counts half: it stands back up, if it isn't finished off first)
		var worth := func(c: Dictionary) -> int: return int(c.attack) / 2 if c.downed else _keep_value(c)
		var mine: Array = d.characters(side).filter(func(e): return d.can_sacrifice(side, e.slot)) 			.map(func(e): return {"slot": e.slot, "v": worth.call(e.card)})
		mine.sort_custom(func(x, y): return x.v < y.v or (x.v == y.v and x.slot < y.slot))
		if not mine.is_empty():
			var weakest: Dictionary = mine[0]
			var best = null
			for c in s.hand:
				if d.can_summon(side, c, weakest.slot, weakest.slot) and (best == null or _deploy_value(c) > _deploy_value(best)):
					best = c
			if best != null and _deploy_value(best) >= int(weakest.v) + (400 if level == "hard" else 800):
				return {"kind": "summon", "uid": best.uid, "slot": weakest.slot, "tributes": [weakest.slot],
					"position": _deploy_position(d, side, best, threat, level)}

	for slot in DuelState.BACK:
		if s.field[slot] == null:
			# Ambushes first; then a Hustle it couldn't use now, to activate when it would do something
			for kind in ["ambush", "hustle"]:
				for c in s.hand:
					if c.cardType == kind and d.can_set(side, c, slot):
						return {"kind": "set", "uid": c.uid, "slot": slot}
			break
	return {}


## Activated abilities (Card Forge "Activate"): use one when it has something to work on and its
## cost is cheap enough. It sacrifices only a Downed character (Hard: or a weak one), and only gives up an attack
## ("exhaust") with a character that can't attack anyway.
## Whether the attack on one of side's characters (an Ambush may answer it) would beat it.
static func _attack_hurts(d: DuelState, side: String) -> bool:
	var ctx: Dictionary = d._attack_ctx
	if ctx.is_empty() or ctx.foe != side:
		return true
	var df = d.card_at(side, int(ctx.target))
	if df == null:
		return true
	var guard: int = df.defense if df.downed or df.position == "def" else df.attack
	return int(ctx.att.attack) + int(ctx.bonus) >= guard


## An effect on every character (target "all") from the card in slot: worth it when it hits more of
## the opponents' characters than the CPU's own (not counting that card). Same as allWorth in DuelAI.js.
static func _all_worth(d: DuelState, side: String, slot: int) -> bool:
	var mine := d.characters(side).filter(func(x): return x.slot != slot and not d.in_stasis(x.card)).size()
	var theirs := d._enemy_chars(side).filter(func(x): return not d.in_stasis(x.card)).size()
	return theirs > mine


static func _activation(d: DuelState, side: String, level := "normal") -> Dictionary:
	var s: Dictionary = d.sides[side]
	for slot in DuelState.FRONT:
		for k in d.activations(side, slot):
			var e: Dictionary = d.activate_groups(d.card_at(side, slot))[k - 1][0]
			var n: int = maxi(1, int(e.get("cost_n", 1)))
			var cost := str(e.get("cost", ""))
			if not d.fx_has_targets(side, slot, e):
				continue
			if str(e.get("target", "")) == "all" and not _all_worth(d, side, slot):
				continue
			if cost == "sacrifice":
				# When the one it would give up (the weakest, as the prompt offers) is Downed (Hard: or weak)
				if level == "easy":
					continue
				var mine: Array = d.characters(side).filter(func(x): return x.slot != slot)
				mine.sort_custom(func(a, b): return DuelState._attack_value(a.card) < DuelState._attack_value(b.card) \
					or (DuelState._attack_value(a.card) == DuelState._attack_value(b.card) and a.slot < b.slot))
				if mine.is_empty() or _keep_value(mine[0].card) > (600 if level == "hard" else -1):
					continue
			if cost == "morale" and s.morale <= n * 3:
				continue
			if cost == "discard" and s.hand.size() < n + 2:
				continue
			if cost == "exhaust" and (d.phase != "brawl" or d.can_attack_with(side, slot)):
				continue
			return {"kind": "activate", "slot": slot, "fx": k}
	# Gutter abilities: the same checks (exile_self, the card leaving the game, is always worth it)
	for g in s.gutter:
		for k in d.gutter_activations(side, int(g.uid)):
			var e: Dictionary = d.fx_groups(g, "gutter")[k - 1][0]
			var n: int = maxi(1, int(e.get("cost_n", 1)))
			var cost := str(e.get("cost", ""))
			if str(e.get("target", "")) == "all" and not _all_worth(d, side, DuelState.NO_SLOT):
				continue
			if cost == "sacrifice":
				if level == "easy":
					continue
				var mine: Array = d.characters(side)
				mine.sort_custom(func(a, b): return DuelState._attack_value(a.card) < DuelState._attack_value(b.card) \
					or (DuelState._attack_value(a.card) == DuelState._attack_value(b.card) and a.slot < b.slot))
				if mine.is_empty() or _keep_value(mine[0].card) > (600 if level == "hard" else -1):
					continue
			if cost == "morale" and s.morale <= n * 3:
				continue
			if cost == "discard" and s.hand.size() < n + 2:
				continue
			return {"kind": "gutter", "uid": int(g.uid), "fx": k}
	return {}


static func _brawl(d: DuelState, side: String, level: String) -> Dictionary:
	# Maya Lv.3 buffs an ally before the punches start
	for slot in DuelState.FRONT:
		if d.can_use_ability(side, slot):
			return {"kind": "ability", "slot": slot}
	var act := _activation(d, side, level)
	if not act.is_empty():
		return act
	# Easy and Normal take the first attacker's best hit; Hard picks the best hit of all
	var plan := {}
	var plan_score := 0.0
	var back := level != "easy" and _behind(d, side)
	for slot in DuelState.FRONT:
		if not d.can_attack_with(side, slot):
			continue
		if level == "easy" and _roll(d, side, slot) < 35:
			continue   # an easy CPU sometimes forgets to attack
		var att: Dictionary = d.card_at(side, slot)
		var best := NO_TARGET
		var best_foe := ""
		var best_score := 0.0
		for foe in d.foes_of(side):
			# FFA: a little extra for hitting whoever is weakest, so the CPU closes players out
			var focus: float = (6000.0 - d.sides[foe].morale) / 6000.0 if d.ffa else 0.0
			for t in d.attack_targets(side, foe, slot):
				var score := 0.0
				if t == DuelState.DIRECT:
					# Finish the game (or a player) if this hit does it; otherwise chip their morale
					score = 100.0 if att.attack >= d.sides[foe].morale else 2.5 + att.attack / 2000.0 + focus
				elif t == DuelState.LEADER:
					# Knock out a dormant leader when one hit does it (−1000 morale, no Dormant bonus);
					# chipping its Influence is a last resort
					score = 4.0 if att.attack >= d.sides[foe].leader.influence else 0.5
					# A Striver whose promotion is "attacks a leader" (Malachar): worth more than most hits
					if level != "easy" and _leader_promotion(d, side, att):
						score = maxf(score, 3.5)
				else:
					score = _target_score(att, d.card_at(foe, t), level, back)
					if score > 0.0:
						score += focus * 0.5
				if score > best_score:
					best_score = score
					best = t
					best_foe = foe
					if level == "easy":
						break
			if level == "easy" and best != NO_TARGET:
				break
		var hit := {"kind": "attack", "from": slot, "target": best}
		if d.ffa:
			hit.foe = best_foe
		if best != NO_TARGET and level != "hard":
			return hit
		if best != NO_TARGET and best_score > plan_score:
			plan_score = best_score
			plan = hit
	return plan


## How much the CPU wants to attack this enemy character (0 = not worth it).
static func _target_score(att: Dictionary, df: Dictionary, level: String, back := false) -> float:
	var score := 0.0
	if df.face_down:
		score = 1.0 if att.attack >= 1600 else 0.0   # unknown DEF: only strong attackers try
	elif df.downed:
		score = 3.0 if att.attack > df.defense else 0.0
	elif df.position == "def":
		score = 2.0 if att.attack > df.defense else 0.0
	elif att.attack > df.attack:
		score = 2.0 + (att.attack - df.attack) / 1000.0
	elif level == "hard" and att.attack == df.attack and att.base_attack < df.base_attack:
		score = 1.5   # both go Down: a trade that costs us the weaker card
	elif back and att.attack == df.attack:
		score = 1.2   # behind: an even trade (both go Down) still thins their side
	if df.get("shield", false):
		score *= 0.5   # the hit only pops the shield
	return score


## How much a character is worth keeping (lowest = the first to sacrifice for a Heavy).
## What a card from the hand is worth on the field (same as deployValue in DuelAI.js): its ATK, or
## most of its DEF for a wall, plus a little for a Guard and for what it does when deployed.
static func _deploy_value(c: Dictionary) -> int:
	var v: int = maxi(int(c.get("base_attack", 0)), int(c.get("base_defense", 0)) * 4 / 5)
	var fx: Array = c.get("effects", []) if c.get("effects") is Array else []
	if fx.any(func(e): return e is Dictionary and str(e.get("when", "")) == "passive" and str(e.get("do", "")) in ["guard", "taunt"]):
		v += 300
	if fx.any(func(e): return e is Dictionary and str(e.get("when", "")) == "deploy"):
		v += 300
	return v


## ATK unless it can't stand up to the biggest threat; a clear wall (DEF at least twice ATK) always DEF.
## Above Easy, also ATK when it can beat something this turn (a trade, like a person would make) or
## fulfil its promotion by attacking a leader. Same as deployPosition in DuelAI.js.
static func _deploy_position(d: DuelState, side: String, c: Dictionary, threat: int, level: String) -> String:
	var atk := int(c.get("base_attack", 0))
	if int(c.get("base_defense", 0)) >= atk * 2:
		return "def"
	if atk >= threat:
		return "atk"
	if level != "easy" and (_has_prey(d, side, atk, _behind(d, side)) or _leader_promotion(d, side, c)):
		return "atk"
	return "def"


## Whether a character with this ATK could beat one of the opponents' this turn (or hit them directly);
## back (behind): an even trade counts too. Same as hasPrey in DuelAI.js.
static func _has_prey(d: DuelState, side: String, atk: int, back: bool) -> bool:
	if d.no_attacks_yet():
		return false
	for foe in d.foes_of(side):
		for t in d.attack_targets(side, foe):
			if t == DuelState.DIRECT:
				return true
			if t == DuelState.LEADER:
				continue
			var df = d.card_at(foe, t)
			if df == null or df.face_down or df.get("shield", false):
				continue
			var guard: int = int(df.defense) if df.downed or df.position == "def" else int(df.attack)
			if atk > guard or (back and atk == guard and not df.downed and df.position != "def"):
				return true
	return false


## A Striver that promotes when it attacks a leader (Malachar), its next level waiting, with a leader
## it can attack this turn. Same as leaderPromotion in DuelAI.js.
static func _leader_promotion(d: DuelState, side: String, c: Dictionary) -> bool:
	var fx: Array = c.get("effects", []) if c.get("effects") is Array else []
	if str(c.get("subtype", "")) != "striver" or not fx.any(func(e): return e is Dictionary \
			and str(e.get("when", "")) == "attack_leader" and str(e.get("do", "")) == "promote"):
		return false
	if d.no_attacks_yet() or not d._next_in_hideout(side, c):
		return false
	return d.foes_of(side).any(func(f): return d.leader_dormant(f))


## Whether the CPU is losing: less Morale than an opponent, or less standing ATK on its side than
## one of theirs. Same as behind in DuelAI.js.
static func _behind(d: DuelState, side: String) -> bool:
	var power := func(who: String) -> int:
		var n := 0
		for e in d.characters(who):
			if not e.card.downed:
				n += int(e.card.attack)
		return n
	var mine: int = power.call(side)
	for f in d.foes_of(side):
		if d.sides[f].morale > d.sides[side].morale or power.call(f) > mine:
			return true
	return false


static func _keep_value(c: Dictionary) -> int:
	if c.downed:
		return -1
	var v: int = c.attack
	if c.has("poison") or c.has("bleed"):
		v -= 500
	return v


## A repeatable 0-99 "dice roll" (the server's CPU must make the same choices).
static func _roll(d: DuelState, side: String, slot: int) -> int:
	return (d.turn * 37 + slot * 53 + d.sides[side].hand.size() * 17) % 100


## The strongest face-up attacker the opponent shows.
static func _threat(d: DuelState, side: String) -> int:
	var threat := 0
	for foe in d.foes_of(side):
		for e in d.characters(foe):
			if e.card.position == "atk" and not e.card.downed and not e.card.face_down:
				threat = maxi(threat, e.card.attack)
	return threat


## A Card Forge Hustle is worth playing now if at least one of its effects would do something
## (buffing allies needs allies, hitting enemies needs enemies). Hand-written Hustles: always.
## Swapping its ATK and DEF lowers what an attacker must beat (its ATK when it stands in ATK
## position, its DEF in DEF or Downed). Same as swapWeakens in DuelAI.js.
static func _swap_weakens(c: Dictionary) -> bool:
	return c.attack < c.defense if c.position == "def" or c.downed else c.defense < c.attack


static func _hustle_useful(d: DuelState, side: String, c: Dictionary) -> bool:
	var effects: Array = c.get("effects", [])
	if effects.is_empty():
		return true
	var foes := d.foes_of(side)
	var allies := d.characters(side).filter(func(e): return not d.in_stasis(e.card))
	var enemies := d._enemy_chars(side).filter(func(e): return not d.in_stasis(e.card))
	var worth := func(x): return 0 if x.card.get("token", false) else int(x.card.get("attack", 0))
	for e in effects:
		if e.get("if_done", false):   # ("If you do, ...": nothing by itself, but one that costs a better character than it takes isn't worth it)
			if str(e.get("do", "")) == "ko" and str(e.get("target", "")) == "ally" and not allies.is_empty() \
					and allies.map(worth).min() >= maxi(0, 0 if enemies.is_empty() else enemies.map(worth).max()):
				return false
			continue
		var what := str(e.get("do", ""))
		match str(e.get("target", "")):
			"ally", "allies":
				if what == "stand":
					if allies.any(func(x): return x.card.downed):
						return true
				elif what == "cleanse":   # (STASIS too)
					if d.characters(side).any(func(x): return d._afflicted(x.card)):
						return true
				elif not allies.is_empty():
					return true
			"enemy", "enemies":
				if what == "swap":   # (only when it makes them easier to beat)
					if enemies.any(func(x): return _swap_weakens(x.card)):
						return true
				elif not enemies.is_empty():
					return true
			"all":   # (everyone's characters: worth it when it hits more of theirs than ours)
				if enemies.size() > allies.size():
					return true
			_:
				if what == "discard":
					if foes.any(func(f): return not d.sides[f].hand.is_empty()):
						return true
				else:
					return true
	return false


static func _weakest(hand: Array) -> Dictionary:
	var worst: Dictionary = hand[0]
	for c in hand:
		if c.authority * 1000 + c.base_attack < worst.authority * 1000 + worst.base_attack:
			worst = c
	return worst
