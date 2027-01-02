## What an attack would do, worked out from what the attacking player can see and changing nothing: the numbers that would
## meet, who goes down, the Morale lost. It follows _atk_go, _atk_brawl and _atk_clash in duel_state.gd (change them together:
## tests/forecast_test.gd plays thousands of attacks and compares). What it can't know it says: `luck` (a coin or die has a
## say), `maybe` (an effect goes off that could change things), `hidden` (face-down cards that could be an Ambush).
extends RefCounted


## {} when there's no such attack. result: what happens to the target ("ko", "down", "saved": it's shielded or can't be
## Downed, "blocked", "lost": the attacker loses, "tie", "direct", "influence", "leader_down"); mine: what happens to the attacker
## ("", "down", "ko"); hurt / cost: Morale the target's side / the attacker's side loses; win: that takes the last of it.
static func of(d: DuelState, side: String, from: int, target: int, foe: String) -> Dictionary:
	var att = d.card_at(side, from)
	if att == null or not d.sides.has(foe):
		return {}
	var out := {"att": 0, "def": 0, "vs": "ATK", "result": "", "mine": "", "hurt": 0, "cost": 0, "win": false, "luck": false,
		"maybe": false, "hidden": false}
	if int(att.get("blind_until", 0)) >= d.turn or int(att.get("confuse_until", 0)) >= d.turn:
		out.luck = true
	var def = d.card_at(foe, target) if target >= 0 else null
	if target >= 0 and (def == null or def.get("face_down", false)):
		return {}
	var at_leader: bool = target == DuelState.LEADER or (def != null and def.get("cardType") == "leader")
	var bonus := 0
	var pierce: bool = not d._passive(side, from, att, "pierce").is_empty() or d.rules.get("pierce", false)
	var reckless := d._passive(side, from, att, "reckless")
	if not reckless.is_empty():
		bonus += maxi(0, int(reckless.get("amount", 0)))
	for when in (["attack", "attack_leader"] if at_leader else ["attack"]):
		var k := 0
		for e in d._fx(att, when):
			k += 1
			var buff := _self_buff(e)
			var late: bool = buff and str(e.get("if", "")) != "" and when == "attack"   # (by the defender: only in a brawl)
			if late and def == null:
				continue
			if not d._fx_cond(side, from, e, def) or not _due(d, att, "%s%d" % [when, k], e, late):
				continue
			if _chancy(e):
				out.luck = true
			elif buff:
				bonus += int(d._scaled(side, from, e).get("atk", 0))
			elif str(e.get("do", "")) == "pierce":
				pierce = true
			else:
				out.maybe = true
	if DuelState.is_lion(att):
		bonus += int(d.sides[side].get("brutus_bonus", 0))

	if target == DuelState.DIRECT:
		out.vs = "DIRECT"
		out.att = maxi(0, int(att.attack) + bonus + int(d._arena().get("direct", 0)) + int(d._weather().get("direct", 0)))
		out.result = "direct"
		out.hurt = _through(d, foe, out.att)
	elif target == DuelState.LEADER:
		var leader = d.sides[foe].leader
		if leader == null:
			return {}
		out.vs = "INFLUENCE"
		out.att = maxi(0, int(att.attack) + bonus)
		out.def = int(leader.get("influence", 0))
		out.result = "leader_down" if out.att >= out.def else "influence"
	else:
		_brawl(d, out, side, from, att, foe, target, def, bonus, pierce)
	out.win = out.hurt > 0 and int(d.sides[foe].morale) <= out.hurt
	# RECKLESS: it goes down after, if it's still up (and the match isn't over)
	if not out.win and not reckless.is_empty() and out.mine == "" and not d._stays_up(side, from, att):
		out.mine = "down" if d._passive(side, from, att, "brittle").is_empty() else "ko"
	return out


