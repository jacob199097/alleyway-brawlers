extends RefCounted
## How a ghost looks (another player's deck played by the CPU while nobody's in the queue: backend/economy/ghosts.js):
## their picture through shaders/ghost.gdshader, wherever it shows (finding a match, the opening, their plate in the match).

const TINT := Color("8ff5e6")   # its cold light: names, frames, glows


## Turns a picture into its ghost. `here` 0..1 can be tweened (material:shader_parameter/here).
static func on(pic: Control, here := 1.0) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/ghost.gdshader")
	m.set_shader_parameter("here", here)
	m.set_shader_parameter("calm", 1.0 if Game.photosafe() else 0.0)
	var fit := func():
		var s := pic.size if pic.size.x > 0.0 else pic.custom_minimum_size
		m.set_shader_parameter("size", s)
		m.set_shader_parameter("dots", clampf(s.x / 26.0, 3.0, 11.0))
	pic.resized.connect(fit)
	fit.call()
	pic.material = m
	return m


static func off(pic: Control) -> void:
	pic.material = null


## Whether a match profile is a ghost's. (Your own account's `ghost` is something else: what your ghost has been up to.)
static func is_ghost(prof) -> bool:
	return prof is Dictionary and prof.get("ghost") is bool and prof.ghost


## "BOB'S GHOST"
static func name_of(username: String) -> String:
	return "%s'S GHOST" % username.to_upper()


## "WON 12  ·  LOST 8", or that it hasn't fought yet.
static func record(wins: int, losses: int) -> String:
	return "HASN'T FOUGHT YET" if wins + losses == 0 else "WON %d  ·  LOST %d" % [wins, losses]
