extends RefCounted
## NEARBY PLAY: one match, run on the hosting device: what backend/socket/onlineMatch.js (two players) and ffaMatch.js
## (three or four, CPUs in the seats nobody took) do on the server, with the same messages, so the duel screen can't
## tell the difference. No rewards, and nothing is reported to anyone.
##   start(entries)   entries: [{pid, profile, setup: {deck, hideout, leader}, bot}]; pid: the player's number in the
##                    party (near.gd), "tell" sends them a message
##   handle(pid, name, data), left(pid, reason), dropped(pid), back(pid); tick() every frame

const View := preload("res://scripts/near/near_view.gd")

const TURN_SECS := 90        # (the same clocks as online)
const AWAY_SECS := 15
const AFK_FORFEIT := 8
const RECONNECT_SECS := 60
const BOT_MOVE_MS := 350
const BOT_EVENT_MS := 140
const BOT_MAX_MS := 3000
const EMOTES := ["hello", "nice", "wp", "thinking", "oops", "hurry", "gotcha", "gg"]
const EMOTE_GAP_MS := 2500

var id := ""
var ffa := false
var over := false
var duel: DuelState
var arena := ""
var seats := {}              # seat -> {pid, profile, bot, connected, gone_until, idle, watching, told, emoted}
var turn_secs := TURN_SECS   # (tests: shorter)
var bot_pace := 1.0          # (tests: 0, CPUs move at once)
var _tell: Callable          # (pid: int, name: String, data: Dictionary)
var _act_at := 0             # when the CPU to act moves, or the player to act has a move played for them (msec)
var _clock_ends := 0


func _init(tell: Callable) -> void:
	_tell = tell


func start(entries: Array, arena_id := "") -> void:
	id = "near-%08x%08x" % [randi(), randi()]
	ffa = entries.size() > 2
	entries = entries.duplicate()
	entries.shuffle()
	var names: Array = ["p1", "p2", "p3", "p4"].slice(0, entries.size()) if ffa else ["player", "opponent"]
	var decks := {}
	var hideouts := {}
	var leaders := {}
	for i in names.size():
		var e: Dictionary = entries[i]
		decks[names[i]] = e.setup.deck
		hideouts[names[i]] = e.setup.hideout
		leaders[names[i]] = e.setup.leader
		seats[names[i]] = {"pid": int(e.get("pid", -1)), "profile": e.profile, "bot": bool(e.get("bot", false)), "connected": true,
			"gone_until": 0, "idle": 0, "watching": not e.get("bot", false), "told": false, "emoted": -EMOTE_GAP_MS}
	var arenas: Array = _read("arenas.json", [])
	var ids: Array = arenas.map(func(a): return str(a.id))
	if ffa:
		ids.append("crossroads")   # (the free-for-all's own)
	arena = arena_id if ids.has(arena_id) else str(ids.pick_random())
	var rules := {"weather": _weather(arenas)}
	for a in arenas:
		if str(a.id) == arena and a.get("bonus") is Dictionary:
			rules.arena_bonus = a.bonus.duplicate(true)
	duel = DuelState.new(decks, hideouts, leaders, names.pick_random(), 0, rules)
	duel.start()
	var events := duel.take_events()
	for s in seats:
		_send_start(s, false)
	_broadcast(events)


static func _read(file: String, fallback):
	var v = JSON.parse_string(FileAccess.get_file_as_string("res://data/" + file))
	return Net.normalize(v) if v != null else fallback


## The weather that rolls in mid-match (backend/utils/weather.js): now and then one of the arena's, for 3-5 turns.
func _weather(arenas: Array) -> Array:
	var kinds: Array = []
	for a in arenas:
		if str(a.id) == arena and a.get("weather") is Array:
			kinds = a.weather
	var out: Array = []
	if kinds.is_empty():
		return out
	var fx: Dictionary = _read("weather.json", {})
	var t := randi_range(3, 6)
	while t < 60:
		if randf() < 0.8:
			var kind := str(kinds.pick_random())
			var front := {"from": t, "until": t + randi_range(3, 5), "kind": kind}
			if fx.get(kind) is Dictionary:
				front.bonus = fx[kind].duplicate(true)
			out.append(front)
			t = front.until
		t += randi_range(3, 6)
	return out


# ── What the players are told ────────────────────────────────────────────────

func _say(seat: String, name: String, data: Dictionary) -> void:
	var s: Dictionary = seats[seat]
	if not s.bot and s.connected and s.watching:
		_tell.call(s.pid, name, data)


func _msg(what: String) -> String:
	return ("ffa:" if ffa else "mp:") + what


func _names(seat: String) -> Dictionary:
	return View.names_for(duel.seats, seat)


