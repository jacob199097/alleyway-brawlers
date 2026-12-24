## How a veteran card looks (backend/economy/veterans.js counts what it's done): the first rank puts its clan's own
## metalwork round it, in bronze; the second in steel, with the scars of its fights cut into it; the third in gold, the
## clan's emblem on top, its scars mended with gold, its ink turned to gold leaf and whoever's in the picture stepping
## out over the frame. The drawing's in card_core.gdshaderinc; what each clan and card gets is data (data/veterans.json,
## data/veteran_cards.json); the pictures are in assets/veteran, the figures' outlines in assets/live/<id>_c.webp.
extends RefCounted

const DIR := "res://assets/veteran/"
const SCARS := DIR + "scars.webp"
const KINDS := ["claw", "slash", "hole", "shot", "crack", "shatter", "burn", "scrape"]   # (as they lie on the sheet)

static var _looks := {}
static var _cards := {}
static var _kept := {}     # a picture's path -> it, the ones used last
static var _asked := {}


static func _load() -> void:
	if _looks.is_empty():
		var a = JSON.parse_string(FileAccess.get_file_as_string("res://data/veterans.json"))
		var b = JSON.parse_string(FileAccess.get_file_as_string("res://data/veteran_cards.json"))
		_looks = a if a is Dictionary else {"styles": {}}
		_cards = b.get("cards", {}) if b is Dictionary else {}


## The metalwork's style and glow for a card: {style, glow, scar}
static func style_of(card: Dictionary) -> Dictionary:
	_load()
	var clan := str(card.get("clan", "")).to_lower()
	return _looks.get("styles", {}).get(clan, {"style": "brawl", "glow": "ff2a90", "scar": "crack"})


## Dresses a card's material (UI.card_material) for its rank; 0 takes it all off. card: the card, or any dict with its id.
## Pictures not in memory yet are read in the background: it shows without them until then.
static func apply(m: ShaderMaterial, tier: int, card: Dictionary) -> void:
	if m == null:
		return
	var id := ""
	for k in ["art_url", "cardId", "id"]:
		if tier > 0 and card.has(k) and not CardDB.get_card(str(card[k])).is_empty():
			id = str(card[k])
			break
	var want := "%d %s" % [tier, id] if id != "" else ""
	if str(m.get_meta("vet", "")) == want:
		return
	m.set_meta("vet", want)
	if want == "":
		m.set_shader_parameter("veteran", 0.0)
		m.set_shader_parameter("vet_pop", Vector3.ZERO)
		return
	var paths := paths_of(id, tier)
	if not _kept.has(paths[0]) and not ResourceLoader.exists(paths[0]):   # (no art at all: the tests on GitHub)
		return
	if _ready(paths):
		_dress(m, id, tier, paths)
	else:
		_when_ready(weakref(m), want, id, tier, paths)


## The pictures a card needs: its metalwork, the scars from the second rank, its figure at the third.
static func paths_of(id: String, tier: int) -> Array[String]:
	var out: Array[String] = ["%s%s_%d.webp" % [DIR, style_of(CardDB.get_card(id)).style, clampi(tier, 1, 3)]]
	if tier >= 2:
		out.append(SCARS)
	if tier >= 3 and _cards.get(id, {}).has("out") and ResourceLoader.exists("res://assets/live/%s_c.webp" % id):
		out.append("res://assets/live/%s_c.webp" % id)
	return out


## Reads the metalwork a match may need ahead (vets: a player's veterans, {id: tier}; clan: their leader's), so nothing pops in on the table.
static func warm(vets: Dictionary, clan: String) -> void:
	for id in vets:
		var c := CardDB.get_card(str(id))
		if str(c.get("clan", "")) in [clan, CardDB.NEUTRAL]:
			_ready(paths_of(str(id), int(vets[id])).slice(0, 2))


static func _dress(m: ShaderMaterial, id: String, tier: int, paths: Array[String]) -> void:
	_load()
	var c := CardDB.get_card(id)
	var look := style_of(c)
	m.set_shader_parameter("vet_sheet", _kept[paths[0]])
	m.set_shader_parameter("vet_glow", Color.html(str(look.get("glow", "ffffff"))))
	var pop := Vector3.ZERO
	var marks: Array[Vector4] = []
	if tier >= 2:
		m.set_shader_parameter("vet_scars", _kept[SCARS])
		marks = scars_of(id)
	if paths.size() > 2:
		var o: Array = _cards[id].out
		pop = Vector3(float(o[0]), float(o[1]), float(o[2]))
		m.set_shader_parameter("vet_cut", _kept[paths[2]])
	m.set_shader_parameter("vet_n", marks.size())
	while marks.size() < 4:
		marks.append(Vector4.ZERO)
	m.set_shader_parameter("vet_scar", marks)
	m.set_shader_parameter("vet_pop", pop)
	m.set_shader_parameter("vet_in", 1.0)
	m.set_shader_parameter("veteran", float(clampi(tier, 1, 3)))
	m.set_meta("vet_worn", {"tier": tier, "want": m.get_meta("vet", ""), "marks": mini(3, scars_of(id).size()) if tier >= 2 else 0, "pop": pop})


