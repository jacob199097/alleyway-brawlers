extends Node
## A long grid of cards filled without holding the game up: the ones in view at once (dealt in), the rest a few a frame.
## The grid is as tall as it's going to be from the start, so its scroll bar doesn't move while they come.
## A list of long rows is a grid one wide.

const AT_ONCE := 40      # and as many more as it's scrolled down by
const ROWS_AT_ONCE := 10   # (of a list one wide)
const SPEND := 3500      # microseconds a frame on the rest

var _grid: GridContainer
var _items: Array = []
var _make: Callable
var _next := 0


## Empties a grid and fills it: make(item) gives each its tile. deal: they come in one after another (CardTile.cascade).
## The ones made at once are given back.
static func into(grid: GridContainer, items: Array, make: Callable, tile: Vector2, deal := true) -> Array:
	var f := grid.get_node_or_null(^"../TileFill")
	if f == null:
		f = new()
		f.name = "TileFill"
		f._grid = grid
		grid.get_parent().add_child(f)
	for c in grid.get_children():
		c.queue_free()
	f._items = items
	f._make = make
	f._next = 0
	var row := tile.y + grid.get_theme_constant("v_separation")
	var rows := ceili(items.size() / float(grid.columns))
	grid.custom_minimum_size.y = maxf(rows * row - grid.get_theme_constant("v_separation"), 0.0)
	var scroll := grid.get_parent()
	while scroll and not scroll is ScrollContainer:
		scroll = scroll.get_parent()
	var down: float = (scroll.scroll_vertical + scroll.size.y) if scroll else 0.0
	var first: Array = []
	var many := maxi(AT_ONCE if grid.columns > 1 else ROWS_AT_ONCE, (ceili(down / row) + 1) * grid.columns)
	while f._next < mini(many, items.size()):
		first.append(f._one())
	if deal:
		CardTile.cascade(first)
	f.set_process(f._next < items.size())
	return first


## All the rest now (one of them's wanted).
static func finish(grid: GridContainer) -> void:
	var f := grid.get_node_or_null(^"../TileFill")
	while f and f._next < f._items.size():
		f._one()


func _one() -> Control:
	var t: Control = _make.call(_items[_next])
	_next += 1
	_grid.add_child(t)
	return t


func _process(_delta: float) -> void:
	var began := Time.get_ticks_usec()
	while _next < _items.size() and Time.get_ticks_usec() - began < SPEND:
		_one()
	if _next >= _items.size():
		set_process(false)
