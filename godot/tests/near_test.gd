extends Node
## Nearby play (scripts/near), without screens or devices:  godot --headless --path godot res://tests/near_test.tscn
## Codes; decks and names from other devices; whole matches of 2, 3 and 4 seats run by near_match.gd with CPUs' choices
## sent as the players' own moves (as the wire would carry them); what each player is sent never shows a hidden card;
## bad moves; conceding, being away, dropping off and coming back; and a real party over this PC's own network.

const Near := preload("res://scripts/near/near.gd")
const Decks := preload("res://scripts/near/near_decks.gd")
const Match := preload("res://scripts/near/near_match.gd")
const View := preload("res://scripts/near/near_view.gd")

var _failed := 0
var _said: Array = []      # [pid, name, data] as the wire carries it
var _biggest := 0


func _ready() -> void:
	get_tree().create_timer(280.0, true, false, true).timeout.connect(func():
		push_error("near_test stuck")
		get_tree().quit(1))
	_codes()
	_decks()
	_moves()
	for seats in [2, 2, 3, 4]:
		_whole_match(seats)
	_leaving()
	await _party()
	print("Nearby play: %s (biggest message %d KB zipped)" % ["OK" if _failed == 0 else "%d FAILED" % _failed, _biggest / 1024])
	get_tree().quit(1 if _failed else 0)


func _ok(what: String, yes: bool) -> void:
	if not yes:
		_failed += 1
		push_error("FAIL: " + what)


func _codes() -> void:
	for a in ["192.168.0.224", "192.168.44.1", "192.168.255.255", "192.168.0.0", "10.0.0.5", "10.255.1.77", "172.16.0.9", "172.31.200.4"]:
		var code := Near.code_for(a)
		_ok("code %s for %s comes back as %s" % [code, a, Near.address_of(code)], Near.address_of(code.to_lower()) == a and code.length() in [4, 6])
	_ok("a public address has no code", Near.code_for("8.8.8.8") == "" and Near.code_for("26.144.1.1") == "")
	for bad in ["", "ABC", "8.8.8.8", "1.2.3", "ABCDEFGH", "OOOO", "999.1.1.1", "192.168.0.900"]:
		_ok("'%s' isn't an address" % bad, Near.address_of(bad) == "")
	var slips := 0
	var code := Near.code_for("192.168.0.224")
	for i in 4:
		for ch in Near.ALPHABET:
			var t := code.substr(0, i) + ch + code.substr(i + 1)
			if t != code and Near.address_of(t) != "":
				slips += 1
	_ok("most one-letter slips are caught (%d of 124 weren't)" % slips, slips < 16)


