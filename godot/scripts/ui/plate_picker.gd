extends RefCounted
## Choosing how you look, from the profile: your icon and your background, each on its own, on a copy of the panel you have in a
## match. What may be chosen is the server's word (GET /api/achievements: cosmetics.avatars); backgrounds are any card you own, any
## arena, the picture your icon is from, or none.

const Banner := preload("res://scripts/ui/player_banner.gd")
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const PLATE := Vector2(380, 232)    # your panel in a match (scenes/duel.tscn)
const STRIP := Vector2(236, 104)    # a background to choose

## How a background sits on a match's panel (duel.gd _build_panel uses the same).
const IN_MATCH := {"corner": 10.0, "fade": 0.40, "dots": 7.0, "face": 0.81, "near": 1.2, "head": 0.40, "shade": 0.66, "reach": true}


## Over `screen`; done: called when something was saved.
static func open(screen: Control, done: Callable) -> void:
	var r := await Api.request("GET", "/api/achievements")
	var inv := await Api.request("GET", "/api/profile/inventory")
	if not is_instance_valid(screen):
		return
	if not r.ok or not r.data is Dictionary:
		UI.toast(screen, "Your pictures couldn't be loaded.", UI.RED)
		return
	var on: Dictionary = r.data.get("equipped", {})
	var me := {"avatar_url": str(on.avatar) if on.get("avatar") is String else "", "banner": on.get("banner"), "chosen_clan": Game.player.get("chosen_clan")}
	var was := me.duplicate()
	var col := Banner.ink(me, UI.GOLD)

	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.8)
	veil.size = UI.frame()
	veil.z_index = 60
	screen.add_child(veil)
	var p := UI.panel(UI.GOLD, Color(0.04, 0.04, 0.1, 0.98))
	p.position = Vector2(210, UI.low(80, 20))
	p.custom_minimum_size = Vector2(1500, 0)
	veil.add_child(p)
	var page := VBoxContainer.new()
	page.add_theme_constant_override("separation", int(UI.low(16, 10)))
	p.add_child(page)
	page.add_child(UI.panel_title("YOUR ICON AND BACKGROUND", 40, UI.GOLD, 520.0))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 34)
	page.add_child(row)

	# Left: your panel as it'll be in a match
	var left := VBoxContainer.new()
	left.custom_minimum_size = Vector2(PLATE.x + 8.0, 0)
	left.add_theme_constant_override("separation", 12)
	row.add_child(left)
	left.add_child(UI.label("IN A MATCH", 20, UI.MUTED, true))
	var stand := Control.new()
	stand.custom_minimum_size = PLATE
	left.add_child(stand)
	var words := UI.label("Your opponent sees this too. Your profile shows the same picture across its top.", 18, UI.MUTED)
	words.autowrap_mode = TextServer.AUTOWRAP_WORD
	words.custom_minimum_size = Vector2(PLATE.x, 0)
	left.add_child(words)

	# Right: what to choose from
	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 12)
	row.add_child(right)
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 12)
	right.add_child(bar)
	var search := LineEdit.new()
	search.placeholder_text = "Search your cards"
	search.custom_minimum_size = Vector2(300, 48)
	search.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1030, UI.low(560, 400))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	right.add_child(scroll)
	var pages := {}
	for k in ["icon", "banner"]:
		var pad := MarginContainer.new()   # (room round them for the ring of the one chosen)
		for side in ["left", "top", "bottom"]:
			pad.add_theme_constant_override("margin_" + side, 6)
		pad.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var flow := HFlowContainer.new()
		flow.add_theme_constant_override("h_separation", 14)
		flow.add_theme_constant_override("v_separation", 14)
		pad.add_child(flow)
		scroll.add_child(pad)
		pages[k] = {"pad": pad, "flow": flow, "tiles": {}}

	# (a background's picture is made when it's scrolled to, and goes when it's a long way off: there can be hundreds)
	var fill := func():
		if not is_instance_valid(scroll) or not pages.banner.pad.visible:
			return
		var seen := scroll.get_global_rect().grow(260.0)
		var near := seen.grow(1400.0)
		for key in pages.banner.tiles:
			var b: Button = pages.banner.tiles[key]
			if b.has_meta("made") and not near.intersects(b.get_global_rect()):
				b.get_child(0).free()
				b.remove_meta("made")
			if b.visible and not b.has_meta("made") and seen.intersects(b.get_global_rect()):
				b.set_meta("made", true)
				var strip := Banner.make({"avatar_url": me.avatar_url, "banner": key if key != "" else null, "chosen_clan": me.chosen_clan}, col, STRIP, {"corner": 8.0, "fade": 0.62, "dots": 6.0, "head": 0.42})
				b.add_child(strip)
				b.move_child(strip, 0)
	var show_plate := func():
		for x in stand.get_children():
			x.queue_free()
		stand.add_child(_plate(me, col))
	var mark := func():
		for part in [["icon", str(me.avatar_url)], ["banner", str(me.banner) if me.banner is String else ""]]:
			for key in pages[part[0]].tiles:
				_ring(pages[part[0]].tiles[key], key == part[1])
	var choose := func(which: String, key: String):
		Sfx.play("click")
		if which == "icon":
			me.avatar_url = key
			var same: Button = pages.banner.tiles.get("")   # ("same as the icon": it has changed)
			if same and same.has_meta("made"):
				same.get_child(0).free()
				same.remove_meta("made")
		else:
			me.banner = key if key != "" else null
		show_plate.call()
		mark.call()
		fill.call()

	# Icons: each picture once (two unlocks can show the same card), the one you wear first among equals
	var shown := {}
	if me.avatar_url != "":
		shown[UI.avatar_source(me.avatar_url)] = me.avatar_url
	var icons: Array = r.data.get("cosmetics", {}).get("avatars", [])
	if me.avatar_url != "" and not me.avatar_url in icons:
		icons = [me.avatar_url] + icons
	for key in icons:
		var src := UI.avatar_source(key)
		if shown.has(src) and shown[src] != str(key):
			continue
		shown[src] = str(key)
		var b := _tile(Vector2(116, 116))
		var img := UI.texture_rect(UI.avatar(key), Vector2(108, 108), true)
		img.position = Vector2(4, 4)
		b.add_child(img)
		b.pressed.connect(choose.bind("icon", str(key)))
		pages.icon.flow.add_child(b)
		pages.icon.tiles[str(key)] = b
	var more := UI.label("More icons: every 5 levels, each clan's Loyalist achievement, and Clan Mastery.", 18, UI.MUTED)
	more.custom_minimum_size = Vector2(1000, 0)
	pages.icon.flow.add_child(more)

	# Backgrounds: the icon's, none, the arenas, then your cards, rarest first
	var strips: Array = [["", "SAME AS YOUR ICON"], ["none", "NONE"]]
	for a in ArenaRoulette.arenas():
		strips.append(["arena:" + str(a.id), str(a.name)])
	var cards: Array = []
	var got := {}
	for it in (inv.data if inv.ok and inv.data is Array else []):
		var c := CardDB.get_card(str(it.get("art_url", "")))
		if not c.is_empty() and not got.has(c.id):
			got[c.id] = true
			cards.append(c)
	cards.sort_custom(func(a, b): return int(a.get("rarity", 1)) > int(b.get("rarity", 1)) if int(a.get("rarity", 1)) != int(b.get("rarity", 1)) else str(a.get("name", "")) < str(b.get("name", "")))
	for c in cards:
		strips.append(["card:" + str(c.id), str(c.get("name", ""))])
	for s in strips:
		var b := _tile(STRIP)
		var cap := UI.label(str(s[1]).to_upper(), 15, Color.WHITE, true)
		cap.position = Vector2(8, STRIP.y - 26.0)
		cap.size = Vector2(STRIP.x - 16.0, 22)
		cap.clip_text = true
		cap.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		b.add_child(cap)
		b.pressed.connect(choose.bind("banner", str(s[0])))
		pages.banner.flow.add_child(b)
		pages.banner.tiles[str(s[0])] = b
	search.text_changed.connect(func(q: String):
		var find := q.strip_edges()
		for key in pages.banner.tiles:
			var id := str(key).substr(5) if str(key).begins_with("card:") else ""
			pages.banner.tiles[key].visible = find == "" or (id != "" and CardDB.search_hit(CardDB.get_card(id), find))
		await screen.get_tree().process_frame
		fill.call())
	scroll.get_v_scroll_bar().value_changed.connect(func(_v): fill.call())

	var tabs := {}
	var turn := func(which: String):
		for k in pages:
			pages[k].pad.visible = k == which
			tabs[k].set_pressed_no_signal(k == which)
		search.visible = which == "banner"
		scroll.scroll_vertical = 0
		await screen.get_tree().process_frame
		await screen.get_tree().process_frame
		fill.call()
	for t in [["icon", "ICON"], ["banner", "BACKGROUND"]]:
		var b := UI.tab(UI.button(t[1], turn.bind(t[0]), Vector2(230, 52), UI.BLUE))
		bar.add_child(b)
		tabs[t[0]] = b
	bar.add_child(search)

	var does := HBoxContainer.new()
	does.alignment = BoxContainer.ALIGNMENT_CENTER
	does.add_theme_constant_override("separation", 20)
	page.add_child(does)
	does.add_child(UI.button("CANCEL", func(): UI.pop_close(veil, p), Vector2(220, 56)))
	does.add_child(UI.button("SAVE", func():
		var change := {}
		if me.avatar_url != was.avatar_url:
			change.avatar = me.avatar_url
		if me.banner != was.banner:
			change.banner = me.banner
		if not change.is_empty():
			var saved := await Api.request("POST", "/api/achievements/equip", change)
			if not saved.ok:
				UI.toast(screen, saved.error, UI.RED)
				return
			Game.player.avatar_url = me.avatar_url
			Game.player.banner = me.banner
		UI.pop_close(veil, p)
		if not change.is_empty():
			done.call(), Vector2(220, 56), UI.GOLD))
	show_plate.call()
	mark.call()
	turn.call("banner")
	UI.pop_open(p, veil)


