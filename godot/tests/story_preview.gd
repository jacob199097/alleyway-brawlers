extends Node
## Pictures of Story Mode for checking it by eye (not part of the test suite; needs a screen):
##   godot --path godot --fixed-fps 30 res://tests/story_preview.tscn -- <folder> [city|pages <clan> <mission> <before|after> [choices, as 0,1] [the way you came, as 1,6]|screens <server>|match <server> <clan> <mission>
## |together <server> <clan> <mission> <name>]   (run it twice, with two names: they find each other)
## pages: every page of a cutscene, once it's full, and every question (add more scenes after a "+").
## watch: a menu of every cutscene, to sit and watch them (no server needed; Escape skips one, and closes the menu).
## screens and match need tests/mock_server.mjs running (STORY_CLEARED=arsonists:1-2-3-4-5,militia:1-6 for some progress);
## match plays a mission alone to its result (add --autoplay: the CPU plays your side too; --talk: a picture of every line
## its foe says and of its twist; --skip: together, both ask to skip the opening comic; --no-comic: OPENING COMIC: OFF; --mobile: a phone's shape).

const City := preload("res://scripts/ui/city_view.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "."
	match args[1] if args.size() > 1 else "city":
		"city": await _city()
		"watch": await _watch()
		"screens": await _screens(args[2])
		"match": await _match(args[2], args[3], int(args[4]))
		"together": await _match(args[2], args[3], int(args[4]), args[5])
		"pages":
			for one in " ".join(args.slice(2)).split(" + "):
				await _comic_pages(one.split(" "))
	get_tree().quit()


func _watch() -> void:
	var over := [false]
	var menu := Control.new()
	menu.size = Vector2(1920, 1080)
	add_child(menu)
	UI.background(menu, "menu_background.jpg", 0.7)
	UI.title(menu, "CUTSCENES")
	var hint := UI.label("Click a scene to play it   ·   click or Space: next line   ·   Escape: skip the scene", 22, UI.MUTED)
	hint.position = Vector2(0, 112)
	hint.size = Vector2(1920, 30)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu.add_child(hint)
	var y := 172.0
	for c in Cutscene.story().campaigns:
		var clan := str(c.clan)
		var col: Color = Cutscene.color_of(clan)
		var name := UI.label(str(c.title).to_upper(), 30, col, true)
		name.position = Vector2(50, y + 10)
		menu.add_child(name)
		var all: Array = []      # (one way through)
		for n in range(1, c.chapters.size() + 1):
			var ch: Dictionary = c.chapters[n - 1]
			var parts: Array = ["before", "after"].filter(func(p): return ch.get(p) is Array)
			for p in parts if n <= 5 else []:
				all.append([n, p])
			var at := Vector2(270 + (n - 1) * 176, y)
			var word := UI.label("%d. %s" % [n, str(ch.title)], 16, Color.WHITE, true)
			word.size.x = 170
			word.clip_text = true
			word.position = at
			menu.add_child(word)
			for i in parts.size():
				var b := UI.button("OPENING" if parts[i] == "before" else "ENDING", _film.bind(menu, clan, [[n, parts[i]]]), Vector2(82, 46), col)
				b.add_theme_font_size_override("font_size", 15)
				b.position = at + Vector2(i * 86, 32)
				menu.add_child(b)
		var whole := UI.button("PLAY ALL", _film.bind(menu, clan, all), Vector2(150, 56), UI.GOLD)
		whole.position = Vector2(1720, y + 26)
		menu.add_child(whole)
		y += 124.0
	var close := UI.button("CLOSE", func(): over[0] = true, Vector2(240, 60), UI.RED)
	close.position = Vector2(840, 960)
	menu.add_child(close)
	print("cutscene menu ready")
	while not over[0]:
		await get_tree().process_frame
		if menu.visible and Input.is_key_pressed(KEY_ESCAPE) and not _held:
			over[0] = true
		_held = Input.is_key_pressed(KEY_ESCAPE)


var _held := false   # (the Escape that ended a scene doesn't close the menu too)


func _film(menu: Control, clan: String, scenes: Array) -> void:
	if not menu.visible:
		return
	menu.visible = false
	for s in scenes:
		print("playing ", clan, " ", s[0], " ", s[1])
		await Cutscene.play_chapter(self, clan, s[0], s[1])
	_held = Input.is_key_pressed(KEY_ESCAPE)
	menu.visible = true


func _sign_in(server: String, who := "shots") -> void:
	Game.settings.server_url = server
	Game.settings.story_comic = not "--no-comic" in OS.get_cmdline_user_args()
	if "--mobile" in OS.get_cmdline_user_args():   # (a phone's shape: its window as asked for, not the whole screen)
		get_window().mode = Window.MODE_WINDOWED
		get_window().size = Vector2i(2400, 1080)
	var holder := Node.new()   # (screen changes free the current scene; this one stays)
	get_tree().root.add_child.call_deferred(holder)
	await get_tree().process_frame
	get_tree().current_scene = holder
	var r := await Api.request("POST", "/api/auth/login", {"email": who + "@x.com", "password": "x"})
	Api.token = r.data.token
	Game.player = r.data.player
	Net.connect_to_server()


func _wait(s: float) -> void:
	await get_tree().create_timer(s, true, false, true).timeout


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(_out.path_join(name + ".png"))
	print("shot ", name)


func _screens(server: String) -> void:
	await _sign_in(server)
	Game.go("fight_mode")
	await _wait(3.0)
	await _shot("1_fight_mode")
	Game.go("story")
	await _wait(4.0)
	await _shot("2_story")
	var s := get_tree().current_scene
	s._select("arsonists", 0)
	await _wait(3.0)
	await _shot("3_finished")
	s._select("militia", 0)
	await _wait(3.0)
	await _shot("4_next")
	s._select("nebula", 4)
	await _wait(3.0)
	await _shot("5_locked")
	s._select("pirates", 1)
	await _wait(2.0)
	s._quick_match()
	await _wait(2.0)
	await _shot("6_queue")
	Net.send("coop:leave")


## Alone against a chapter: through its opening, the match itself (both sides played by the CPU's rules), its phases,
## the ending and the results.
func _match(server: String, clan: String, n: int, who := "") -> void:
	await _sign_in(server, who if who != "" else "shots")
	Game.go("story")
	await _wait(3.0)
	var s := get_tree().current_scene
	s._select(clan, n)
	await _wait(1.5)
	var args := OS.get_cmdline_user_args()
	var heard := {}
	if who != "":
		s._quick_match()
	else:
		s._solo()
	await _wait(5.0)
	await _shot("1_opening")
	var ends := Time.get_ticks_msec() + 420000
	var was := ""
	var shots := 0
	while Time.get_ticks_msec() < ends:
		await get_tree().process_frame
		var scene := get_tree().current_scene
		var film = get_tree().get_first_node_in_group("cutscene")
		if film and "--skip" in args and was != "duel" and film._vote.is_valid():
			await _wait(2.0 if who == "ann" else 5.0)
			if is_instance_valid(film) and not film._asked:
				await _shot("1_before_asking")
				film._skip()
				await _wait(0.6)
				if is_instance_valid(film):
					await _shot("1_asked_to_skip")
			continue
		if film:                                      # (watch a few seconds, then on)
			await _wait(2.5)
			if is_instance_valid(film):
				if was == "duel":
					await _shot("8_ending")
					film._skip()                      # (to its question, if it has one, and the last answer)
					var until := Time.get_ticks_msec() + 9000
					while is_instance_valid(film) and film._ask_on.is_empty() and Time.get_ticks_msec() < until:
						await get_tree().process_frame
					if is_instance_valid(film) and not film._ask_on.is_empty():
						await _wait(1.5)
						await _shot("8_question")
						film._ask_on.chosen = int(film._ask_on.n) - 1
						await _wait(1.0)
				if is_instance_valid(film):
					film._end()
			await _wait(1.0)
			continue
		if scene == null:
			continue
		if scene.scene_file_path == Game.SCREENS.duel and was != "duel":
			was = "duel"
			await _wait(3.0)
			await _shot("2_face_off")
			scene._base_speed = 4.0
			Engine.time_scale = 4.0
		elif was == "duel" and scene.scene_file_path == Game.SCREENS.post_match:
			Engine.time_scale = 1.0
			await _wait(5.0)
			await _shot("9_result")
			var play = Game.match_result.get("play", {})   # (its Play of the Match: duel.gd _note_play)
			print("play of the match: turn ", play.get("turn"), ", ", play.get("damage"), " Morale, ", play.get("kos"), " KOs, ", play.get("hits", []).size(), " blows, by ", play.hits.map(func(h): return h.card.get("name")) if play.has("hits") else "")
			return
		elif was == "duel" and "--talk" in args and str(scene.showing).begins_with("twist") and heard.get("twists", 0) < 2:
			heard.twists = int(heard.get("twists", 0)) + 1
			await _wait(0.12)
			await _shot("5_twist_%d" % heard.twists)
			while is_instance_valid(scene) and str(scene.showing).begins_with("twist"):
				await get_tree().process_frame
		elif was == "duel" and "--talk" in args and _line_up(scene) and not heard.has(_line_up(scene)):
			var up := _line_up(scene)
			heard[up] = true
			var talk = (scene._turf if scene._turf else scene._foe).talk
			await _wait(1.0)
			await _shot("4_talk_%02d_%s" % [heard.size(), talk._last_kind])
		elif was == "duel" and scene._turf_phase >= 1 and shots == 0:
			shots = 1
			await _shot("3_phase")
	print("match: no result in time")


## The line their foe is saying, or "".
func _line_up(scene: Node) -> String:
	var show = scene._turf if scene._turf else scene._foe
	return str(show.talk._now.get_meta("balloon")._text.text) if show and show.talk._now else ""


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


## Several moments in one sheet, three across.
func _sheet(name: String, shots: Array) -> void:
	var sheet := Image.create(3 * 800, ceili(shots.size() / 3.0) * 450, false, Image.FORMAT_RGB8)
	for i in shots.size():
		await shots[i].call()
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image()
		im.convert(Image.FORMAT_RGB8)
		if DirAccess.dir_exists_absolute(_out + "/full"):      # (each one at its real size too)
			im.save_png("%s/full/%s_%d.png" % [_out, name, i])
		im.resize(800, 450, Image.INTERPOLATE_BILINEAR)
		sheet.blit_rect(im, Rect2i(0, 0, 800, 450), Vector2i(i % 3 * 800, i / 3 * 450))
	sheet.save_png("%s/%s.png" % [_out, name])


## Every page of a cutscene when it's full, and every question, each to its own file.
func _comic_pages(a: PackedStringArray) -> void:
	var clan := a[0]
	var n := int(a[1])
	var picks: Array = Array(a[3].split(",")).map(func(x): return int(x)) if a.size() > 3 and a[3] != "" else []
	if a.size() > 4:
		Cutscene.paths[clan] = Array(a[4].split(",")).map(func(x): return int(x))
	var name := "%s_%d_%s" % [clan, n, a[2]]
	var got := [false, null]
	(func():
		got[1] = await Cutscene.play_chapter(self, clan, n, a[2])
		got[0] = true).call()
	await get_tree().process_frame
	var film = get_tree().get_first_node_in_group("cutscene")
	var page := 0
	var last: Image = null
	var shot := 0
	var idle := 0
	while not got[0] and is_instance_valid(film):
		await get_tree().process_frame
		idle += 1
		if not is_instance_valid(film):
			break
		if film._pages != page:
			if last:
				last.save_png("%s/%s_%02d.png" % [_out, name, shot])
				shot += 1
				last = null
			page = film._pages
			idle = 0
		if not film._ask_on.is_empty():
			await _frames(45)
			film._ask_move(1)
			await _frames(12)
			await _shot("%s_%02d_ask" % [name, shot])
			shot += 1
			film._ask_on.chosen = picks.pop_front() if not picks.is_empty() else 0
			await _frames(6)
			idle = 0
		elif film._more.visible or idle > 75:
			await _frames(26)
			await RenderingServer.frame_post_draw
			last = get_viewport().get_texture().get_image()
			if is_instance_valid(film):
				film._go = true
			idle = 0
			await _frames(2)
	if last:
		last.save_png("%s/%s_%02d.png" % [_out, name, shot])
	print("pages ", name, " -> ", got[1])


func _city() -> void:
	var host := Control.new()
	add_child(host)
	var c := City.make()
	host.add_child(c)
	var shots: Array = [func(): await _frames(30)]
	for id in c.clans:
		shots.append(func():
			c.focus(id, 0.0)
			await _frames(90))
	shots.append(func():
		c.focus("all", 0.0)
		for id in c.clans + [City.TOWN]:
			c.level(id, 0.0)
		await _frames(90))
	shots.append(func():
		c.level(c.clans[0], 1.0)
		c.level(City.TOWN, 0.5)
		await _frames(30))
	await _sheet("city", shots)
