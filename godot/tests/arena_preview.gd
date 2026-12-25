extends Node
## Pictures of matches in their 3D arenas, for checking them by eye (not part of the test suite; needs a screen):
##   godot --path godot --fixed-fps 30 res://tests/arena_preview.tscn -- <folder> <bare|match> <arena> ... [--no-intro --autoplay]
## play: a menu of the arenas, to play a match in one against the CPU; no server, nothing's recorded:
##   godot --path godot res://tests/arena_preview.tscn -- . play menu --decks=<file: {clan: {deck, hideout, leader}}>
## throw: a match's loose things picked up and thrown (yours, then the other player's).
## alive: eight pictures, a third of a second apart, of an arena or a menu's backdrop (bg_social.jpg) with nothing on it: what moves by itself.
## touch: everything in it that can be touched is, then a picture a moment after. bare: only the arena. match: a few turns in, both sides played by the CPU's rules (with --no-intro --autoplay).

const Arena := preload("res://scripts/duel/arena_3d.gd")
const Holiday := preload("res://scripts/holiday.gd")
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0]
	for a in args:                 # (--season=winter: with the packs in builds/holiday, tools/make_holiday.mjs)
		if a.begins_with("--season="):
			Holiday.on = a.trim_prefix("--season=")
			var from := ProjectSettings.globalize_path("res://").path_join("../builds/holiday")
			for f in DirAccess.get_files_at(from):
				if f.begins_with(Holiday.on + "_"):
					ProjectSettings.load_resource_pack(from.path_join(f), false)
	for id in args.slice(2):
		if id.begins_with("--"):
			continue
		var n: Node
		if args[1] == "play":
			await _play_menu()
			break
		if args[1] == "shaders":              # every shader there is, on something that's drawn
			for file in DirAccess.get_files_at("res://shaders"):
				if file.ends_with(".gdshader"):
					var m := ShaderMaterial.new()
					m.shader = load("res://shaders/" + file)
					if m.shader.get_mode() == Shader.MODE_SPATIAL:
						var mi := MeshInstance3D.new()
						mi.mesh = BoxMesh.new()
						mi.material_override = m
						add_child(mi)
					elif m.shader.get_mode() == Shader.MODE_CANVAS_ITEM:
						var c := ColorRect.new()
						c.size = Vector2(50, 50)
						c.material = m
						add_child(c)
			var cam := Camera3D.new()
			cam.position.z = 5.0
			add_child(cam)
			await _frames(10)
			print("shaders drawn: ", get_child_count() - 1)
			break
		elif args[1] == "turf":
			await _turf()
			break
		elif args[1] in ["ffa", "coop"]:
			await _online(args[1])
			break
		elif args[1] == "bare":
			n = Arena.open(id, _props_of(id))
			add_child(n)
			await _frames(60)
		elif args[1] == "alive":
			if id.ends_with(".jpg"):
				n = Control.new()
				add_child(n)
				UI.background(n, id, 0.0)
			else:
				n = Arena.open(id, _props_of(id))
				add_child(n)
			await _frames(75)
			var live: Node = n.folk if "folk" in n else null
			if live and "--drive" in args:   # (whatever drives by, now)
				for w in live._who:
					if w.kind == "drive":
						w.wait = 0.02
			if "--animals" in args and n.get("critters"):     # (all of them out and about, then a bang at the fifth picture)
				for w in n.critters._them:
					w.wait = minf(w.wait, 0.3)
				await _frames(60)
			for i in 8:
				if "--animals" in args and n.get("critters") and i == 4:
					n.critters.react(1.0)
				if live and "--cheer" in args and i == 1:
					live.celebrate(1.0)
				await _frames(10)
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_jpg("%s/alive_%s_%d.jpg" % [_out, id.get_basename(), i], 0.92)
			if "--time" in args:             # (how long it takes to draw)
				var rid := get_viewport().get_viewport_rid()
				RenderingServer.viewport_set_measure_render_time(rid, true)
				await _frames(20)
				var gpu := 0.0
				var cpu := 0.0
				for i in 60:
					await _frames(1)
					gpu += RenderingServer.viewport_get_measured_render_time_gpu(rid) / 60.0
					cpu += RenderingServer.viewport_get_measured_render_time_cpu(rid) / 60.0
				var t := Time.get_ticks_usec()
				for i in 200:
					for who in [n, live]:
						if who and who.has_method("_process"):
							who._process(0.005)
				var script := (Time.get_ticks_usec() - t) / 200000.0
				print("time %s: %.2f ms on the graphics card, %.2f ms before it, scripts %.2f ms, %d drawing calls" % [id, gpu, cpu, script, Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)])
		elif args[1] == "touch":
			n = Arena.open(id, _props_of(id))
			add_child(n)
			while not n.touch:
				await get_tree().process_frame
			await _frames(70)
			await _touch_all(n, id)
		else:
			Game.duel_setup = {"arena": id}
			Game.settings.arena_3d = not "--flat" in args
			n = load("res://scenes/duel.tscn").instantiate()
			add_child(n)
			Engine.time_scale = 4.0
			n._base_speed = 4.0
			await _frames(260)
			Engine.time_scale = 1.0
			n._base_speed = 1.0
			for a in args:                 # (--weather=storm)
				if a.begins_with("--weather="):
					n._weather_in(a.trim_prefix("--weather="), true)
			await _frames(20)
			var was := Time.get_ticks_usec()
			await _frames(60)
			print("%s: drawn at %s, eased %d, %.1f ms a frame" % [id, n._arena3d._view.size if n._arena3d else "-", n._arena3d._eased if n._arena3d else 0, (Time.get_ticks_usec() - was) / 60000.0])
			if args[1] == "throw":
				await _throw(n, id)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [_out, args[1], id], 0.92)
		n.queue_free()
		await _frames(3)
	get_tree().quit()


