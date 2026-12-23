extends Node
## Pictures of Story Mode for checking it by eye (not part of the test suite; needs a screen):
##   godot --path godot --fixed-fps 30 res://tests/story_preview.tscn -- <folder> [city|scene <clan> <chapter> <before|after> [from]|places <arena> ...|cast <key> ...|screens <server>|match <server> <clan> <chapter>
## |together <server> <clan> <chapter> <name>]   (run it twice, with two names: they find each other)
## watch: a menu of every cutscene, to sit and watch them (no server needed; Escape skips one, and closes the menu).
## screens and match need tests/mock_server.mjs running (STORY_CLEARED=arsonists:5,militia:2 for some progress);
## match plays a chapter alone to its result (add --autoplay: the CPU plays your side too).

const City := preload("res://scripts/ui/city_3d.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const Stage := preload("res://scripts/ui/stage_3d.gd")
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "."
	match args[1] if args.size() > 1 else "city":
		"city": await _city()
		"watch": await _watch()
		"places": await _places(args.slice(2))
		"cast": await _cast(args.slice(2))
		"mugs": await _mugs(args.slice(2))
		"look": await _look(args[2], args.slice(3))
		"screens": await _screens(args[2])
		"match": await _match(args[2], args[3], int(args[4]))
		"together": await _match(args[2], args[3], int(args[4]), args[5])
		"scene": await _scene(args[2], int(args[3]), args[4], int(args[5]) if args.size() > 5 else 0)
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
		var all: Array = []
		for n in range(1, c.chapters.size() + 1):
			var ch: Dictionary = c.chapters[n - 1]
			var parts: Array = ["before", "after"].filter(func(p): return ch.get(p) is Array)
			for p in parts:
				all.append([n, p])
			var at := Vector2(300 + (n - 1) * 268, y)
			var word := UI.label("%d. %s" % [n, str(ch.title)], 19, Color.WHITE, true)
			word.position = at
			menu.add_child(word)
			for i in parts.size():
				var b := UI.button("OPENING" if parts[i] == "before" else "ENDING", _film.bind(menu, clan, [[n, parts[i]]]), Vector2(122, 52), col)
				b.position = at + Vector2(i * 130, 32)
				menu.add_child(b)
		var whole := UI.button("PLAY ALL", _film.bind(menu, clan, all), Vector2(170, 62), UI.GOLD)
		whole.position = Vector2(1690, y + 22)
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
		if film:                                      # (watch a few seconds, then on)
			await _wait(2.5)
			if is_instance_valid(film):
				if was == "duel":
					await _shot("8_ending")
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
			return
		elif was == "duel" and scene._turf_phase >= 1 and shots == 0:
			shots = 1
			await _shot("3_phase")
	print("match: no result in time")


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


## A chapter's cutscene from its line `from` on: nine moments of it, a click between each.
func _scene(clan: String, n: int, part: String, from: int) -> void:
	var ch := Cutscene.chapter(clan, n)
	var c := Cutscene.campaign(clan)
	Cutscene.play(self, (ch[part] as Array).slice(from), {"clan": clan, "place": ch.arena, "title": ch.title if from == 0 else "",
		"heading": "NIGHT %d  ·  %s" % [int(c.night), str(c.title).to_upper()]})
	var scene = get_child(-1).get_child(0)
	var shots: Array = [func(): await _frames(50)]
	for i in 8:
		shots.append(func():
			for n2 in 2:
				if is_instance_valid(scene):
					scene._go = true
				await _frames(3 if n2 == 0 else 60))
	await _sheet("scene_%s_%d_%s" % [clan, n, part], shots)


## Each place from the front, over a shoulder and close, with two people in it.
func _places(ids: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for id in ids:
		shots.append(func():
			c.go(id, ["cinder", "graves"], ["cinder"])
			await _frames(40))
		shots.append(func():
			c.speak("graves", "Hold the line.")
			c._film("over", c.actors.graves, c.actors.cinder)
			await _frames(25))
		shots.append(func():
			c.speak("cinder", "Tell me that was us.")
			c._film("medium", c.actors.cinder, c.actors.graves)
			await _frames(25))
	await _sheet("places", shots)


## People, two at a time: both, then each of them close.
func _cast(keys: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for i in range(0, keys.size(), 2):
		var a: String = keys[i]
		var b: String = keys[mini(i + 1, keys.size() - 1)]
		shots.append(func():
			c.go("alley", [a, b], [a])
			await _frames(40)
			c.speak(a, "Well?")
			c._film("two", c.actors[a], c.actors[b])
			await _frames(30))
		for k in [a, b]:
			shots.append(func():
				c.speak(k, "Now you listen to me!" if k == a else "I have been listening.")
				c._film("medium" if k == a else "close", c.actors[k], c.actors[b if k == a else a])
				for f in 40:
					c.letter("no way out"[f % 10])
					await get_tree().process_frame)
	await _sheet("cast", shots)


## Everyone named, one at a time: their whole self, then their face from the front and from the side as they talk.
func _mugs(keys: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for k in keys:
		shots.append(func():
			c.go("junkyard", [k, "cop" if k != "cop" else "fuse"], [k])
			await _frames(30)
			for o in c.actors:
				c.actors[o].visible = o == k
			var a = c.actors[k]
			c.speak(k, "Hm.")
			c._cut({"pos": Vector3(a.position.x, a.tall * 0.55, a.position.z) + a.forward() * 3.6 * a.tall / 1.7, "look": Vector3(a.position.x, a.tall * 0.52, a.position.z), "fov": 32.0, "on": a.head()})
			await _frames(30))
		for side in [0.25, 0.9]:
			shots.append(func():
				var a = c.actors[k]
				var d: Vector3 = a.forward().rotated(Vector3.UP, side - 0.35)
				a.look = a.head() + a.forward() * 3.0
				a.talk(true, "Listen.")
				c._cut({"pos": a.head() + d * 1.05 * a.tall / 1.7, "look": a.head() - Vector3(0, 0.05, 0), "fov": 28.0, "on": a.head()})
				for f in 12:
					c.letter("no way out"[f % 10])
					await get_tree().process_frame)
	await _sheet("mugs", shots)


## People in a place, one at a time: whole, to the waist, their face, and their face from the side, at full size.
func _look(id: String, keys: Array) -> void:
	var c := Stage.make()
	add_child(c)
	for k in keys:
		c.go(id, [k, "graves" if k != "graves" else "cinder"], [k])
		await _frames(30)
		for o in c.actors:
			c.actors[o].visible = o == k
		var a = c.actors[k]
		var kk: float = a.tall / 1.75
		c.speak(k, "Hm.")
		a.look = a.head() + a.forward() * 3.0
		var n := 0
		for s in [[4.2, 0.0, 0.52, 34.0], [1.9, 0.35, 0.80, 34.0], [1.05, -0.12, 0.0, 26.0], [1.0, 0.75, 0.0, 26.0], [1.6, 0.3, 0.06, 34.0]]:
			var d: Vector3 = a.forward().rotated(Vector3.UP, s[1])
			var on: Vector3 = a.head() if s[2] == 0.0 else a.position + Vector3(0, a.tall * s[2], 0)
			c._cut({"pos": on + d * s[0] * kk, "look": on, "fov": s[3], "on": a.head()})
			for f in 16:
				c.letter("now wait"[f % 8])
				await get_tree().process_frame
			await _shot("%s_%d" % [k, n])
			n += 1


func _city() -> void:
	var host := Control.new()
	add_child(host)
	var c := City.make()
	host.add_child(c)
	c.focus("all", 0.0)
	var shots: Array = [func(): await _frames(5)]
	for id in c.clans:
		shots.append(func():
			c.focus(id, 0.0)
			await _frames(3))
	shots.append(func():
		c.focus("all", 0.0)
		c.light("all", false, 1.0)
		await _frames(18))
	shots.append(func():
		c.stars(0.0, 0.2)
		c.hole(true, 0.5)
		await _frames(45))
	await _sheet("city", shots)