func _players(seat: String) -> Dictionary:
	var names := _names(seat)
	var out := {}
	for s in seats:
		out[names[s]] = seats[s].profile
	return out


func _send_start(seat: String, resync: bool) -> void:
	var left := ceili((_clock_ends - Time.get_ticks_msec()) / 1000.0)
	var data := {"matchId": id, "mode": "ffa" if ffa else "near", "near": true, "resync": resync, "arena": arena,
		"arenaBonus": duel.rules.get("arena_bonus"), "weather": duel.rules.get("weather", []),
		"view": View.rename(View.view_for(duel, seat), _names(seat)), "clock": left if left > 0 else turn_secs}
	var players := _players(seat)
	if ffa:
		data.players = players
	else:
		data.you = players.player
		data.opponent = players.opponent
		var foe: Dictionary = seats[DuelState.other(seat)]
		data.opponentGone = 0 if foe.connected else maxi(0, ceili((foe.gone_until - Time.get_ticks_msec()) / 1000.0))
	_say(seat, _msg("start"), data)


func _broadcast(events: Array) -> void:
	var clock := 0 if duel.winner != "" else _arm(events.size())
	var away: bool = duel.winner == "" and seats[_to_act()].idle > 0
	for seat in seats:
		if seats[seat].bot or not seats[seat].connected or not seats[seat].watching:
			continue
		var names := _names(seat)
		_say(seat, _msg("update"), {"matchId": id, "clock": clock, "away": away,
			"events": events.map(func(e): return View.rename(View.event_for(e, seat), names)),
			"view": View.rename(View.view_for(duel, seat), names)})
	if duel.winner != "":
		_finish(duel.winner, duel.end_reason if duel.end_reason != "" else "morale")
	elif ffa:   # (whoever just went out hears their place straight away, and may watch the rest)
		for seat in seats:
			if int(duel.sides[seat].get("out", 0)) > 0 and not seats[seat].told:
				seats[seat].told = true
				_say(seat, "ffa:out", _result(seat))


func _result(seat: String) -> Dictionary:
	var names := _names(seat)
	var places := {}
	for s in duel.places:
		places[names[s]] = duel.places[s]
	return {"matchId": id, "near": true, "place": int(duel.places.get(seat, duel.sides[seat].get("out", 0))), "places": places,
		"players": _players(seat), "rewards": null, "achievements": [], "turns": duel.turn}


func _finish(winner: String, reason: String) -> void:
	if over:
		return
	over = true
	for seat in seats:
		if ffa:
			_say(seat, "ffa:over", _result(seat))
		else:
			_say(seat, "mp:over", {"matchId": id, "near": true, "reason": reason, "result": "win" if seat == winner else "loss",
				"rewards": null, "achievements": [], "turns": duel.turn, "player_morale": duel.sides[seat].morale,
				"opponent_morale": duel.sides[DuelState.other(seat)].morale})


# ── Moves and clocks ─────────────────────────────────────────────────────────

func _to_act() -> String:
	return str(duel.pending.side) if not duel.pending.is_empty() else duel.active


## Whoever has to act next: the CPU's thinking time, or the player's clock. Returns the seconds on it.
func _arm(events: int) -> int:
	var now := Time.get_ticks_msec()
	var s: Dictionary = seats[_to_act()]
	if s.bot:   # (at the pace the players' screens can show it)
		_act_at = now + int(minf(BOT_MAX_MS, BOT_MOVE_MS + BOT_EVENT_MS * events) * bot_pace)
		_clock_ends = 0
		return turn_secs
	var secs: int = mini(AWAY_SECS, turn_secs) if s.idle > 0 else turn_secs
	_act_at = now + secs * 1000
	_clock_ends = _act_at
	return secs


func tick() -> void:
	if over:
		return
	var now := Time.get_ticks_msec()
	for seat in seats:
		var s: Dictionary = seats[seat]
		if not s.connected and s.gone_until > 0 and now >= s.gone_until:
			s.gone_until = 0
			_out(seat, "disconnect")
			if over:
				return
	if now >= _act_at:
		if seats[_to_act()].bot:
			_bot_move(_to_act())
		else:
			_auto_play(_to_act())


func _bot_move(seat: String) -> void:
	var a := DuelAI.choose(duel, seat, "normal")
	if a.is_empty() or not duel.do_action(seat, a):
		if not duel.do_action(seat, {"kind": "next"}):
			_auto_play(seat)
			return
	_broadcast(duel.take_events())


## A safe move for someone who let their clock run out; too many of them in a row, and they're out.
func _auto_play(seat: String) -> void:
	var s: Dictionary = seats[seat]
	s.idle += 1
	if s.idle >= AFK_FORFEIT:
		_out(seat, "afk")
		return
	var a := {"kind": "next"}
	if not duel.pending.is_empty():
		a = {"kind": "choose", "option": duel.pending.options[0].id} if duel.pending.kind == "choose" \
			else {"kind": "discard", "uid": duel.sides[seat].hand[0].uid}
	if duel.do_action(seat, a):
		_broadcast(duel.take_events())
	else:
		_arm(0)