func _play_menu() -> void:
	Game.offline = true                   # (nothing goes to a server)
	Game.player = {}
	Game.settings.arena_3d = true
	var decks: Dictionary = {}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--decks="):
			decks = JSON.parse_string(FileAccess.get_file_as_string(a.trim_prefix("--decks=")))
	var tree := get_tree()
	tree.current_scene = null             # (matches come and go: this stays)
	var layer := CanvasLayer.new()
	add_child(layer)
	var menu := Control.new()
	menu.size = Vector2(1920, 1080)
	layer.add_child(menu)
	UI.background(menu, "menu_background.jpg", 0.7)
	UI.title(menu, "PICK AN ARENA")
	# Whose decks, and how good the CPU is
	var clans: Array = decks.keys()
	var pick := {"you": 0, "rival": 1, "level": 1}
	var levels := ["easy", "normal", "hard"]
	var x := 330.0
	for k in ["you", "rival", "level"]:
		var b: Button
		var words := func() -> String:
			return {"you": "YOU:  ", "rival": "RIVAL:  ", "level": "CPU:  "}[k] + str(levels[pick[k]] if k == "level" else CardDB.clan(clans[pick[k]]).get("name", clans[pick[k]])).to_upper()
		b = UI.button(words.call(), Callable(), Vector2(400, 56), UI.GOLD if k == "level" else UI.BLUE if k == "you" else UI.RED)
		b.pressed.connect(func():
			pick[k] = (pick[k] + 1) % (levels.size() if k == "level" else clans.size())
			b.text = words.call())
		b.position = Vector2(x, 118)
		b.focus_mode = Control.FOCUS_NONE
		menu.add_child(b)
		x += 430.0
	var asked := [""]
	var list: Array = preload("res://scripts/ui/arena_roulette.gd").arenas()
	for i in list.size():
		var at := Vector2(75 + (i % 6) * 298, 200 + (i / 6) * 250)
		var tile := UI.button("", func(): asked[0] = str(list[i].id), Vector2(280, 228), UI.PURPLE)
		tile.position = at
		menu.add_child(tile)
		var pic := UI.texture_rect(preload("res://scripts/ui/arena_roulette.gd").thumb(str(list[i].image)), Vector2(264, 176), true)
		pic.position = Vector2(8, 8)
		pic.mouse_filter = Control.MOUSE_FILTER_IGNORE
		tile.add_child(pic)
		var name := UI.label(str(list[i].name).to_upper(), 20, Color.WHITE, true)
		name.position = Vector2(8, 190)
		name.size = Vector2(264, 28)
		name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		tile.add_child(name)
	var close := UI.button("CLOSE", func(): asked[0] = "close", Vector2(240, 60), UI.RED)
	close.position = Vector2(840, 980)
	menu.add_child(close)
	print("arena menu ready")
	while true:
		await tree.process_frame
		if menu.visible:
			if asked[0] == "close":
				return
			if asked[0] != "":
				var mine: Dictionary = decks[clans[pick.you]]
				Game.duel_setup = {"arena": asked[0], "mode": "cpu", "difficulty": levels[pick.level], "first": "player" if randf() < 0.5 else "opponent",
					"deck": mine.deck, "hideout": mine.hideout, "leader": mine.leader, "rival": decks[clans[pick.rival]]}
				print("a match in ", asked[0])
				asked[0] = ""
				menu.visible = false
				await Game.go("duel")
		elif tree.current_scene and not tree.current_scene.scene_file_path in [Game.SCREENS.duel, Game.SCREENS.post_match]:
			tree.current_scene.queue_free()   # (left, or done: back to the menu)
			tree.current_scene = null
			Game.duel_setup = {}
			menu.visible = true