## The metal being put on (ui/veteran_forge.gd, and the previews below): 0 none of it, 0.72 all of it; then up to 1 what the
## rank adds: its scars, or the figure coming out.
static func forging(m: ShaderMaterial, v: float) -> void:
	var w: Dictionary = m.get_meta("vet_worn", {})
	if w.is_empty() or w.want != m.get_meta("vet", ""):
		return
	m.set_shader_parameter("vet_in", clampf(v / 0.72, 0.0, 1.0))
	var late := clampf((v - 0.72) / 0.28, 0.0, 1.0)
	if int(w.tier) == 2:
		m.set_shader_parameter("vet_n", int(floorf(late * int(w.marks) + 0.01)))
	elif w.pop != Vector3.ZERO:
		m.set_shader_parameter("vet_pop", Vector3(w.pop.x, w.pop.y, lerpf(1.002, w.pop.z, late)))


## Dresses it for a rank with none of the metal on yet, once its pictures are read.
static func ready_to_forge(m: ShaderMaterial, tier: int, card: Dictionary) -> void:
	apply(m, tier, card)
	var want := str(m.get_meta("vet", ""))
	var tree := Engine.get_main_loop() as SceneTree
	for i in 240:
		if m.get_meta("vet_worn", {}).get("want", "") == want:
			break
		await tree.process_frame
	forging(m, 0.0)


## A quick look at a rank (the mastery box's buttons): its metal runs on from the foot up. node: what the material's on.
static func try_on(node: CanvasItem, m: ShaderMaterial, tier: int, card: Dictionary) -> void:
	if m.has_meta("vet_try") and m.get_meta("vet_try") is Tween:
		m.get_meta("vet_try").kill()
	if tier <= 0:
		apply(m, 0, {})
		return
	await ready_to_forge(m, tier, card)
	if not is_instance_valid(node) or not node.is_inside_tree() or not str(m.get_meta("vet", "")).begins_with("%d " % tier):
		return
	var t := node.create_tween()
	m.set_meta("vet_try", t)
	t.tween_method(func(v: float): forging(m, v), 0.0, 1.0, 0.85).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## Its scars, the same every time it's looked at: its clan's, one by how it earned its rank, and one of its own.
static func scars_of(id: String) -> Array[Vector4]:
	_load()
	var c := CardDB.get_card(id)
	var r := RandomNumberGenerator.new()
	r.seed = hash("scars " + id)
	var earned: Array = _looks.get("earned", {}).get(UI.veteran_kind(c), ["slash"])
	var kinds: Array = [str(style_of(c).get("scar", "slash"))]
	for pool in [earned, KINDS]:
		var left: Array = pool.filter(func(k): return not k in kinds)
		if not left.is_empty():
			kinds.append(left[r.randi() % left.size()])
	var at: Array = _cards.get(id, {}).get("scars", [[-0.30, -0.40], [0.30, -0.06]])
	at = at.slice(0, 2) + [[-0.375, 0.655] if r.randf() < 0.5 else [0.385, 0.16]]    # (and one on the frame, clear of the words)
	var out: Array[Vector4] = []
	for i in kinds.size():
		var size := float(_looks.get("size", {}).get(kinds[i], 0.14)) * r.randf_range(0.9, 1.15) * (1.0 if i < 2 else 0.5)
		var turn := r.randf_range(-0.10, 0.10) if kinds[i] in ["claw", "slash", "scrape"] else r.randf()
		out.append(Vector4(float(at[i][0]), float(at[i][1]), size * (1.0 if r.randf() < 0.5 else -1.0), KINDS.find(kinds[i]) + clampf(fposmod(turn, 1.0), 0.0, 0.999)))
	return out


## Whether they're all in memory; asks for the ones that aren't.
static func _ready(paths: Array[String]) -> bool:
	var all := true
	for p in paths:
		if _kept.has(p):
			var t: Texture2D = _kept[p]
			_kept.erase(p)      # (to the end: the most recently used)
			_kept[p] = t
			continue
		if not _asked.has(p):
			_asked[p] = true
			ResourceLoader.load_threaded_request(p)
		if ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			all = false
			continue
		_asked.erase(p)
		var got := ResourceLoader.load_threaded_get(p) as Texture2D
		_kept[p] = got if got != null else load(p)
	var most := 14 if Game.mobile() else 40
	while all and _kept.size() > maxi(most, paths.size()):
		_kept.erase(_kept.keys()[0])
	return all


static func _when_ready(m: WeakRef, want: String, id: String, tier: int, paths: Array[String]) -> void:
	var tree := Engine.get_main_loop() as SceneTree
	while true:
		await tree.process_frame
		var mat := m.get_ref() as ShaderMaterial
		if mat == null or str(mat.get_meta("vet", "")) != want:
			return
		if _ready(paths):
			_dress(mat, id, tier, paths)
			return
