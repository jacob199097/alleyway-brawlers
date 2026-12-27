## Looking at one card beside a grid of them: the panel shows the card under the pointer, but not every card it passes on the way to
## the panel. A new card is shown straight away when the pointer isn't on its way there, else once it rests on it:
##   var aim := HoverAim.new(panel, func(tile): show(tile.card))      add_child(aim)
##   tile.hovered.connect(aim.over)
## On its way: moving toward the panel, inside the wedge from where it was to the panel's near corners (opened out a little). It
## stays with the card it left until it gets there, turns away or stops.
extends Node

const REST := 0.22         # how long it has to all but stand still on a card it was passing, in seconds, to mean that one
const SLOW := 90.0         # what counts as standing still, in the game's pixels a second
const TRAIL := 0.09        # how far back its way is measured from, in seconds
const WIDE := 170.0        # how far past the panel's corners still counts as heading for it

var _panel: Control
var _show: Callable
var _next: Control         # the card it's passing over
var _still := 0.0
var _clock := 0.0
var _trail: Array = []     # [[when, where]...]: the last moments


func _init(panel: Control, show: Callable) -> void:
	_panel = panel
	_show = show


## The pointer is over another card (CardTile.hovered).
func over(tile: Control) -> void:
	_next = null
	_still = 0.0
	if not _trail.is_empty() and is_instance_valid(_panel) and way(_trail[0][1], Game.pad.pointer(_panel), _panel.get_global_rect()) > 0:
		_next = tile
	else:
		_show.call(tile)


## Which way it's going, from where it was a moment ago to where it is: 1 to the panel, 0 nowhere much, -1 somewhere else.
static func way(was: Vector2, now: Vector2, panel: Rect2) -> int:
	var went := now - was
	if went.length() < SLOW * TRAIL:
		return 0
	if panel.has_point(now):
		return 1
	var side := signf(panel.get_center().x - was.x)   # (which side of the grid it's on)
	var left := ((panel.position.x if side > 0.0 else panel.end.x) - now.x) * side
	if went.x * side <= 0.0 or left <= 0.0:
		return -1
	var lands := now.y + went.y / absf(went.x) * left
	return 1 if lands > panel.position.y - WIDE and lands < panel.end.y + WIDE else -1


func _process(delta: float) -> void:
	if not is_instance_valid(_panel) or not _panel.is_inside_tree():
		return
	var at: Vector2 = Game.pad.pointer(_panel)
	_clock += delta
	var t := _clock
	_trail.append([t, at])
	while _trail.size() > 2 and t - float(_trail[1][0]) >= TRAIL:
		_trail.pop_front()
	if _next == null:
		return
	if not is_instance_valid(_next) or not _next.is_visible_in_tree() or not _next.get_global_rect().has_point(at):
		_next = null   # (it went on: to another card, which says so itself, or off them all)
		return
	var going := way(_trail[0][1], at, _panel.get_global_rect())
	_still = _still + delta if going == 0 else 0.0
	if going < 0 or _still >= REST:
		var tile := _next
		_next = null
		_show.call(tile)
