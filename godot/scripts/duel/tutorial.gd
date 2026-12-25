extends Node
## The guided first duel: six short lessons, each learned by playing it. It sets up a staged match on the
## real duel screen, shows a coach panel step by step, highlights what to click, only lets the player make the
## move being taught, and plays the opponent's turns from a script: summoning, brawls, leaders and direct
## attacks, a Hustle, an Ambush sprung on the rival's attack, and their own leader awakening. After the last
## lesson the match carries on as a normal game against the CPU, a blow or two from won.
##
## Cards are picked from data/cards.json by what they are (the player's own clan's first), so the tutorial
## keeps working when the card set changes: a lesson with no card simple enough for it is left out. Effects are
## switched off here, except the Hustle's and the Ambush's being taught.
##
## What it doesn't teach comes up when it matters, in their first matches (scripts/duel/coach.gd), and the
## Street School (scripts/ui/card_school.gd, in How to Play) has every kind of card and keyword.

const INFO := "info"    # read, then press NEXT
const DO := "do"        # make the highlighted move ("free": any of the moves it allows, in any order)
const WAIT := "wait"    # watch the opponent's turn
const LESSONS := ["YOUR FIRST CHARACTER", "BRAWLING", "BLOCKS AND LEADERS", "HUSTLES", "AMBUSHES", "YOUR LEADER"]
const HINT_AFTER := 14.0   # seconds on a move before the coach points it out again

var screen: Node        # duel.gd
var d: DuelState
var steps: Array = []
var index := 0
var active := true      # false once the lessons are over (free play)

var cards := {}         # role -> card dict (in the state) : p1 p2 p3 hustle ambush, o1 o2 o3 o4
var _opp_plan := {}     # turn -> {card, slot, position, at (role: the card it then attacks)}
var _opp_done := {}
var _panel: PanelContainer
var _step_label: Label
var _title: Label
var _pips: Control
var _body: RichTextLabel
var _next: Button
var _marker: Control
var _home := 24.0       # the panel's place, across
var _shown := -1
var _since := 0.0       # how long this step has been up
var _held := 0.0        # how long a question has waited for its step
var _any_answer := false   # (one no step is about, whatever asked it: answered as they like, rather than stuck)
var _veil := 0.0        # the dark around what a reading step points at (0-1)


# ── Setup ────────────────────────────────────────────────────────────────────

## Build the staged match. Returns the DuelState for the duel screen to run.
func make_duel(duel_screen: Node) -> DuelState:
	screen = duel_screen
	var pool := _characters()
	var clan := str(Game.player.get("chosen_clan", "")) if Game.player.get("chosen_clan") != null else ""
	var ids := {}
	for x in [["p1", 1, "attack", true], ["p2", 2, "attack", true], ["p3", 3, "attack", true],
			["o1", 1, "attack", true], ["o2", 2, "defense", false], ["o3", 3, "attack", true], ["o4", 4, "attack", true]]:
		ids[x[0]] = _pick(pool, x[1], x[2], x[3], ids.values(), clan, x[0].begins_with("p"))
	ids.hustle = _trick("hustle", clan, 3)
	ids.ambush = _trick("ambush", clan, 4 - (int(CardDB.get_card(ids.hustle).authority) if ids.hustle != "" else 0))
	var fill := pool.filter(func(id): return int(CardDB.get_card(id).authority) >= 4)
	var own := fill.filter(func(id): return str(CardDB.get_card(id).get("clan", "")) == clan)
	fill = own if own.size() >= 6 else pool if fill.is_empty() else fill
	var f := func(i: int) -> String: return fill[i % fill.size()]
	# Draws come off the back of the deck: the opening hand is the last five cards
	var pdeck: Array = []
	var odeck: Array = []
	for i in 30:
		pdeck.append(f.call(i))
		odeck.append(f.call(i + 3))
	var tricks: Array = [ids.ambush, ids.hustle].map(func(id): return id if id != "" else f.call(1))
	pdeck.append_array([f.call(7), f.call(6)] + tricks + [ids.p3, ids.p2, ids.p1])
	odeck.append_array([f.call(8), f.call(5), ids.o4, ids.o3, ids.o2, ids.o1])
	var leader := ""
	var foe_leader := ""
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if c.get("cardType") != "leader":
			continue
		if leader == "" or (str(c.get("clan", "")) == clan and str(CardDB.get_card(leader).get("clan", "")) != clan):
			leader = id
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if c.get("cardType") == "leader" and foe_leader == "" and str(c.get("clan", "")) != str(CardDB.get_card(leader).get("clan", "")):
			foe_leader = id
	if foe_leader == "":
		foe_leader = leader
	var hideout: Array = []   # (every higher level of the deck's Strivers: they can't promote without them)
	var seen := {}
	for id in pdeck + odeck:
		var next := CardDB.next_form(str(id))
		while next != "" and not seen.has(next):
			seen[next] = true
			hideout.append_array([next, next, next])
			next = CardDB.next_form(next)
	d = DuelState.new({"player": pdeck, "opponent": odeck}, {"player": hideout, "opponent": hideout.duplicate()},
		{"player": leader, "opponent": foe_leader}, "player", -1)
	# Find the staged cards (hand order is fixed: opening draws alternate, player first)
	var from_top := func(side: String, i: int) -> Dictionary: return d.sides[side].deck[d.sides[side].deck.size() - 1 - i]
	cards = {"p1": from_top.call("player", 0), "p2": from_top.call("player", 1), "p3": from_top.call("player", 2),
		"o1": from_top.call("opponent", 0), "o2": from_top.call("opponent", 1), "o3": from_top.call("opponent", 2), "o4": from_top.call("opponent", 3)}
	if ids.hustle != "":
		cards.hustle = from_top.call("player", 3)
	if ids.ambush != "":
		cards.ambush = from_top.call("player", 4)
	_strip_effects()
	_fix_numbers()
	_opp_plan = {
		2: {"card": "o1", "slot": 2, "position": "atk"},
		4: {"card": "o2", "slot": 2, "position": "def"},
	}
	if cards.has("hustle"):
		_opp_plan[6] = {"card": "o3", "slot": 1, "position": "atk"}
	if cards.has("hustle") and cards.has("ambush"):
		_opp_plan[8] = {"card": "o4", "slot": 3, "position": "atk", "at": "p1"}
	_build_steps()
	_build_ui()
	return d


