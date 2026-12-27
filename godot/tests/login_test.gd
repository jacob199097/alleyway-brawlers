extends Control
## The saved login: made new while it's good, kept when the server can't be reached (only just starting again, or no internet),
## and asked for again, with the reason, once it has run out. With a little server of its own.
##   godot --headless --path godot res://tests/login_test.tscn

const PORT := 4177
var _tcp := TCPServer.new()
var _open: Array = []          # [connection, what it has sent so far]
var _asked: Array = []         # "GET /api/profile/me" …, in order
var _tokens: Array = []        # the token each came with
var _me := 200                 # what /api/profile/me answers
var _busy := 0                 # this many answers are 503 first
var _bad := 0


func _ok(what: String, right: bool) -> void:
	print("ok   " if right else "FAIL ", what)
	if not right:
		_bad += 1


func _ready() -> void:
	# (out of the scene's place: the screens change underneath it)
	await get_tree().process_frame
	var root := get_tree().root
	root.remove_child(self)
	root.add_child(self)
	_run()


func _process(_delta: float) -> void:
	while _tcp.is_listening() and _tcp.is_connection_available():
		_open.append([_tcp.take_connection(), ""])
	for o in _open.duplicate():
		var c: StreamPeerTCP = o[0]
		c.poll()
		if c.get_status() != StreamPeerTCP.STATUS_CONNECTED:
			_open.erase(o)
			continue
		if c.get_available_bytes() > 0:
			o[1] += c.get_utf8_string(c.get_available_bytes())
		var head: int = o[1].find("\r\n\r\n")
		if head < 0:
			continue
		var long := RegEx.create_from_string("(?i)content-length: (\\d+)").search(o[1])
		if long and o[1].length() < head + 4 + int(long.get_string(1)):
			continue
		_open.erase(o)
		_answer(c, o[1])