func _decks() -> void:
	var all := Decks.starters()
	_ok("every clan with a starter has it (%d)" % all.size(), all.size() >= 6)
	for d in all:
		_ok("%s can be played" % d.name, Decks.problem(d) == "")
	var cpus := Decks.rivals()
	_ok("the CPU has decks besides the starters (%d)" % cpus.size(), cpus.size() > all.size())
	for d in cpus:
		_ok("%s can be played" % d.name, Decks.problem(d) == "")
	_ok("never your own clan's", not Decks.rivals(all[0].clan).any(func(d): return d.clan == all[0].clan))
	var out := {}
	for i in cpus.size():
		out[str(Decks.next_rival().deck)] = true
	_ok("a CPU's deck doesn't come again until the others have (%d of %d)" % [out.size(), cpus.size()], out.size() == cpus.size() and cpus.size() > 100)
	var good: Dictionary = all[0]
	var broken := func(change: Callable) -> String:
		var d := good.duplicate(true)
		change.call(d)
		return Decks.problem(d)
	_ok("an unknown card is refused", broken.call(func(d): d.deck[0] = "nope") != "")
	_ok("a number for a card is refused", broken.call(func(d): d.deck[0] = 7) != "")
	_ok("four copies are refused", broken.call(func(d): d.deck = d.deck.slice(4) + [d.deck[-1], d.deck[-1], d.deck[-1], d.deck[-1]]) != "")
	_ok("too few cards are refused", broken.call(func(d): d.deck = d.deck.slice(0, 39)) != "")
	_ok("a leader that isn't one is refused", broken.call(func(d): d.leader = d.deck[0]) != "")
	_ok("two clans are refused", broken.call(func(d): d.deck[0] = all[1].deck[0]) != "")
	_ok("promoted cards wait in the Hideout", broken.call(func(d): d.deck[0] = d.hideout[0]) != "")
	for junk in [null, 5, "x", [], {}, {"deck": 1, "hideout": [], "leader": ""}]:
		_ok("junk isn't a deck", Decks.problem(junk) != "")
	var p := Decks.clean_profile({"username": "[b]Mallory\n the very long name[/b]", "level": "9", "avatar_url": "http://x/y.png", "card_back": "../../x", "title": 5, "extra": 1})
	_ok("a profile is cleaned: %s" % p, not "[" in p.username and p.username.length() <= 16 and p.level == 1 and p.avatar_url == "" and p.card_back == null and p.title == null and not p.has("extra"))
	for junk in [null, 5, [], {"username": {}}]:
		_ok("a junk profile gets a plain one", Decks.clean_profile(junk).username == "Player")
	for bytes in [PackedByteArray(), "hello there".to_utf8_buffer(), PackedByteArray([0x1f, 0x8b, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])]:
		_ok("junk off the wire is dropped", Near.unpack(bytes).is_empty())
	_ok("a message off the wire", Near.unpack(Near.pack("a:b", {"n": 3, "5": [1.5]})) == ["a:b", {"n": 3, 5: [1.5]}])


func _moves() -> void:
	var seats := ["p1", "p2", "p3"]
	_ok("a foe is named by their seat", View.action_from({"kind": "attack", "from": 2, "target": -1, "foe": "foe2"}, seats, "p2") == {"kind": "attack", "from": 2, "target": -1, "foe": "p1"})
	for junk in [null, 3, {}, {"kind": 4}, {"kind": "win"}, {"kind": "summon"}, {"kind": "summon", "uid": "x", "slot": 1}, {"kind": "summon", "uid": 1, "slot": 99},
			{"kind": "attack", "from": -3, "target": 0}, {"kind": "attack", "from": 1, "target": 44}, {"kind": "choose"}, {"kind": "discard", "uid": []}]:
		_ok("junk isn't a move: %s" % [junk], View.action_from(junk, seats, "p1").is_empty())


func _entries(n: int, bots := 0) -> Array:
	var decks := Decks.starters()
	var out: Array = []
	for i in n:
		out.append({"pid": i, "profile": Decks.clean_profile({"username": "P%d" % i}), "setup": decks.pick_random(), "bot": i >= n - bots})
	return out


func _hear(pid: int, name: String, data: Dictionary) -> void:
	var bytes := Near.pack(name, data)
	_biggest = maxi(_biggest, bytes.size())
	var m := Near.unpack(bytes)
	_ok("%s survives the wire" % name, not m.is_empty())
	_said.append([pid, m[0], m[1]])


## What a player was sent shows only what they may see.
func _check_hidden(m: RefCounted, pid: int, data: Dictionary) -> void:
	var seat: String = m.seat_of(pid)
	var names := View.names_for(m.duel.seats, seat)
	var sides: Dictionary = data.view.sides
	_ok("everyone's in the view", sides.size() == m.duel.seats.size() and sides.has("player"))
	var marked: Array = m.duel.foes_of(seat) if m.duel.reveals(seat) else []
	for s in names:
		if s == seat or marked.has(s):
			continue
		var side: Dictionary = sides[names[s]]
		for c in side.hand + side.hideout + side.deck:
			_ok("a hidden card shows nothing", not c.has("id") and not c.has("name"))
		for c in side.field:
			_ok("a face-down card shows nothing", c == null or not c.face_down or not c.has("name"))
	for e in data.get("events", []):
		if e.get("side", "player") == "player" or not e.type in ["draw", "set", "bounce"]:
			continue
		_ok("a hidden %s shows nothing" % e.type, not e.card.has("name"))


