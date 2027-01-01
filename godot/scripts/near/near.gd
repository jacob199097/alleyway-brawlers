extends Node
## NEARBY PLAY (Net.near): up to four devices in the same place play each other with no internet and no server. One
## hosts: it keeps the party, runs the match (near_match.gd) and talks to the others over whatever local network they
## share: a Wi-Fi, a phone's hotspot, or Bluetooth tethering / a Bluetooth personal area network (Bluetooth then carries
## an ordinary network, so the game needs nothing of its own for it). The screen is screens/nearby.gd.
## While a party is on, Net.send comes here instead of the server, and what the host answers arrives as Net's own
## events ("mp:start", "ffa:update"...), so the duel screen plays the same as online. No rewards; nothing is reported.
##
## The host's address is a short code (code_for / address_of); games on the same network are also found by asking
## around (UDP: "who's there?"). Messages are [name, data] as zipped JSON over a WebSocket:
##   guest -> host  near:hello {v, key, profile, deck}, near:deck, near:ready {ready}, near:leave, and the match's own
##   host -> guest  near:in {playing}, near:party {...}, near:no / near:bye {why}, and the match's own (FROM_HOST)
## Nothing another device says is trusted: decks, names and moves are checked, and sizes are capped.

signal changed              # the party, or the games found
signal ended(why: String)   # the party is over for this device

const Match := preload("res://scripts/near/near_match.gd")
const Decks := preload("res://scripts/near/near_decks.gd")

const PROTO := 1
const PORT := 47620          # the game (TCP) and, one up, "who's there?" (UDP)
const SEATS := 4
const HELLO := "alleyway-brawlers?"
const MAX_PACKET := 1 << 20      # zipped
const MAX_TEXT := 8 << 20        # unzipped
const RETRY_SECS := 60           # a guest whose link dropped mid-match keeps trying this long (its seat waits as long)
const ALPHABET := "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
const FROM_HOST := ["mp:start", "mp:update", "mp:over", "mp:opponent", "mp:emote", "mp:arena", "mp:error",
	"ffa:start", "ffa:update", "ffa:out", "ffa:over", "ffa:error"]
const START_KEYS := ["matchId", "mode", "near", "resync", "arena", "arenaBonus", "weather", "view", "clock", "players", "you", "opponent", "opponentGone"]
const KEY_PATH := "user://near_key.txt"

var role := ""               # "" | "host" | "guest"
var party := {}              # {mode: "duel"|"ffa", cpus, playing, players: [{pid, profile, deck (its name), clan, ready, here, host}]}
var my_pid := 0
var games := {}              # found nearby: address -> {name, players, playing, same, at}
var last_why := ""           # why the last party ended (the screen says it when it opens)
var turn_secs := 0           # (tests: a shorter clock)
var bot_pace := 1.0          # (tests: 0)
var current: RefCounted = null   # the match being run here (the host)

var _server: TCPServer
var _links: Array = []       # the host's: {ws, pid (-1: hasn't said hello), since}
var _members := {}           # the host's: pid -> {key, profile, setup, ready, here}
var _next_pid := 1
var _party_id := 0            # (a host on two networks answers on both: one game all the same)
var _local: Array = []       # messages for the host's own screen, given to it next frame
var _ws: WebSocketPeer       # a guest's link
var _address := ""
var _linked := false         # it said hello and was let in
var _lost_at := 0            # when it dropped
var _try_at := 0
var _dying: Array = []       # links saying goodbye: [ws, when to close it, when to forget it]
var _my_deck := {}
var _ears: PacketPeerUDP     # the host's: hears "who's there?"
var _voice: PacketPeerUDP    # asks it
var _ask_at := 0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS


func on() -> bool:
	return role != ""


# ── Addresses and codes ──────────────────────────────────────────────────────