## A Hustle or an Ambush simple enough to teach with, for at most this much Authority, that needs nothing else to
## work: the Hustle deals with one enemy character, the Ambush with the one attacking. "" if there's none.
func _trick(type: String, clan: String, most: int) -> String:
	var wants: Array = ["ko", "down", "bounce"] if type == "hustle" else ["down", "buff", "blind"]
	var best := ""
	var best_score := -1
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		var fx: Array = c.get("effects", []) if c.get("effects") is Array else []
		if c.get("cardType") != type or str(c.get("subtype", "")) != "" or fx.size() != 1 or int(c.authority) > most:
			continue
		var e: Dictionary = fx[0]
		var at := wants.find(str(e.get("do", "")))
		if at < 0 or str(e.get("when", "")) != ("deploy" if type == "hustle" else "defend") \
				or str(e.get("target", "")) != ("enemy" if type == "hustle" else "attacker") \
				or ["if", "only", "per", "luck", "cost", "clan"].any(func(k): return str(e.get(k, "")) != ""):
			continue
		if e.do == "buff" and int(e.get("atk", 0)) > -400:
			continue
		var home := str(c.get("clan", ""))
		# (an Ambush's words may ask for its own clan's characters: only theirs, or a card for any deck)
		if type == "ambush" and home != clan and home != "neutral":
			continue
		var score := (wants.size() - at) * 2 + (3 if home == clan else 2 if home == "neutral" else 0)
		if score > best_score:
			best = id
			best_score = score
	return best


## Level-1 characters that need no sacrifice.
func _characters() -> Array:
	var out: Array = []
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if c.get("cardType") == "gang_member" and int(c.get("level", 1)) == 1 and not c.get("token", false) and not DuelState.needs_tribute(c):
			out.append(id)
	return out


## The card at this Authority with the highest/lowest stat: one of the player's clan's (mine), or another's; any
## clan's if theirs has none, then the nearest cheaper one (a dearer one couldn't be played on its turn).
func _pick(pool: Array, cost: int, stat: String, highest: bool, avoid: Array, clan: String, mine: bool) -> String:
	for want in range(cost, -1, -1):
		for fits in [func(c): return (str(c.get("clan", "")) == clan) == mine, func(_c): return true]:
			var best := ""
			for id in pool:
				var c: Dictionary = CardDB.get_card(id)
				if id in avoid or int(c.authority) != want or not fits.call(c):
					continue
				if best == "" or (int(c[stat]) > int(CardDB.get_card(best)[stat])) == highest \
						and int(c[stat]) != int(CardDB.get_card(best)[stat]):
					best = id
			if best != "":
				return best
	return pool[0]


func _strip_effects() -> void:
	var taught: Array = [cards.get("hustle"), cards.get("ambush")]
	for side in d.sides:
		var s: Dictionary = d.sides[side]
		for c in s.deck:
			if taught.any(func(t): return t != null and t.uid == c.uid):
				continue
			c.effectKey = ""
			c.effects = []   # Card Forge effects too
			c.erase("ability")
			c.effectText = "Card effects are switched off in the tutorial."
		if s.leader != null:
			s.leader.effectKey = ""
			s.leader.effects = []
			s.leader.awakenCondition = {"authority": 5} if side == "player" else {}   # (on turn 9: the last lesson)
			s.leader.effectText = "Dormant leader. While it's Dormant it can be attacked: hits remove its Influence, and at 0 it's defeated and its Dormant effects end."