func _whole_match(n: int) -> void:
	_said = []
	var m: RefCounted = Match.new(_hear)
	m.start(_entries(n))
	var from := 0
	var bad := 0
	var last := {}       # pid -> the last view they were sent
	var gone := 0        # how many were out before the last move (whoever goes out with it hears the end instead)
	for i in 6000:
		for k in range(from, _said.size()):
			var msg: Array = _said[k]
			if msg[2].has("view"):
				last[msg[0]] = msg[2].view
				if k % 7 == 0:
					_check_hidden(m, msg[0], msg[2])
		from = _said.size()
		if m.over:
			break
		var seat: String = m._to_act()
		var pid: int = m.seats[seat].pid
		# The move, as that player's own device names things: opponents by their view's names
		var a := DuelAI.choose(m.duel, seat, "normal")
		var mine := View.rename(a, View.names_for(m.duel.seats, seat)) as Dictionary
		var was: int = _said.size()
		gone = m.duel.sides.values().filter(func(s): return int(s.get("out", 0)) > 0).size()
		m.handle(pid, m._msg("action"), {"matchId": m.id, "action": Net.normalize(JSON.parse_string(JSON.stringify(mine)))})
		if _said.slice(was).any(func(x): return x[1].ends_with(":error")):
			bad += 1
			print("    refused: %s (%s, %s)" % [a, m.duel.phase, m.duel.pending.get("key", "")])
			m.handle(pid, m._msg("action"), {"matchId": m.id, "action": {"kind": "next"}})
	_ok("a match of %d ends (turn %d)" % [n, m.duel.turn], m.over)
	_ok("its moves were taken (%d weren't)" % bad, bad < 5)
	var overs := _said.filter(func(x): return x[1].ends_with(":over"))
	_ok("everyone hears the end", overs.size() == n)
	if n == 2:
		var results: Array = overs.map(func(x): return x[2].result)
		results.sort()
		_ok("one wins, one loses: %s" % [results], results == ["loss", "win"])
	else:
		var places: Array = overs.map(func(x): return x[2].place)
		places.sort()
		_ok("everyone has their own place: %s" % [places], places == range(1, n + 1))
		_ok("those who go out hear it at once", _said.filter(func(x): return x[1] == "ffa:out").size() == gone)
	_ok("no rewards", overs.all(func(x): return x[2].rewards == null))
	print("  %d players: over on turn %d, %d messages" % [n, m.duel.turn, _said.size()])