## This device's addresses on the networks it shares with others, likeliest first: [[address, network's name], ...].
static func addresses() -> Array:
	var out: Array = []
	for i in IP.get_local_interfaces():
		var label := str(i.get("friendly", i.get("name", "")))
		var low := label.to_lower() + " " + str(i.get("name", "")).to_lower()
		if ["vpn", "virtual", "vethernet", "docker", "wsl", "hamachi", "tailscale", "zerotier", "loopback", "rmnet", "ccmni", "teredo"].any(func(w): return w in low):
			continue   # (not a network the people around you are on)
		for a in i.get("addresses", []):
			if _rank(str(a)) < 9:
				out.append([str(a), label])
	out.sort_custom(func(a, b): return _rank(a[0]) < _rank(b[0]))
	return out


static func _parts(address: String) -> Array:
	var p := address.split(".")
	if p.size() != 4:
		return []
	var out: Array = []
	for x in p:
		if not x.is_valid_int() or int(x) < 0 or int(x) > 255:
			return []
		out.append(int(x))
	return out


## The kinds of local address, likeliest first; 9: not one.
static func _rank(address: String) -> int:
	var p := _parts(address)
	if p.is_empty():
		return 9
	if p[0] == 192 and p[1] == 168:
		return 0
	if p[0] == 10:
		return 1
	if p[0] == 172 and p[1] >= 16 and p[1] < 32:
		return 2
	return 9


static func _check(n: int, bits: int) -> int:
	var h := 7
	while n > 0:
		h = (h * 31 + (n & 0xFF)) & 0xFFFFFF
		n >>= 8
	return (h ^ (h >> 7)) & ((1 << bits) - 1)


## An address as a code to read out: 4 letters and digits on a home network or a hotspot (192.168.x.x), 6 on the
## others. A few of its bits check the rest, so most slips are caught. "" for an address that isn't on a local network.
static func code_for(address: String) -> String:
	var p := _parts(address)
	var n := 0
	match _rank(address):
		0:
			n = (p[2] << 8) | p[3]
			return _letters((n << 4) | _check(n, 4), 4)
		1, 2:
			n = (int(p[0] == 172) << 24) | (p[1] << 16) | (p[2] << 8) | p[3]
			return _letters((n << 5) | _check(n, 5), 6)
	return ""


static func _letters(n: int, count: int) -> String:
	var out := ""
	for i in count:
		out = ALPHABET[n & 31] + out
		n >>= 5
	return out


## The address a typed code (or a plain address) means, "" if it isn't one.
static func address_of(text: String) -> String:
	var t := text.strip_edges().to_upper().replace(" ", "").replace("-", "")
	if not _parts(t).is_empty():
		return t if _rank(t) < 9 or t == "127.0.0.1" else ""
	if t.length() != 4 and t.length() != 6:
		return ""
	var n := 0
	for ch in t:
		var k := ALPHABET.find(ch)
		if k < 0:
			return ""
		n = (n << 5) | k
	var bits := 4 if t.length() == 4 else 5
	var body := n >> bits
	if _check(body, bits) != (n & ((1 << bits) - 1)):
		return ""
	if t.length() == 4:
		return "192.168.%d.%d" % [body >> 8, body & 255]
	var a := "%d.%d.%d.%d" % [172 if body >> 24 else 10, (body >> 16) & 255, (body >> 8) & 255, body & 255]
	return a if _rank(a) < 9 else ""


static func port() -> int:
	for a in OS.get_cmdline_user_args():   # (tests: several parties on one PC)
		if a.begins_with("--near-port="):
			return int(a.substr(12))
	return PORT


## This device's own key: a player whose game closed gets their seat back with it.
static func _key() -> String:
	for a in OS.get_cmdline_user_args():   # (tests: several players on one PC)
		if a.begins_with("--near-key="):
			return a.substr(11)
	var k := FileAccess.get_file_as_string(KEY_PATH) if FileAccess.file_exists(KEY_PATH) else ""
	if k.length() < 16:
		k = Crypto.new().generate_random_bytes(16).hex_encode()
		var f := FileAccess.open(KEY_PATH, FileAccess.WRITE)
		if f:
			f.store_string(k)
	return k