## Make sure each lesson plays out as described, whatever the card stats are.
func _fix_numbers() -> void:
	var p1: Dictionary = cards.p1
	var p2: Dictionary = cards.p2
	var p3: Dictionary = cards.p3
	var o1: Dictionary = cards.o1
	var o2: Dictionary = cards.o2
	var o4: Dictionary = cards.o4
	if p2.base_attack <= o1.base_attack:
		_set_stats(p2, o1.base_attack + 400, p2.base_defense)
	if p1.base_attack <= o1.base_defense:
		_set_stats(p1, o1.base_defense + 200, p1.base_defense)
	if p2.base_attack <= o2.base_defense:
		_set_stats(p2, o2.base_defense + 400, p2.base_defense)
	# Their attack at the end beats your first character by a little: the Ambush turns it round
	_set_stats(o4, p1.base_attack + 300, mini(o4.base_defense, p1.base_attack + 200))
	# One hit from the first character defeats the leader
	d.sides.opponent.leader.influence = p1.base_attack
	# What the lessons deal, and what's left to finish in free play: past their blocker, then one direct hit.
	# (Never more than a full 6000: the hitter who lands two of the blows hits a little softer if it has to)
	var dealt := func() -> int:
		var n: int = (p2.base_attack - o1.base_attack) + DuelState.LEADER_DEFEAT_PENALTY + p3.base_attack
		if cards.has("hustle"):
			n += p1.base_attack + p2.base_attack + p3.base_attack
		return n + 200   # (the Ambush can turn their attack into a win for you, by 200)
	var over: int = dealt.call() + 300 - 6000
	if over > 0:
		_set_stats(p3, maxi(500, p3.base_attack - ceili(over / 200.0) * 100), p3.base_defense)
	d.sides.opponent.morale = mini(6000, dealt.call() + p3.base_attack * 4 / 5)


static func _set_stats(c: Dictionary, atk: int, def: int) -> void:
	c.base_attack = atk
	c.attack = atk
	c.base_defense = def
	c.defense = def


# ── Lessons ──────────────────────────────────────────────────────────────────

func _n(role: String) -> String:
	return "[color=#f4d35e]%s[/color]" % str(cards[role].name)


