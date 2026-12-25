## How a veteran card looks (backend/economy/veterans.js counts what it's done): its clan's own metalwork round it, in bronze, then
## steel, then gold with the clan's emblem on top. Only the border: its picture is left as it is (scars and figures stepping
## out of the frame were tried, and removed on request). The drawing's in card_core.gdshaderinc; what each clan gets is data
## (data/veterans.json); the pictures are in assets/veteran.
extends RefCounted

const DIR := "res://assets/veteran/"

static var _looks := {}
static var _kept := {}     # a picture's path -> it, the ones used last
static var _asked := {}


static func _load() -> void:
	if _looks.is_empty():
		var a = JSON.parse_string(FileAccess.get_file_as_string("res://data/veterans.json"))
		_looks = a if a is Dictionary else {"styles": {}}


## The metalwork's style and glow for a card: {style, glow}
static func style_of(card: Dictionary) -> Dictionary:
	_load()
	var clan := str(card.get("clan", "")).to_lower()
	return _looks.get("styles", {}).get(clan, {"style": "brawl", "glow": "ff2a90"})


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
		return
	var path := metal_of(id, tier)
	if not _kept.has(path) and not ResourceLoader.exists(path):   # (no art at all: the tests on GitHub)
		return
	if _ready(path):
		_dress(m, id, tier, path)
	else:
		_when_ready(weakref(m), want, id, tier, path)


## The picture of a card's metalwork at a rank.
static func metal_of(id: String, tier: int) -> String:
	return "%s%s_%d.webp" % [DIR, style_of(CardDB.get_card(id)).style, clampi(tier, 1, 3)]


## Reads the metalwork a match may need ahead (vets: a player's veterans, {id: tier}; clan: their leader's), so nothing pops in on the table.
static func warm(vets: Dictionary, clan: String) -> void:
	for id in vets:
		var c := CardDB.get_card(str(id))
		if str(c.get("clan", "")) in [clan, CardDB.NEUTRAL]:
			_ready(metal_of(str(id), int(vets[id])))


static func _dress(m: ShaderMaterial, id: String, tier: int, path: String) -> void:
	m.set_shader_parameter("vet_sheet", _kept[path])
	m.set_shader_parameter("vet_glow", Color.html(str(style_of(CardDB.get_card(id)).get("glow", "ffffff"))))
	m.set_shader_parameter("vet_in", 1.0)
	m.set_shader_parameter("veteran", float(clampi(tier, 1, 3)))
	m.set_meta("vet_worn", m.get_meta("vet", ""))


## The metal being put on (ui/veteran_forge.gd, and the previews below), from the foot up: 0 none of it, 1 all of it.
static func forging(m: ShaderMaterial, v: float) -> void:
	if str(m.get_meta("vet_worn", "")) != "" and m.get_meta("vet_worn") == m.get_meta("vet", ""):
		m.set_shader_parameter("vet_in", clampf(v, 0.0, 1.0))


## Dresses it for a rank with none of the metal on yet, once its pictures are read.
static func ready_to_forge(m: ShaderMaterial, tier: int, card: Dictionary) -> void:
	apply(m, tier, card)
	var want := str(m.get_meta("vet", ""))
	var tree := Engine.get_main_loop() as SceneTree
	for i in 240:
		if str(m.get_meta("vet_worn", "")) == want:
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


## Whether it's in memory; asks for it if it isn't.
static func _ready(path: String) -> bool:
	if _kept.has(path):
		var t: Texture2D = _kept[path]
		_kept.erase(path)      # (to the end: the most recently used)
		_kept[path] = t
		return true
	if not _asked.has(path):
		_asked[path] = true
		ResourceLoader.load_threaded_request(path)
	if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		return false
	_asked.erase(path)
	var got := ResourceLoader.load_threaded_get(path) as Texture2D
	_kept[path] = got if got != null else load(path)
	while _kept.size() > (14 if Game.mobile() else 40):
		_kept.erase(_kept.keys()[0])
	return true


static func _when_ready(m: WeakRef, want: String, id: String, tier: int, path: String) -> void:
	var tree := Engine.get_main_loop() as SceneTree
	while true:
		await tree.process_frame
		var mat := m.get_ref() as ShaderMaterial
		if mat == null or str(mat.get_meta("vet", "")) != want:
			return
		if _ready(path):
			_dress(mat, id, tier, path)
			return
