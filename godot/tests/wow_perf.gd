extends Node
## The slowest and average frames of the opening and the finisher (needs a screen; not part of the test suite):
##   godot --path godot res://tests/wow_perf.tscn

func _ready() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	Game.duel_setup = {"arena": "alley"}
	var d: Node = load("res://scenes/duel.tscn").instantiate()
	add_child(d)
	await _measure("opening", 5.0)
	d._intro_skip = true
	await _measure("board", 2.0)
	d._turf_finisher(true)
	await _measure("finisher", 3.2)
	get_tree().quit()


func _measure(what: String, secs: float) -> void:
	var all: Array[float] = []
	var end := Time.get_ticks_msec() + int(secs * 1000)
	var last := Time.get_ticks_usec()
	while Time.get_ticks_msec() < end:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		all.append((now - last) / 1000.0)
		last = now
	all.sort()
	print("PERF %s: average %.1f ms, slowest three %.0f / %.0f / %.0f ms" % [what, all.reduce(func(a, b): return a + b) / all.size(), all[-1], all[-2], all[-3]])
