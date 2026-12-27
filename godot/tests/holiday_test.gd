extends Node
## Seasonal arenas (scripts/holiday.gd, data/holidays.json) without a server or a screen: everyday while nothing's on or its
## pack isn't here, dressed once it is, and everything the data names exists.
##   godot --headless --path godot res://tests/holiday_test.tscn

const Holiday := preload("res://scripts/holiday.gd")
const Stage := preload("res://scripts/ui/stage_3d.gd")
const Turf := preload("res://scripts/ui/turf_3d.gd")
const ClipList := preload("res://scripts/ui/clip_list.gd")
const PACK := "user://holiday_test.pck"
var _bad := 0


func _ok(what: String, right: bool) -> void:
	if not right:
		_bad += 1
		print("FAIL ", what)


func _json(f: String):
	return JSON.parse_string(FileAccess.get_file_as_string("res://data/" + f))


## A file at another place that's really this one: what a pack brings, without the pictures.
func _as(p: PCKPacker, path: String, real: String) -> void:
	var f := "user://%s.import" % path.get_file()
	var w := FileAccess.open(f, FileAccess.WRITE)
	w.store_string(FileAccess.get_file_as_string(real + ".import"))
	w.close()
	p.add_file(path + ".import", f)


## The turf map is an arena too, one that never dresses up (0.9.207 crashed on it: nobody had told it which film was its own).
func _turf_map(when: String) -> void:
	var t: TextureRect = Turf.new()
	t._id = "turf"
	_ok("%s: the turf map's set" % when, t._set_file("turf") == "res://assets/models/set_turf.glb")
	if ResourceLoader.exists("res://assets/models/set_docks.glb"):   # (GitHub's tests run without any of the sets, as a phone does)
		_ok("%s: the turf map's film" % when, ResourceLoader.exists(t._set_file("turf")) and t._filmed())
	t.free()


## The people of a place are cut out of their sheet by a list (scripts/ui/clip_list.gd): every sheet here is the size its list says, and
## one that isn't (a season's pack, older or newer than the game) shows nobody (0.9.212's winter alley cut them into slices).
func _people() -> void:
	var clips: Dictionary = _json("clips.json")
	for k in clips:
		var v: Dictionary = clips[k]
		for part in [["p", v.get("sheet")], ["q", v.get("sheet2", v.get("stay", {}).get("sheet"))]]:
			var f := "res://assets/film/%s_%s.webp" % [k, part[0]]
			if part[1] is Array and part[1] != [1.0, 1.0] and ResourceLoader.exists(f):
				_ok("%s is the size its list says" % f, ClipList.fits(load(f), part[1]))
	var t := ImageTexture.create_from_image(Image.create_empty(64, 32, false, Image.FORMAT_L8))
	_ok("a sheet of its list's size", ClipList.fits(t, [64.0, 32.0]))
	_ok("another size: not its sheet", not ClipList.fits(t, [64.0, 48.0]) and not ClipList.fits(t, null) and not ClipList.fits(null, [64.0, 32.0]))
	_ok("the everyday list", ClipList.of("docks") == clips.docks)
	_ok("nobody known there", ClipList.of("nowhere").is_empty())


func _ready() -> void:
	_people()
	var arenas: Array = _json("arenas.json")
	var ids: Array = arenas.map(func(a): return str(a.id))
	var loose: String = FileAccess.get_file_as_string("res://data/loose.json")
	var docks: Dictionary = arenas.filter(func(a): return a.id == "docks")[0]
	for id in Holiday.data():
		if str(id).begins_with("_"):
			continue
		var h: Dictionary = Holiday.data()[id]
		for a in h.inside:
			_ok("%s: no arena called %s" % [id, a], a in ids)
		_ok("%s: no weather called %s" % [id, h.weather], h.weather == "" or Stage.WEATHER.has(h.weather))
		for n in h.loose:
			_ok("%s: nothing loose called %s" % [id, n], n == null or ResourceLoader.exists("res://assets/models/loose_%s.glb" % n) and '"%s"' % n in loose)
		_ok("%s: from and to" % id, str(h["from"]).length() == 5 and str(h["to"]).length() == 5)

	Holiday.on = ""
	_ok("nothing's on: the everyday film", Holiday.film("docks") == "docks")
	_ok("nothing's on: the everyday arena", Holiday.dress(docks) == docks)
	_turf_map("nothing's on")
	Holiday.on = "winter"
	_turf_map("winter")
	_ok("its pack isn't here: the everyday film", Holiday.film("docks") == "docks")
	_ok("its pack isn't here: the everyday picture", Holiday.picture(docks.image) == docks.image)
	_ok("its pack isn't here: the everyday weather", Holiday.place("docks", {"weather": "rain"}).weather == "rain")

	var p := PCKPacker.new()
	p.pck_start(PACK)
	var still: String = str(docks.image).get_basename() + "_winter.jpg"
	_as(p, "res://assets/film/docks_winter.webp", "res://assets/film/docks.webp")
	_as(p, "res://assets/models/set_docks_winter.glb", "res://assets/models/set_docks.glb")
	_as(p, "res://assets/" + still, "res://assets/" + docks.image)
	var own := {"fps": 12.0, "sheet": [64.0, 32.0], "sheet2": [64.0, 32.0], "clips": []}   # (the list its people come with)
	var w := FileAccess.open("user://docks_winter_p.json", FileAccess.WRITE)
	w.store_string(JSON.stringify(own))
	w.close()
	p.add_file("res://assets/film/docks_winter_p.json", "user://docks_winter_p.json")
	p.flush()
	_ok("the pack mounts", ProjectSettings.load_resource_pack(PACK, false))
	_ok("dressed: its film", Holiday.film("docks") == "docks_winter")
	_ok("dressed: its people by the pack's own list", ClipList.of("docks_winter") == own)
	_ok("snow in its picture, and only there", Holiday.falling("res://assets/" + still) == "snow" and Holiday.falling("res://assets/" + str(docks.image)) == "")
	_ok("the others stay as they are", Holiday.film("alley") == "alley")
	_ok("dressed: its picture", Holiday.picture(docks.image) == still)
	_ok("its picture's own name again", Holiday.plain(still) == docks.image)
	_ok("it snows", Holiday.place("docks", {"weather": "rain", "sky": "x"}) == {"weather": "snow", "sky": "x"})
	var d := Holiday.dress(docks)
	_ok("dressed: the arena's line", d.image == still and d.fx.any(func(e): return e.kind == "snow") and d.ground.kind == "snow" and d.board.style == "snow")
	_ok("the arena's own line isn't touched", docks.image != still and not docks.get("fx", []).any(func(e): return e.kind == "snow"))
	_ok("the match's rules don't change", d.get("bonus") == docks.get("bonus") and d.get("weather") == docks.get("weather"))
	_ok("snowballs", "snowball" in Holiday.loose("docks", ["a", "b", "c", "d"]) and "b" in Holiday.loose("docks", ["a", "b", "c", "d"]))
	_ok("none under a roof", Holiday.loose("pit", ["a", "b", "c", "d"]) == ["a", "b", "c", "d"])
	var was = Game.settings.get("holiday_arenas", true)
	Game.settings.holiday_arenas = false
	_ok("switched off: everyday again", Holiday.film("docks") == "docks" and Holiday.dress(docks) == docks)
	Game.settings.holiday_arenas = was
	Holiday.on = ""
	print("seasonal arenas: all good" if _bad == 0 else "%d wrong" % _bad)
	get_tree().quit(0 if _bad == 0 else 1)
