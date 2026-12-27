extends Node
## A test player for online matches: logs in, joins the Casual queue, lets the CPU play its
## side through the server, and reports the result when the match ends.
## Run two at once against tests/mock_server.mjs:
##   godot --headless --path godot res://tests/online_bot.tscn -- <email> [server] [--autoplay]
## Flags after the email: "--autoplay" (required for the bot to play), "--drop" (disconnects once
## mid-match to test reconnecting; "--drop=<secs>": back after that long), "--restart" (has the mock server restart mid-match, as an
## update does: backend/socket/keep.js; "--restart=spoil": and change something, so the match is called off), "--drop-early" (disconnects
## before the match: at Scissors Paper Rock, which calls it off, or while waiting for a partner, who still finds them), "--concede"
## (concedes after a few turns), "--cpu" (plays the
## server's CPU instead of queueing; Ranked is against players only), "--ffa" (joins a
## free-for-all lobby, readies up, and plays its seat), "--turf=<boss>:<level>" (quick-matches Turf Defense
## for that boss level and plays its seat with its partner), "--raid" (joins a crew
## and makes an attack in the week's crew battle, from its screen).
## At the end it prints the KOs its veterans' tags counted (duel.gd _count_ko): the mock server prints its own count of the
## same match ("VETERAN KOS"), and the two must be the same.

const TIMEOUT_SECS := 900.0

var _email := ""
var _elapsed := 0.0
var _dropped := false
var _conceded := false
var _readied := false
var _kos_before := {}
var _kos_after := {}


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_email = args[0] if args.size() > 0 else "bot@example.com"
	Game.settings.server_url = args[1] if args.size() > 1 and not args[1].begins_with("--") else "http://127.0.0.1:3999"
	_run()


func _run() -> void:
	await get_tree().process_frame
	var holder := Node.new()   # screen changes free the current scene; keep this script alive
	get_tree().root.add_child(holder)
	get_tree().current_scene = holder
	var r := await Api.request("POST", "/api/auth/login", {"email": _email, "password": "x"})
	for i in 5:   # (a busy computer, or frames sped up: it gives up before the server has answered)
		if not r.ok:
			r = await Api.request("POST", "/api/auth/login", {"email": _email, "password": "x"})
	if not r.ok:
		_finish(1, "login failed: " + r.error)
		return
	Api.token = r.data.token
	Game.player = r.data.player
	Net.connect_to_server()
	var args := OS.get_cmdline_user_args()
	if "--cpu" in args:
		var why := await Game.request_cpu_match(false)
		if why != "":
			_finish(1, why)
	elif "--ffa" in args:
		Game.go("ffa_lobby")
	elif "--raid" in args:
		await Api.request("POST", "/api/crews/crew-0/join")
		Game.go("crew_battle")
	elif _turf_spec() != "":
		Net.coop_join = {"boss": _turf_spec().get_slice(":", 0), "level": int(_turf_spec().get_slice(":", 1))}
		Game.go("turf_defense")
	else:
		Game.go("matchmaking")


## "--turf=<boss>:<level>" → "<boss>:<level>" ("" without it).
func _turf_spec() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--turf="):
			return a.substr(7)
	return ""


