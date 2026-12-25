extends Node
## The arenas at a time of the year: snow and lights in winter, pumpkins at Halloween (data/holidays.json). Their pictures
## and sets aren't in the game: while one is on, the server's manifest names its packs (backend/utils/holiday.js) and they're
## fetched here a pack at a time, from the menus only, kept in user://holiday, and mounted. An arena whose pack is here
## shows its other self; the rest stay as they always are. Only for show: Settings → Seasonal Arenas turns it off.
## (No class_name: a patch can't add one. Use preload.)

const Self := preload("res://scripts/holiday.gd")
const DATA := "res://data/holidays.json"
const DIR := "user://holiday"
const INFO := DIR + "/holiday.json"      # {id, until, here: {pack: sha256}}
const FILM := "res://assets/film/%s.webp"
const SET := "res://assets/models/set_%s.glb"
const TRIES := 3

static var on := ""                       # the one that's on ("winter"), or ""
static var _about := {}
static var _info := {}
static var _mounted := {}
static var _news = null

var _queue: Array = []                    # [[pack, {hash, size}]]
var _tried := {}
var _busy := false


static func data() -> Dictionary:
	if _about.is_empty():
		var d = JSON.parse_string(FileAccess.get_file_as_string(DATA))
		_about = d if d is Dictionary else {"_about": ""}
	return _about


static func _shown() -> bool:
	return on != "" and bool(Game.settings.get("holiday_arenas", true)) and data().get(on) is Dictionary


# ── What there is to see ─────────────────────────────────────────────────────

## "docks" → "docks_winter" while that's on and here (a 3D arena's film and set), else as it was.
static func film(id: String) -> String:
	if not _shown():
		return id
	var other := "%s_%s" % [id, on]
	return other if ResourceLoader.exists(FILM % other) and ResourceLoader.exists(SET % other) else id


## The same for a picture in assets: "arena_1v1_docks.jpg" → "arena_1v1_docks_winter.jpg".
static func picture(image: String) -> String:
	if not _shown() or image == "":
		return image
	var other := "%s_%s.%s" % [image.get_basename(), on, image.get_extension()]
	return other if ResourceLoader.exists("res://assets/" + other) else image


## A picture's own name again ("arena_1v1_docks_winter.jpg" → "arena_1v1_docks.jpg"): what's known about it goes by that.
static func plain(file: String) -> String:
	for id in data():
		if file.get_basename().ends_with("_" + str(id)):
			return "%s.%s" % [file.get_basename().trim_suffix("_" + str(id)), file.get_extension()]
	return file


## What falls in a picture that's dressed for it ("snow"), "" for any other.
static func falling(file: String) -> String:
	return str(data()[on].get("weather", "")) if _shown() and file.get_file().get_basename().ends_with("_" + on) else ""


## An arena (data/arenas.json's line) dressed for it.
static func dress(arena: Dictionary) -> Dictionary:
	var image := str(arena.get("image", ""))
	var other := picture(image)
	if other == image:
		return arena
	var a := arena.duplicate(true)
	a.image = other
	var d: Dictionary = data()[on]
	if str(arena.get("id", "")) in d.get("inside", []):
		return a
	var takes: Array = d.get("takes", [])
	a.fx = (a.get("fx", []) as Array).filter(func(e): return not (e is Dictionary and str(e.get("kind", "")) in takes)) + d.get("falls", [])
	var alive: Dictionary = a.get("alive", {})
	alive.merge(d.get("alive", {}), true)
	a.alive = alive
	if str(a.get("ambience", "city_rain")) in d.get("quiet", []):
		a.ambience = ""
	if d.get("ground") is Dictionary:
		a.ground = d.ground
	if d.has("board"):   # (paint can't be seen on snow: the slots are pressed into it, in the arena's colour)
		var was: Dictionary = a.get("board", {})
		a.board = {"style": d.board, "color": was.get("color", was.get("tint", "#cfdcff"))}
	return a


## A 3D arena's place (data/stage.json's line): what falls in it.
static func place(id: String, about: Dictionary) -> Dictionary:
	if film(id) == id:
		return about
	var d: Dictionary = data()[on]
	if str(d.get("weather", "")) == "" or id in d.get("inside", []):
		return about
	return about.merged({"weather": d.weather}, true)


## The four things lying by the board (data/loose.json names).
static func loose(id: String, names: Array) -> Array:
	if not _shown() or names.size() < 4 or id in data()[on].get("inside", []):
		return names
	var d: Array = data()[on].get("loose", [])
	return range(names.size()).map(func(i): return str(d[i]) if i < d.size() and d[i] is String else names[i])


# ── Having it ────────────────────────────────────────────────────────────────

## As the game starts: the packs fetched another day, if it's still on (told by the server then, so it works offline too).
static func wake() -> void:
	_info = _read()
	if _info.is_empty():
		_clear()
		return
	if Time.get_unix_time_from_system() > float(_info.get("until", 0)):
		_clear()
		return
	on = str(_info.get("id", ""))
	for pack in _info.get("here", {}):
		_mount(str(pack))


