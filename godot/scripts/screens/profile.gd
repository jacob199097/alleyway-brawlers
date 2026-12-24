extends Screen
## Profile: avatar, name, title, rank, level/XP, stats and recent matches. The avatar, title and
## card back are chosen on the Achievements screen, which unlocks them.
## Opened from the friends list (Game.view_player_id), it shows that friend's profile instead:
## the same stats without currencies or the look button, their clan mastery, best cards and recent
## matches (watched as a spectator sees them).

const CrewBadge := preload("res://scripts/ui/crew_badge.gd")

var _friend := false
var _friend_id := ""
var _p := {}          # the profile shown
var _views := {}       # tab -> its Control (built when first opened)
var _tabs := {}


func _low() -> bool:
	return true


func _ready() -> void:
	var id := Game.view_player_id
	Game.view_player_id = ""
	_friend = id != ""
	_friend_id = id
	back_to = "social" if _friend else "main_menu"
	UI.background(self, "menu_background.jpg", 0.1)
	Game.play_menu_music()
	UI.back_button(self, func(): Game.go(back_to))
	if not _friend:
		await Game.refresh_player()
		_render(Game.player)
		return
	var spin := UI.spinner(self, UI.frame() / 2, "LOADING PROFILE…")
	var r := await Api.request("GET", "/api/profile/player/" + id)
	spin.queue_free()
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, str(r.get("error", "")) if str(r.get("error", "")) != "" else "That profile couldn't be loaded.", UI.RED)
		return
	_render(r.data)