func _leaving() -> void:
	_said = []
	var m: RefCounted = Match.new(_hear)
	m.start(_entries(2))
	m.handle(0, "mp:action", {"matchId": "another", "action": {"kind": "next"}})
	m.handle(9, "mp:concede", {"matchId": m.id})
	_ok("someone else can't play or end it", not m.over)
	var idle: int = 1 if m.seat_of(0) == m._to_act() else 0   # (whoever isn't to act)
	_said = []
	m.handle(idle, "mp:action", {"matchId": m.id, "action": {"kind": "next"}})
	_ok("out of turn: refused, and shown the board again", _said.map(func(x): return x[1]) == ["mp:error", "mp:start"])
	m.handle(idle, "mp:emote", {"matchId": m.id, "key": "gg"})
	m.handle(idle, "mp:emote", {"matchId": m.id, "key": "rude"})
	_ok("an emote reaches the other", _said.filter(func(x): return x[1] == "mp:emote" and x[0] != idle).size() == 1)
	m.handle(idle, "mp:arena", {"matchId": m.id, "do": "throw", "i": 3, "p": [10, 20, 1.0], "v": [500, -900, 3.0], "extra": 1})
	m.handle(idle, "mp:arena", {"matchId": m.id, "do": "poke", "on": "mark", "n": 2})
	for odd in [{"do": "throw", "i": 3, "p": [10, 20, 1.0]}, {"do": "hold", "i": 8, "p": [0, 0, 0]}, {"do": "hold", "i": 1, "p": [NAN, 0, 0]}, {"do": "hold", "i": 1, "p": "x"}, {"do": "poke", "on": "floor", "n": 1}, {"do": "wipe"}, {}]:
		m.handle(idle, "mp:arena", odd.merged({"matchId": m.id}))
	var played := _said.filter(func(x): return x[1] == "mp:arena")
	_ok("what's thrown about in the arena reaches the other, nothing odd", played.size() == 2 and played.all(func(x): return x[0] != idle) \
		and played[0][2].keys().size() == 5 and played[0][2].i == 3 and played[0][2].v[1] == -900 and played[1][2].n == 2)
	m.dropped(1)
	_ok("the other hears they dropped", _said[-1][1] == "mp:opponent" and _said[-1][2].status == "disconnected")
	m.back(1)
	_ok("...and that they're back", _said[-1][2].status == "back" and not m.over)
	m.dropped(1)
	m.seats[m.seat_of(1)].gone_until = 1
	m.tick()
	_ok("gone too long: they lose", m.over and _said[-1][1] == "mp:over" and _said[-1][0] == 0 and _said[-1][2].result == "win" and _said[-1][2].reason == "disconnect")
	# Away: moves are played for them, then they're out
	m = Match.new(_hear)
	m.start(_entries(2))
	for i in 400:
		if m.over:
			break
		m._act_at = 0
		m.tick()
	_ok("nobody playing ends it", m.over and _said[-1][2].reason in ["afk", "deck_out", "morale"])
	# Three at a table with a CPU: two concede, the CPU takes it or the last player does
	_said = []
	m = Match.new(_hear)
	m.bot_pace = 0.0
	m.start(_entries(4, 1))
	m.handle(0, "ffa:concede", {"matchId": m.id})
	_ok("out of a free-for-all, it goes on", not m.over and _said.any(func(x): return x[0] == 0 and x[1] == "ffa:out" and x[2].place == 4))
	m.handle(0, "ffa:quit", {})
	var n := _said.filter(func(x): return x[0] == 0).size()
	m.left(1, "disconnect")
	_ok("done watching: told nothing more", _said.filter(func(x): return x[0] == 0).size() == n and not m.over)
	for i in 3000:
		if m.over:
			break
		if m.seats[m._to_act()].bot:
			m._act_at = 0
			m.tick()
		else:
			var at := _said.size()
			m.handle(2, "ffa:action", {"matchId": m.id, "action": View.rename(DuelAI.choose(m.duel, m._to_act()), View.names_for(m.duel.seats, m._to_act()))})
			if _said.slice(at).any(func(x): return x[1] == "ffa:error"):
				m.handle(2, "ffa:action", {"matchId": m.id, "action": {"kind": "next"}})
	_ok("a player and a CPU finish it", m.over)


# ── A party over the network ─────────────────────────────────────────────────

func _until(what: String, ok: Callable, secs := 8.0) -> void:
	var end := Time.get_ticks_msec() + int(secs * 1000)
	while not ok.call() and Time.get_ticks_msec() < end:
		await get_tree().process_frame
	_ok(what, ok.call())


class Guest:
	extends RefCounted
	## A guest made of nothing but the wire (one Net per process: the real guest is tests/near_bot.gd's)
	var ws := Near._socket()
	var got: Array = []
	var hello: Dictionary

	func _init(key: String, deck) -> void:
		hello = {"v": Near.PROTO, "key": key, "profile": {"username": key}, "deck": deck}
		ws.connect_to_url("ws://127.0.0.1:%d" % Near.port())

	func tick() -> void:
		ws.poll()
		if ws.get_ready_state() == WebSocketPeer.STATE_OPEN and not hello.is_empty():
			Near._put(ws, "near:hello", hello)
			hello = {}
		while ws.get_ready_state() == WebSocketPeer.STATE_OPEN and ws.get_available_packet_count() > 0:
			got.append(Near.unpack(ws.get_packet()))

	func last(name: String) -> Dictionary:
		for i in range(got.size() - 1, -1, -1):
			if got[i][0] == name:
				return got[i][1]
		return {}