## What the server says is on: {id, until, packs: {name: {hash, size}}}, or null.
static func told(news, root: Node) -> void:
	_news = news
	if not (news is Dictionary) or not (news.get("packs") is Dictionary) or not data().has(str(news.get("id", ""))):
		if on != "":
			on = ""
			_clear()
		return
	if str(_info.get("id", "")) != str(news.id):
		_clear()
	on = str(news.id)
	_info = {"id": on, "until": float(news.get("until", 0)), "here": _info.get("here", {})}
	_write()
	if DisplayServer.get_name() == "headless" or not _shown():
		return
	var me: Node = root.get_node_or_null("Holiday")
	if me == null:
		me = Self.new()
		me.name = "Holiday"
		root.add_child(me)
	me._want(news.packs)


## A setting it goes by was changed (game.gd set_setting): what's wanted now.
static func again(root: Node) -> void:
	if _news is Dictionary:
		told(_news, root)


## Which packs this device needs: the main menu's, and each arena's (its film, its set and its still) or only the stills where
## arenas are pictures.
func _want(packs: Dictionary) -> void:
	_queue.clear()
	var in_3d: bool = not Game.mobile() and bool(Game.settings.get("arena_3d", true))
	for name in packs:
		if not (packs[name] is Dictionary) or (str(name) == "flat" if in_3d else not str(name) in ["flat", "menu"]):
			continue
		var full := "%s_%s" % [on, name]
		if str(_info.here.get(full, "")) != str(packs[name].get("hash", "")):
			_queue.append([full, packs[name]])
	_queue.shuffle()   # (everybody asking for the same one first would leave the rest till last)
	_queue.sort_custom(func(a, b): return str(a[0]).ends_with("_menu") and not str(b[0]).ends_with("_menu"))
	_next()


## Never while a match is on, or about to be: it's their connection.
func _in_the_way() -> bool:
	var scene := get_tree().current_scene
	return Game.offline or scene == null or (scene.scene_file_path != Game.SCREENS.boot and Game.BUSY_SCREENS.any(func(s): return scene.scene_file_path == Game.SCREENS[s]))


func _next() -> void:
	if _busy:
		return
	_busy = true
	while not _queue.is_empty() and is_inside_tree():
		if _in_the_way():
			await get_tree().create_timer(3.0).timeout
			continue
		var it: Array = _queue.pop_front()
		if not await _get_pack(it[0], str(it[1].get("hash", ""))):
			_tried[it[0]] = int(_tried.get(it[0], 0)) + 1
			if _tried[it[0]] < TRIES:
				_queue.append(it)
			await get_tree().create_timer(8.0).timeout
		await get_tree().create_timer(0.5).timeout
	_busy = false


func _get_pack(pack: String, want: String) -> bool:
	DirAccess.make_dir_recursive_absolute(DIR)
	var part := "%s/%s.part" % [DIR, pack]
	var http := HTTPRequest.new()
	http.use_threads = true
	http.download_file = part
	http.timeout = 300.0
	add_child(http)
	if http.request("%s/api/content/holiday/%s.pck" % [Api.base_url(), pack]) != OK:
		http.queue_free()
		return false
	var res: Array = await http.request_completed
	http.queue_free()
	if res[0] != HTTPRequest.RESULT_SUCCESS or res[1] != 200:
		DirAccess.remove_absolute(part)
		return false
	var got := {}
	var task := WorkerThreadPool.add_task(func(): got["hash"] = FileAccess.get_sha256(part))
	while not WorkerThreadPool.is_task_completed(task):
		await get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(task)
	if str(got.get("hash", "")) != want:
		DirAccess.remove_absolute(part)
		return false
	if _mounted.has(pack):   # (a newer one of a pack that's in use: from the next start)
		_info.here[pack] = want
		DirAccess.rename_absolute(part, "%s/%s.next" % [DIR, pack])
		_write()
		return true
	DirAccess.rename_absolute(part, _path(pack))
	_info.here[pack] = want
	_write()
	_mount(pack)
	return true


static func _path(pack: String) -> String:
	return "%s/%s.pck" % [DIR, pack]


static func _mount(pack: String) -> void:
	var newer := "%s/%s.next" % [DIR, pack]
	if not _mounted.has(pack) and FileAccess.file_exists(newer):
		DirAccess.remove_absolute(_path(pack))
		DirAccess.rename_absolute(newer, _path(pack))
	# (never over the game's own files)
	if not _mounted.has(pack) and FileAccess.file_exists(_path(pack)) and ProjectSettings.load_resource_pack(_path(pack), false):
		_mounted[pack] = true
	elif not _mounted.has(pack):
		(_info.here as Dictionary).erase(pack)


## It's over (or another's begun): the packs go, those in use at the next start.
static func _clear() -> void:
	for f in DirAccess.get_files_at(DIR) if DirAccess.dir_exists_absolute(DIR) else PackedStringArray():
		if not _mounted.has(f.get_basename()):
			DirAccess.remove_absolute("%s/%s" % [DIR, f])
	_info = {}


static func _read() -> Dictionary:
	if not FileAccess.file_exists(INFO):
		return {}
	var d = JSON.parse_string(FileAccess.get_file_as_string(INFO))
	return d if d is Dictionary and d.get("here") is Dictionary else {}


static func _write() -> void:
	DirAccess.make_dir_recursive_absolute(DIR)
	var f := FileAccess.open(INFO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(_info))