func _render(p: Dictionary) -> void:
	_p = p
	# The player card: a glass card edged in their clan's colour, the picture framed at the top
	var clan_col: Color = CardDB.clan(str(p.get("chosen_clan", ""))).get("color", UI.GOLD)
	var card := UI.glass(UI.panel(Color(clan_col, 0.9), Color(0.05, 0.05, 0.1, 0.9)), Color(0.04, 0.03, 0.08, 0.6))
	card.position = Vector2(110, UI.low(50, 20))
	card.custom_minimum_size = Vector2(680, 0)
	add_child(card)
	var left := VBoxContainer.new()
	left.custom_minimum_size = Vector2(620, 0)
	left.add_theme_constant_override("separation", int(UI.low(12, 8)))
	card.add_child(left)
	var face := UI.low(240, 170)
	var av := UI.texture_rect(UI.avatar(p.get("avatar_url")), Vector2(face, face), true)
	UI.season_border(av, p.get("border_tier"), face)   # (a season border: economy/seasons.js)
	var frame := PanelContainer.new()
	var fb := UI.box(Color(0, 0, 0, 0.5), clan_col, 4, 12)
	for m in ["content_margin_left", "content_margin_right", "content_margin_top", "content_margin_bottom"]:
		fb.set(m, 6)
	frame.add_theme_stylebox_override("panel", UI._glow(fb, clan_col, 0.9))
	frame.add_child(av)
	var av_box := CenterContainer.new()
	av_box.add_child(frame)
	left.add_child(av_box)
	if not Game.offline and not _friend:
		var look_box := CenterContainer.new()
		look_box.add_child(UI.button("CHANGE LOOK  ·  ACHIEVEMENTS", func(): Game.go("achievements"), Vector2(420, 54), UI.GOLD))
		left.add_child(look_box)
	for spec in [[str(p.get("username", "")), 52, UI.GOLD], [UI.shown_title(p), 28, UI.RED]]:
		var l := UI.label(spec[0], spec[1], spec[2], true)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		left.add_child(l)
	# The rank: its badge beside its name
	var rank := str(p.get("rank", "rookie"))
	var rank_row := HBoxContainer.new()
	rank_row.alignment = BoxContainer.ALIGNMENT_CENTER
	rank_row.add_theme_constant_override("separation", 10)
	if UI.tex("ranks/%s.png" % rank):
		rank_row.add_child(UI.texture_rect(UI.tex("ranks/%s.png" % rank), Vector2(46, 46)))
	rank_row.add_child(UI.label(rank.replace("_", " ").to_upper(), 26, UI.BLUE, true))
	if not Game.offline and not _friend:
		var lb := UI.button("LEADERBOARD", func(): Game.go("leaderboard"), Vector2(170, 40), UI.GOLD)
		lb.add_theme_font_size_override("font_size", 16)
		rank_row.add_child(lb)
	left.add_child(rank_row)
	var mp = p.get("most_played")
	if mp is Dictionary and mp.has("clan"):   # the clan they play most, and their mastery with it
		var mc: Color = Color(str(mp.color)) if mp.get("color") is String else CardDB.clan(str(mp.clan)).get("color", UI.GOLD)
		var most := UI.label("MOST PLAYED  ·  %s  ·  MASTERY LV %d" % [str(mp.get("name", mp.clan)).to_upper(), int(mp.get("level", 1))], 22, mc, true)
		most.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		left.add_child(most)
	if p.get("crew") is Dictionary:   # who they run with (yours opens it)
		var crew_row := HBoxContainer.new()
		crew_row.alignment = BoxContainer.ALIGNMENT_CENTER
		crew_row.add_theme_constant_override("separation", 10)
		crew_row.add_child(CrewBadge.make(p.crew, 46))
		if _friend:
			crew_row.add_child(UI.label(str(p.crew.name).to_upper(), 24, CrewBadge.tint(p.crew).lightened(0.3), true))
		else:
			crew_row.add_child(UI.button(str(p.crew.name).to_upper(), func(): Game.go("crew"), Vector2(260, 44), UI.GOLD))
		left.add_child(crew_row)
	var lv_box := CenterContainer.new()
	lv_box.add_child(UI.texture_rect(UI.level_icon(int(p.get("level", 1))), Vector2.ONE * UI.low(120, 84)))
	left.add_child(lv_box)
	var xp := UI.xp_progress(p)
	var lvl := UI.label("Level %d  —  %d / %d XP" % [int(p.get("level", 1)), xp.current, xp.needed], 24)
	lvl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	left.add_child(lvl)
	var track := ColorRect.new()
	track.color = Color("1a1a3a")
	track.custom_minimum_size = Vector2(620, 16)
	left.add_child(track)
	var fill := ColorRect.new()
	fill.color = UI.BLUE
	fill.size = Vector2(620 * xp.pct, 16)
	track.add_child(fill)
	UI.grow_bar(fill, 0.4, 1.0)
	var rp := UI.label("%d Rank Points" % int(p.get("rank_points", 0)), 22, UI.MUTED)
	rp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	left.add_child(rp)
	if p.has("last_played_at"):   # (online now, or when they last finished a match)
		var online: bool = _friend and p.get("is_online", false)
		var seen := UI.label("● Online now" if online else "Last played %s" % UI.ago(p.get("last_played_at")),
			20, UI.GREEN if online else UI.MUTED)
		seen.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		left.add_child(seen)
	var bio = p.get("profile_bio")
	if bio is String and bio != "":
		var b := UI.label("\"%s\"" % bio, 20, UI.MUTED)
		b.autowrap_mode = TextServer.AUTOWRAP_WORD
		b.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		left.add_child(b)
	UI.fit(card, UI.frame().y - card.position.y - 92.0)   # (above BACK)

	var wins := int(p.get("wins", 0))
	var losses := int(p.get("losses", 0))
	var rate: String = "%.1f%%" % (100.0 * wins / (wins + losses)) if wins + losses > 0 else "—"
	var collection: String = "%.1f%%" % float(p.get("collection_pct", 0) if p.get("collection_pct") != null else 0)
	var stats := [
		["KARAT", str(int(p.get("karat", 0)))], ["CONTRABAND", str(int(p.get("contraband", 0)))],
		["WINS", str(wins)], ["LOSSES", str(losses)], ["WIN RATE", rate], ["COLLECTION", collection],
		["DUST", str(int(p.get("dust", 0)))],
	]
	if _friend:   # (a friend's currencies are their own business)
		var clan := CardDB.clan(str(p.get("chosen_clan", "")))
		stats = [["WINS", str(wins)], ["LOSSES", str(losses)], ["WIN RATE", rate], ["COLLECTION", collection],
			["ACHIEVEMENTS", str(int(p.get("achievements", 0)))], ["CLAN", str(clan.get("name", "—")).to_upper()],
			["MATCHES", str(wins + losses + int(p.get("draws", 0)))],
			["PLAYING SINCE", str(p.get("created_at", "")).left(10)]]
	var stats_view := Control.new()
	stats_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(stats_view)
	_views["stats"] = stats_view
	if not Game.offline:
		var bar := HBoxContainer.new()
		bar.position = Vector2(900, UI.low(170, 22))
		bar.add_theme_constant_override("separation", 12)
		add_child(bar)
		var tabs := [["stats", "STATS"], ["mastery", "CLAN MASTERY"]] + ([] if _friend else [["decks", "DECKS"]])
		for t in tabs:
			var b := UI.button(t[1], _tab.bind(t[0]), Vector2(280, 54), UI.BLUE)
			b.toggle_mode = true
			b.set_pressed_no_signal(t[0] == "stats")
			bar.add_child(b)
			_tabs[t[0]] = b
	var grid := GridContainer.new()
	grid.columns = 3
	grid.position = Vector2(900, UI.low(250, 92))
	grid.add_theme_constant_override("h_separation", 24)
	grid.add_theme_constant_override("v_separation", int(UI.low(24, 14)))
	stats_view.add_child(grid)
	for s in stats:
		var cell := UI.glass(UI.panel(UI.BLUE))
		cell.custom_minimum_size = Vector2(280, UI.low(130, 108))
		var v := VBoxContainer.new()
		v.alignment = BoxContainer.ALIGNMENT_CENTER
		cell.add_child(v)
		var cap := UI.label(s[0], 20, UI.MUTED)
		cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(cap)
		var val := UI.label(s[1], 44, UI.GOLD, true)
		val.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var pic := UI.icon({"KARAT": "karat", "CONTRABAND": "contraband", "DUST": "dust", "WINS": "cup_gold", "ACHIEVEMENTS": "star", "MATCHES": "clash"}.get(s[0], ""), 52)
		if pic:
			var line := HBoxContainer.new()
			line.alignment = BoxContainer.ALIGNMENT_CENTER
			line.add_theme_constant_override("separation", 12)
			line.add_child(pic)
			line.add_child(val)
			v.add_child(line)
		else:
			v.add_child(val)
		grid.add_child(cell)
		_count_in(val, str(s[1]))
	UI.stagger(grid.get_children(), 0.15, 0.06)
	if not Game.offline and not _friend:
		_recent_matches(stats_view)
		_showcase(stats_view)
	elif not Game.offline:   # a friend's: their recent matches (watch them) and their showcase (else their best cards)
		_recent_matches(stats_view, _friend_id)
		var shown: Array = p.get("showcase", []) if p.get("showcase") is Array else []
		if shown.is_empty():
			_friend_cards(stats_view, p.get("best_cards", []) if p.get("best_cards") is Array else [])
		else:
			_showcase_row(stats_view, shown, "THEIR SHOWCASE", false)