func _build_steps() -> void:
	var p1: Dictionary = cards.p1
	var p2: Dictionary = cards.p2
	var p3: Dictionary = cards.p3
	var o1: Dictionary = cards.o1
	var next_btn := func(): return screen._ui.next.get_global_rect().grow(6)
	var press := func(a): return a.kind == "next"
	steps = [
		{"lesson": 0, "type": INFO, "mark": func(): return _panel_rect("opponent"),
			"text": "Welcome to the alley! That's your rival, and this is their [b]Morale[/b]. Knock it down to [b]0[/b] and you win.\n\nLet's see what you've got."},
		{"lesson": 0, "type": DO, "allow": func(a): return a.kind == "choose" and a.option == "keep",
			"done": func(): return d.pending.is_empty() and d.phase == "deployment",
			"text": "These are your 5 cards. Once, now, at the start of a match, you may send back any you don't want for new ones.\n\nThis one's good: [b]KEEP THIS HAND[/b]."},
		{"lesson": 0, "type": INFO, "mark": func(): return _hand_rect(p1),
			"text": "Meet %s. The number in the [b]top corner[/b] is what it costs. [b]ATK[/b] and [b]DEF[/b] are at the bottom, and what it does is in between.\n\nHover any card to read it big, on the left." % _n("p1")},
		{"lesson": 0, "type": INFO, "mark": func(): return screen._panels.player.auth.get_global_rect().grow(8),
			"text": "Cards are paid for with [b]Authority[/b]. You have [b]1[/b] now. It refills every turn, and grows by 1, so the big cards come later."},
		{"lesson": 0, "type": DO, "mark": func(): return _hand_rect(p1),
			"allow": func(a): return _summons(a, p1),
			"done": func(): return _on_field("player", p1),
			"text": "Put %s on the street: [b]click it[/b], choose [b]SUMMON[/b], then click a glowing lane. (Or drag it there.)" % _n("p1")},
		{"lesson": 0, "type": DO, "mark": next_btn, "allow": press,
			"done": func(): return d.active == "opponent",
			"text": "Nobody attacks on turn 1, so that's all for now. Press [b]this button[/b] (or [b]Space[/b]) until your turn ends."},
		{"lesson": 1, "type": WAIT, "done": func(): return d.active == "player" and d.turn == 3 and d.phase == "deployment",
			"text": "Your rival's turn. Watch what they do…"},
		{"lesson": 1, "type": DO, "mark": func(): return _hand_rect(p2),
			"allow": func(a): return _summons(a, p2),
			"done": func(): return _on_field("player", p2),
			"text": "They've put %s in your way. You have [b]2[/b] Authority now: summon %s." % [_n("o1"), _n("p2")]},
		{"lesson": 1, "type": DO, "mark": next_btn, "allow": press,
			"done": func(): return d.phase == "brawl",
			"text": "Time to fight. Press the button to start the [b]BRAWL[/b]."},
		{"lesson": 1, "type": DO, "mark": func(): return _field_rect("player", p2) if not _attacking() else _field_rect("opponent", o1),
			"allow": func(a): return _attacks(a, p2, _slot("opponent", o1)),
			"done": func(): return o1.downed,
			"text": "[b]Click %s[/b], then [b]click %s[/b].\n\nATK against ATK: [b]%d[/b] beats [b]%d[/b]. The difference comes off their Morale." % [_n("p2"), _n("o1"), p2.base_attack, o1.base_attack]},
		{"lesson": 1, "type": INFO, "mark": func(): return _field_rect("opponent", o1),
			"text": "It's [b]Downed[/b]: turned on its side, it can't attack or protect anyone. Leave it and it gets back up after a full round.\n\nSo don't leave it."},
		{"lesson": 1, "type": DO, "mark": func(): return _field_rect("player", p1) if not _attacking() else _field_rect("opponent", o1),
			"allow": func(a): return _attacks(a, p1, _slot("opponent", o1)),
			"done": func(): return not _on_field("opponent", o1),
			"text": "Hit it while it's down with %s. Your ATK only has to beat its [b]DEF[/b] (%d)." % [_n("p1"), o1.base_defense]},
		{"lesson": 1, "type": DO, "mark": next_btn, "allow": press, "shout": "K.O.!",
			"done": func(): return d.active == "opponent",
			"text": "[b]K.O.![/b] It's out of the fight, in the [b]Gutter[/b].\n\nEach character attacks once a turn, so you're done: press the button until your turn ends."},
		{"lesson": 2, "type": WAIT, "done": func(): return d.active == "player" and d.turn == 5 and d.phase == "deployment",
			"text": "Your rival's turn…"},
		{"lesson": 2, "type": INFO, "mark": func(): return _field_rect("opponent", cards.o2),
			"text": "This one is [b]sideways[/b]: it's in [b]DEF position[/b]. It won't attack, it blocks.\n\nTo beat a blocker your ATK must be higher than its [b]DEF[/b]. Fall short and [b]you[/b] lose the difference."},
		{"lesson": 2, "type": DO, "mark": func(): return _hand_rect(p3),
			"allow": func(a): return _summons(a, p3),
			"done": func(): return _on_field("player", p3),
			"text": "Bring in %s first. More fighters, more attacks." % _n("p3")},
		{"lesson": 2, "type": DO, "mark": next_btn, "allow": press,
			"done": func(): return d.phase == "brawl",
			"text": "On to the [b]BRAWL[/b]."},
		{"lesson": 2, "type": DO, "mark": func(): return _field_rect("player", p2) if not _attacking() else _field_rect("opponent", cards.o2),
			"allow": func(a): return _attacks(a, p2, _slot("opponent", cards.o2)),
			"done": func(): return cards.o2.downed or not _on_field("opponent", cards.o2),
			"text": "Break the block with %s: [b]%d ATK[/b] against [b]%d DEF[/b]." % [_n("p2"), p2.base_attack, cards.o2.base_defense]},
		{"lesson": 2, "type": DO, "mark": func(): return _field_rect("player", p1) if not _attacking() else _leader_rect(),
			"allow": func(a): return _attacks(a, p1, DuelState.LEADER),
			"done": func(): return d.sides.opponent.leader_state == "defeated",
			"text": "That's their [b]Leader[/b], waiting to join in. Until it does, you can wear down its [b]Influence[/b] and knock it out for good.\n\nAttack it with %s." % _n("p1")},
		{"lesson": 2, "type": DO, "mark": func(): return _field_rect("player", p3) if not _attacking() else _direct_rect(),
			"allow": func(a): return _attacks(a, p3, DuelState.DIRECT),
			"done": func(): return d.phase == "brawl" and not screen._playing and _p3_attacked(),
			"text": "Nobody's left standing to protect them. Click %s, then [b]DIRECT ATTACK[/b]: all of its ATK comes off their Morale!" % _n("p3")},
	]
	if cards.has("hustle"):
		var h: Dictionary = cards.hustle
		var o3: Dictionary = cards.o3
		steps.append_array([
			{"lesson": 2, "type": DO, "mark": next_btn, "allow": press, "shout": "DIRECT HIT!",
				"done": func(): return d.active == "opponent",
				"text": "That's how matches are won. Press the button until your turn ends."},
			{"lesson": 3, "type": WAIT, "done": func(): return d.active == "player" and d.turn == 7 and d.phase == "deployment",
				"text": "Your rival's turn…"},
			{"lesson": 3, "type": DO, "mark": func(): return _hand_rect(h),
				"allow": func(a): return a.kind == "hustle" and int(a.uid) == h.uid,
				"done": func(): return not _in_hand(h),
				"text": "%s is trouble. You don't have to fight fair: %s is a [b]Hustle[/b], a trick you play from your hand.\n\n[i]“%s”[/i]\n\nClick it, then [b]ACTIVATE[/b]." % [_n("o3"), _n("hustle"), h.effectText]},
			{"lesson": 3, "type": DO, "mark": func(): return _field_rect("opponent", o3),
				"allow": func(a): return a.kind == "choose" and str(a.option) == str(_slot("opponent", o3)),
				"done": func(): return d.pending.is_empty() and (o3.downed or not _on_field("opponent", o3)),
				"text": "The cards it can hit are glowing. Pick %s." % _n("o3")},
			{"lesson": 3, "type": DO, "mark": next_btn, "allow": press, "shout": "GONE!",
				"done": func(): return d.phase == "brawl",
				"text": "Problem solved, and the way is clear. [b]BRAWL[/b]!"},
			{"lesson": 3, "type": DO, "free": true, "mark": func(): return _ready_rect() if not _attacking() else _direct_rect(),
				"allow": func(a): return a.kind == "attack" and int(a.target) == DuelState.DIRECT,
				"done": func(): return d.phase == "brawl" and not screen._playing and _all_attacked(),
				"text": "Everybody in! [b]DIRECT ATTACK[/b] with all three of your characters, one after another."},
		])
	if cards.has("hustle") and cards.has("ambush"):
		var am: Dictionary = cards.ambush
		steps.append_array([
			{"lesson": 4, "type": DO, "mark": next_btn, "allow": press,
				"done": func(): return d.phase == "regroup",
				"text": "Now the [b]REGROUP[/b] phase: after the brawl you can still spend what Authority you have left. Press the button."},
			{"lesson": 4, "type": DO, "mark": func(): return _hand_rect(am),
				"allow": func(a): return a.kind == "set" and int(a.uid) == am.uid,
				"done": func(): return not _in_hand(am),
				"text": "They'll want revenge. %s is an [b]Ambush[/b]: set it [b]face-down[/b] behind your characters and wait.\n\nClick it, [b]SET AMBUSH[/b], then a glowing slot in your back row." % _n("ambush")},
			{"lesson": 4, "type": DO, "mark": next_btn, "allow": press,
				"done": func(): return d.active == "opponent",
				"text": "They can see there's a card. They can't see which. End your turn and let them come."},
			{"lesson": 4, "type": DO, "allow": func(a): return a.kind == "choose" and str(d.pending.get("key", "")) == "ambush" and str(a.option) == str(_back_slot(am)),
				"done": func(): return _back_slot(am) < 0,
				"text": "Your rival's turn. Let them attack…",
				"when": func(): return str(d.pending.get("key", "")) == "ambush",
				"then": "There it is! %s is stronger than %s, but you were ready. [b]Spring your Ambush![/b]\n\n[i]“%s”[/i]" % [_n("o4"), _n("p1"), am.effectText]},
			{"lesson": 5, "type": WAIT, "shout": "GOTCHA!", "done": func(): return d.active == "player" and d.turn == 9 and str(d.pending.get("key", "")) == "awaken",
				"text": "Walked right into it."},
		])
	else:
		steps.append_array([
			{"lesson": 5, "type": DO, "mark": next_btn, "allow": press,
				"done": func(): return d.active == "opponent", "text": "End your turn."},
			{"lesson": 5, "type": WAIT, "done": func(): return d.active == "player" and (str(d.pending.get("key", "")) == "awaken" or d.sides.player.leader_state != "dormant"),
				"text": "Your rival's turn…", "skip_turns": true},
		])
	steps.append_array([
		{"lesson": 5, "type": DO, "free": true, "allow": func(a): return a.kind == "choose" and str(a.option).is_valid_int() and d.sides.player.field[int(a.option)] == null,
			"done": func(): return d.sides.player.leader_state != "dormant",
			"text": "Your own [b]Leader[/b] has been watching. Each one says on its card what makes it [b]AWAKEN[/b], and yours is ready now.\n\nChoose a lane and bring it onto the street!"},
		{"lesson": 5, "type": INFO, "last": true, "mark": func(): return _field_rect("player", d.sides.player.leader),
			"text": "%s has joined the fight! It can attack from your next turn.\n\nYou know everything you need. Get past their blocker, then go for their Morale.%s" % [str(d.sides.player.leader.name),
				" [b]There's a free pack in it for you.[/b]" if Game.tutorial_pack() else ""]},
	])