func _process(delta: float) -> void:
	_elapsed = Time.get_ticks_msec() / 1000.0   # real time (tests run with sped-up frames)
	if _elapsed > TIMEOUT_SECS:
		_finish(1, "timed out")
		return
	var scene := get_tree().current_scene
	if scene == null:
		return
	var args := OS.get_cmdline_user_args()
	if scene.name == "FfaLobby" and not _readied and scene.get("_count") > 0:
		_readied = true
		print("[%s] in the lobby: ready" % _email)
		scene._toggle_ready()
	if scene.name == "CrewBattle" and not _readied and not (scene.get("_data") as Dictionary).is_empty():
		var rivals: Array = scene._data.battle.them.members.filter(func(m): return m.mine == null)
		_readied = true
		print("[%s] attacks %s" % [_email, rivals[0].username])
		scene._attack(rivals[0], null)
	if "--drop-early" in args and not _dropped and ((scene.get("_rps_id") is String and scene._rps_id != "") or scene.get("_looking") is Dictionary and not scene._looking.is_empty()):
		_dropped = true
		print("[%s] dropping the connection at %s" % [_email, scene.name])
		Net.disconnect_from_server()
		get_tree().create_timer(3.0, true, false, true).timeout.connect(func(): Net.connect_to_server())
	if scene.get("_rps_id") is String and _dropped and UI.dialog_open(scene):
		_finish(0, "said: %s" % " / ".join(UI.dialog_open(scene).find_children("*", "Label", true, false).map(func(l): return l.text)))
		return
	if scene.name == "Duel" and scene.get("_vet_kos") != null and scene._vet_kos.has("player"):
		if _kos_before.is_empty():
			_kos_before = scene._vet_kos.player.duplicate()
		_kos_after = scene._vet_kos.player.duplicate()
	if scene.name == "Duel" and scene.get("duel") != null and scene.duel.turn >= 3:
		if _flag("--drop") != "" and not _dropped:
			_dropped = true
			print("[%s] dropping the connection" % _email)
			Net.disconnect_from_server()
			get_tree().create_timer(maxf(3.0, float(_flag("--drop"))), true, false, true).timeout.connect(func(): Net.connect_to_server())
		if _flag("--restart") != "" and not _dropped:
			_dropped = true
			print("[%s] has the server restart on turn %d" % [_email, scene.duel.turn])
			Net.closed.connect(func(): print("[%s] told: %s" % [_email, _countdown_words(get_tree().current_scene)]), CONNECT_ONE_SHOT | CONNECT_DEFERRED)
			Net.event.connect(func(name: String, data):
				if name in ["mp:start", "ffa:start", "coop:start"]:
					print("[%s] back in the match, turn %d" % [_email, int(data.view.turn)]))
			Api.request("POST", "/mock/restart" + ("?spoil=1" if _flag("--restart") == "spoil" else ""))
	if scene.name == "Duel" and scene.get("overlay") != null and scene.get("_mode") == "over":
		var said: Control = UI.dialog_open(scene.overlay)
		if said:
			_finish(0, "said: %s" % " / ".join(said.find_children("*", "Label", true, false).map(func(l): return l.text)))
			return
	if scene.name == "Duel" and scene.get("duel") != null and scene.duel.turn >= 3:
		if "--concede" in args and not _conceded:
			_conceded = true
			print("[%s] conceding" % _email)
			Net.send("mp:concede", {"matchId": scene._match_id})
	if scene.name == "PostMatch":
		var d: Dictionary = Game.match_result
		var rw = d.get("rewards")
		_finish(0, "result %s (%s)%s, turns %s, morale %s vs %s, rewards %s" % [d.get("result"), d.get("reason", ""),
			"  ·  FFA place %s of %s" % [d.get("place"), (d.get("players", {}) as Dictionary).size()] if d.get("ffa", false) and not d.get("coop", false) \
				else "  ·  TURF %s %s, prize %s" % [d.get("boss", {}).get("id"), d.get("boss", {}).get("level_name"), (rw.get("prize") if rw is Dictionary else null)] if d.get("coop", false) else "",
			d.get("turns"), d.get("player_morale"), d.get("opponent_morale"),
			"+%s XP +%s Karat" % [rw.xpEarned, rw.karatEarned] if rw is Dictionary else "none"])
		if "--raid" in args:
			print("[%s] mode %s, crew battle %s" % [_email, d.get("mode"), JSON.stringify(d.get("crew_battle"))])


## "--name" → "yes", "--name=<value>" → its value, "" without it.
func _flag(name: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a == name:
			return "yes"
		if a.begins_with(name + "="):
			return a.get_slice("=", 1)
	return ""


func _countdown_words(scene: Node) -> String:
	var box = scene.get("_ui").get("countdown") if scene and scene.get("_ui") != null else null
	return "nothing" if box == null or not is_instance_valid(box) else " / ".join(box.find_children("*", "Label", true, false).map(func(l): return l.text))


func _finish(code: int, msg: String) -> void:
	set_process(false)
	var kos := {}
	for id in _kos_after:
		if int(_kos_after[id]) > int(_kos_before.get(id, 0)):
			kos[id] = int(_kos_after[id]) - int(_kos_before.get(id, 0))
	print("[%s] tags counted %s" % [_email, JSON.stringify(kos)])
	print("[%s] %s" % [_email, msg])
	get_tree().quit(code)
