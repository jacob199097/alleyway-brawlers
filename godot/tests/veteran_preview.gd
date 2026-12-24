extends Control
## Photographs veteran cards (scripts/ui/veteran_look.gd), silent and by itself:
##   godot --path godot --resolution 1920x1080 res://tests/veteran_preview.tscn -- <folder> <card, or its start, e.g. arso_ or arso_001> ...
## --cost: how long a frame takes with a sheet of them on screen.
## No cards named: one of each clan. --tiers=0,1,2,3: which ranks; --across=4: how many in a row; --live: moving (living art);
## --calm: Photosensitive mode; --at=0.6,1.7: when (seconds), the cards leaning one way and then the other; --forge: the metal being put on.

var _mats: Array[ShaderMaterial] = []
var _t := 0.0


func _ready() -> void:
	var a := OS.get_cmdline_user_args()
	var tiers: Array = [1, 2, 3]
	var across := 0
	var at: Array = [0.6]
	var ids: Array[String] = []
	for x in a.slice(1):
		if x.begins_with("--tiers="):
			tiers = Array(x.substr(8).split(",")).map(func(s): return int(s))
		elif x.begins_with("--across="):
			across = int(x.substr(9))
		elif x.begins_with("--at="):
			at = Array(x.substr(5).split(",")).map(func(s): return float(s))
		elif not x.begins_with("--"):
			for id in CardDB.all():
				if id == "card_" + x or (x.ends_with("_") and id.begins_with("card_" + x)):
					ids.append(id)
	if ids.is_empty():
		var seen := {}
		for id in CardDB.all():
			var c: Dictionary = CardDB.get_card(id)
			if str(c.get("subtype", "")) == "striver" and not seen.has(c.clan):
				seen[c.clan] = true
				ids.append(id)
	if "--calm" in a:
		Game.settings.photosensitive = true
	var bg := ColorRect.new()
	bg.color = Color("#2a2433")
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var jobs: Array = []
	for id in ids:
		for t in tiers:
			jobs.append([id, t])
	if across == 0:
		across = maxi(tiers.size(), 4)
	var wide := 1920.0 / across
	var tall := wide / 1.16 * 1492 / 1054 * 1.10
	var rows := maxi(1, int(1080.0 / tall))
	var sheet := across * rows
	for s in ceili(jobs.size() / float(sheet)):
		var holder := Control.new()
		add_child(holder)
		_mats.clear()
		for i in mini(sheet, jobs.size() - s * sheet):
			var c: Dictionary = CardDB.get_card(jobs[s * sheet + i][0])
			var r := TextureRect.new()
			r.texture = CardDB.art(c.id)
			r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			r.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			r.size = Vector2(1, 1492.0 / 1054) * wide / 1.16
			r.position = Vector2(i % across * wide + wide * 0.07, i / across * tall + tall * 0.055)
			r.material = UI.card_material(r.size, int(c.get("rarity", 1)), c if "--live" in a else {}, true)
			UI.veteran_fx(r.material, jobs[s * sheet + i][1], c)
			_mats.append(r.material)
			holder.add_child(r)
		await get_tree().create_timer(0.7).timeout
		if "--cost" in a:
			Engine.max_fps = 0
			DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
			await get_tree().create_timer(0.5).timeout
			var t0 := Time.get_ticks_usec()
			for f in 400:
				await get_tree().process_frame
			print("sheet %d: %.3f ms a frame" % [s + 1, (Time.get_ticks_usec() - t0) / 400000.0])
		_t = 0.0
		var n := 0
		for when in at:
			while _t < when:
				await get_tree().process_frame
			if "--forge" in a:
				for m in _mats:
					m.set_shader_parameter("vet_in", when / float(at[-1]))
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			n += 1
			get_viewport().get_texture().get_image().save_jpg("%s/vet_%02d_%d.jpg" % [a[0], s + 1, n], 0.92)
		holder.queue_free()
		await get_tree().process_frame
	print("photographed ", jobs.size())
	get_tree().quit()


func _process(d: float) -> void:
	_t += d
	for m in _mats:
		m.set_shader_parameter("y_rot", sin(_t * TAU / 5.0) * 12.0)
		m.set_shader_parameter("x_rot", sin(_t * TAU / 3.3) * 5.0)
