extends Control
## The pop-ups at the bottom right (Net.corner_toast): clicked, flicked away, pulled a little and let go, right-clicked, waited on by the mouse.
##   godot --headless --fixed-fps 60 --path godot res://tests/toast_test.tscn

var _bad := 0
var _clicks := 0
var _at := Vector2(500, 300)


func _ok(what: String, right: bool) -> void:
	print("ok   " if right else "FAIL ", what)
	if not right:
		_bad += 1


func _rest(seconds: float) -> void:
	var t := 0.0
	while t < seconds:
		await get_tree().process_frame
		t += get_process_delta_time()


func _move(to: Vector2, steps := 8) -> void:
	var from := _at
	for i in steps:
		var e := InputEventMouseMotion.new()
		e.position = from.lerp(to, (i + 1.0) / steps)
		e.global_position = e.position
		e.relative = e.position - _at
		_at = e.position
		get_viewport().push_input(e, true)
		await get_tree().process_frame


func _press(down: bool, button := MOUSE_BUTTON_LEFT) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = button
	e.pressed = down
	e.position = _at
	e.global_position = _at
	get_viewport().push_input(e, true)
	await get_tree().process_frame


## A new one, slid in, the mouse on it.
func _toast(secs := 4.0) -> Control:
	var p := UI.panel(UI.BLUE)
	p.custom_minimum_size = Vector2(420, 90)
	Net.corner_toast(p, "", func(): _clicks += 1, secs)
	await _rest(0.6)
	await _move(p.get_global_rect().get_center())
	return p


func _gone(p) -> bool:
	return not is_instance_valid(p)


func _ready() -> void:
	Game.offline = true
	var p := await _toast()
	var home := p.position.x
	_ok("it's in its corner", home > 1300.0 and home < 1500.0)
	await _press(true)
	_ok("pressed, nothing yet", _clicks == 0 and not _gone(p))
	await _press(false)
	await _rest(0.1)
	_ok("let go: clicked, and gone", _clicks == 1 and _gone(p))

	p = await _toast()
	await _press(true)
	await _move(_at + Vector2(140, 6))
	_ok("pulled, it comes along", absf(p.position.x - home - 140.0) < 2.0)
	await _press(false)
	await _rest(0.4)
	_ok("flicked away, not clicked", _clicks == 1 and _gone(p))

	p = await _toast(1.0)
	await _press(true)
	await _move(_at + Vector2(40, 0))
	await _press(false)
	await _rest(0.4)
	_ok("pulled a little: back where it was, not clicked", _clicks == 1 and not _gone(p) and absf(p.position.x - home) < 1.0)
	await _move(Vector2(500, 300))
	await _rest(2.0)
	_ok("... and it still leaves in time", _gone(p))

	p = await _toast()
	await _press(true, MOUSE_BUTTON_RIGHT)
	await _press(false, MOUSE_BUTTON_RIGHT)
	await _rest(0.4)
	_ok("right-clicked away", _clicks == 1 and _gone(p))

	p = await _toast(1.0)
	await _rest(3.0)
	_ok("it waits while the mouse is on it", not _gone(p))
	await _move(Vector2(500, 300))
	await _rest(2.0)
	_ok("and goes when it's left", _gone(p))
	_ok("none left behind", Net._friend_toasts.is_empty())
	print("the corner's pop-ups: ", "all good" if _bad == 0 else "%d WRONG" % _bad)
	get_tree().quit(0 if _bad == 0 else 1)