## A stat's number counting up to what it says ("1200", "63.2%"; anything else is left as it is).
func _count_in(l: Label, text: String) -> void:
	var pct := text.ends_with("%")
	var num := text.trim_suffix("%")
	if not num.is_valid_float():
		return
	var to := float(num)
	l.text = "0%" if pct else "0"
	l.create_tween().tween_method(func(x: float):
		l.text = ("%.1f%%" % x) if pct else str(int(round(x))), 0.0, to, 0.9).set_delay(0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _tab(which: String) -> void:
	Sfx.play("click")
	for k in _tabs:
		_tabs[k].set_pressed_no_signal(k == which)
	for k in _views:
		_views[k].visible = k == which
	if _views.has(which):
		return
	var view := Control.new()
	view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(view)
	_views[which] = view
	if which == "mastery":
		_mastery(view)
	else:
		_decks(view)


## Clan mastery (economy/mastery.js): each clan's level, progress and what the next levels pay.
func _mastery(view: Control) -> void:
	var scroll := ScrollContainer.new()   # (one panel per clan: with many clans it scrolls)
	scroll.position = Vector2(900, UI.low(250, 92))
	scroll.size = Vector2(920, UI.frame().y - scroll.position.y - UI.low(50, 20))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	view.add_child(scroll)
	var col := VBoxContainer.new()
	col.custom_minimum_size = Vector2(888, 0)
	col.add_theme_constant_override("separation", 18)
	scroll.add_child(col)
	var wait := UI.label("Loading…", 22, UI.MUTED)
	col.add_child(wait)
	var list: Array = []
	if _friend:   # (a friend's mastery came with their profile)
		list = _p.get("mastery", []) if _p.get("mastery") is Array else []
	else:
		var r := await Api.request("GET", "/api/achievements")
		if not is_instance_valid(col):
			return
		list = r.data.get("mastery", []) if r.ok and r.data is Dictionary else []
	wait.queue_free()
	if list.is_empty():
		col.add_child(UI.label("Clan mastery isn't available right now.", 22, UI.MUTED))
		return
	col.add_child(UI.label("Every match levels up the clan the deck is built from: a win 100 XP, anything else 40.", 20, UI.MUTED))
	for m in list:
		var p := UI.panel(Color(str(m.get("color", "#b388ff"))), Color(0.05, 0.05, 0.12, 0.92))
		p.custom_minimum_size = Vector2(888, 0)
		col.add_child(p)
		var v := VBoxContainer.new()
		v.add_theme_constant_override("separation", 8)
		p.add_child(v)
		var top := HBoxContainer.new()
		v.add_child(top)
		var name := UI.label("%s  ·  LEVEL %d / %d" % [str(m.name).to_upper(), int(m.level), int(m.max)], 30, Color(str(m.get("color", "#b388ff"))), true)
		name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		top.add_child(name)
		top.add_child(UI.label("%d wins · %d games" % [int(m.wins), int(m.games)], 20, UI.MUTED))
		var next = m.get("next")
		var track := ColorRect.new()
		track.color = Color("1a1a3a")
		track.custom_minimum_size = Vector2(860, 14)
		v.add_child(track)
		var fill := ColorRect.new()
		fill.color = Color(str(m.get("color", "#b388ff")))
		var pct := 1.0 if next == null else clampf(float(int(m.xp) - int(m.floor)) / maxf(1.0, float(int(next) - int(m.floor))), 0.0, 1.0)
		fill.size = Vector2(860 * pct, 14)
		track.add_child(fill)
		UI.grow_bar(fill, 0.2)
		var coming := ""
		for rw in m.get("rewards", []):
			if int(rw.level) > int(m.level):
				coming = "Level %d: %s" % [int(rw.level), _mastery_reward(rw.reward)]
				break
		var line := ("%d / %d XP" % [int(m.xp), int(next)] + ("  ·  Next  %s" % coming if coming != "" else "")) if next != null else "Mastered: every reward unlocked"
		v.add_child(UI.label(line, 20, Color.WHITE))


static func _mastery_reward(r: Dictionary) -> String:
	if r.get("title") is String:
		return "the title \"%s\"" % r.title
	if r.get("avatar") is String:
		var c := CardDB.get_card(str(r.avatar).substr(5))
		return "%s's profile picture" % str(c.get("name", "a card"))
	return UI.reward_text(r)


## Each deck's record (games and wins since this was added).
func _decks(view: Control) -> void:
	var col := VBoxContainer.new()
	col.position = Vector2(900, UI.low(250, 92))
	col.custom_minimum_size = Vector2(888, 0)
	col.add_theme_constant_override("separation", 10)
	view.add_child(col)
	var wait := UI.label("Loading…", 22, UI.MUTED)
	col.add_child(wait)
	var r := await Api.request("GET", "/api/deck")
	if not is_instance_valid(col):
		return
	wait.queue_free()
	if not r.ok or not (r.data is Array) or r.data.is_empty():
		col.add_child(UI.label("No decks yet: build one in the Deck Builder.", 22, UI.MUTED))
		return
	for d in r.data:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 16)
		col.add_child(row)
		var n := UI.label(str(d.get("name", "Deck")) + ("  ★" if d.get("is_active", false) else ""), 24, UI.GOLD if d.get("is_active", false) else Color.WHITE, true)
		n.custom_minimum_size = Vector2(420, 0)
		row.add_child(n)
		row.add_child(UI.label(_record(d), 22, Color(0.85, 0.85, 0.95)))