## A free-for-all, or Turf Defense with tests/online_bot.tscn as the partner (tests/mock_server.mjs): the whole table.
func _online(mode: String) -> void:
	Game.settings.server_url = _server()
	var r := await Api.request("POST", "/api/auth/login", {"email": "shots@x.com", "password": "x"})
	Api.token = r.data.token
	Game.player = r.data.player
	Net.connect_to_server()
	var tree := get_tree()
	tree.current_scene = null             # (screens come and go: this one stays)
	await tree.create_timer(1.0).timeout
	if mode == "coop":
		Net.coop_join = {"boss": "veyr", "level": 1}
		Game.go("turf_defense")
	else:
		Game.go("ffa_lobby")
	var from := Time.get_ticks_msec()     # (by the clock: a busy computer's game may run slower than the server)
	var asked := mode == "coop"
	while (tree.current_scene == null or tree.current_scene.name != "Duel") and Time.get_ticks_msec() - from < 60000:
		await tree.create_timer(0.25).timeout
		if not asked and Time.get_ticks_msec() - from > 3000 and tree.current_scene and tree.current_scene.has_method("_toggle_ready"):
			asked = true
			tree.current_scene._toggle_ready()
	if tree.current_scene == null or tree.current_scene.name != "Duel":
		push_error("no %s match began" % mode)
		return
	for i in 2:
		for j in 24:
			await tree.create_timer(0.5).timeout
			for b in tree.current_scene.find_children("*", "Button", true, false):
				if "KEEP THIS HAND" in b.text:
					b.pressed.emit()
					break
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s_%d.jpg" % [_out, mode, i], 0.92)
	print("%s: its arena %s, 3D %s" % [mode, tree.current_scene._arena_info.get("id", "crossroads"), tree.current_scene._arena3d != null])


