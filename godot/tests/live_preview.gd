extends Control
## Photographs living card art (scripts/ui/live_art.gd), a sheet of 12 at a time, tilted one way and then the other:
##   godot --path godot --resolution 1920x1080 res://tests/live_preview.tscn -- <folder> <card id or its start, e.g. arso_> ...
## --at=1.2,3.4 when (seconds); --line="fire .2 .3 .4" tries a line on them all; --cost prints how long a frame takes with a sheet of them on screen; --flat: as they were before.

const Live := preload("res://scripts/ui/live_art.gd")
var _mats: Array[ShaderMaterial] = []
var _t := 0.0


func _ready() -> void:
	var a := OS.get_cmdline_user_args()
	var dir := a[0]
	var at: Array[float] = [1.25, 3.75]
	var want: Array[String] = []
	var line := ""
	for x in a.slice(1):
		if x.begins_with("--at="):
			at.assign(Array(x.substr(5).split(",")).map(func(s): return float(s)))
		elif x.begins_with("--line="):
			line = x.substr(7)
		elif not x.begins_with("--"):
			want.append("card_" + x)
	var ids: Array[String] = []
	for w in want:
		for id in CardDB.all().keys():
			if (id == w or (w.ends_with("_") and id.begins_with(w))) and Live.has(id) and not ids.has(id):
				ids.append(id)
	if "--line" in " ".join(a):
		for id in ids:
			Live._parsed[id] = Live.read(line)
	var bg := ColorRect.new()
	bg.color = Color("#0e0d14")
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await get_tree().create_timer(0.5).timeout
	for s in ceili(ids.size() / 12.0):
		var holder := Control.new()
		add_child(holder)
		_mats.clear()
		for i in mini(12, ids.size() - s * 12):
			var id := ids[s * 12 + i]
			var c: Dictionary = CardDB.get_card(id)
			var clip := Control.new()
			clip.clip_contents = true
			clip.position = Vector2(i % 4 * 480, i / 4 * 360)
			clip.size = Vector2(478, 358)
			holder.add_child(clip)
			var r := TextureRect.new()
			r.texture = CardDB.art(id)
			r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			r.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			r.size = Vector2(424, 424.0 * 1492 / 1054)
			r.position = Vector2(27, 8)
			r.material = UI.card_material(r.size, int(c.get("rarity", 1)), {} if "--flat" in a else c, true)
			_mats.append(r.material)
			clip.add_child(r)
		_t = 0.0
		var n := 0
		for when in at:
			var t0 := Time.get_ticks_usec()
			var f0 := Engine.get_frames_drawn()
			while _t < when:
				await get_tree().process_frame
			if "--cost" in a:
				print("sheet %d: %.2f ms a frame" % [s + 1, (Time.get_ticks_usec() - t0) / 1000.0 / maxi(1, Engine.get_frames_drawn() - f0)])
			await RenderingServer.frame_post_draw
			n += 1
			get_viewport().get_texture().get_image().save_jpg("%s/%s_%d_%d.jpg" % [dir, a[1].trim_suffix("_"), s + 1, n], 0.9)
		holder.queue_free()
		await get_tree().process_frame
	print("photographed ", ids.size())
	get_tree().quit()


func _process(d: float) -> void:
	_t += d
	for m in _mats:
		m.set_shader_parameter("y_rot", sin(_t * TAU / 5.0) * 14.0)
		m.set_shader_parameter("x_rot", sin(_t * TAU / 3.3) * 6.0)
