extends SceneTree
## Writes the seasonal arenas' packs (tools/make_holiday.mjs copies this into its project and runs it there, once everything's
## imported): -- <list.json>: {"<out>.pck": ["res://assets/...", ...]}. Each file goes in as the game would have it exported:
## its .import and what that names.


func _init() -> void:
	var list: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	var bad := 0
	for out in list:
		var p := PCKPacker.new()
		if p.pck_start(out) != OK:
			printerr("can't write ", out)
			quit(1)
			return
		for f in list[out]:
			if str(f).ends_with(".json"):   # (a list: as it is)
				p.add_file(f, f)
				continue
			var about := ConfigFile.new()
			if about.load(f + ".import") != OK or not about.get_value("remap", "valid", true):
				printerr("not imported: ", f)
				bad += 1
				continue
			var note := ConfigFile.new()   # (what an exported game keeps of it: the remap)
			for k in ["importer", "type", "path"]:
				if about.has_section_key("remap", k):
					note.set_value("remap", k, about.get_value("remap", k))
			var kept := "user://%s.import" % str(f).md5_text()
			note.save(kept)
			p.add_file(f + ".import", kept)
			for made in about.get_value("deps", "dest_files", []):
				p.add_file(made, made)
		p.flush()
	quit(1 if bad else 0)