## "12 games · 7 wins · 58%" (or "No games yet").
static func _record(d: Dictionary) -> String:
	var g := int(d.get("games", 0))
	var w := int(d.get("wins", 0))
	return "No games yet" if g == 0 else "%d game%s · %d win%s · %d%%" % [g, "" if g == 1 else "s", w, "" if w == 1 else "s", roundi(100.0 * w / g)]


## Your last matches, each with a replay (routes/replays.js on the server).
## Your showcase, beside the last row of stats: the three cards you picked to show off (backend/economy/showcase.js).
## Friends see it on your profile, and opponents see it under your leader in the match intro. EDIT picks them.
func _showcase(parent: Control) -> void:
	_showcase_row(parent, Game.player.get("showcase", []) if Game.player.get("showcase") is Array else [], "YOUR SHOWCASE", true)


## Where the showcase goes: beside the last row of stats.
static func _showcase_at() -> Vector2:
	return Vector2(1214, UI.low(548, 334))


## A showcase: up to three cards (game ids) under a heading; your own has EDIT, and empty slots to fill.
func _showcase_row(parent: Control, ids: Array, heading: String, mine: bool) -> void:
	var box := Control.new()
	box.name = "Showcase"
	box.position = _showcase_at()
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(box)
	box.add_child(UI.label(heading, 18, UI.GOLD, true))
	var row: Array = []
	for i in 3:
		var c := CardDB.get_card(str(ids[i])) if i < ids.size() else {}
		if not c.is_empty():
			var t := CardTile.make(c, Vector2(100, 141))
			t.position = Vector2(i * 114, 26)
			t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
			t.pressed.connect(func(tt): UI.card_zoom(self, tt.card))
			box.add_child(t)
			row.append(t)
		elif mine:   # an empty slot: click to pick
			var slot := UI.button("+", _pick_showcase.bind(box), Vector2(100, 141), UI.STEEL)
			slot.position = Vector2(i * 114, 26)
			slot.tooltip_text = "Pick a card to show off"
			box.add_child(slot)
	if mine:
		var edit := UI.button("EDIT", _pick_showcase.bind(box), Vector2(110, 44), UI.GOLD)
		edit.position = Vector2(3 * 114, 26)
		box.add_child(edit)
	CardTile.cascade(row, 0.5)


