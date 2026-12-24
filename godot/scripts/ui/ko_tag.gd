## A veteran card's knockouts, counted on a tag of its own metal with a skull on the end (assets/veteran/tag.webp, struck by
## tools/blender/render_veterans.py: a row for each rank, its middle made to be stretched). On the field it hangs off the
## card's right side and ticks over as the card knocks others out (duel.gd _count_ko); on a tile, in the zoom and in the
## library it's the count so far. The server counts them (backend/economy/veterans.js).
## As a node it's the tag on its own, for a line of text; whoever draws a card draws it there with paint().
extends Control

const SHEET := "veteran/tag.webp"
const ROW := Vector2(500, 190)     # one row of the picture
const LEFT := 160.0                # how much of it, from the left, is the skull,
const RIGHT := 92.0                # and from the right, its other end: the plate between is stretched to the number
const PLATE := 117.0               # how tall the plate is in it (its middle's the row's)
const EDGE := 36.0                 # from the plate's right edge to the row's
const MILESTONES := [10, 25, 50, 100, 250, 500, 1000, 2500, 5000]   # (called out on the field)

var tier := 1
var kos := 0


static func make(tier_: int, kos_: int, high := 26.0) -> Control:
	var t: Control = load("res://scripts/ui/ko_tag.gd").new()
	t.tier = tier_
	t.kos = kos_
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	t.custom_minimum_size = Vector2(wide(kos_, high), high * 1.4)
	return t


func _draw() -> void:
	paint(self, Vector2(size.x, size.y / 2.0), size.y / 1.4, tier, kos)


static func words(n: int) -> String:
	return str(n) if n < 10000 else "%dK" % (n / 1000)


static func _font(high: float) -> Array:
	return [UI.font_of("label"), maxi(6, roundi(high * 0.86))]


## How wide the tag is, its plate `high` tall.
static func wide(n: int, high: float) -> float:
	var f := _font(high)
	return (LEFT + RIGHT - EDGE - 40.0) * high / PLATE + _room(n, f)


static func _room(n: int, f: Array) -> float:
	return f[0].get_string_size(words(n), HORIZONTAL_ALIGNMENT_LEFT, -1, f[1]).x


## The tag, its right end at `at` (its middle's height). pop: 1 as it ticks over, down to 0.
static func paint(ci: CanvasItem, at: Vector2, high: float, tier_: int, n: int, pop := 0.0) -> void:
	var sheet: Texture2D = UI.tex(SHEET)
	var k := high * (1.0 + 0.45 * pop) / PLATE
	var f := _font(high * (1.0 + 0.45 * pop))
	var room := _room(n, f)
	var total := (LEFT + RIGHT) * k + room
	var x := at.x + EDGE * k + (total - total / (1.0 + 0.45 * pop)) / 2.0 - total   # (it swells about its middle)
	var y := at.y - ROW.y * k / 2.0
	var col: Color = UI.VETERAN_COLORS[clampi(tier_, 1, 3)]
	if sheet:
		var row := ROW.y * (clampi(tier_, 1, 3) - 1)
		var light := Color.WHITE.lerp(Color(1.9, 1.7, 1.5), pop)
		var tall := ROW.y * k
		ci.draw_texture_rect_region(sheet, Rect2(x, y, LEFT * k, tall), Rect2(0, row, LEFT, ROW.y), light)
		ci.draw_texture_rect_region(sheet, Rect2(x + LEFT * k, y, room, tall), Rect2(LEFT + 40, row, 120, ROW.y), light)
		ci.draw_texture_rect_region(sheet, Rect2(x + LEFT * k + room, y, RIGHT * k, tall), Rect2(ROW.x - RIGHT, row, RIGHT, ROW.y), light)
	else:   # (no art: the tests on GitHub)
		ci.draw_rect(Rect2(x + 40 * k, at.y - high / 2.0, total - (40 + EDGE) * k, high), Color(0.05, 0.05, 0.08, 0.9))
	var base := Vector2(x + LEFT * k, at.y + f[1] * 0.35)
	ci.draw_string_outline(f[0], base, words(n), HORIZONTAL_ALIGNMENT_LEFT, -1, f[1], maxi(1, roundi(f[1] * 0.14)), Color(0, 0, 0, 0.9))
	ci.draw_string(f[0], base, words(n), HORIZONTAL_ALIGNMENT_LEFT, -1, f[1], col.lightened(0.45).lerp(Color.WHITE, pop))