## Is this the summon (in ATK) of that card?
func _summons(a: Dictionary, c: Dictionary) -> bool:
	return a.kind == "summon" and int(a.uid) == c.uid and a.get("position", "atk") == "atk"


func _attacks(a: Dictionary, c: Dictionary, target: int) -> bool:
	return a.kind == "attack" and target != -99 and int(a.from) == _slot("player", c) and int(a.target) == target


func _in_hand(c: Dictionary) -> bool:
	return d.sides.player.hand.any(func(x): return x.uid == c.uid)


## Where this card lies in the back row (-1: it doesn't).
func _back_slot(c: Dictionary) -> int:
	for b in DuelState.BACK:
		if d.sides.player.field[b] != null and d.sides.player.field[b].uid == c.uid:
			return b
	return -1


## The player's characters that can still attack this turn.
func _fresh() -> Array:
	return ["p1", "p2", "p3"].map(func(k): return cards[k]).filter(func(c): return _on_field("player", c) and not c.has_attacked and not c.downed)


func _all_attacked() -> bool:
	return _fresh().is_empty()


func _ready_rect() -> Rect2:
	var left := _fresh()
	return _field_rect("player", left[0]) if not left.is_empty() else Rect2()


func _p3_attacked() -> bool:
	var c = cards.p3
	return c.has_attacked or not _on_field("player", c)


