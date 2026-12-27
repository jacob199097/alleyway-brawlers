extends Node
## Photosensitive mode: plays every animated card for some seconds and counts how often each part of its picture flashes
## (a change of a tenth of full brightness and back, as the web's guidelines measure it: never more than three a second over
## more than a small patch: about a ninth of a card shown as big as the game ever does; a card fails here at a third of that).
##   godot --path godot --fixed-fps 30 --resolution 640x360 res://tests/calm_test.tscn -- [--normal] [--secs=9] [card id's start ...]
## Needs a screen (not --headless). --normal: with the mode off, to see what it takes away.

const Live := preload("res://scripts/ui/live_art.gd")
const COLS := 12
const ROWS := 5
const CELL := Vector2(160, 216)
const PATCH := 20   # of a card's 540 blocks
const SMALL := Vector2i(240, 135)   # (blocks of 8 pixels)


func _ready() -> void:
	var a := OS.get_cmdline_user_args()
	var secs := 9.0
	var starts: Array[String] = []
	for x in a:
		if x.begins_with("--secs="):
			secs = float(x.substr(7))
		elif not x.begins_with("--"):
			starts.append("card_" + x)
	var was := [Game.settings.get("card_motion", true), Game.settings.get("photosensitive", false)]
	Game.settings.card_motion = true
	Game.settings.photosensitive = not ("--normal" in a)
	var ids := CardDB.all().keys().filter(func(id): return Live.has(id) and (starts.is_empty() or starts.any(func(s): return id.begins_with(s))))
	ids.sort()
	var bad: Array[String] = []
	var worst := 0
	var small := 0
	var most_blocks := 0
	var per := COLS * ROWS
	for s in ceili(ids.size() / float(per)):
		var view := SubViewport.new()
		view.size = Vector2i(1920, 1080)
		view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		add_child(view)
		var mats: Array[ShaderMaterial] = []
		var here := ids.slice(s * per, (s + 1) * per)
		for i in here.size():
			var c: Dictionary = CardDB.get_card(here[i])
			var r := TextureRect.new()
			r.texture = CardDB.art(here[i])
			r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			r.size = CELL - Vector2(8, 4)
			r.position = Vector2(i % COLS, i / COLS) * CELL
			var m := UI.card_material(r.size, int(c.get("rarity", 1)), c, true)
			r.material = m
			mats.append(m)
			view.add_child(r)
		for i in 900:
			if mats.all(func(m): return m.shader == Live.LIVE):
				break
			await get_tree().process_frame
		var n := SMALL.x * SMALL.y
		var top := PackedFloat32Array()   # each block: the last peak or dip, which way it went, and when it turned
		var way := PackedInt32Array()
		var turns: Array[PackedInt32Array] = []
		var most := PackedInt32Array()
		top.resize(n)
		way.resize(n)
		most.resize(n)
		for i in n:
			turns.append(PackedInt32Array())
		var frames := int(secs * 30.0)
		for f in frames + 10:
			await RenderingServer.frame_post_draw
			if f < 10:
				continue
			var im := view.get_texture().get_image()
			im.convert(Image.FORMAT_RGBF)
			im.resize(SMALL.x, SMALL.y, Image.INTERPOLATE_BILINEAR)
			var px := im.get_data().to_float32_array()
			for i in n:
				var l := 0.2126 * pow(px[i * 3], 2.2) + 0.7152 * pow(px[i * 3 + 1], 2.2) + 0.0722 * pow(px[i * 3 + 2], 2.2)
				if f == 10:
					top[i] = l
					continue
				var d := l - top[i]
				if way[i] >= 0 and d > 0.0 or way[i] <= 0 and d < 0.0:
					if way[i] != 0:
						top[i] = l   # (further the same way)
					elif absf(d) >= 0.1:
						way[i] = 1 if d > 0.0 else -1
						top[i] = l
				elif absf(d) >= 0.1 and minf(l, top[i]) < 0.8:   # (it turned back, by a tenth or more)
					way[i] = -way[i]
					top[i] = l
					var tn := turns[i]
					tn.append(f)
					while tn[0] < f - 30:
						tn.remove_at(0)
					turns[i] = tn
					most[i] = maxi(most[i], tn.size())
		for i in here.size():
			var blocks := 0
			var peak := 0
			var x0 := int(i % COLS * CELL.x / 8.0)
			var y0 := int(i / COLS * CELL.y / 8.0)
			for y in int(CELL.y / 8.0):
				for x in int(CELL.x / 8.0):
					var k := most[(y0 + y) * SMALL.x + x0 + x]
					peak = maxi(peak, k)
					if k > 6:   # (three flashes: six changes)
						blocks += 1
			worst = maxi(worst, peak)
			small += 1 if blocks > 0 else 0
			most_blocks = maxi(most_blocks, blocks)
			if blocks > PATCH:
				bad.append("%s: %d changes in a second, %d of 540 blocks over the limit" % [here[i], peak, blocks])
		view.queue_free()
		await get_tree().process_frame
	for b in bad:
		print("FLASHES  ", b)
	print("Calm: %d cards, %d flash too much (over %d blocks), %d with a block or more over the limit; the most: %d blocks, %d changes in a second" % [ids.size(), bad.size(), PATCH, small, most_blocks, worst])
	Game.settings.card_motion = was[0]
	Game.settings.photosensitive = was[1]
	get_tree().quit(1 if bad else 0)