static func _brawl(d: DuelState, out: Dictionary, side: String, from: int, att: Dictionary, foe: String, target: int, def: Dictionary,
		bonus: int, pierce: bool) -> void:
	var def_atk := 0
	var def_def := 0
	var k := 0
	for e in d._fx(def, "defend"):
		k += 1
		if not d._fx_cond(foe, target, e, att) or not _due(d, def, "defend%d" % k, e):
			continue
		if _chancy(e):
			out.luck = true
		elif _self_buff(e):
			var se := d._scaled(foe, target, e)
			def_atk += int(se.get("atk", 0))
			def_def += int(se.get("def", 0))
		else:
			out.maybe = true
	# (another of theirs, or a card in their back row, may step in)
	for b in DuelState.BACK:
		var c = d.card_at(foe, b)
		if c != null and c.get("face_down", false):
			out.hidden = true
		elif c != null and c.get("cardType") == "ambush" and not d._fx(c, "defend").is_empty():
			out.maybe = true
	for x in d.characters(foe):
		if x.slot != target and not d._fx(x.card, "ally_attacked").is_empty():
			out.maybe = true
	if d._lasting(foe).any(func(x): return not d._fx(x.card, "ally_attacked").is_empty()):
		out.maybe = true
	var a := int(att.attack)
	var brace := d._passive(foe, target, def, "brace")
	if not brace.is_empty() and int(def.get("brace_turn", -1)) != d.turn and not d._ignores(side, from, att, "brace") \
			and att.get("mods", []).filter(func(m): return m.get("swap", false)).size() % 2 == 0:   # (ATK and DEF swapped: what it loses comes off the DEF it shows)
		a = maxi(0, a - maxi(1, int(brace.get("amount", 1))))
	match str(att.get("effectKey", "")):
		"goldfang_attacker":
			bonus += 500 if def.position == "def" and not def.downed else 0
		"hunter_lv1", "hunter_lv2", "hunter_lv3", "mauler":
			bonus += 500 if def.downed else 0
	if def.get("effectKey") == "bulwark":
		bonus -= 300
	var vs_def: bool = def.downed or def.position == "def"
	out.vs = "DEF" if vs_def else "ATK"
	out.att = maxi(0, a + bonus)
	out.def = (int(def.defense) + def_def) if vs_def else (int(def.attack) + def_atk)
	var over: int = out.att - out.def
	if over > 0:
		out.result = _falls(d, foe, target, def)
		if not vs_def or pierce:
			out.hurt = _battle(d, foe, target, def, over)
	elif over < 0:
		out.result = "blocked" if vs_def else "lost"
		out.cost = _battle(d, side, from, att, -over)
		if not vs_def:
			out.mine = _falls(d, side, from, att)
	elif vs_def:
		out.result = "blocked"
	else:
		out.result = "tie"
		out.mine = _falls(d, side, from, att)
	if out.mine == "saved":
		out.mine = ""
	if over >= 0:   # (its last word may take the attacker with it, or save it)
		var own: Array = def.effects if def.get("effects") is Array else []   # (SILENCED or not: that ends as it leaves the field)
		for e in own.filter(func(x): return str(x.get("when", "")) == "self_ko") + d._fx(def, "self_ko") + d._fx(def, "self_downed"):
			if str(e.get("target", "")) in ["attacker", "enemy", "enemies", "all"]:
				out.maybe = true
	if _answered(d, foe, out.result):
		out.maybe = true


## Whether something of the defender's side answers what comes of it: a character left standing is RESCUED, one that's
## Downed may be stood back up; either can hit back.
static func _answered(d: DuelState, foe: String, result: String) -> bool:
	if result == "ko":
		return false
	var when := ["ally_downed", "dormant_ally_downed"] if result == "down" else ["rescue", "dormant_rescue"]
	var cards: Array = (d.characters(foe) + d._lasting(foe)).map(func(x): return x.card)
	var s: Dictionary = d.sides[foe]
	if s.get("leader") != null and str(s.get("leader_state", "")) == "dormant":
		cards.append(s.leader)
	return cards.any(func(c): return when.any(func(w): return d._fx(c, w).any(func(e):
		return str(e.get("do", "")) in ["stand", "damage"] or str(e.get("target", "")) in ["attacker", "enemy", "enemies", "all", "all_others"])))


## Losing a brawl: KO'd if it's Downed already, else Downed (or not at all).
static func _falls(d: DuelState, side: String, slot: int, c: Dictionary) -> String:
	if c.get("shield", false):
		return "saved"
	if c.downed:
		return "ko"
	if d._stays_up(side, slot, c):
		return "saved"
	return "down" if d._passive(side, slot, c, "brittle").is_empty() else "ko"


static func _battle(d: DuelState, side: String, slot: int, c: Dictionary, amount: int) -> int:
	return _through(d, side, amount) if d._passive(side, slot, c, "no_battle_damage").is_empty() else 0


## What a barricade lets through.
static func _through(d: DuelState, side: String, amount: int) -> int:
	return maxi(0, amount - int(d.sides[side].get("barricade", 0)))


static func _self_buff(e: Dictionary) -> bool:
	return str(e.get("do", "")) == "buff" and str(e.get("target", "self")) == "self"


static func _chancy(e: Dictionary) -> bool:
	return str(e.get("luck", "")) in ["coin", "die", "double"] or str(e.get("if_luck", "")) != "" or str(e.get("per", "")) == "roll"


## Whether an effect goes off this time: its "every N times" and "once each turn" (looked at, not counted).
static func _due(d: DuelState, c: Dictionary, key: String, e: Dictionary, uncounted := false) -> bool:
	if not uncounted and int(e.get("total", 0)) <= 0 and int(e.get("times", 1)) > 1 \
			and int(c.get("fx_count", {}).get(key, 0)) + 1 < int(e.times):
		return false
	return not e.get("once", false) or int(c.get("fx_used", {}).get(key, -1)) != d.turn