## Pick the showcase: the cards you own, one of each (a search box narrows them); click to pick up to three, in
## order, then SAVE.
func _pick_showcase(old_box: Control) -> void:
	var r := await Api.request("GET", "/api/profile/inventory")
	if not r.ok or not (r.data is Array):
		UI.toast(self, "Your cards couldn't be loaded.", UI.RED)
		return
	var cards: Array = []
	var seen := {}
	for it in r.data:
		var id := str(it.get("art_url", ""))
		var c := CardDB.get_card(id)
		if c.is_empty() or seen.has(id):
			continue
		seen[id] = true
		cards.append(c)
	cards.sort_custom(func(a, b): return int(a.get("rarity", 1)) > int(b.get("rarity", 1)) if int(a.get("rarity", 1)) != int(b.get("rarity", 1)) else str(a.get("name", "")) < str(b.get("name", "")))
	var picked: Array = (Game.player.get("showcase", []) as Array).duplicate() if Game.player.get("showcase") is Array else []
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.8)
	veil.size = UI.frame()
	veil.z_index = 60
	add_child(veil)
	var p := UI.panel(UI.GOLD, Color(0.04, 0.04, 0.1, 0.98))
	p.position = Vector2(210, UI.low(70, 20))
	p.custom_minimum_size = Vector2(1500, 0)
	veil.add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	p.add_child(col)
	col.add_child(UI.panel_title("YOUR SHOWCASE", 40, UI.GOLD, 520.0))
	var sub := UI.label("Pick up to three cards to show off: friends see them on your profile, and opponents see them under your leader as a match begins.", 20, UI.MUTED)
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD
	sub.custom_minimum_size = Vector2(1440, 0)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(sub)
	var search := LineEdit.new()
	search.placeholder_text = "Search your cards"
	search.custom_minimum_size = Vector2(500, 46)
	search.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	col.add_child(search)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1440, UI.low(600, 450))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	col.add_child(scroll)
	var grid := GridContainer.new()
	grid.columns = 11
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	scroll.add_child(grid)
	var tiles := {}
	var mark := func():
		for id in tiles:
			var t: CardTile = tiles[id]
			var n: int = picked.find(id)
			t.selected = n >= 0
			t.badge = str(n + 1) if n >= 0 else ""
			t.refresh()
	for c in cards:
		var t := CardTile.make(c, Vector2(118, 167))
		var id := str(c.get("id", ""))
		t.pressed.connect(func(_tt):
			if picked.has(id):
				picked.erase(id)
			elif picked.size() < 3:
				picked.append(id)
			else:
				UI.toast(self, "Three at most: click one of yours to take it off first.", UI.GOLD)
				return
			Sfx.play("click")
			mark.call())
		t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
		grid.add_child(t)
		tiles[id] = t
	mark.call()
	search.text_changed.connect(func(q: String):
		for id in tiles:
			tiles[id].visible = q.strip_edges() == "" or CardDB.search_hit(tiles[id].card, q))
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 20)
	col.add_child(row)
	row.add_child(UI.button("CANCEL", func(): UI.pop_close(veil, p), Vector2(220, 56)))
	row.add_child(UI.button("SAVE", func():
		var s := await Api.request("PUT", "/api/profile/showcase", {"cards": picked})
		if not s.ok:
			UI.toast(self, str(s.get("error", "That couldn't be saved.")), UI.RED)
			return
		Game.player["showcase"] = s.data.get("showcase", picked) if s.data is Dictionary else picked
		UI.pop_close(veil, p)
		if is_instance_valid(old_box):
			var parent := old_box.get_parent()
			old_box.queue_free()
			_showcase(parent)
		UI.toast(self, "Showcase saved.", UI.GOLD), Vector2(220, 56), UI.GOLD))
	UI.pop_open(p, veil)