func _party() -> void:
	var near: Node = Net.near
	var deck: Dictionary = Decks.starters()[0]
	Game.play_offline()
	_ok("it hosts", near.host(deck) == "")
	_ok("a second game can't open on this device", TCPServer.new().listen(Near.port()) != OK)
	var guests: Array = [Guest.new("ann-key", deck), Guest.new("bob-key", {"deck": []}), Guest.new("cat-key", deck)]
	var tick := func(): for g in guests: g.tick()
	get_tree().process_frame.connect(tick)
	await _until("two of them are in", func(): return near.party.players.size() == 3)
	await _until("the one with no deck is told why", func(): return guests[1].last("near:bye").get("why", "") != "")
	_ok("the host can't start before they're ready", near.start_problem() != "")
	Near._put(guests[0].ws, "near:ready", {"ready": true})
	Near._put(guests[2].ws, "near:ready", {"ready": true})
	await _until("they're ready", func(): return near.party.players.all(func(p): return p.ready))
	_ok("three can't play one on one", near.start_problem() != "")
	near.set_mode("ffa")
	_ok("a free-for-all can start", near.start_problem() == "")
	near.bot_pace = 0.0
	var heard: Array = []
	Net._on_global_event("", null)   # (nothing: only that it's there)
	Net.event.disconnect(Net._on_global_event)   # (no screens here)
	Net.event.connect(func(n, d): heard.append([n, d]))
	near.start_match()
	await _until("everyone gets the start", func(): return heard.any(func(m): return m[0] == "ffa:start") and guests[0].last("ffa:start").has("view") and guests[2].last("ffa:start").has("view"))
	_ok("four at the table", guests[0].last("ffa:start").players.size() == 4)
	_ok("the host's moves go to the match", near.send("ffa:resync", {}) and not near.send("chat:send", {}))
	# One drops and comes back with their key
	guests[0].ws.close()
	await _until("the host sees them gone", func(): return near.party.players.any(func(p): return not p.here))
	guests[0] = Guest.new("ann-key", deck)
	await _until("they're back in their seat", func(): return guests[0].last("near:in").get("playing", false) and near.party.players.all(func(p): return p.here))
	Near._put(guests[0].ws, "ffa:resync", {})
	await _until("...and get the match as it is", func(): return guests[0].last("ffa:start").get("resync", false))
	# Everyone but the CPU gives up
	Near._put(guests[0].ws, "ffa:concede", {"matchId": near.current.id})
	Near._put(guests[2].ws, "near:leave", {})
	await _until("a player who leaves is out of the party", func(): return near.party.players.size() == 2)
	near.send("ffa:concede", {"matchId": near.current.id})
	await _until("the CPU wins, and the party's back", func(): return near.current.over and not near.party.playing, 30.0)
	_ok("the host heard it", heard.any(func(m): return m[0] == "ffa:over"))
	near.kick(near.party.players[1].pid)
	await _until("taken out, and told", func(): return guests[0].last("near:bye").has("why") and near.party.players.size() == 1)
	# Found by asking around
	var ear := PacketPeerUDP.new()
	ear.bind(0)
	ear.set_dest_address("127.0.0.1", Near.port() + 1)
	ear.put_packet(Near.HELLO.to_ascii_buffer())
	await _until("it answers who's there", func(): return ear.get_available_packet_count() > 0)
	var says = JSON.parse_string(ear.get_packet().get_string_from_utf8())
	_ok("...with its name and players: %s" % [says], says is Dictionary and int(says.alleyway) == Near.PROTO and int(says.players) == 1)
	near.leave()
	_ok("closed", not near.on() and near.host(deck) == "")
	near.leave()
	get_tree().process_frame.disconnect(tick)