# ── Hosting ──────────────────────────────────────────────────────────────────

## Opens a party on this device. "" when it worked, else why not.
func host(setup: Dictionary) -> String:
	leave()
	_server = TCPServer.new()
	if _server.listen(port()) != OK:
		_server = null
		return "This device can't open a game right now. Is another copy of AlleyWay Brawlers already hosting on it?"
	_ears = PacketPeerUDP.new()
	if _ears.bind(port() + 1) != OK:
		_ears = null   # (not found by itself: its code still works)
	_begin("host")
	_party_id = randi()
	my_pid = 0
	_next_pid = 1
	_members = {0: {"key": _key(), "profile": _face(Decks.me(), setup), "setup": setup, "ready": true, "here": true}}
	party = {"mode": "duel", "cpus": true, "playing": false}
	_tell_party()
	return ""


func _begin(as_role: String) -> void:
	look(false)
	role = as_role
	last_why = ""
	Net.disconnect_from_server()   # (a friend's challenge or the online queue can't cut in; back when the party's over)


func _tell_party() -> void:
	party.players = _members.keys().map(func(pid): return {"pid": pid, "profile": _members[pid].profile, "deck": str(_members[pid].setup.get("name", "")),
		"clan": str(_members[pid].setup.get("clan", "")), "ready": _members[pid].ready, "here": _members[pid].here, "host": pid == 0})
	for l in _links:
		if l.pid > 0:
			_put(l.ws, "near:party", party.merged({"you": l.pid}))
	changed.emit()


func set_mode(mode: String) -> void:
	if role == "host" and mode in ["duel", "ffa"]:
		party.mode = mode
		_tell_party()


func set_cpus(fill: bool) -> void:
	if role == "host":
		party.cpus = fill
		_tell_party()


## What stops the host from starting ("": nothing).
func start_problem() -> String:
	var n: int = party.get("players", []).size()
	if party.get("playing", false):
		return "The last match is still being played"
	if n < 2:
		return "Waiting for someone to join"
	if party.mode == "duel" and n > 2:
		return "1 v 1 is for two: switch to Free-For-All"
	if party.mode == "ffa" and n < 3 and not party.cpus:
		return "A free-for-all needs three: wait for one more, or let CPUs fill in"
	if party.players.any(func(p): return not p.ready):
		return "Waiting for everyone to be ready"
	return ""


func start_match(arena := "") -> void:
	if role != "host" or start_problem() != "":
		return
	var entries: Array = []
	for pid in _members:
		entries.append({"pid": pid, "profile": _members[pid].profile, "setup": _members[pid].setup})
	if party.mode == "ffa" and party.cpus:
		var decks: Array = Decks.rivals()   # (a clan each, with any of its decks)
		decks.shuffle()
		var spare: Array = []
		for d in decks:
			if not spare.any(func(s): return s.clan == d.clan):
				spare.append(d)
		var k := 0
		while entries.size() < SEATS and not spare.is_empty():
			k += 1
			var who: Dictionary = Decks.rival_profile(spare[k % spare.size()])
			who.merge({"title": null, "card_back": null, "cpu": true, "border_tier": null})
			entries.append({"pid": -1, "bot": true, "setup": spare[k % spare.size()], "profile": who})
	party.playing = true
	for pid in _members:
		_members[pid].ready = pid == 0
	_tell_party()
	current = Match.new(_to_player)
	current.bot_pace = bot_pace
	if turn_secs > 0:
		current.turn_secs = turn_secs
	current.start(entries, arena)


## A match's message for one player.
func _to_player(pid: int, name: String, data: Dictionary) -> void:
	if pid == 0:
		_local.append([name, data])
		return
	for l in _links:
		if l.pid == pid:
			_put(l.ws, name, data)


