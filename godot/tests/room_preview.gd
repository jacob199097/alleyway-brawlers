extends Control
## The menus' backdrops (scripts/ui/living_bg.gd) one after the other, each leaned to the left and to the right as far as the
## mouse can lean it, so a tear or a stretched edge shows. Run (windowed):
##   godot --path godot res://tests/room_preview.tscn -- <out_dir> [picture]...      (bg_shop, menu_background ...)
## With --clips: the people who go about in them instead (tools/blender/clips.py), six pictures of each thing they do.
## With --alive: as it is in the game, going on by itself, six pictures two thirds of a second apart.
## With --time: how long the graphics card draws each of them for, leaned.
## With MAPS=<folder> in the environment, their depth comes from the <picture>_z.png (and _u.webp) there, not the game's own: to judge new ones by.

const ALL := ["menu_background", "arena_lobby", "arena_rooftop", "bg_achievements", "bg_auction_house", "bg_card_library",
	"bg_deck_builder", "bg_shop", "bg_contraband", "bg_profile", "bg_social", "bg_mailbox", "bg_leaderboard", "bg_crew", "bg_clan_select", "bg_pack"]


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out: String = args[0] if args.size() > 0 else "user://rooms"
	DirAccess.make_dir_recursive_absolute(out)
	var people := "--clips" in args
	for a in args:                    # (--season=winter, for menu_background_winter: with the packs in builds/holiday)
		if a.begins_with("--season="):
			preload("res://scripts/holiday.gd").on = a.trim_prefix("--season=")
			ProjectSettings.load_resource_pack(ProjectSettings.globalize_path("res://").path_join("../builds/holiday/%s_menu.pck" % a.trim_prefix("--season=")), false)
	var list: Array = Array(args.slice(1)).filter(func(a): return not a.begins_with("--"))
	if list.is_empty():
		list = ALL
	for p in list:
		var tex: Texture2D = UI.tex(p + ".jpg")
		if not tex:
			print("no picture: ", p)
			continue
		var bg = preload("res://scripts/ui/living_bg.gd").new().setup(tex, 0.0, false)
		add_child(bg)
		if "--alive" in args:
			for i in 100:                 # (their frames come in; everybody's about their business)
				await get_tree().process_frame
			for i in 6:
				for f in 20:
					await get_tree().process_frame
				get_viewport().get_texture().get_image().save_jpg("%s/%s_%d.jpg" % [out, p, i], 0.92)
			print("alive ", p, ": ", bg._stay.size(), " who stay, ", bg._clips.size(), " who go about")
			bg.queue_free()
			await get_tree().process_frame
			continue
		bg.set_process(false)
		if people:
			await _people(bg, p, out)
			bg.queue_free()
			await get_tree().process_frame
			continue
		var map := "%s/%s_z.png" % [OS.get_environment("MAPS"), p]
		if bg._room and FileAccess.file_exists(map):
			bg._room.set_shader_parameter("map", ImageTexture.create_from_image(Image.load_from_file(map)))
			var under := map.replace("_z.png", "_u.webp")
			if FileAccess.file_exists(under):
				bg._room.set_shader_parameter("under", ImageTexture.create_from_image(Image.load_from_file(under)))
				bg._room.set_shader_parameter("has_under", true)
		for side in [-1.0, 1.0]:
			if bg._room:
				bg._room.set_shader_parameter("lean", Vector2(side, side * 0.6) * bg.LEAN)
			for i in 4:
				await get_tree().process_frame
			if "--time" in args:
				var rid := get_viewport().get_viewport_rid()
				RenderingServer.viewport_set_measure_render_time(rid, true)
				var sum := 0.0
				for i in 60:
					await get_tree().process_frame
					sum += RenderingServer.viewport_get_measured_render_time_gpu(rid)
				print("time ", p, " ", side, " %.2f ms" % (sum / 60.0))
			var t := Time.get_ticks_usec()
			var img := get_viewport().get_texture().get_image()
			if img:
				img.save_jpg("%s/%s_%s.jpg" % [out, p, "a" if side < 0 else "b"], 0.92)
			print("room ", p, " ", side, " depth " if bg._room else " flat ", (Time.get_ticks_usec() - t) / 1000, " ms")
		bg.queue_free()
		await get_tree().process_frame
	get_tree().quit()


func _people(bg, picture: String, out: String) -> void:
	if bg._clips.is_empty():
		print("nobody in ", picture)
		return
	while bg._sheet != "":
		bg._go_about(0.0)
		await get_tree().process_frame
	for c in bg._clips.size():
		bg._doing = c
		var n: int = bg._clips[c].frames.size()
		for i in 6:
			bg._shown = -1
			bg._since = (n * (i + 0.5) / 6.0) / float(bg._about.fps)
			bg._go_about(0.0)
			for f in 3:
				await get_tree().process_frame
			get_viewport().get_texture().get_image().save_jpg("%s/%s_%d_%d.jpg" % [out, picture, c, i], 0.92)
		print("clip ", picture, " ", c, ": ", n, " frames")