## A friend's best cards: the ones they've played most and won most with (card XP), with their records.
func _friend_cards(parent: Control, best: Array) -> void:
	var cards: Array = []
	for b in best:
		var c := CardDB.get_card(str(b.get("id", "")))
		if not c.is_empty():
			cards.append([c, b])
	if cards.is_empty():
		return
	var head := UI.label("THEIR BEST CARDS", 18, UI.GOLD, true)
	head.position = _showcase_at()
	parent.add_child(head)
	var row: Array = []
	for i in cards.size():
		var t := CardTile.make(cards[i][0], Vector2(100, 141))
		t.position = _showcase_at() + Vector2(i * 114, 26)
		t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
		t.tooltip_text = "%d games · %d wins" % [int(cards[i][1].get("plays", 0)), int(cards[i][1].get("wins", 0))]
		parent.add_child(t)
		row.append(t)
	CardTile.cascade(row, 0.5)


## who: a friend's matches (their profile), else your own
func _recent_matches(parent: Control, who := "") -> void:
	var head := UI.label("RECENT MATCHES", 26, UI.GOLD, true)
	head.position = Vector2(900, UI.low(700, 506))
	parent.add_child(head)
	var back := UI.glass(UI.panel(Color(UI.BLUE, 0.35)))
	back.position = Vector2(884, UI.low(738, 542))
	back.size = Vector2(916, UI.low(260, 236))
	parent.add_child(back)
	# The server keeps your last 3: SAVE one to keep it, OPEN to watch a saved one
	var open := UI.button("OPEN SAVED REPLAY", _open_saved, Vector2(250, 40), UI.GOLD)
	open.position = Vector2(1538, UI.low(1004, 790))   # (under the list: the best cards sit beside the heading)
	parent.add_child(open)
	var scroll := ScrollContainer.new()
	scroll.position = Vector2(900, UI.low(744, 548))
	scroll.size = Vector2(888, UI.low(250, 226))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	parent.add_child(scroll)
	var list := VBoxContainer.new()
	list.custom_minimum_size = Vector2(870, 0)
	list.add_theme_constant_override("separation", 8)
	scroll.add_child(list)
	var spin := UI.label("Loading…", 20, UI.MUTED)
	list.add_child(spin)
	var r := await Api.request("GET", "/api/replays" + ("?player=" + who if who != "" else ""))
	if not is_instance_valid(list):
		return
	spin.queue_free()
	if not r.ok or not (r.data is Array):
		list.add_child(UI.label("Replays aren't available right now.", 20, UI.MUTED))
		return
	if r.data.is_empty():
		list.add_child(UI.label("No matches to watch yet." if who != "" else "Play a match and it shows up here, ready to watch again.", 20, UI.MUTED))
		return
	for m in r.data:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 16)
		var won: bool = m.get("result") == "win"
		var res := UI.label({"win": "WIN", "loss": "LOSS"}.get(m.get("result"), "DRAW"), 22, UI.GREEN if won else UI.RED, true)
		res.custom_minimum_size = Vector2(80, 0)
		row.add_child(res)
		var mode: String = {"casual": "Casual", "ranked": "Ranked", "friendly": "Friendly", "cpu": "VS CPU", "cpu_ranked": "Ranked vs CPU", "cpu_challenge": "Weekly Challenge", "cpu_story": "Story Mode"}.get(m.get("mode"), "Match")
		var opp: Dictionary = m.get("opponent", {}) if m.get("opponent") is Dictionary else {}
		var info := UI.label("vs %s  ·  %s  ·  %d turns  ·  %s" % [opp.get("username", "?"), mode, int(m.get("turns", 0)),
			str(m.get("created_at", "")).left(10)], 20, Color(0.85, 0.85, 0.95))
		info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(info)
		var id := str(m.id)
		row.add_child(UI.button("WATCH", func(): _watch(id), Vector2(120, 44), UI.BLUE))
		var label_text := "vs %s %s" % [str(opp.get("username", "")), str(m.get("created_at", "")).left(10)]
		row.add_child(UI.button("SAVE", func(): _save(id, label_text), Vector2(100, 44), UI.GREEN))
		list.add_child(row)
	var note := UI.label("Watched as a spectator sees it: both hands hidden." if who != "" else "The server keeps your last 3 matches. SAVE one to keep it on this computer.", 16, UI.MUTED)
	list.add_child(note)


