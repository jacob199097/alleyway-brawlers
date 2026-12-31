extends Control
## The Card Library's big card follows the mouse, but not over every card it crosses on its way to it (scripts/ui/hover_aim.gd): a real
## pointer, moved over the real screen, with no server. And its cards have their pictures while they're in view, or nearly, and not
## when they're a long way off (scripts/ui/tile_watch.gd).
##   godot --headless --fixed-fps 60 --path godot res://tests/hover_test.tscn

var _bad := 0
var _in: SubViewport       # (a window's own mouse can't be moved without moving the player's: this one's can)
var _lib: Control
var _at := Vector2(700, 60)


func _ok(what: String, right: bool) -> void:
	print("ok   " if right else "FAIL ", what)
	if not right:
		_bad += 1
		if OS.has_environment("GITHUB_ACTIONS"):   # (where the run's own page shows it)
			print("::error title=Card Library::", what)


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


## In view without its picture, a long way off with it, and with it altogether.
func _dressed() -> Array:
	var view: Rect2 = _lib._grid.get_parent().get_parent().get_global_rect()
	var bare := 0
	var far := 0
	var all := 0
	for t in _lib._grid.get_children():
		if not t is CardTile or t.is_queued_for_deletion():
			continue
		all += int(t.dressed)
		var r: Rect2 = t.get_global_rect()
		if r.intersects(view):
			bare += int(not t.dressed)
		elif t.dressed and maxf(r.position.y - view.end.y, view.position.y - r.end.y) > 1100.0:
			far += 1
	return [bare, far, all]


## The same once the pictures have had their time: a real one, up to 15 seconds of it. They're read in the background, and
## with --fixed-fps the game's own second is over in a few hundredths: too few for a slow disk (GitHub's).
func _settled() -> Array:
	await _rest(0.4)
	var began := Time.get_ticks_msec()
	while _dressed()[0] > 0 and Time.get_ticks_msec() - began < 15000:
		await get_tree().process_frame
	return _dressed()


func _much(c: Dictionary, key: String) -> int:
	return int(c[key]) if c.get(key) != null else -1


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
	# Only what's in view, or nearly, has its picture: through all of it and back, in jumps and in one go
	var scroll: ScrollContainer = _lib._grid.get_parent().get_parent()
	var end := int(scroll.get_v_scroll_bar().max_value - scroll.size.y)
	var got := await _settled()
	_ok("the cards in view have their pictures (%d of %d have)" % [got[2], _lib._grid.get_child_count()], got[0] == 0 and got[2] < 150 and end > 3000)
	for part in [0.3, 0.32, 0.8, 1.0, 0.0]:
		scroll.scroll_vertical = int(end * part)
		got = await _settled()
		_ok("... and at %d%% of the way down (%d without, %d far off with, %d in all)" % [part * 100, got[0], got[1], got[2]], got[0] == 0 and got[1] == 0 and got[2] < 150)
	for i in 40:   # (flicked through: none left behind when it stops)
		scroll.scroll_vertical = int(end * i / 39.0)
		await get_tree().process_frame
	got = await _settled()
	_ok("... and after a flick to the end", got[0] == 0 and got[1] == 0)
	_ok("no more pictures are kept than there's room for (%d)" % CardDB._art.size(), CardDB._art.size() <= CardDB.KEPT)
	_lib._query = "the"
	_lib._render()
	got = await _settled()
	_ok("... and once a search has changed what's there", got[0] == 0 and got[2] > 0)
	# Every order has all the cards, once each, and starts from the top; a grid is only filled a few cards a frame
	# (as many as a few milliseconds are enough for: a fast machine, with nothing to draw, makes 200 in two frames)
	_lib._query = ""
	for w in _lib.CardSort.WAYS:
		Game.settings.library_sort = w[0]
		scroll.scroll_vertical = 900
		_lib._refilter()
		await get_tree().process_frame
		await get_tree().process_frame
		var early: int = _lib._grid.get_child_count()
		var up := scroll.scroll_vertical == 0
		await _rest(1.5)
		var there: Array = _lib._grid.get_children().map(func(t): return t.card)
		var once := {}
		for c in there:
			once[c.id] = true
		var right := true
		for i in range(1, there.size()):
			var x: Dictionary = there[i - 1]
			var y: Dictionary = there[i]
			match w[0]:
				"rarity": right = right and int(x.rarity) >= int(y.rarity)
				"low": right = right and int(x.get("authority", 99)) <= int(y.get("authority", 99))
				"high": right = right and int(x.get("authority", -1)) >= int(y.get("authority", -1))
				"atk": right = right and _much(x, "attack") >= _much(y, "attack")
				"def": right = right and _much(x, "defense") >= _much(y, "defense")
				"name": right = right and str(x.name).to_lower().trim_prefix("\"") <= str(y.name).to_lower().trim_prefix("\"")
				"clan": right = right and str(x.clan) <= str(y.clan)
		_ok("%s: all %d, in order, from the top (%d at first)" % [w[1], there.size(), early], right and up and early * 2 < there.size() and once.size() == there.size() and there.size() > 600)
	# A search can ask for a rarity, and for numbers
	var cards: Array = CardDB.all().values()
	for q in [["legendary", func(c): return int(c.rarity) == 5], ["common", func(c): return int(c.rarity) == 1], ["atk>=3000 cost<9", func(c): return _much(c, "attack") >= 3000 and int(c.authority) < 9],
			["def:0", func(c): return _much(c, "defense") == 0], ["lv:1 levels:3", func(c): return CardDB.striver_stage(c) == Vector2i(1, 3)],
			["levels>3", func(c): return CardDB.striver_stage(c).y > 3]]:
		var hits := cards.filter(func(c): return CardDB.search_hit(c, q[0]))
		var want := cards.filter(q[1])
		_ok("\"%s\": %d of %d" % [q[0], hits.size(), want.size()], hits.size() == want.size() and hits.all(q[1]))
	print("hover: all good" if _bad == 0 else "%d wrong" % _bad)
	get_tree().quit(0 if _bad == 0 else 1)