# ── Board lookups (screen rectangles for the highlight) ─────────────────────

func _slot(side: String, c: Dictionary) -> int:
	for slot in DuelState.FRONT:
		if d.sides[side].field[slot] == c:
			return slot
	return -99


func _on_field(side: String, c: Dictionary) -> bool:
	return _slot(side, c) != -99


func _attacking() -> bool:
	return screen._mode == "target"


func _view_rect(v: Node2D) -> Rect2:
	if v == null or not is_instance_valid(v):
		return Rect2()
	var sz: Vector2 = screen.CARD * v.scale.x
	if absf(sin(v.rotation)) > 0.7:
		sz = Vector2(sz.y, sz.x)
	return Rect2(v.global_position - sz / 2, sz).grow(8)


func _hand_rect(c: Dictionary) -> Rect2:
	for v in screen.hand.player:
		if v.uid == c.uid:
			return _view_rect(v)
	return Rect2()


func _field_rect(side: String, c: Dictionary) -> Rect2:
	var slot := _slot(side, c)
	return _view_rect(screen.field[side].get(slot)) if slot != -99 else Rect2()


func _leader_rect() -> Rect2:
	return _view_rect(screen.leaders.get("opponent"))


func _direct_rect() -> Rect2:
	var b = screen._direct_btn
	return b.get_global_rect().grow(6) if b and is_instance_valid(b) else Rect2()


func _panel_rect(side: String) -> Rect2:
	return screen._panels[side].root.get_global_rect().grow(6)


# ── Gating and the opponent's script ─────────────────────────────────────────

## May the player make this move right now? (A refused move nudges the coach panel.)
func allow(a: Dictionary) -> bool:
	if permits(a):
		return true
	if steps[index].type != DO or not steps[index].done.call():
		nudge()
	return false


## Would the coach let this move through? No nudge: the duel screen asks this to offer only the
## move the step is about (its menus, lanes, targets and END TURN button).
func permits(a: Dictionary) -> bool:
	if not active:
		return true
	# The opening hand's KEEP is fine whenever it's asked: pressed before the lesson about it comes up,
	# that step is simply done when it's reached (refusing it closed the question and soft-locked the lesson)
	if a.get("kind") == "choose" and a.get("option") == "keep" and str(d.pending.get("key", "")) == "mulligan":
		return true
	if a.get("kind") == "choose" and _any_answer:
		return true
	var st: Dictionary = steps[index]
	# (done already: the coach is a frame from moving on, and a second press of Space then would skip the next lesson)
	return st.type == DO and not st.done.call() and st.allow.call(a)


## Outside the lessons' moves, a question's answers aren't offered either (duel.gd _show_choice).
func offers(option: String) -> bool:
	return permits({"kind": "choose", "option": option})


func nudge() -> void:
	Sfx.play("click", 0.7, -4.0)
	var t := _panel.create_tween()
	for x in [14.0, -10.0, 6.0, 0.0]:
		t.tween_property(_panel, "position:x", _home + x, 0.05)
	_body.modulate = Color(1.6, 1.4, 0.8)
	_body.create_tween().tween_property(_body, "modulate", Color.WHITE, 0.4)


