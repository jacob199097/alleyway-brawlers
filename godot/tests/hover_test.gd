extends Control
## The Card Library's big card follows the mouse, but not over every card it crosses on its way to it (scripts/ui/hover_aim.gd): a real
## pointer, moved over the real screen, with no server.
##   godot --headless --fixed-fps 60 --path godot res://tests/hover_test.tscn

var _bad := 0
var _in: SubViewport       # (a window's own mouse can't be moved without moving the player's: this one's can)
var _lib: Control
var _at := Vector2(700, 60)


func _ok(what: String, right: bool) -> void:
	print("ok   " if right else "FAIL ", what)
	if not right:
		_bad += 1


func _tile(col: int, row: int) -> Control:
	return _lib._grid.get_child(row * _lib._grid.columns + col)


## The mouse goes there, in so many seconds.
func _to(where: Vector2, seconds: float) -> void:
	var from := _at
	var t := 0.0
	while t < seconds:
		var tick := get_process_delta_time()
		t = minf(t + tick, seconds)
		var e := InputEventMouseMotion.new()
		e.position = from.lerp(where, t / seconds)
		e.global_position = e.position
		e.relative = e.position - _at
		_at = e.position
		_in.push_input(e, true)
		await get_tree().process_frame


func _rest(seconds: float) -> void:
	var t := 0.0
	while t < seconds:
		await get_tree().process_frame
		t += get_process_delta_time()


func _middle(c: Control) -> Vector2:
	return c.get_global_rect().get_center()


func _ready() -> void:
	Game.offline = true
	_in = SubViewport.new()
	_in.size = Vector2i(1920, 1080)
	add_child(_in)
	_lib = load(Game.SCREENS.card_library).instantiate()
	_in.add_child(_lib)
	await _rest(2.0)
	_ok("the cards are there (%d)" % _lib._grid.get_child_count(), _lib._grid.get_child_count() > 40)
	var first := _tile(1, 1)
	await _to(_middle(first), 0.3)
	await _rest(0.4)
	_ok("resting on a card shows it", _lib._detail_id == str(first.card.id))
	# Straight to the big card, over six others
	await _to(Vector2(1500, _middle(first).y + 60), 0.45)
	_ok("over the others on the way to the big card: it's still there", _lib._detail_id == str(first.card.id))
	await _rest(0.5)
	_ok("and stays while the mouse is on it", _lib._detail_id == str(first.card.id))
	# Slower, and slanting
	await _to(_middle(first), 0.4)
	await _rest(0.4)
	await _to(Vector2(1480, 860), 1.1)
	_ok("slower and downhill: the same", _lib._detail_id == str(first.card.id))
	# Stopping on one on the way
	await _to(_middle(first), 0.4)
	await _rest(0.4)
	var other := _tile(4, 1)
	await _to(_middle(other), 0.3)
	await _rest(0.5)
	_ok("stopping on another shows that one", _lib._detail_id == str(other.card.id))
	# Up, down and away from it: at once
	var below := _tile(4, 2)
	await _to(_middle(below), 0.2)
	await get_tree().process_frame
	_ok("to the one below: at once", _lib._detail_id == str(below.card.id))
	var left := _tile(2, 2)
	await _to(_middle(left), 0.2)
	await get_tree().process_frame
	_ok("away from it: at once", _lib._detail_id == str(left.card.id))
	print("hover: all good" if _bad == 0 else "%d wrong" % _bad)
	get_tree().quit(0 if _bad == 0 else 1)
