## Leaders that show what they've been through: when a leader itself is attacked (its Influence while it's Dormant, or in a brawl once
## it's on the field) its card, and the picture on its side's plate, are slashed, inked, shot, cracked and scorched, one mark at
## a time (AT), the colour going out of them; Influence won back takes the last ones off again. Morale has nothing to do with it.
## The drawing's in wounds.gdshaderinc. duel.gd keeps count (_leader_left, _hurt). Only a look.
extends RefCounted

const SHEET := "res://assets/veteran/scars.webp"
## What's left of it (1: untouched, 0: beaten) when each mark's made
const AT := [0.88, 0.74, 0.60, 0.48, 0.36, 0.25, 0.15, 0.07]
## On the card: x, y (card widths from its middle, down), half its side, kind (as they lie on the sheet: claw, slash, hole, shot, crack, shatter, burn, scrape; 8: ink). Clear of its name, its words and its numbers
const CARD := [
	[0.23, -0.38, 0.17, 1], [-0.33, -0.06, 0.15, 8], [-0.24, -0.40, 0.11, 3], [0.07, -0.19, 0.29, 0],
	[0.41, 0.06, 0.20, 4], [0.30, -0.47, 0.21, 8], [-0.13, -0.27, 0.30, 5], [-0.42, 0.10, 0.24, 6]]
## On a plate's picture: the same, in its own widths
const PLATE := [
	[0.25, -0.27, 0.23, 1], [-0.36, 0.32, 0.20, 8], [0.36, 0.30, 0.18, 3], [-0.10, 0.10, 0.44, 0],
	[-0.34, -0.32, 0.27, 4], [0.38, -0.40, 0.25, 8], [0.12, 0.14, 0.42, 5], [-0.30, 0.02, 0.34, 6]]

static var _sheet: Texture2D


## How many marks it has with this much (0..1) of it left.
static func marks(share: float) -> int:
	return AT.filter(func(a): return share <= a).size()


## Shows it on a material that has the uniforms (UI.card_material, or a plate's: portrait). seed: whose (its marks lie their own way).
static func apply(m: ShaderMaterial, share: float, seed_ := 0, on_plate := false) -> void:
	var n := marks(share)
	m.set_shader_parameter("hurt_n", n)
	m.set_shader_parameter("hurt", clampf(1.0 - share, 0.0, 1.0) if n > 0 else 0.0)
	if n == 0:
		return
	if _sheet == null and ResourceLoader.exists(SHEET):
		_sheet = load(SHEET)
	if _sheet == null:                        # (no art at all: the tests on GitHub)
		m.set_shader_parameter("hurt_n", 0)
		return
	if m.get_shader_parameter("vet_scars") == null:
		m.set_shader_parameter("vet_scars", _sheet)
	var r := RandomNumberGenerator.new()
	r.seed = 77 + seed_ * 1013
	var way := -1.0 if r.randf() < 0.5 else 1.0
	var out: Array[Vector4] = []
	for k in (PLATE if on_plate else CARD):
		var turn := r.randf_range(-0.09, 0.09)
		out.append(Vector4((k[0] + r.randf_range(-0.03, 0.03)) * way, k[1] + r.randf_range(-0.03, 0.03), k[2] * r.randf_range(0.9, 1.1) * way,
			k[3] + fposmod(turn, 1.0) * 0.999))
	m.set_shader_parameter("hurt_at", out)


## The plate's picture, made ready for them (not one with a look of its own: a ghost's). -> its material, or null
static func plate(pic: Control) -> ShaderMaterial:
	if pic == null or not is_instance_valid(pic):
		return null
	if pic.material == null:
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/hurt.gdshader")
		m.set_shader_parameter("size", pic.size)
		pic.material = m
	var mat := pic.material as ShaderMaterial
	return mat if mat and mat.shader and mat.shader.resource_path.ends_with("/hurt.gdshader") else null


## The last mark, just made: white hot, and cooling.
static func fresh(node: Node, m: ShaderMaterial) -> void:
	node.create_tween().tween_method(func(v: float): m.set_shader_parameter("hurt_new", v * v), Game.flash_level(), 0.0, 0.9)