## The opponent's move, or {} to let the normal CPU decide (after the lessons).
func opponent_move() -> Dictionary:
	if not active:
		return {}
	if not d.pending.is_empty():
		if d.pending.kind == "choose":
			var ids: Array = d.pending.options.map(func(o): return o.id)
			return {"kind": "choose", "option": "keep" if "keep" in ids else ids[0]}
		return {"kind": "discard", "uid": d.sides.opponent.hand[0].uid}
	if _opp_plan.has(d.turn):
		var p: Dictionary = _opp_plan[d.turn]
		var c: Dictionary = cards[p.card]
		if d.phase == "deployment" and not _opp_done.has(d.turn):
			_opp_done[d.turn] = true
			return {"kind": "summon", "uid": c.uid, "slot": p.slot, "position": p.position}
		if d.phase == "brawl" and p.has("at") and not _opp_done.has(-d.turn):
			_opp_done[-d.turn] = true
			return {"kind": "attack", "from": _slot("opponent", c), "target": _slot("player", cards[p.at])}
	return {"kind": "next"}


# ── Coach panel ──────────────────────────────────────────────────────────────

func _build_ui() -> void:
	_marker = Control.new()
	_marker.size = Vector2(1920, 1080)
	_marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marker.draw.connect(_draw_marker)
	screen.overlay.add_child(_marker)
	_panel = UI.panel(Color(UI.BLUE, 0.7), Color(0.03, 0.03, 0.09, 0.97))
	# As wide as the card panel it sits on (which reaches into the room at the side of a wide phone: duel.gd _build_detail)
	var side := minf(Game.wide.margin.x, 240.0)
	var w := 350.0 + side
	var words := UI.text_size(24 if Game.mobile() else 20)
	_home = 24.0 - side
	_panel.position = Vector2(_home, 24)
	_panel.custom_minimum_size = Vector2(w + 30, 0)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 12)
	_panel.add_child(col)
	var head := HBoxContainer.new()
	col.add_child(head)
	_title = UI.label("", 26, UI.GOLD, true)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_title)
	_step_label = UI.label("", 16, UI.MUTED)
	head.add_child(_step_label)
	_pips = Control.new()   # (a bar per lesson, filling as it goes)
	_pips.custom_minimum_size = Vector2(w, 8)
	_pips.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pips.draw.connect(_draw_pips)
	col.add_child(_pips)
	_body = RichTextLabel.new()
	_body.bbcode_enabled = true
	_body.fit_content = true
	_body.scroll_active = false
	_body.custom_minimum_size = Vector2(w, 0)
	_body.add_theme_font_size_override("normal_font_size", words)
	_body.add_theme_font_size_override("bold_font_size", words)
	_body.add_theme_font_size_override("italics_font_size", words - 1)
	_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(_body)
	_next = UI.button("NEXT  ▶", _advance, Vector2(w, 60 if Game.mobile() else 52), UI.GOLD)
	col.add_child(_next)
	var skip := UI.button("Skip tutorial", _ask_skip, Vector2(w, 44 if Game.mobile() else 38))
	skip.add_theme_font_size_override("font_size", 20 if Game.mobile() else 16)
	col.add_child(skip)
	screen.overlay.add_child(_panel)
	screen._detail_below(340.0 if Game.mobile() else 306.0)


func _ask_skip() -> void:
	UI.dialog(screen.overlay, "SKIP THE TUTORIAL?", ("There's a free pack for finishing it. " if Game.tutorial_pack() else "") + "You can play it any time from Fight → Tutorial.",
		[["SKIP", _skip, UI.RED], ["KEEP LEARNING", func(): pass]])


func _skip() -> void:
	Game.set_setting("tutorial_done", true)
	Game.go("main_menu")


func _advance() -> void:
	if index >= steps.size():
		return
	if steps[index].get("last", false):
		_finish()
		return
	index += 1
	_ask_held()


## The question that waited for this step (holds_question).
func _ask_held() -> void:
	if not d.pending.is_empty() and str(d.pending.get("side", "")) == "player" and not holds_question():
		screen._player_ready()


## A question waits for the step it belongs to: the welcome is read before the opening hand is asked about, and the leader's
## lane comes up a frame before the coach gets to it. (Asked too soon, none of its answers would be offered.)
func holds_question() -> bool:
	return active and (steps[index].type == INFO or not d.pending.get("options", []).any(func(o): return offers(str(o.id))))


func _finish() -> void:
	active = false
	Game.set_setting("tutorial_done", true)
	screen._callout_word("FINISH THEM!", UI.GOLD)
	var t := _panel.create_tween()
	t.tween_property(_panel, "modulate:a", 0.0, 0.3)
	t.tween_callback(_panel.queue_free)
	_marker.queue_free()
	# Hand the turn back to the duel screen (the CPU takes over the opponent from here)
	screen._player_ready()


