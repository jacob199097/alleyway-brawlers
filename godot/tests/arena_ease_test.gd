extends Node
## A computer that can't keep up gets a lighter arena, never a still one: at every step of arena_3d.gd's easing somebody in the picture still moves.
## Needs a real screen (not --headless): godot --path godot res://tests/arena_ease_test.tscn -- [arena]

const Arena := preload("res://scripts/duel/arena_3d.gd")


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var id: String = args[0] if args else "docks"
	var a := Arena.open(id)
	if a == null:
		print("no 3D arena here: nothing to see")
		get_tree().quit()
		return
	a.size = Vector2(1920, 1080)
	add_child(a)
	await a.shown
	await get_tree().create_timer(1.5).timeout
	var bad := 0
	for level in Arena.PACED + Arena.PACE.size():
		a._ease_to(level)
		a._t = 0.0                                    # (nothing eases by itself meanwhile)
		await get_tree().create_timer(0.4).timeout
		var was: Image = a._view.get_texture().get_image()
		var most := 0
		for i in 6:
			await get_tree().create_timer(0.25).timeout
			var now: Image = a._view.get_texture().get_image()
			var n := 0
			for y in range(0, now.get_height(), 6):
				for x in range(0, now.get_width(), 6):
					if absf(now.get_pixel(x, y).get_luminance() - was.get_pixel(x, y).get_luminance()) > 0.06:
						n += 1
			most = maxi(most, n)
		print("step %d: %d x %d, %d places moved" % [level, was.get_width(), was.get_height(), most])
		if most < 4:
			bad += 1
	# Slow, then quick again: down it goes, and back up in time
	a._ease_to(0)
	a._t = 10.0
	a._least = 0
	for i in 400:
		a._slow = 0.05
		a._ease_off(0.05)
	var down: int = a._eased
	for i in 400000:
		a._slow = 0.004
		a._spare += 0.05
		a._looked = 200
		a._ease_off(0.004)
		if a._eased == 0:
			break
	print("slow: step %d, then quick: step %d" % [down, a._eased])
	if down < 3 or a._eased != 0:
		bad += 1
	print("Arena easing: %d wrong" % bad)
	get_tree().quit(1 if bad else 0)
