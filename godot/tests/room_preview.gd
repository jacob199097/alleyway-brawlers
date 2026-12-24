extends Control
## The menus' backdrops (scripts/ui/living_bg.gd) one after the other, each leaned to the left and to the right as far as the
## mouse can lean it, so a tear or a stretched edge shows. Run (windowed):
##   godot --path godot res://tests/room_preview.tscn -- <out_dir> [picture]...      (bg_shop, menu_background ...)
## With MAPS=<folder> in the environment, their depth comes from the <picture>_z.png there, not the game's own: to judge new ones by.

const ALL := ["menu_background", "arena_lobby", "arena_rooftop", "bg_achievements", "bg_auction_house", "bg_card_library",
	"bg_deck_builder", "bg_shop", "bg_contraband", "bg_profile", "bg_social", "bg_mailbox", "bg_leaderboard", "bg_crew", "bg_clan_select", "bg_pack"]


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out: String = args[0] if args.size() > 0 else "user://rooms"
	DirAccess.make_dir_recursive_absolute(out)
	var list: Array = Array(args.slice(1)) if args.size() > 1 else ALL
	for p in list:
		var tex: Texture2D = UI.tex(p + ".jpg")
		if not tex:
			print("no picture: ", p)
			continue
		var bg = preload("res://scripts/ui/living_bg.gd").new().setup(tex, 0.0, false)
		add_child(bg)
		bg.set_process(false)
		var map := "%s/%s_z.png" % [OS.get_environment("MAPS"), p]
		if bg._room and FileAccess.file_exists(map):
			bg._room.set_shader_parameter("map", ImageTexture.create_from_image(Image.load_from_file(map)))
		for side in [-1.0, 1.0]:
			if bg._room:
				bg._room.set_shader_parameter("lean", Vector2(side, side * 0.6) * bg.LEAN)
			for i in 4:
				await get_tree().process_frame
			var t := Time.get_ticks_usec()
			var img := get_viewport().get_texture().get_image()
			if img:
				img.save_jpg("%s/%s_%s.jpg" % [out, p, "a" if side < 0 else "b"], 0.92)
			print("room ", p, " ", side, " depth " if bg._room else " flat ", (Time.get_ticks_usec() - t) / 1000, " ms")
		bg.queue_free()
		await get_tree().process_frame
	get_tree().quit()