## Called every frame by the duel screen.
func update() -> void:
	if not active:
		return
	var st: Dictionary = steps[index]
	var idle: bool = not screen._playing and screen._queue.is_empty()
	if st.type in [DO, WAIT] and idle and st.done.call():
		index += 1
		_ask_held()
		Sfx.play("phase", 1.3, -6.0)
		var was: Dictionary = st
		st = steps[index]
		if st.has("shout"):
			screen._callout_word(st.shout, UI.GOLD)
		elif st.lesson != was.lesson:
			Sfx.play("promote", 1.3, -8.0)
	_since += get_process_delta_time()
	var asked: bool = str(d.pending.get("side", "")) == "player"
	_any_answer = _any_answer and asked
	_held = _held + get_process_delta_time() if idle and asked and st.type != INFO and holds_question() else 0.0
	if _held > 4.0:
		_any_answer = true
		_ask_held()
	if st.type == DO and _since > HINT_AFTER and idle and d.active == "player" and screen._mode == "":   # (still on it: here, this one)
		_since = 0.0
		nudge()
	_veil = move_toward(_veil, 1.0 if st.type == INFO and st.has("mark") and idle else 0.0, get_process_delta_time() * 4.0)
	if _shown == index and st.has("when") and st.when.call() and _body.text != UI.touch_words(st.then):   # (the moment the step was waiting for)
		_say(st.then)
	if _shown != index:
		_shown = index
		_since = 0.0
		screen._update_next_btn()   # (END TURN is only lit when it's the move)
		_title.text = str(LESSONS[st.lesson])
		_step_label.text = "%d / %d" % [int(st.lesson) + 1, LESSONS.size()]
		_next.visible = st.type == INFO
		_next.text = "FINISH THEM OFF  ▶" if st.get("last", false) else "NEXT  ▶"
		_say(st.text)
		_pips.queue_redraw()
	_marker.queue_redraw()
	var menu = screen._menu   # (a question blurs what's under it: the coach stays over that)
	if menu != null and is_instance_valid(menu) and menu.get_parent() == _panel.get_parent() and menu.get_index() > _panel.get_index():
		_panel.get_parent().move_child(_panel, menu.get_index())


func _say(text: String) -> void:
	_body.text = UI.touch_words(text)
	_panel.reset_size()
	_panel.modulate.a = 0.0
	_panel.create_tween().tween_property(_panel, "modulate:a", 1.0, 0.2)


func _draw_pips() -> void:
	if index >= steps.size():
		return
	var n := LESSONS.size()
	var w := (_pips.size.x - 6.0 * (n - 1)) / n
	for i in n:
		var mine := range(steps.size()).filter(func(k): return steps[k].lesson == i)
		var done := mine.filter(func(k): return k < index).size() / float(mine.size()) if not mine.is_empty() else 1.0 if i < int(steps[index].lesson) else 0.0
		var at := Rect2(i * (w + 6.0), 0, w, 8)
		_pips.draw_rect(at, Color(1, 1, 1, 0.12))
		_pips.draw_rect(Rect2(at.position, Vector2(w * done, 8)), UI.GOLD)


func _draw_marker() -> void:
	if not active or index >= steps.size():
		return
	var st: Dictionary = steps[index]
	if not st.has("mark") or screen._playing:
		return
	var r: Rect2 = st.mark.call()
	if r.size == Vector2.ZERO:
		return
	if _veil > 0.0:   # a reading step: the rest of the table steps back
		var dark := Color(0.01, 0.01, 0.04, 0.5 * _veil)
		var all := Rect2(-600, -600, 3120, 2280)
		var hole := r.grow(10.0)
		_marker.draw_rect(Rect2(all.position, Vector2(all.size.x, hole.position.y - all.position.y)), dark)
		_marker.draw_rect(Rect2(all.position.x, hole.end.y, all.size.x, all.end.y - hole.end.y), dark)
		_marker.draw_rect(Rect2(all.position.x, hole.position.y, hole.position.x - all.position.x, hole.size.y), dark)
		_marker.draw_rect(Rect2(hole.end.x, hole.position.y, all.end.x - hole.end.x, hole.size.y), dark)
	var pulse := 0.5 + 0.5 * sin(Time.get_ticks_msec() / 160.0)
	_marker.draw_rect(r.grow(4.0 + pulse * 6.0), Color(UI.GOLD, 0.25 + 0.35 * pulse), false, 3.0)
	_marker.draw_rect(r, Color(UI.GOLD, 0.9), false, 4.0)
	# A bouncing pointer above the target
	var tip := Vector2(r.get_center().x, r.position.y - 10.0 - pulse * 12.0)
	if tip.y < 40.0:
		tip = Vector2(r.get_center().x, r.end.y + 10.0 + pulse * 12.0)
		_marker.draw_colored_polygon(PackedVector2Array([tip, tip + Vector2(-18, 26), tip + Vector2(18, 26)]), UI.GOLD)
	else:
		_marker.draw_colored_polygon(PackedVector2Array([tip, tip + Vector2(-18, -26), tip + Vector2(18, -26)]), UI.GOLD)
