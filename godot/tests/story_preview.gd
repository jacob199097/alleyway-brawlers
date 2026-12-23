extends Node
## Pictures of Story Mode for checking it by eye (not part of the test suite; needs a screen):
##   godot --path godot --fixed-fps 30 res://tests/story_preview.tscn -- <folder> [city|scene <clan> <chapter> <before|after> [from]|places <arena> ...|cast <key> ...]

const City := preload("res://scripts/ui/city_3d.gd")
const Cutscene := preload("res://scripts/ui/cutscene.gd")
const Stage := preload("res://scripts/ui/stage_3d.gd")
var _out := "."


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "."
	match args[1] if args.size() > 1 else "city":
		"city": await _city()
		"places": await _places(args.slice(2))
		"cast": await _cast(args.slice(2))
		"mugs": await _mugs(args.slice(2))
		"scene": await _scene(args[2], int(args[3]), args[4], int(args[5]) if args.size() > 5 else 0)
	get_tree().quit()


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


## Several moments in one sheet, three across.
func _sheet(name: String, shots: Array) -> void:
	var sheet := Image.create(3 * 800, ceili(shots.size() / 3.0) * 450, false, Image.FORMAT_RGB8)
	for i in shots.size():
		await shots[i].call()
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image()
		im.convert(Image.FORMAT_RGB8)
		if DirAccess.dir_exists_absolute(_out + "/full"):      # (each one at its real size too)
			im.save_png("%s/full/%s_%d.png" % [_out, name, i])
		im.resize(800, 450, Image.INTERPOLATE_BILINEAR)
		sheet.blit_rect(im, Rect2i(0, 0, 800, 450), Vector2i(i % 3 * 800, i / 3 * 450))
	sheet.save_png("%s/%s.png" % [_out, name])


## A chapter's cutscene from its line `from` on: nine moments of it, a click between each.
func _scene(clan: String, n: int, part: String, from: int) -> void:
	var ch := Cutscene.chapter(clan, n)
	var c := Cutscene.campaign(clan)
	Cutscene.play(self, (ch[part] as Array).slice(from), {"clan": clan, "place": ch.arena, "title": ch.title if from == 0 else "",
		"heading": "NIGHT %d  ·  %s" % [int(c.night), str(c.title).to_upper()]})
	var scene = get_child(-1).get_child(0)
	var shots: Array = [func(): await _frames(50)]
	for i in 8:
		shots.append(func():
			for n2 in 2:
				if is_instance_valid(scene):
					scene._go = true
				await _frames(3 if n2 == 0 else 60))
	await _sheet("scene_%s_%d_%s" % [clan, n, part], shots)


## Each place from the front, over a shoulder and close, with two people in it.
func _places(ids: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for id in ids:
		shots.append(func():
			c.go(id, ["cinder", "graves"], ["cinder"])
			await _frames(40))
		shots.append(func():
			c.speak("graves", "Hold the line.")
			c._film("over", c.actors.graves, c.actors.cinder)
			await _frames(25))
		shots.append(func():
			c.speak("cinder", "Tell me that was us.")
			c._film("medium", c.actors.cinder, c.actors.graves)
			await _frames(25))
	await _sheet("places", shots)


## People, two at a time: both, then each of them close.
func _cast(keys: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for i in range(0, keys.size(), 2):
		var a: String = keys[i]
		var b: String = keys[mini(i + 1, keys.size() - 1)]
		shots.append(func():
			c.go("alley", [a, b], [a])
			await _frames(40)
			c.speak(a, "Well?")
			c._film("two", c.actors[a], c.actors[b])
			await _frames(30))
		for k in [a, b]:
			shots.append(func():
				c.speak(k, "Now you listen to me!" if k == a else "I have been listening.")
				c._film("medium" if k == a else "close", c.actors[k], c.actors[b if k == a else a])
				for f in 40:
					c.letter("no way out"[f % 10])
					await get_tree().process_frame)
	await _sheet("cast", shots)


## Everyone named, one at a time: their whole self, then their face from the front and from the side as they talk.
func _mugs(keys: Array) -> void:
	var c := Stage.make()
	add_child(c)
	var shots: Array = []
	for k in keys:
		shots.append(func():
			c.go("junkyard", [k, "cop" if k != "cop" else "fuse"], [k])
			await _frames(30)
			for o in c.actors:
				c.actors[o].visible = o == k
			var a = c.actors[k]
			c.speak(k, "Hm.")
			c._cut({"pos": Vector3(a.position.x, a.tall * 0.55, a.position.z) + a.forward() * 3.6 * a.tall / 1.7, "look": Vector3(a.position.x, a.tall * 0.52, a.position.z), "fov": 32.0, "on": a.head()})
			await _frames(30))
		for side in [0.25, 0.9]:
			shots.append(func():
				var a = c.actors[k]
				var d: Vector3 = a.forward().rotated(Vector3.UP, side - 0.35)
				a.look = a.head() + a.forward() * 3.0
				a.talk(true, "Listen.")
				c._cut({"pos": a.head() + d * 1.05 * a.tall / 1.7, "look": a.head() - Vector3(0, 0.05, 0), "fov": 28.0, "on": a.head()})
				for f in 12:
					c.letter("no way out"[f % 10])
					await get_tree().process_frame)
	await _sheet("mugs", shots)


func _city() -> void:
	var host := Control.new()
	add_child(host)
	var c := City.make()
	host.add_child(c)
	c.focus("all", 0.0)
	var shots: Array = [func(): await _frames(5)]
	for id in c.clans:
		shots.append(func():
			c.focus(id, 0.0)
			await _frames(3))
	shots.append(func():
		c.focus("all", 0.0)
		c.light("all", false, 1.0)
		await _frames(18))
	shots.append(func():
		c.stars(0.0, 0.2)
		c.hole(true, 0.5)
		await _frames(45))
	await _sheet("city", shots)