## Where saved replays go: a folder in the player's Downloads.
static func replay_dir() -> String:
	var dl := OS.get_system_dir(OS.SYSTEM_DIR_DOWNLOADS)
	if dl == "":
		dl = OS.get_user_data_dir()
	return dl.path_join("Alleyway Brawlers Replays")


## Saves a replay as a file (the playback the server built, so it plays without the server).
func _save(id: String, what: String) -> void:
	var spin := UI.spinner(self, Vector2(960, UI.frame().y - 40), "SAVING REPLAY…")
	var r := await Api.request("GET", "/api/replays/" + id)
	spin.queue_free()
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, str(r.get("error", "")) if str(r.get("error", "")) != "" else "That replay couldn't be saved.", UI.RED)
		return
	var dir := replay_dir()
	DirAccess.make_dir_recursive_absolute(dir)
	var name := ("replay %s" % what).validate_filename().replace(" ", "_") + ".json"
	var f := FileAccess.open(dir.path_join(name), FileAccess.WRITE)
	if f == null:
		UI.toast(self, "Couldn't write to %s." % dir, UI.RED)
		return
	f.store_string(JSON.stringify({"format": "alleyway-replay", "version": 1, "game": str(ProjectSettings.get_setting("application/config/version", "")),
		"saved": Time.get_datetime_string_from_system(), "title": what, "replay": r.data}))
	f.close()
	UI.toast(self, "Saved to Downloads/Alleyway Brawlers Replays/%s" % name, UI.GREEN)


## Pick a saved replay file and watch it.
func _open_saved() -> void:
	var fd := FileDialog.new()
	fd.file_mode = FileDialog.FILE_MODE_OPEN_FILE
	fd.access = FileDialog.ACCESS_FILESYSTEM
	fd.use_native_dialog = true
	fd.filters = PackedStringArray(["*.json ; Alleyway Brawlers replays"])
	var dir := replay_dir()
	fd.current_dir = dir if DirAccess.dir_exists_absolute(dir) else OS.get_system_dir(OS.SYSTEM_DIR_DOWNLOADS)
	fd.file_selected.connect(func(path: String):
		var f := FileAccess.open(path, FileAccess.READ)
		var doc = JSON.parse_string(f.get_as_text()) if f else null
		if not (doc is Dictionary) or doc.get("format") != "alleyway-replay" or not (doc.get("replay") is Dictionary):
			UI.toast(self, "That file isn't an Alleyway Brawlers replay.", UI.RED)
			return
		_play(doc.replay))
	add_child(fd)
	fd.popup_centered(Vector2i(1000, 640))


func _watch(id: String) -> void:
	var spin := UI.spinner(self, Vector2(960, UI.frame().y - 40), "LOADING REPLAY…")
	var r := await Api.request("GET", "/api/replays/" + id)
	spin.queue_free()
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, str(r.get("error", "")) if str(r.get("error", "")) != "" else "That replay couldn't be loaded.", UI.RED)
		return
	_play(r.data)


func _play(raw: Dictionary) -> void:
	var data: Dictionary = Net.normalize(raw)   # same number handling as live match messages
	if not (data.get("start") is Dictionary):
		UI.toast(self, "That replay couldn't be loaded.", UI.RED)
		return
	Game.duel_setup = {"online": true, "start": data.start, "replay": data}
	Game.go("duel")

