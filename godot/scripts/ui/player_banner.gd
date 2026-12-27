extends RefCounted
## A player's background: the picture across the top of their profile and behind their name in a match, printed in their clan's
## ink and coming apart into the comic's dots toward its foot (ghost.gdshader). Which picture is `banner` in their profile
## (backend/economy/achievements.js equip): "card:<id>" of a card they own, "arena:<id>", one of their profile pictures, "none";
## nothing: the card their profile picture is from. Chosen in the profile (plate_picker.gd).

const Entrance := preload("res://scripts/duel/clan_entrance.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const GHOST := preload("res://shaders/ghost.gdshader")


## The ink a player's background is printed in: their clan's colour (other: when they have none).
static func ink(p: Dictionary, other: Color) -> Color:
	return CardDB.clan(str(p.get("chosen_clan", ""))).get("color", other) if p.get("chosen_clan") is String else other


## The picture a profile's background shows: {tex, window (the part of it that's the picture), face ([x, y, size] in the window, or
## [])}; {}: none.
static func picture(p: Dictionary) -> Dictionary:
	var key := str(p.banner) if p.get("banner") is String else ""
	if key == "none":
		return {}
	if key.begins_with("arena:"):
		var arena := ArenaRoulette.find(key.substr(6))
		var tex: Texture2D = ArenaRoulette.thumb(str(arena.get("image", ""))) if not arena.is_empty() else null
		if tex:
			return {"tex": tex, "window": Rect2(Vector2.ZERO, tex.get_size()), "face": [], "inked": 0.38}   # (a place keeps most of its own colours)
		key = ""
	var id := UI.avatar_source(key if key != "" else p.get("avatar_url"))
	if CardDB.get_card(id).is_empty() or CardDB.art(id) == null:   # (a picture of its own, or none yet: their clan's leader, else any)
		var clan := str(p.get("chosen_clan")) if p.get("chosen_clan") is String else ""
		id = UI._avatar_card(func(c): return c.get("cardType") == "leader" and (clan == "" or c.get("clan") == clan))
	return Entrance.picture(CardDB.get_card(id)) if id != "" else {}


## The background itself, `size` big. how: corner (the panel's cut corner, top left), fade (how far down it starts to go), dots
## (their size), face (where along it a face should be: 0 to 1; the picture is made up to `near` times bigger to get it there),
## head (how far down it a face should be), shade (how dark its left is, for the words over it), reach (a face goes where it's wanted
## whatever the picture: turned round if it's on the left of it, and past its left edge the picture goes on mirrored, in the dark
## under the words. No words over anybody's face).
static func make(p: Dictionary, col: Color, size: Vector2, how := {}) -> Control:
	var c := Control.new()
	c.size = size
	c.custom_minimum_size = size
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var pic := picture(p)
	if pic.is_empty():
		return c
	var tex: Texture2D = pic.tex
	var s := tex.get_size()
	var window: Rect2 = pic.window
	var face: Array = pic.get("face", [])
	var turned: bool = how.get("reach", false) and face.size() == 3 and float(face[0]) < 0.42
	var from := _part(pic, size, how, turned)
	var m := ShaderMaterial.new()
	m.shader = GHOST
	var says := {"size": size, "here": 0.86, "inked": float(pic.get("inked", 1.0)), "calm": 1.0, "dots": float(how.get("dots", 9.0)), "fade": float(how.get("fade", 0.42)),
		"ink": Color(col.darkened(0.93), 1.0), "mid": Color(col.darkened(0.42), 1.0), "lit": Color(col.lightened(0.62), 1.0)}
	for k in says:
		m.set_shader_parameter(k, says[k])
	c.material = m
	var corner := float(how.get("corner", 14.0))
	var dark := Color.WHITE.lerp(Color.BLACK, float(how.get("shade", 0.0)))
	# (where the picture's own left edge is: left of it, the picture mirrored)
	var edge := clampf(-from.position.x / from.size.x * size.x, 0.0, size.x - 4.0)
	if edge <= corner + 1.0:
		edge = 0.0
	var parts: Array = []
	if edge > 0.0:
		parts.append(PackedVector2Array([Vector2(corner, 0), Vector2(edge, 0), Vector2(edge, size.y), Vector2(0, size.y), Vector2(0, corner)]))
		parts.append(PackedVector2Array([Vector2(edge, 0), Vector2(size.x - 3.0, 0), Vector2(size.x, 3.0), size, Vector2(edge, size.y)]))
	else:
		parts.append(PackedVector2Array([Vector2(corner, 0), Vector2(size.x - 3.0, 0), Vector2(size.x, 3.0), size, Vector2(0, size.y), Vector2(0, corner)]))
	c.draw.connect(func():
		for pts: PackedVector2Array in parts:
			var uvs := PackedVector2Array()
			var tones := PackedColorArray()
			for q in pts:
				var u := from.position + q / size * from.size
				u.x = absf(u.x)
				if turned:
					u.x = window.size.x - u.x
				uvs.append((window.position + u) / s)
				var t := dark.lerp(Color.WHITE, clampf(q.x / size.x, 0.0, 1.0))
				tones.append(Color(t.r, t.g, t.b, 1.0))
			c.draw_polygon(pts, tones, uvs, tex))
	return c


## The part of the picture shown (from the picture's own corner): across all of it, or nearer so that its face comes where it's
## wanted; never past its edges, or with `reach` only past its left one, and not so far that the face is seen again in the mirror.
static func _part(pic: Dictionary, size: Vector2, how: Dictionary, turned := false) -> Rect2:
	var window: Rect2 = pic.window
	var face: Array = pic.get("face", [])
	var at := Vector2(0.5, 0.3)
	if face.size() == 3:
		at = Vector2(1.0 - float(face[0]) if turned else float(face[0]), float(face[1]))
	var near := 1.0
	if how.has("face") and face.size() == 3:
		near = clampf(float(how.face) / maxf(at.x, 0.05), 1.0, float(how.get("near", 1.5)))
		if how.get("reach", false):   # (a big face isn't made bigger)
			near = clampf(0.3 / maxf(float(face[2]), 0.05), 1.0, near)
	var part := Vector2(window.size.x, window.size.x * size.y / size.x) / near
	if part.y > window.size.y:   # (a tall panel: all of its height)
		part *= window.size.y / part.y
	var from := Vector2(window.size.x * at.x - part.x * float(how.get("face", at.x)), window.size.y * at.y - part.y * float(how.get("head", 0.36)))
	var past := 0.0
	if how.get("reach", false) and face.size() == 3:
		past = window.size.x * maxf(0.0, at.x - float(face[2]) * 0.6)
	return Rect2(from.clamp(Vector2(-past, 0.0), window.size - part), part)
