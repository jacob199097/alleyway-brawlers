extends Control
## Photographs variant covers (scripts/ui/cover_look.gd) and hurt leaders (duel/leader_hurt.gd), silent and by itself:
##   godot --path godot --resolution 1920x1080 res://tests/cover_preview.tscn -- <folder> <card, e.g. arso_001> ...
## A page a card, every style on it (--small: a row a card, as big as on the table). --live: moving (living art); --only=comic,pop: just these; --vet=3: as veterans; --calm: Photosensitive mode;
## --hurt: leaders as their Morale falls, in place of the covers.

const Cover := preload("res://scripts/ui/cover_look.gd")


func _ready() -> void:
	var a := OS.get_cmdline_user_args()
	var ids: Array[String] = []
	var vet := 0
	var only: PackedStringArray = []
	for x in a.slice(1):
		if x.begins_with("--vet="):
			vet = int(x.substr(6))
		elif x.begins_with("--only="):
			only = x.substr(7).split(",")
		elif not x.begins_with("--"):
			ids.append("card_" + x)
	if "--calm" in a:
		Game.settings.photosensitive = true
	var bg := ColorRect.new()
	bg.color = Color("#2a2433")
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var small := "--small" in a
	var looks: Array = [""]
	looks.append_array(Cover.data().styles.keys())
	if not only.is_empty():
		looks = Array(only)
	if "--hurt" in a:
		looks = [1.0, 0.75, 0.5, 0.25, 0.1]
	var wide := 112.0 if small else 300.0
	var across := 99 if small else 6
	var rows := 6 if small else maxi(1, 2 / ceili(looks.size() / 6.0))
	var n := 0
	for page in range(0, ids.size(), rows):
		var holder := Control.new()
		add_child(holder)
		for i in rows:
			if page + i >= ids.size():
				break
			var c: Dictionary = CardDB.get_card(ids[page + i])
			for k in looks.size():
				var r := TextureRect.new()
				r.texture = CardDB.art(c.id)
				r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
				r.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
				r.size = Vector2(1, 1492.0 / 1054) * wide
				r.position = Vector2(20 + (k % across) * (wide + (18 if small else 14)), 20 + (i + k / across) * (r.size.y + (14 if small else 90)))
				r.material = UI.card_material(r.size, int(c.get("rarity", 1)), c if "--live" in a else {}, true)
				UI.veteran_fx(r.material, vet, c)
				if looks[k] is String:
					Cover.apply(r.material, looks[k], c)
				else:
					load("res://scripts/duel/leader_hurt.gd").apply(r.material, float(looks[k]), 7)
				holder.add_child(r)
		for lean in [0.0, 14.0]:
			for r in holder.get_children():
				r.material.set_shader_parameter("y_rot", lean)
				r.material.set_shader_parameter("x_rot", lean * 0.4)
			await get_tree().create_timer(1.0).timeout
			await RenderingServer.frame_post_draw
			n += 1
			get_viewport().get_texture().get_image().save_jpg("%s/cover_%d.jpg" % [a[0], n], 0.93)
			print("shot %d" % n)
			if small:
				break
		holder.queue_free()
	get_tree().quit()