func _answer(c: StreamPeerTCP, said: String) -> void:
	var first := said.get_slice("\r\n", 0).split(" ")
	var what := "%s %s" % [first[0], first[1].get_slice("?", 0)]
	if not first[1].begins_with("/socket.io"):
		_asked.append(what)
		var t := RegEx.create_from_string("(?i)authorization: Bearer (\\S+)").search(said)
		_tokens.append(t.get_string(1) if t else "")
	var code := 404
	var data := {"error": "Not found."}
	match what:
		"GET /api/profile/me":
			code = _me
			data = {"username": "Mara", "level": 3, "karat": 10, "chosen_clan": 1} if code == 200 else {"error": "Your login has run out.", "code": "signed_out"} if code == 401 else {"error": "oops"}
		"POST /api/auth/renew":
			code = 200
			data = {"token": "fresh-%d" % _asked.count(what)}
		"POST /api/auth/login":
			code = 401
			data = {"error": "Invalid credentials."}
		"GET /api/content/manifest":
			code = 200
			data = {"client": {}, "cards": {}, "art": {}, "backs": {}, "sfx": {}}
	if _busy > 0 and not first[1].begins_with("/socket.io"):
		_busy -= 1
		code = 503
	var body := JSON.stringify(data).to_utf8_buffer()
	c.put_data(("HTTP/1.1 %d X\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % [code, body.size()]).to_utf8_buffer() + body)


func _up() -> void:
	_tcp.listen(PORT, "127.0.0.1")


func _down() -> void:
	_tcp.stop()


func _screen() -> String:
	var s := get_tree().current_scene
	return s.scene_file_path.get_file().get_basename() if s else ""


## Until it's so, for so many seconds at most.
func _until(there: Callable, secs := 25.0) -> bool:
	var end := Time.get_ticks_msec() + secs * 1000.0
	while Time.get_ticks_msec() < end:
		if there.call():
			return true
		await get_tree().process_frame
	return false


## The words on a screen, joined.
func _words(n: Node) -> String:
	var out: String = str(n.text) + "\n" if n is Label or n is Button else ""
	for c in n.get_children():
		if not (c is CanvasItem) or c.visible:
			out += _words(c)
	return out


func _press(text: String) -> bool:
	for b in get_tree().current_scene.find_children("*", "Button", true, false):
		if b.text == text and b.is_visible_in_tree():
			b.pressed.emit()
			return true
	return false


func _run() -> void:
	Game.settings.server_url = "http://127.0.0.1:%d" % PORT
	Game.settings.tutorial_offered = true
	Game.server_override = ""
	Game.offline = false
	_up()

	print("== a login that's good")
	Api.token = "old"
	Game._renewed_msec = -1
	_ok("the player's there", await Game.check_login() == "ok" and Game.player.username == "Mara")
	await _until(func(): return Api.token != "old", 5.0)
	_ok("it was made new", Api.token == "fresh-1")
	await Game.check_login()
	_ok("once a day at most, and the new one is used", _asked.count("POST /api/auth/renew") == 1 and _tokens[-1] == "fresh-1")

	print("== the server starts again")
	_asked.clear()
	_busy = 1
	_ok("a question it couldn't take is asked again", await Game.check_login() == "ok" and _asked.count("GET /api/profile/me") == 2)
	_asked.clear()
	_busy = 1
	var r: Dictionary = await Api.request("POST", "/api/auth/renew")
	_ok("something to be done is not (it might be done twice)", r.status == 503 and _asked.size() == 1)
	_busy = 2
	_ok("not back yet: nothing's wrong with the login", await Game.check_login() == "away" and Api.token == "fresh-1")
	_me = 500
	_ok("nor when it answers with an error", await Game.check_login() == "away" and Api.token == "fresh-1")
	_me = 200
	_down()
	_ok("nor when nothing answers", await Game.check_login() == "away" and Api.token == "fresh-1")

	print("== the main menu, with no server")
	Game.go("main_menu")
	_ok("it says so", await _until(func(): return _screen() == "main_menu" and "CAN'T REACH THE SERVER" in _words(get_tree().current_scene).to_upper()))
	_ok("and opens with what's known", await _until(func(): return "MARA" in _words(get_tree().current_scene).to_upper(), 5.0) and Api.token == "fresh-1")
	var menu := get_tree().current_scene
	await _until(func(): return UI.dialog_open(menu) != null)   # (What's New: this version's notes)
	_up()
	_asked.clear()
	await _until(func(): return _asked.count("GET /api/profile/me") >= 2)
	_ok("it doesn't change under something that's open", get_tree().current_scene == menu and not Game._going and UI.dialog_open(menu) != null)
	UI.dialog_open(menu).queue_free()
	_ok("the server's back: it opens again by itself", await _until(func(): return _screen() == "main_menu" and get_tree().current_scene != menu and is_instance_valid(get_tree().current_scene)))

	print("== starting the game, with no server")
	await _until(func(): return not Game._going)
	_down()
	Game.go("boot")
	_ok("it says so, and keeps the login", await _until(func(): return _screen() == "boot" and "LOGIN IS SAVED" in _words(get_tree().current_scene).to_upper()) and Api.token == "fresh-1")
	_up()
	_ok("the server's back: on to the menu by itself", await _until(func(): return _screen() == "main_menu") and Api.token == "fresh-1")
	await _until(func(): return not Game._going)
	_down()
	Game.go("boot")
	await _until(func(): return _screen() == "boot" and "LOGIN IS SAVED" in _words(get_tree().current_scene).to_upper())
	_ok("PLAY OFFLINE", _press("PLAY OFFLINE") and await _until(func(): return _screen() == "main_menu") and Game.offline and Game.player.username == "Guest")
	_up()
	_ok("GO ONLINE is on the menu", await _until(func(): return "GO ONLINE" in _words(get_tree().current_scene), 10.0))
	await _until(func(): return not Game._going)
	_press("GO ONLINE")
	_ok("back as themselves, with no password", await _until(func(): return _screen() == "main_menu" and Game.player.get("username") == "Mara") and Api.token == "fresh-1")

	print("== screens whose questions fail (all but who's asking)")
	for s in ["achievements", "auction_house", "card_library", "clan_select", "crew", "crew_battle", "deck_builder", "leaderboard", "mailbox", "shop", "social", "story", "territory", "turf_defense"]:
		await _until(func(): return not Game._going)
		Game.go(s)
		var said := await _until(func(): return _screen() == Game.SCREENS[s].get_file().get_basename() and UI.dialog_open(get_tree().current_scene) != null)
		var words := _words(UI.dialog_open(get_tree().current_scene)) if said else ""
		_ok("%s says so, with a way on" % s, "TRY AGAIN" in words or "BACK" in words)
	await _until(func(): return not Game._going)
	Game.go("main_menu")
	_ok("and the quest board", await _until(func(): return _screen() == "main_menu" and "QUESTS COULDN'T BE LOADED" in _words(get_tree().current_scene).to_upper()))

	print("== a login that has run out")
	await _until(func(): return not Game._going)
	r = await Api.request("POST", "/api/auth/login", {"email": "a", "password": "b"})
	await get_tree().process_frame
	_ok("a wrong password is not that", r.status == 401 and Api.token == "fresh-1" and not Game._going)
	_me = 401
	Api.request("GET", "/api/profile/me")
	_ok("the login screen, which says why", await _until(func(): return _screen() == "login" and "SIGNED OUT" in _words(get_tree().current_scene).to_upper()) and Api.token == "")
	Api.token = "old"
	Game.go("boot")
	await _until(func(): return _screen() == "boot", 5.0)
	_ok("the same as the game starts", await _until(func(): return _screen() == "login" and "SIGNED OUT" in _words(get_tree().current_scene).to_upper()) and Api.token == "")
	_me = 200
	Api.token = "old"
	Game.go("main_menu")
	await _until(func(): return _screen() == "main_menu" and not Game._going)
	Net._handle('44{"message":"Invalid or expired token."}')
	_ok("and when it's the live connection that's refused", await _until(func(): return _screen() == "login") and Api.token == "")

	print("the saved login: all right" if _bad == 0 else "%d WRONG" % _bad)
	get_tree().quit(1 if _bad else 0)