func kick(pid: int) -> void:
	if role != "host" or pid == 0 or not _members.has(pid):
		return
	for l in _links.duplicate():
		if l.pid == pid:
			_bye(l, "The host took you out of the game.")
	_gone(pid, true)


## Someone with no picture of their own (no account on their device) goes by their deck's leader.
static func _face(profile: Dictionary, setup: Dictionary) -> Dictionary:
	if profile.avatar_url == "" or profile.get("borrowed", false):
		profile.avatar_url = "card:%s" % setup.leader if setup.leader != "" else ""
		profile.borrowed = true
	return profile


## A player's link closed (for_good: they left, or were taken out).
func _gone(pid: int, for_good: bool) -> void:
	if not _members.has(pid):
		return
	if current and not current.over and current.seat_of(pid) != "" and not for_good:
		_members[pid].here = false   # (their seat waits for them)
		current.dropped(pid)
	else:
		if current:
			current.left(pid, "disconnect")
		_members.erase(pid)
	_tell_party()


func _bye(l: Dictionary, why: String) -> void:
	_put(l.ws, "near:bye", {"why": why})
	_links.erase(l)
	_let_go(l.ws)


## Closes a link in a moment (closing it at once would cut off the last words on their way).
func _let_go(ws: WebSocketPeer) -> void:
	var now := Time.get_ticks_msec()
	_dying.append([ws, now + 1000, now + 3000])


func _host_tick() -> void:
	var now := Time.get_ticks_msec()
	while _server.is_connection_available():
		var tcp := _server.take_connection()
		if _links.size() >= 12:
			tcp.disconnect_from_host()
			continue
		var ws := _socket()
		if ws.accept_stream(tcp) == OK:
			_links.append({"ws": ws, "pid": -1, "since": now})
	for l in _links.duplicate():
		l.ws.poll()
		while _links.has(l) and l.ws.get_ready_state() == WebSocketPeer.STATE_OPEN and l.ws.get_available_packet_count() > 0:
			var m := unpack(l.ws.get_packet())
			if not m.is_empty():
				_from_guest(l, m[0], m[1])
		if not _links.has(l):
			continue
		if l.ws.get_ready_state() == WebSocketPeer.STATE_CLOSED:
			_links.erase(l)
			if l.pid > 0:
				_gone(l.pid, false)
		elif l.pid < 0 and now - l.since > 10000:   # (it never said who it is)
			_links.erase(l)
			_let_go(l.ws)
	if _ears:
		while _ears.get_available_packet_count() > 0:
			var ask := _ears.get_packet()
			if ask.size() == HELLO.length() and ask.get_string_from_ascii() == HELLO:
				_ears.set_dest_address(_ears.get_packet_ip(), _ears.get_packet_port())
				_ears.put_packet(JSON.stringify({"alleyway": PROTO, "id": _party_id, "name": _members[0].profile.username, "players": _members.size(), "playing": party.playing}).to_utf8_buffer())
	if current:
		current.tick()
		if current.over and party.playing:
			party.playing = false
			for pid in _members.keys():
				if not _members[pid].here:   # (never came back)
					_members.erase(pid)
			_tell_party()
	var mail := _local
	_local = []
	for m in mail:   # (through the same wringer as everyone else's, so nothing on screen is the rules' own)
		Net.event.emit(m[0], Net.normalize(JSON.parse_string(JSON.stringify(m[1]))))


func _from_guest(l: Dictionary, name: String, data: Dictionary) -> void:
	if l.pid < 0:
		if name == "near:hello":
			_hello(l, data)
		return
	var who: Dictionary = _members[l.pid]
	match name:
		"near:ready":
			who.ready = data.get("ready") is bool and data.ready
			_tell_party()
		"near:deck":
			var why := Decks.problem(data.get("deck"))
			if why != "":
				_put(l.ws, "near:no", {"why": why})
				return
			who.setup = Decks.clean(data.deck)
			_face(who.profile, who.setup)
			_tell_party()
		"near:leave":
			var pid: int = l.pid
			_links.erase(l)
			_let_go(l.ws)
			_gone(pid, true)
		_:
			if current and (name.begins_with("mp:") or name.begins_with("ffa:")):
				current.handle(l.pid, name, data)