## The turf map in 3D, against tests/mock_server.mjs: the whole city, a district pointed at, flown in on, and opened.
func _turf() -> void:
	Game.settings.arena_3d = not "--flat" in OS.get_cmdline_user_args()
	Game.settings.server_url = _server()
	var r := await Api.request("POST", "/api/auth/login", {"email": "shots@x.com", "password": "x"})
	Api.token = r.data.token
	Game.player = r.data.player
	var n = load("res://scenes/territory.tscn").instantiate()
	add_child(n)
	while n._pins.is_empty():
		await get_tree().process_frame
	await _frames(110)
	await _turf_shot("1_city" if n._map else "0_painted")
	if not n._map:
		for i in 4:
			await _frames(40)
			await _turf_shot("0_painted_%d" % (i + 1))
		return
	var was := Time.get_ticks_usec()
	var rid: RID = n._map._view.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(rid, true)
	await _frames(90)
	print("the city's drawing: %.2f ms on the graphics card, %.2f ms before it" % [RenderingServer.viewport_get_measured_render_time_gpu(rid), RenderingServer.viewport_get_measured_render_time_cpu(rid)])
	print("the whole city: %.1f ms a frame, its script %.2f ms, drawing calls %d, triangles %d" % [(Time.get_ticks_usec() - was) / 90000.0, Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)])
	print("at the middle of the screen: ", n._map.district_at(Vector2(960, 540)), "  fps ", Engine.get_frames_per_second())
	for id in ["base", "docks", "caldera"]:
		n._map.fly_to(id, 3.0)
		await _frames(60)
		n._map.point(id)
		n._map.play(id)
		await _frames(14)
		await _turf_shot("2_" + id)
	n._map.fly_back()
	await _frames(60)
	for d in n._data.districts:   # (each is where its spot says it is)
		var at: Vector2 = n._map.spot(str(d.id))
		if n._map.district_at(at) != str(d.id):
			push_error("%s isn't under its own marker: %s" % [d.id, n._map.district_at(at)])
	# By hand: scroll in on one, drag the city along, point at it, click it
	var at: Vector2 = n._map.spot("koi") - Vector2(0, 60)
	for i in 4:
		n._gui_input(_mouse(MOUSE_BUTTON_WHEEL_UP, at, true))
	await _frames(60)
	print("scrolled in to ", snappedf(n._map.zoomed(), 0.01), ", under the pointer: ", n._map.district_at(at))
	if n._map.district_at(at) != "koi":
		push_error("scrolling in doesn't stay on what's under the pointer")
	n._gui_input(_mouse(MOUSE_BUTTON_LEFT, at, true))
	for i in 10:
		n._gui_input(_moved(at + Vector2(-20.0 * i, 0)))
		await _frames(1)
	n._gui_input(_mouse(MOUSE_BUTTON_LEFT, at - Vector2(180, 0), false))
	await _frames(30)
	if n._detail:
		push_error("a drag opened a district")
	if n._map.district_at(at - Vector2(180, 0)) != "koi":
		push_error("the city doesn't come along with the pointer: " + n._map.district_at(at - Vector2(180, 0)))
	n._gui_input(_moved(at - Vector2(180, 0)))
	if n._map._over != "koi":
		push_error("pointing at a district doesn't light it")
	n._gui_input(_mouse(MOUSE_BUTTON_LEFT, at - Vector2(180, 0), true))
	n._gui_input(_mouse(MOUSE_BUTTON_LEFT, at - Vector2(180, 0), false))
	if not n._detail:
		push_error("a click didn't open the district")
	await _frames(20)
	n._close()
	for i in 12:
		n._gui_input(_mouse(MOUSE_BUTTON_WHEEL_DOWN, Vector2(960, 540), true))
	await _frames(60)
	print("scrolled out to ", snappedf(n._map.zoomed(), 0.01))
	n._open(n._data.districts[0])
	await _frames(70)
	await _turf_shot("3_open")


func _mouse(button: int, at: Vector2, down: bool) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = button
	e.pressed = down
	e.position = at
	return e


func _moved(at: Vector2) -> InputEventMouseMotion:
	var e := InputEventMouseMotion.new()
	e.position = at
	return e


func _turf_shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_jpg("%s/turf_%s.jpg" % [_out, name], 0.92)


## Every mark, part and prop answers to a click where it's drawn, and so does the ground.
func _touch_all(n, id: String) -> void:
	var t = n.touch
	var said := {}
	for i in t._marks.size():
		var at: Vector2 = t._on_screen(t._marks[i][1])
		if Rect2(0, 0, 1920, 1080).has_point(at):
			var what: Array = t.under(at)
			if what.is_empty():
				push_error("%s: nothing at mark %s" % [id, t._marks[i][0]])
			said[t._marks[i][0]] = true
			t._touch(i, at)
		await _frames(4)
	for q in t._parts:
		var at: Vector2 = t._on_screen(q[0][0].global_transform * (q[1] as Vector3))
		if Rect2(0, 0, 1920, 1080).has_point(at):
			t.over(at, true)
			t.poke(at)
		await _frames(1)
	for k in 5:
		for p in (n.props._props if n.props else []):
			if not p.broken:
				t._knock(p, t._on_screen(p.pivot.position + Vector3(0, 0.4, 0)))
		await _frames(8)
	t.poke(Vector2(1500, 930))
	t.strike(Vector2(1000, 450), 1.0, Color.ORANGE)
	t.strike(Vector2(760, 620), 0.3)
	var broken: int = (n.props._props if n.props else []).filter(func(p): return p.broken).size()
	print("TOUCH %s: %d marks (%s), %d parts, %d props broken" % [id, t._marks.size(), ", ".join(said.keys()), t._parts.size(), broken])
	await _frames(9)


