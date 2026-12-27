## Variant covers: a card's picture printed another way (noir, pencils, newsprint...: data/variants.json, which the server
## reads too: backend/economy/variants.js). The printing's in card_cover.gdshaderinc; its one colour is the clan's.
## Whose cards wear what: Game.cover_of (the player's own), a match's profiles' `covers` (both players').
extends RefCounted

static var _data := {}
static var _faces := {}


static func data() -> Dictionary:
	if _data.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/variants.json"))
		_data = d if d is Dictionary else {"styles": {}}
	return _data


## A style: {n, name, about, buy, color}, or {} for one this game doesn't know (a newer server's).
static func style(id: String) -> Dictionary:
	return data().get("styles", {}).get(id, {})


static func title(id: String) -> String:
	return str(style(id).get("name", id.capitalize()))


## Where the face is in this card's picture (data/comic.json: across, down, how tall), or nothing.
static func face(card: Dictionary) -> Vector3:
	if _faces.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/comic.json"))
		_faces = d.get("faces", {}) if d is Dictionary else {"": []}
	for k in ["art_url", "cardId", "id"]:
		var f = _faces.get(str(card.get(k, "")), [])
		if f is Array and f.size() == 3:
			return Vector3(f[0], f[1], f[2])
	return Vector3.ZERO


## Puts a cover on a card's material (UI.card_material); "" takes it off. card: the card, or any dict with its id.
static func apply(m: ShaderMaterial, id: String, card: Dictionary) -> void:
	if m == null:
		return
	var look := style(id)
	m.set_shader_parameter("cover", float(look.get("n", 0)))
	if look.is_empty():
		return
	var clan := str(card.get("clan", ""))
	for k in ["art_url", "cardId", "id"]:
		if clan == "" and card.has(k):
			clan = str(CardDB.get_card(str(card[k])).get("clan", ""))
	var c: Color = (CardDB.clan(clan).get("color", Color("#ff3a4c")) as Color)
	m.set_shader_parameter("cover_tint", Color.from_hsv(c.h, clampf(c.s * 1.25, 0.72, 1.0), 1.0))      # (as strong as an ink)
	m.set_shader_parameter("cover_face", face(card) if look.get("face", false) else Vector3.ZERO)
