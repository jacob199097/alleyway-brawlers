extends Node
## Pictures of matches in their 3D arenas, for checking them by eye (not part of the test suite; needs a screen):
##   godot --path godot --fixed-fps 30 res://tests/arena_preview.tscn -- <folder> <bare|match> <arena> ... [--no-intro --autoplay]
## touch: everything in it that can be touched is, then a picture a moment after. bare: only the arena. match: a few turns in, both sides played by the CPU's rules (with --no-intro --autoplay).

const Arena := preload("res://scripts/duel/arena_3d.gd")
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0]
	for id in args.slice(2):
		if id.begins_with("--"):
			continue
		var n: Node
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
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [_out, args[1], id], 0.92)
		n.queue_free()
		await _frames(3)
	get_tree().quit()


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
		await tree.create_timer(2.0).timeout
		tree.current_scene._toggle_ready()
	var waited := 0.0
	while (tree.current_scene == null or tree.current_scene.name != "Duel") and waited < 40.0:
		await tree.create_timer(0.25).timeout
		waited += 0.25
	if tree.current_scene.name != "Duel":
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
		return
	var was := Time.get_ticks_usec()
	await _frames(90)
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
