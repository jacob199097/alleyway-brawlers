## Where everybody filmed in a place is on their sheet of pictures (tools/blender/clips.py): the line for it in data/clips.json, or the
## one that came with the sheet itself (assets/film/<picture>_p.json: a season's pack brings its own, tools/make_holiday.mjs, as it's
## fetched apart from the game's updates and may be older or newer than them).
## Cut out by another sheet's line, people come out in slices, all over the place (0.9.212 and 0.9.213's winter alley, until the game
## was started again): so a sheet that isn't the size its line says shows nobody.
## (No class_name: a patch can't add one. Use preload.)
extends RefCounted

static var _all := {}        # data/clips.json
static var _own := {}        # picture -> the line that came with its sheet


static func of(picture: String) -> Dictionary:
	if _own.has(picture):
		return _own[picture]
	var with := "res://assets/film/%s_p.json" % picture
	if picture != "" and FileAccess.file_exists(with):
		var d = JSON.parse_string(FileAccess.get_file_as_string(with))
		if d is Dictionary:
			_own[picture] = d
			return d
	if _all.is_empty():
		var got = JSON.parse_string(FileAccess.get_file_as_string("res://data/clips.json")) if FileAccess.file_exists("res://data/clips.json") else null
		_all = got if got is Dictionary else {"": {}}
	return _all.get(picture, {})


## Whether this is the sheet its line was written for. says: [across, down] (a line's "sheet", "sheet2" or its stay's "sheet").
static func fits(sheet, says) -> bool:
	return sheet is Texture2D and says is Array and says.size() == 2 and Vector2(sheet.get_size()) == Vector2(says[0], says[1])