## The loose things (arena_loose.gd): lying there, one in the hand, thrown, where it came down, and the other player's.
func _throw(n, id: String) -> void:
	var l = n._loose
	if not l:
		print(id, ": nothing to throw")
		return
	n._mode = "over"                      # (the match holds still)
	await _snap("%s_0lie" % id)
	# The other player's screen: they hear what's said, and see it end up at the same place, from across the table
	var other = preload("res://scripts/duel/arena_loose.gd").make(id, {}, null)
	other.name = "Other"
	add_child(other)
	while other._things.size() < 8:
		await get_tree().process_frame
	var pass_on := func(d): other.seen(JSON.parse_string(JSON.stringify(d)))
	l.said.connect(pass_on)

	for k in 2:
		var from: Vector2 = l._spot(l._things[k].node.position)
		print(id, " grabbed ", l._things[k].name, ": ", l.grab(from))
		for i in 8:
			var at := from.lerp(Vector2(1080 + 240 * k, 640), i / 8.0)
			l._trail.append([Time.get_ticks_msec(), at])
			l._things[k].target = l._carried(at, l.HELD_AT)
			await _frames(1)
		if k == 0:
			await _frames(12)
			await _snap("%s_1held" % id)
		l._trail = [[Time.get_ticks_msec() - 60, Vector2(1080, 640)]]
		l._let_go(Vector2(1000 + 130 * k, 520))
		await _frames(7)
	await _snap("%s_2fly" % id)
	await _frames(45)
	await _snap("%s_3down" % id)
	for k in 2:
		print("%s: %s came down at %s for you, %s for them" % [id, l._things[k].name, l._things[k].p, other._things[k + 4].p])
	l.said.disconnect(pass_on)
	other.queue_free()
	# With the mouse, as a player does it
	n._mode = "idle"
	n._queue.clear()
	while l._things.any(func(t): return t.state != "home" or not t.node.visible):
		await get_tree().process_frame
	var here: Vector2 = l._spot(l._things[2].node.position)
	var win := get_viewport().get_screen_transform()      # (events are told in the window's pixels)
	Game.pad.active = true                # (its cursor stands in for the mouse: a hidden desktop has none)
	var go := func(at: Vector2, e: InputEvent):
		Game.pad.cursor = at
		e.device = Game.pad.DEVICE
		if e is InputEventMouseMotion and l._held >= 0:
			e.button_mask = MOUSE_BUTTON_MASK_LEFT
		Input.parse_input_event(e)
		await _frames(2)
	await go.call(here, _moved(win * here))
	var hand: bool = l._over == 2
	await go.call(here, _mouse(MOUSE_BUTTON_LEFT, win * here, true))
	var took: bool = l._held == 2
	for i in 6:
		await go.call(here + Vector2(-30, -45) * i, _moved(win * (here + Vector2(-30, -45) * i)))
	await go.call(here + Vector2(-150, -225), _mouse(MOUSE_BUTTON_LEFT, win * (here + Vector2(-150, -225)), false))
	Game.pad.active = false
	print("%s: with the mouse: under it %s, picked up %s, thrown %s at %s" % [id, hand, took, l._things[2].state == "fly", l._things[2].v])
	n._mode = "over"
	l.seen({"do": "hold", "i": 1, "p": [300, 300, 1.1]})
	for i in 10:
		l.seen({"do": "hold", "i": 1, "p": [300 - 20 * i, 320 - 12 * i, 1.1]})
		await _frames(3)
	await _snap("%s_4theirs" % id)
	l.seen({"do": "throw", "i": 1, "p": [100, 200, 1.1], "v": [-300, -900, 3.0]})
	await _frames(170)
	print("%s: %s, picture %s" % [id, l._things.map(func(t): return t.state), l._view.size])


func _snap(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [_out, name], 0.92)


func _props_of(id: String) -> Array:
	return load("res://scripts/ui/arena_roulette.gd").find(id).get("props", [])


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _server() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--server="):
			return a.trim_prefix("--server=")
	return "http://127.0.0.1:3999"
