extends Node
## A long grid of cards (the Card Library, the deck builder, what you can sell): only the ones in view, or
## nearly, have their pictures. The others are only their borders until they're scrolled to (hundreds of cards
## at once would be more than a phone's memory holds, and a second's wait as the screen opens). CardTile puts one in every
## scroll box it finds itself in; the screens needn't know.

const NEAR := 460.0      # px beyond the view: dressed already when it comes in
const FAR := 1000.0      # ... and this far off its picture goes
const FAR_PHONE := 620.0
const AT_ONCE := 8       # pictures on their way at a time
const SPEND := 9000      # microseconds a frame, at most, on dressing them (one is always done)
const EVERY := 0.25      # seconds between looks when nothing's scrolled (a filter hides some, a panel opens)

var _scroll: ScrollContainer
var _tiles: Array = []
var _next: Array = []    # the ones to dress, those in view first
var _new: Array = []     # the ones added this frame: they have no place until the next
var _came := -1          # the frame that was
var _was := -1
var _again := 0.0


## The one that looks after a scroll box.
static func of(scroll: ScrollContainer) -> Node:
	var w := scroll.get_node_or_null(^"TileWatch")
	if w == null:
		w = new()
		w.name = "TileWatch"
		w._scroll = scroll
		scroll.add_child(w)
	return w


func add(tile: Control) -> void:
	var now := Engine.get_process_frames()
	if now != _came:
		if now > _came + 2:   # (not just the next few of a grid still being filled, out of view: tile_fill.gd)
			_again = 0.0
		_settle()
		_came = now
	_new.append(tile)


func _settle() -> void:
	_tiles.append_array(_new)
	_new.clear()


func _process(delta: float) -> void:
	_again -= delta
	if not _scroll.is_visible_in_tree():
		return
	if Engine.get_process_frames() > _came:
		_settle()
	if _again <= 0.0 or _scroll.scroll_vertical != _was:
		_look()
	var began := Time.get_ticks_usec()
	var coming := 0
	var later: Array = []
	for t in _next:
		if not is_instance_valid(t) or t.dressed:
			continue
		if coming >= AT_ONCE or Time.get_ticks_usec() - began > SPEND:
			later.append(t)
		elif CardDB.ready(t.picture_id()):
			t.dress(true)
		else:
			coming += 1
			later.append(t)
	_next = later


func _look() -> void:
	_again = EVERY
	_was = _scroll.scroll_vertical
	_tiles = _tiles.filter(func(t): return is_instance_valid(t) and not t.is_queued_for_deletion())
	var view := _scroll.get_global_rect()
	var by: Array = []
	for t in _tiles:
		if not t.is_visible_in_tree():
			continue
		var r: Rect2 = t.get_global_rect()
		var off := maxf(maxf(r.position.y - view.end.y, view.position.y - r.end.y), 0.0)
		if off <= NEAR:
			if not t.dressed:
				by.append([off, by.size(), t])
		elif off > (FAR_PHONE if Game.mobile() else FAR):
			t.undress()
	by.sort()   # (the nearest first; those in view in their order)
	_next = by.map(func(b): return b[2])
