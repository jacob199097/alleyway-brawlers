extends Node
## A test player for nearby play (scripts/near), through the real screens: run one host and one to three guests on one
## PC; each plays its side with the CPU's choices, and the match's result is printed.
##   godot --headless --path godot res://tests/near_bot.tscn -- host --near-key=host --players=2 --autoplay
##   godot --headless --path godot res://tests/near_bot.tscn -- guest --near-key=ann1 --autoplay
## Host: --players=N (start when N are in), --ffa (a free-for-all; CPUs fill it), --again (a second match after it).
## Either: --concede (gives up). --turn=N: when these happen (4). Guest: --drop (its link breaks once mid-match), --leave (leaves mid-match), --find (from the list, not by address).
## Several parties at once: --near-port=N, the same for each of a party.
## --throw: throws the arena's loose things about (with a screen); the other prints where it saw them come down.
## --shots=<folder>: pictures of the Nearby screen (not headless). --secs=N: give up after this long.

var _args := OS.get_cmdline_user_args()
var _host := false
var _name := ""
var _done := {}
var _matches := 0
var _end_at := 0


func _arg(flag: String, fallback := "") -> String:
	for a in _args:
		if a.begins_with("--%s=" % flag):
			return a.get_slice("=", 1)
	return fallback


func _ready() -> void:
	_host = "host" in _args
	_name = _arg("near-key", "bot")
	_end_at = Time.get_ticks_msec() + int(_arg("secs", "100")) * 1000
	await get_tree().process_frame
	var holder := Node.new()   # (screen changes free the current scene; this stays)
	get_tree().root.add_child(holder)
	get_tree().current_scene = holder
	Game.play_offline()
	Game.settings.near_name = _name.capitalize()
	Game.settings.near_deck = ""
	Game.go("nearby")


## Once per name: true the first time.
func _once(what: String) -> bool:
	if _done.has(what):
		return false
	_done[what] = true
	return true


func _shot(name: String, wait := 1.0) -> void:
	var dir := _arg("shots")
	if dir == "" or not _once("shot " + name):
		return
	await get_tree().create_timer(wait).timeout
	get_viewport().get_texture().get_image().save_png("%s/%s_%s.png" % [dir, _name, name])
	print("[%s] shot %s" % [_name, name])


func _process(_delta: float) -> void:
	var scene := get_tree().current_scene
	if Time.get_ticks_msec() > _end_at:
		_finish(1, "timed out (%s, party %s) %s" % [scene.name if scene else "?", Net.near.party, Net.near.last_why])
		return
	if scene == null:
		return
	var near: Node = Net.near
	if scene.name == "Nearby" and not scene._starting:
		var people: Array = near.party.get("players", [])
		if _host:
			if not near.on():
				_shot("door", 0.8)
				if (_arg("shots") == "" or Time.get_ticks_msec() > 5000) and _once("host"):
					if _arg("shots") != "":
						scene._how()
						await _shot("how", 0.8)
						scene._on_ended("")
						UI.dialog_open(scene).queue_free()
					scene._host()
					_shot("alone", 0.6)
			elif people.size() >= int(_arg("players", "2")) and not near.party.playing and _matches < (2 if "--again" in _args else 1):
				if "--ffa" in _args and near.party.mode != "ffa":
					near.set_mode("ffa")
				_shot("party", 0.6)
				if near.start_problem() == "" and (_arg("shots") == "" or _done.has("wait %d" % _matches)):
					_matches += 1
					print("[%s] starting match %d: %s" % [_name, _matches, people.map(func(p): return p.profile.username)])
					near.start_match()
				elif near.start_problem() == "" and _once("waiting"):
					get_tree().create_timer(2.0).timeout.connect(func(): _done["wait %d" % _matches] = true)
		elif not near.on():
			if "--find" in _args:
				if near.games.size() > 0:
					_shot("found", 0.3)
					if (_arg("shots") == "" or _done.has("seen")) and _once("join"):
						print("[%s] found %s" % [_name, near.games])
						scene._join(near.games.keys()[0])
					elif _once("look"):
						get_tree().create_timer(1.2).timeout.connect(func(): _done["seen"] = true)
			elif _once("join"):
				scene._join("127.0.0.1")
		elif near.linked() and not near.party.is_empty() and not near.party.playing and not scene._mine().is_empty() and not scene._mine().ready:
			if _once("ready %d" % _matches):
				near.set_ready(true)
				_shot("ready", 0.4)
	if scene.name == "Duel" and scene.get("_loose") and scene._loose._things.size() == 8:
		if _once("loose"):
			scene._loose.landed.connect(func(at, _p, what): print("[%s] %s came down at %s" % [_name, what, at]))
			if "--throw" in _args:
				_throw(scene._loose)
		if not "--throw" in _args and scene._loose._things.slice(4).any(func(t): return t.state == "held"):
			_shot("their_hand", 0.25)
		if not "--throw" in _args and scene._loose._things.slice(4).any(func(t): return t.state == "lies"):
			_shot("their_throw", 0.0)
	if scene.name == "Duel" and scene.get("duel") != null and scene.duel.turn >= int(_arg("turn", "4")):
		if "--drop" in _args and _once("drop"):
			print("[%s] link breaks" % _name)
			near._ws.close()
		if "--concede" in _args and _once("concede"):
			_shot("duel", 0.0)
			get_tree().create_timer(1.0).timeout.connect(func():
				for w in ["ffa", "mp"]:
					Net.send(w + ":concede", {"matchId": scene._match_id}))
		if "--leave" in _args and _once("leave"):
			print("[%s] leaves" % _name)
			near.leave()
			_finish(0, "left")
	if scene.name == "PostMatch" and _once("post %d" % scene.get_instance_id()):
		var d: Dictionary = Game.match_result
		print("[%s] result %s (%s), near %s, place %s, turns %s, rewards %s" % [_name, d.get("result"), d.get("reason"), d.get("near"), d.get("place", "-"), d.get("turns"), d.get("rewards")])
		_shot("results", 4.0)
		if not _host:
			_matches += 1
		var more: bool = "--again" in _args and (_matches < 2)
		await get_tree().create_timer(6.0 if _arg("shots") != "" else 1.0).timeout
		if more:
			Game.go("nearby")   # (BRAWL AGAIN)
		elif _host:   # (stays a moment, so the others hear the end)
			await get_tree().create_timer(4.0).timeout
			_finish(0, "done")
		else:
			_finish(0, "done")


func _throw(l) -> void:
	await get_tree().create_timer(16.0).timeout
	for n in 6:
		await get_tree().create_timer(3.0).timeout
		if not is_instance_valid(l) or not l.is_inside_tree():
			return
		var from: Vector2 = l._spot(l._things[n % 4].node.position)
		if not l.grab(from):
			continue
		var to := Vector2(randf_range(850, 1300), 560)
		for i in 30:
			l._trail.append([Time.get_ticks_msec(), from.lerp(to, i / 30.0)])
			l._things[l._held].target = l._carried(from.lerp(to, i / 30.0), l.HELD_AT)
			await get_tree().create_timer(0.02).timeout
		l._trail = [[Time.get_ticks_msec() - 60, to]]
		l._let_go(to + Vector2(randf_range(-60, 60), randf_range(-90, -20)))


func _finish(code: int, msg: String) -> void:
	set_process(false)
	print("[%s] %s" % [_name, msg])
	get_tree().quit(code)