func _hello(l: Dictionary, data: Dictionary) -> void:
	if not data.get("v") is int or data.v != PROTO:
		_bye(l, "That game is on another version of AlleyWay Brawlers: update the game on both devices.")
		return
	var key: String = data.key if data.get("key") is String else ""
	if key.length() < 4 or key.length() > 64:
		_bye(l, "That didn't work. Try again.")
		return
	if key == _members[0].key:
		_bye(l, "You're already in that game.")
		return
	for pid in _members:
		if _members[pid].key == key:   # (back again: their link dropped, or their game closed)
			for o in _links.duplicate():
				if o.pid == pid:
					_links.erase(o)
					_let_go(o.ws)
			l.pid = pid
			_members[pid].here = true
			var playing: bool = current != null and not current.over and current.seat_of(pid) != ""
			if playing:
				current.back(pid)
			_put(l.ws, "near:in", {"playing": playing})
			_tell_party()
			return
	if _members.size() >= SEATS:
		_bye(l, "That game is full.")
		return
	var why := Decks.problem(data.get("deck"))
	if why != "":
		_bye(l, why)
		return
	l.pid = _next_pid
	_next_pid += 1
	_members[l.pid] = {"key": key, "profile": _face(Decks.clean_profile(data.get("profile")), data.deck), "setup": Decks.clean(data.deck), "ready": false, "here": true}
	_put(l.ws, "near:in", {"playing": false})
	_tell_party()


# ── Joining ──────────────────────────────────────────────────────────────────

func join(address: String, setup: Dictionary) -> void:
	leave()
	_begin("guest")
	_address = address
	_my_deck = setup
	_linked = false
	_lost_at = Time.get_ticks_msec()
	party = {}
	_dial()


func _dial() -> void:
	_try_at = Time.get_ticks_msec() + 5000
	_ws = _socket()
	if _ws.connect_to_url("ws://%s:%d" % [_address, port()]) != OK:
		_ws = null


func _guest_tick() -> void:
	var now := Time.get_ticks_msec()
	if _ws:
		var ws := _ws
		ws.poll()
		while _ws == ws and ws.get_ready_state() == WebSocketPeer.STATE_OPEN and ws.get_available_packet_count() > 0:
			var m := unpack(ws.get_packet())
			if not m.is_empty():
				_from_host(m[0], m[1])
		if role != "guest" or _ws != ws:
			return
		if ws.get_ready_state() == WebSocketPeer.STATE_OPEN and not ws.has_meta("hello"):
			ws.set_meta("hello", true)
			_put(ws, "near:hello", {"v": PROTO, "key": _key(), "profile": Decks.me(), "deck": _my_deck})
		elif ws.get_ready_state() == WebSocketPeer.STATE_CLOSED:
			_ws = null
			if _linked:
				_linked = false
				_lost_at = now
				_screen("_on_net_closed")
				changed.emit()
	if _linked:
		return
	var playing: bool = party.get("playing", false)
	if now - _lost_at > (RETRY_SECS if playing else 12) * 1000:
		_end("The host's game is gone. Are you still on the same network?" if not party.is_empty() else "Nobody answered. Check the code, and that both devices are on the same network. If the host is a Windows PC, it has to allow the game when Windows asks about the firewall.")
	elif now >= _try_at:
		if _ws:
			_ws.close()
		_dial()


