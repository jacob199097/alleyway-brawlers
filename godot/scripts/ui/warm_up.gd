## Draws each of the game's 2D shaders once, two pixels big, behind the loading screen. A graphics card builds a
## shader the first time it's drawn, which can take most of a second (the living cards'), and it would otherwise be
## in the middle of a match. It keeps what it built, so only the first start after an update takes longer.
extends CanvasLayer

const DIR := "res://shaders/"
## The dearest first. (A new shader for a match: its name here)
const SHADERS := ["card_live", "card", "status", "mat_alive", "arena_glow", "arena_fog", "arena_warp", "arena_beam", "fx_fire", "fx_smoke",
	"fx_comet", "fx_rift", "fx_runes", "fx_beam", "fx_vortex", "evolve_page", "evolve_crack", "evolve_fire", "spin_disc", "neon_glow", "season_border", "glass", "post", "comic",
	"wipe", "shine", "backdrop", "room", "pack_foil", "pack_stage", "ghost", "hurt", "crew_clash", "city", "city_life", "city_glow", "city_smoke"]

var done := false
var _left: Array = []


func _init() -> void:
	layer = -128   # (under the screen's own backdrop: never seen)
	_left = SHADERS.duplicate()


func _process(_delta: float) -> void:
	for c in get_children():
		c.queue_free()
	while not _left.is_empty():
		var path := DIR + str(_left.pop_front()) + ".gdshader"
		if not ResourceLoader.exists(path):
			continue
		var m := ShaderMaterial.new()
		m.shader = load(path)
		var r := ColorRect.new()
		r.size = Vector2(2, 2)
		r.position = Vector2(4, 4)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		r.material = m
		add_child(r)
		return
	done = true
	set_process(false)
	queue_free()


## Waits until every shader has been drawn (or for `most` seconds).
static func finish(w: Node, most := 20.0) -> void:
	var until := Time.get_ticks_msec() + int(most * 1000.0)
	while is_instance_valid(w) and not w.done and Time.get_ticks_msec() < until:
		await w.get_tree().process_frame