static func _tile(size: Vector2) -> Button:
	var b := Button.new()
	b.custom_minimum_size = size
	b.clip_contents = false
	for state in ["normal", "hover", "pressed", "focus"]:
		b.add_theme_stylebox_override(state, UI.box(Color(0.02, 0.02, 0.05, 0.9), Color(1, 1, 1, 0.12), 1, 8))
	var ring := Panel.new()   # (over the picture, so it's never hidden by it)
	ring.name = "Ring"
	ring.set_anchors_preset(Control.PRESET_FULL_RECT)
	ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(ring)
	b.mouse_entered.connect(func(): ring.modulate = Color(1.35, 1.35, 1.35))
	b.mouse_exited.connect(func(): ring.modulate = Color.WHITE)
	return b


static func _ring(b: Button, on: bool) -> void:
	var ring: Panel = b.get_node("Ring")
	b.move_child(ring, -1)
	var sb := UI.box(Color(0, 0, 0, 0), UI.GOLD if on else Color(1, 1, 1, 0.22), 4 if on else 1, 8)
	sb.draw_center = false
	ring.add_theme_stylebox_override("panel", sb)


## A copy of your panel in a match: as duel.gd _build_panel lays it out.
static func _plate(me: Dictionary, col: Color) -> Control:
	var p := Panel.new()
	p.size = PLATE
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.05, 0.05, 0.1, 1.0), UI.BLUE, 2, 10), UI.BLUE, 0.8))
	var art := Banner.make(me, col, Vector2(PLATE.x - 4.0, 150), IN_MATCH)
	art.position = Vector2(2, 2)
	p.add_child(art)
	var av := UI.texture_rect(UI.avatar(me.avatar_url), Vector2(64, 64), true)
	av.position = Vector2(14, 14)
	UI.season_border(av, Game.player.get("border_tier"), 64.0)
	p.add_child(av)
	var level := int(Game.player.get("level", 1))
	var emblem := UI.texture_rect(UI.level_icon(level), Vector2(24, 24))
	emblem.position = Vector2(92, 37)
	p.add_child(emblem)
	for l in [[str(Game.player.get("username", "YOU")).to_upper().left(14), 26, Color.WHITE, true, Vector2(92, 6)],
			["LV %d  ·  %s" % [level, UI.shown_title(Game.player).to_upper()], 14, UI.BLUE, false, Vector2(120, 39)],
			["MORALE", 13, Color(0.74, 0.76, 0.88), false, Vector2(14, 92)], ["AUTHORITY 2/2", 18, UI.GOLD, true, Vector2(14, 152)],
			["HAND 5  ·  DECK 34", 15, Color(0.62, 0.66, 0.82), false, Vector2(14, 180)]]:
		var w := UI.label(l[0], l[1], l[2], l[3])
		w.position = l[4]
		p.add_child(w)
	var morale := UI.label("6000", 50, Color.WHITE, true)
	morale.size = Vector2(PLATE.x - 28.0, 60)
	morale.position = Vector2(14, 75)
	morale.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	p.add_child(morale)
	var line := ColorRect.new()
	line.position = Vector2(14, 137)
	line.size = Vector2(PLATE.x - 28.0, 10)
	line.color = UI.BLUE
	p.add_child(line)
	return p