func _from_host(name: String, data: Dictionary) -> void:
	match name:
		"near:in":
			_linked = true
			if data.get("playing", false):
				if not _screen("_on_net_opened"):   # (the duel screen asks for its match; with no duel on, ask here)
					_put(_ws, "mp:resync", {})
					_put(_ws, "ffa:resync", {})
			elif _in_duel():
				last_why = "The match ended while you were away."
				Game.go("nearby")
			changed.emit()
		"near:party":
			var list: Array = []
			for p in (data.get("players") if data.get("players") is Array else []).slice(0, SEATS):
				if p is Dictionary:
					list.append({"pid": int(str(p.get("pid", 0))), "profile": Decks.clean_profile(p.get("profile")), "deck": str(p.get("deck", "")).left(24),
						"clan": str(p.get("clan", "")).left(40), "ready": str(p.get("ready")) == "true", "here": str(p.get("here")) == "true", "host": str(p.get("host")) == "true"})
			my_pid = int(str(data.get("you", 0)))
			party = {"mode": "ffa" if str(data.get("mode")) == "ffa" else "duel", "cpus": str(data.get("cpus")) == "true", "playing": str(data.get("playing")) == "true", "players": list}
			changed.emit()
		"near:no":
			_toast(str(data.get("why", "")).left(200))
		"near:bye":
			_end(str(data.get("why", "")).left(200))
		_:
			if name in FROM_HOST:
				if name.ends_with(":start"):   # (only what a nearby match has)
					for k in data.keys():
						if not k in START_KEYS:
							data.erase(k)
				Net.event.emit(name, data)


func _at(screen: String) -> bool:
	var s := get_tree().current_scene
	return s != null and s.scene_file_path == Game.SCREENS[screen]


func _in_duel() -> bool:
	return _at("duel")


## Tells the duel screen its link dropped or is back. False with no duel on screen.
func _screen(method: String) -> bool:
	if not _in_duel() or not get_tree().current_scene.has_method(method):
		return false
	get_tree().current_scene.call(method)
	return true


func _toast(msg: String) -> void:
	var s := get_tree().current_scene
	if msg != "" and s is Control:
		UI.toast(s, msg, UI.RED)


# ── Both ─────────────────────────────────────────────────────────────────────

func linked() -> bool:
	return role == "host" or _linked


func set_ready(yes: bool) -> void:
	if role == "guest" and _linked:
		_put(_ws, "near:ready", {"ready": yes})


func set_deck(setup: Dictionary) -> void:
	_my_deck = setup
	if role == "host":
		_members[0].setup = setup
		_face(_members[0].profile, setup)
		_tell_party()
	elif role == "guest" and _linked:
		_put(_ws, "near:deck", {"deck": setup})


## Net.send while a party is on.
func send(name: String, data) -> bool:
	if not (name.begins_with("mp:") or name.begins_with("ffa:")):
		return false
	var d: Dictionary = data if data is Dictionary else {}
	if role == "host":
		if current == null or current.over:
			return false
		current.handle(0, name, d.duplicate(true))
		return true
	if not _linked:
		return false
	_put(_ws, name, d)
	return true


## Leaves the party (the host's closes for everyone).
func leave() -> void:
	if role != "":
		_end("", false)


func _end(why: String, tell := true) -> void:
	var was := role
	role = ""   # (first: what follows must not come back here)
	if was == "host":
		for l in _links.duplicate():
			_bye(l, "The host closed the game.")
		_server.stop()
		if _ears:
			_ears.close()
	elif _ws:
		if _linked:
			_put(_ws, "near:leave", {})
		_let_go(_ws)
	_server = null
	_ears = null
	_ws = null
	_links = []
	_members = {}
	_local = []
	_linked = false
	current = null
	party = {}
	last_why = why
	if not Game.offline and Api.token != "":
		Net.connect_to_server()
	if tell:
		if _in_duel():
			Game.go("nearby")
		ended.emit(why)