## Out of the match: conceded, away too long, or gone.
func _out(seat: String, reason: String) -> void:
	if over or int(duel.sides[seat].get("out", 0)) > 0:
		return
	if ffa:
		if duel.concede(seat, reason):
			_broadcast(duel.take_events())
	else:
		_finish(DuelState.other(seat), reason)


func seat_of(pid: int) -> String:
	for s in seats:
		if seats[s].pid == pid and not seats[s].bot:
			return s
	return ""


func handle(pid: int, name: String, data: Dictionary) -> void:
	var seat := seat_of(pid)
	if seat == "" or over:
		return
	var s: Dictionary = seats[seat]
	var what := name.get_slice(":", 1)
	if name != _msg(what) or (what in ["action", "concede", "emote", "arena"] and str(data.get("matchId", "")) != id):
		return
	match what:
		"action":
			var a := View.action_from(data.get("action"), duel.seats, seat)
			if a.is_empty() or not duel.do_action(seat, a):
				_say(seat, _msg("error"), {"message": "That move is not allowed right now."})
				_send_start(seat, true)
				return
			s.idle = 0
			_broadcast(duel.take_events())
		"concede":
			_out(seat, "concede")
		"emote":
			var now := Time.get_ticks_msec()
			if not ffa and EMOTES.has(data.get("key")) and now - int(s.emoted) >= EMOTE_GAP_MS:
				s.emoted = now
				_say(DuelState.other(seat), "mp:emote", {"matchId": id, "key": data.key})
		"arena":   # (throwing the arena's things about: the other player sees it)
			var play := _arena_play(s, data)
			if not ffa and not play.is_empty():
				_say(DuelState.other(seat), "mp:arena", play.merged({"matchId": id}))
		"quit":   # (out, and done watching)
			_out(seat, "concede")
			s.watching = false
		"resync":
			_send_start(seat, true)


## What may be passed on of a player's playing with the arena, cleaned up, or {}: the same as backend/socket/arenaPlay.js.
func _arena_play(s: Dictionary, data: Dictionary) -> Dictionary:
	var what := str(data.get("do", ""))
	var out := {"do": what}
	if what == "poke":
		var n = data.get("n")
		if not str(data.get("on", "")) in ["mark", "part", "prop", "folk"] or not (n is int or n is float) or not (n >= 0 and n < 200):
			return {}
		out.on = str(data.on)
		out.n = int(n)
	elif what in ["hold", "throw"]:
		var i = data.get("i")
		if not (i is int or i is float) or not (i >= 0 and i < 8):
			return {}
		out.i = int(i)
		for k in (["p"] if what == "hold" else ["p", "v"]):
			var a = data.get(k)
			if not a is Array or a.size() != 3 or a.any(func(x): return not (x is int or x is float) or not absf(x) <= (1200.0 if k == "p" else 4000.0)):
				return {}
			out[k] = a
	else:
		return {}
	var now := Time.get_ticks_msec()
	if now - int(s.get("did_" + what, -1000)) < {"hold": 50, "throw": 120, "poke": 180}[what]:
		return {}
	s["did_" + what] = now
	return out


func _tell_others(seat: String, data: Dictionary) -> void:
	for o in seats:
		if o != seat:
			_say(o, "mp:opponent", data)


## Their device dropped off: their seat waits a minute for them.
func dropped(pid: int) -> void:
	var seat := seat_of(pid)
	if seat == "" or over or not seats[seat].connected:
		return
	seats[seat].connected = false
	if int(duel.sides[seat].get("out", 0)) > 0:
		return
	seats[seat].gone_until = Time.get_ticks_msec() + RECONNECT_SECS * 1000
	_tell_others(seat, {"status": "disconnected", "graceSecs": RECONNECT_SECS, "name": str(seats[seat].profile.get("username", ""))})


## ...and it's back (its duel screen asks for the match as it is now: "resync").
func back(pid: int) -> void:
	var seat := seat_of(pid)
	if seat == "" or over:
		return
	var was_gone: bool = not seats[seat].connected
	seats[seat].connected = true
	seats[seat].gone_until = 0
	if was_gone and int(duel.sides[seat].get("out", 0)) == 0:
		_tell_others(seat, {"status": "back", "name": str(seats[seat].profile.get("username", ""))})


## They left for good.
func left(pid: int, reason := "concede") -> void:
	var seat := seat_of(pid)
	if seat == "" or over:
		return
	seats[seat].connected = false
	seats[seat].gone_until = 0
	_out(seat, reason)