func _process(_delta: float) -> void:
	for d in _dying.duplicate():
		var now := Time.get_ticks_msec()
		d[0].poll()
		if d[0].get_ready_state() == WebSocketPeer.STATE_CLOSED or now > d[2]:
			_dying.erase(d)
		elif now > d[1] and d[0].get_ready_state() == WebSocketPeer.STATE_OPEN:
			d[0].close()
	if role == "host":
		_host_tick()
	elif role == "guest":
		_guest_tick()
	if on() and (_at("main_menu") or _at("login")):   # (whatever way they got there, they've left)
		leave()
	if _voice:
		_look_tick()


static func _socket() -> WebSocketPeer:
	var ws := WebSocketPeer.new()
	ws.inbound_buffer_size = 2 * MAX_PACKET
	ws.outbound_buffer_size = 4 * MAX_PACKET
	ws.max_queued_packets = 1024
	ws.heartbeat_interval = 12.0   # (a device that vanished is noticed within two; loading a match takes less)
	return ws


static func pack(name: String, data) -> PackedByteArray:
	return JSON.stringify([name, data]).to_utf8_buffer().compress(FileAccess.COMPRESSION_GZIP)


static func _put(ws: WebSocketPeer, name: String, data) -> void:
	if ws and ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		ws.send(pack(name, data))


## A message off the wire, [name, data], or [] when it isn't one.
static func unpack(bytes: PackedByteArray) -> Array:
	if bytes.size() < 10 or bytes.size() > MAX_PACKET or bytes[0] != 0x1f or bytes[1] != 0x8b:
		return []
	var text := bytes.decompress_dynamic(MAX_TEXT, FileAccess.COMPRESSION_GZIP).get_string_from_utf8()
	var v = JSON.parse_string(text) if text != "" else null
	if not v is Array or v.size() != 2 or not v[0] is String or not v[1] is Dictionary:
		return []
	return [v[0], Net.normalize(v[1])]


# ── Finding games ────────────────────────────────────────────────────────────

## Looks for games on the networks this device is on, until told to stop.
func look(yes: bool) -> void:
	if not yes:
		if _voice:
			_voice.close()
		_voice = null
		games = {}
		return
	if _voice or on():
		return
	_voice = PacketPeerUDP.new()
	if _voice.bind(0) != OK:
		_voice = null
		return
	_voice.set_broadcast_enabled(true)
	_ask_at = 0


func _look_tick() -> void:
	var now := Time.get_ticks_msec()
	if now >= _ask_at:
		_ask_at = now + 1500
		var to := {"255.255.255.255": true}
		for a in addresses():
			var p: PackedStringArray = (a[0] as String).split(".")
			to["%s.%s.%s.255" % [p[0], p[1], p[2]]] = true
			to["%s.%s.%s.1" % [p[0], p[1], p[2]]] = true   # (the phone whose hotspot or tethering this is, if it's the host)
		for a in to:
			_voice.set_dest_address(a, port() + 1)
			_voice.put_packet(HELLO.to_ascii_buffer())
	while _voice.get_available_packet_count() > 0:
		var bytes := _voice.get_packet()
		var from := _voice.get_packet_ip()
		var v = JSON.parse_string(bytes.get_string_from_utf8()) if bytes.size() < 600 else null
		if v is Dictionary and v.get("alleyway") is float and (games.has(from) or games.size() < 20):
			var id := int(v.id) if v.get("id") is float else 0
			var twin: Array = games.keys().filter(func(a): return a != from and games[a].id == id and id != 0)
			if not twin.is_empty():   # (the same game by another address: the likelier one)
				if _rank(twin[0]) <= _rank(from):
					continue
				games.erase(twin[0])
			var was = games.get(from, {})
			games[from] = {"name": Decks.clean_profile({"username": v.get("name")}).username, "players": clampi(int(v.players), 1, SEATS) if v.get("players") is float else 1,
				"id": id, "playing": v.get("playing") is bool and v.playing, "same": int(v.alleyway) == PROTO, "at": now}
			if was.get("players") != games[from].players or was.get("playing") != games[from].playing:
				changed.emit()
	for a in games.keys():
		if now - games[a].at > 6000:
			games.erase(a)
			changed.emit()
