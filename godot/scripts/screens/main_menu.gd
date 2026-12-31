extends Screen
## Main menu: player bar (avatar, name, level, title, XP, currencies, settings/mail/social/shop
## icons), quests on the left, Fight / Deck Editor / Card Library in the middle, and
## Shop / Profile / Social on the right.

const BAR_SCALE := 0.8   # main_menu_bar.png is 2400 wide; drawn at 1920

var _contraband: Label
var _karat: Label
var _quest_box: Control
var _quests_shown := {}        # quest id → true: already on the board (it doesn't slide in again)
var _first_known := false      # the server has answered GET /api/quests (or can't)
var _shop_sign: Control
var _pack_tag: PanelContainer  # "2 FREE PACKS" on the shop's sign
const Puzzle := preload("res://scripts/duel/puzzle.gd")
const WhatsNew := preload("res://scripts/ui/whats_new.gd")
const EventPage := preload("res://scripts/ui/event_page.gd")
var _events: Array = []         # what's on (ui/event_page.gd), as the server has it
var _events_known := false
var _event_tag: PanelContainer  # its tag on FIGHT's sign
var _fight_sign: Control


func _low() -> bool:
	return true


func _ready() -> void:
	UI.background(self, "menu_background.jpg", 0.24)
	UI.prefetch("arena_rooftop.jpg")   # (PLAY's screen, fight_mode.gd: its backdrop loads in the background)
	Game.load_looks()   # (which of the player's cards move, and the covers they wear: packs, the library, the deck builder)
	Game.play_menu_music()
	var asking := Control.new()   # (an answer that takes its time: the empty alley says what it's waiting for)
	add_child(asking)
	UI.later(asking, 0.8, func(): UI.spinner(asking, Vector2(960, UI.low(760, 640)), "CONNECTING…"))
	var login: String = await Game.check_login()
	asking.queue_free()
	match login:
		"ended":
			Game.login_ended()
			return
		"away":   # (the menu as it was known last; the player is still signed in)
			if Game.player.is_empty():
				Game.go("boot")
				return
			_until_back()
	_build_bar(Game.player)
	_version_label()
	_build_center()
	_build_right()
	_build_quests()
	_intro()
	if not Game.offline:
		preload("res://scripts/near/near_decks.gd").remember()   # (this device keeps their decks, for playing nearby with no internet)
		Net.rejoin()   # a match still running (the game closed mid-match) opens again
	var returning: bool = Game.settings.tutorial_offered
	if await _offer_tutorial():   # (before the daily reward: a new player's first question is how to play)
		return
	if not Game.offline:
		await _daily()
		if not is_inside_tree():
			return
		await load("res://scripts/ui/seasons.gd").claim_waiting(self)   # (a finished season's reward)
		if not is_inside_tree():
			return
		_ghost_news()
	if not _patch_notes(returning) and returning:   # (one big page a visit)
		_event_news()


## The server couldn't be reached as this menu opened: it's looked for every few seconds, and then the menu opens again, up to date.
func _until_back() -> void:
	UI.toast(self, "Can't reach the server right now. Trying again…", UI.GOLD)
	while true:
		await get_tree().create_timer(4.0).timeout
		if not is_inside_tree():
			return
		var now: String = await Game.check_login()
		if not is_inside_tree():
			return
		if now == "ended":
			Game.login_ended()
			return
		if now == "ok" and UI.dialog_open(self) == null and not get_children().any(func(c): return c is SettingsPanel):
			Game.go("main_menu")
			return


## What your ghost got up to while you were away (backend/economy/ghosts.js): said once, in the corner.
func _ghost_news() -> void:
	var g = Game.player.get("ghost")
	var news: Dictionary = g.get("news", {}) if g is Dictionary and g.get("news") is Dictionary else {}
	var won := int(news.get("wins", 0))
	var lost := int(news.get("losses", 0))
	if won + lost == 0:
		return
	g.news = {"wins": 0, "losses": 0}
	Api.request("POST", "/api/profile/ghost/told", {"wins": won, "losses": lost})
	var look := preload("res://scripts/ui/ghost_look.gd")
	var p := UI.panel(look.TINT, Color(0.02, 0.06, 0.09, 0.97))
	p.custom_minimum_size = Vector2(460, 0)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(row)
	var pic := UI.icon("ghost", 72)
	if pic:
		row.add_child(pic)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 2)
	col.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(col)
	col.add_child(UI.label("WHILE YOU WERE AWAY", 18, look.TINT, true))
	var what := "Your ghost won all %d of its fights" % won if lost == 0 and won > 1 else "Your ghost fought and won" if lost == 0 else "Your ghost fought and lost" if won == 0 and lost == 1 \
		else "Your ghost lost all %d of its fights" % lost if won == 0 else "Your ghost won %d of %d fights" % [won, won + lost]
	col.add_child(UI.label(what, 24, Color.WHITE, true))
	Net.corner_toast(p, "ghost", func():
		Game.start_now = "decks"   # (profile.gd: straight to its DECKS)
		Game.go("profile"), 8.0)


## First visit: the guided first duel, suggested once. True if they went to play it (or this screen's gone).
func _offer_tutorial() -> bool:
	if Game.settings.tutorial_done or Game.settings.tutorial_offered:
		return false
	for i in 30:   # (what the server says first: they may have played it on another device)
		if _first_known or Game.offline:
			break
		await get_tree().create_timer(0.1).timeout
		if not is_inside_tree():
			return true
	Game.set_setting("tutorial_offered", true)
	if Game.first_steps.any(func(q): return q.id == "first_tutorial" and q.claimed):
		Game.set_setting("tutorial_done", true)
		return false
	await get_tree().create_timer(0.6).timeout
	if not is_inside_tree():
		return true
	var gone := [false]
	var dlg := UI.dialog(self, "NEW TO THE ALLEY?", "Six short lessons, about five minutes, all of it hands-on: your first character, brawling, tricks, ambushes and your leader."
		+ ("\n\nFinish it and a free pack is yours." if Game.tutorial_pack() else ""),
		[["PLAY THE TUTORIAL", func():
			gone[0] = true
			Game.start_tutorial(), UI.GREEN], ["NOT NOW", func(): pass]])
	await dlg.tree_exited
	return gone[0] or not is_inside_tree()


## Today's daily reward (GET /api/daily), if it hasn't been taken: shown, and waited on until closed.
func _daily() -> void:
	var r := await Api.request("GET", "/api/daily")
	if not r.ok or not (r.data is Dictionary) or r.data.get("claimed", true) or not is_inside_tree():
		return
	await get_tree().create_timer(0.5).timeout
	var popup := _daily_popup(r.data)
	await popup.tree_exited


## The seven-day track: past days ticked off, today's glowing, the rest to come; CLAIM pays today's.
func _daily_popup(s: Dictionary) -> Control:
	var day := int(s.get("day", 1))
	var rewards: Array = s.get("rewards", [])
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.62)
	veil.size = UI.frame()
	veil.z_index = 40
	add_child(veil)
	var panel := UI.glass(UI.panel(UI.STEEL, Color(0.05, 0.05, 0.1, 0.9)), Color(0.04, 0.03, 0.08, 0.7))
	panel.position = Vector2(300, UI.low(250, 150))
	panel.custom_minimum_size = Vector2(1320, 0)
	veil.add_child(panel)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	panel.add_child(col)
	var title := UI.panel_title("DAILY REWARD", 52, UI.GOLD, 560.0)
	col.add_child(title)
	var sub := UI.label("Day %d of 7  ·  come back every day: day 7 brings a free pack. Miss a day and it starts over." % day, 21, UI.MUTED)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(sub)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 14)
	col.add_child(row)
	var tiles: Array = []
	for i in rewards.size():
		var t := _daily_tile(i + 1, rewards[i], day)
		row.add_child(t)
		tiles.append(t)
	UI.stagger(tiles, 0.15, 0.06)
	var claim := UI.button("CLAIM DAY %d" % day, func(): pass, Vector2(360, 66), UI.GREEN)
	var bc := CenterContainer.new()
	bc.add_child(claim)
	col.add_child(bc)
	claim.pressed.connect(func():
		claim.disabled = true
		claim.text = "…"
		var r := await Api.request("POST", "/api/daily/claim")
		if not is_instance_valid(veil):
			return
		if not r.ok:
			UI.toast(self, r.error, UI.RED)
			UI.pop_close(veil, panel)
			return
		await _daily_paid(r.data, tiles[day - 1] if day <= tiles.size() else null)
		if not is_instance_valid(veil):
			return
		await get_tree().create_timer(0.9).timeout
		UI.pop_close(veil, panel))
	UI.pop_open(panel, veil)   # (the same open and close as every panel)
	Sfx.play("promote", 1.3, -8.0)
	return veil


## One day's tile: DAY n, what it pays, ticked off (before today), glowing (today) or dim (to come).
func _daily_tile(n: int, reward: Dictionary, today: int) -> PanelContainer:
	var past := n < today
	var now := n == today
	var col := UI.GOLD if now else Color(0.5, 0.85, 0.5) if past else Color(1, 1, 1, 0.25)
	var tile := UI.panel(col, Color(0.12, 0.09, 0.02, 0.85) if now else Color(0.03, 0.03, 0.08, 0.75))
	tile.custom_minimum_size = Vector2(160, 250)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 8)
	tile.add_child(v)
	var head := UI.label("DAY %d" % n, 24, col if not past else UI.MUTED, true)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(head)
	var icon := CenterContainer.new()
	icon.custom_minimum_size = Vector2(0, 110)
	v.add_child(icon)
	var words: Array = []
	if int(reward.get("free_packs", 0)) > 0:
		var art := UI.tex("%s_booster.png" % str(Game.player.get("chosen_clan", "")))
		if art:
			icon.add_child(UI.texture_rect(art, Vector2(80, 108)))
		words.append("FREE PACK")
	elif int(reward.get("dust", 0)) > 0:
		icon.add_child(UI.icon("dust", 112))
	else:
		icon.add_child(UI.icon("karats" if int(reward.get("karat", 0)) >= 100 else "karat", 112 if int(reward.get("karat", 0)) >= 100 else 92))
	if int(reward.get("karat", 0)) > 0:
		words.push_front("%d KARAT" % int(reward.karat))
	if int(reward.get("dust", 0)) > 0:
		words.push_front("%d DUST" % int(reward.dust))
	var amt := UI.label("\n".join(words), 18, Color.WHITE if not past else UI.MUTED, true)
	amt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(amt)
	if past:
		tile.modulate = Color(0.75, 0.75, 0.8)
		var tick := UI.label("✓", 28, Color(0.5, 0.95, 0.5), true)
		tick.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(tick)
	elif now:
		tile.pivot_offset = tile.custom_minimum_size / 2
		var pulse := tile.create_tween().set_loops()
		pulse.tween_property(tile, "scale", Vector2.ONE * 1.06, 0.7).set_trans(Tween.TRANS_SINE)
		pulse.tween_property(tile, "scale", Vector2.ONE, 0.7).set_trans(Tween.TRANS_SINE)
		tile.set_meta("pulse", pulse)
	else:
		tile.modulate = Color(0.6, 0.6, 0.68)
	return tile


## Today's reward paid: the tile stamps, coins fly to the Karat count, the menu's numbers catch up.
func _daily_paid(d: Dictionary, tile) -> void:
	var reward: Dictionary = d.get("reward", {})
	var k0 := int(Game.player.get("karat", 0))
	Game.player.karat = int(d.get("karat", k0))
	Game.player.dust = int(d.get("dust", Game.player.get("dust", 0)))
	Game.player.free_packs = int(d.get("free_packs", Game.player.get("free_packs", 0)))
	Sfx.play("level_up", 1.1, -4.0)
	var from := UI.frame() / 2
	if tile is Control and is_instance_valid(tile):
		var tc: Control = tile
		from = tc.get_global_rect().get_center()
		if tc.has_meta("pulse"):   # (it stops breathing: it's taken)
			(tc.get_meta("pulse") as Tween).kill()
		var stamp := tc.create_tween()
		stamp.tween_property(tc, "scale", Vector2.ONE * 1.18, 0.1)
		stamp.tween_property(tc, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
		var tick := UI.label("✓", 90, Color(0.5, 1.0, 0.5), true)
		tick.size = tc.size
		tick.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		tick.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		tick.pivot_offset = tick.size / 2
		tick.scale = Vector2.ONE * 2.2
		tc.add_child(tick)
		tick.create_tween().tween_property(tick, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if int(reward.get("karat", 0)) > 0 and _karat:
		_coins(from, _karat.get_global_rect().get_center(), UI.GOLD)
		await get_tree().create_timer(0.5).timeout
		Sfx.play("karat", 1.0, -2.0)
		UI.count_up(_karat, k0, int(Game.player.karat), 0.7, "%d", "click")
	var gained := []
	if int(reward.get("dust", 0)) > 0:
		gained.append("+%d DUST" % int(reward.dust))
	if int(reward.get("free_packs", 0)) > 0:
		gained.append("+1 FREE PACK")
	if not gained.is_empty():
		UI.toast(self, "  ·  ".join(gained), UI.PURPLE)


## "What's new" once per version (data/patch_notes.json): every version since the one the
## player last saw. New players just start from the current one.
func _patch_notes(returning: bool) -> bool:
	var mine := str(ProjectSettings.get_setting("application/config/version", ""))
	var seen := str(Game.settings.get("last_seen_version", ""))
	if mine == "" or seen == mine:
		return false
	Game.set_setting("last_seen_version", mine)
	if returning:
		_show_patch_notes(seen, mine)
	return returning


## The notes for every version after `seen` up to `mine` ("" seen: just `mine`): ui/whats_new.gd.
func _show_patch_notes(seen: String, mine: String) -> void:
	var versions: Array = WhatsNew.since(seen, mine)
	if versions.is_empty():
		return
	await get_tree().create_timer(0.7).timeout
	WhatsNew.open(self, versions)


# ── What's on: a time of the year, the season (ui/event_page.gd) ─────────────

## Asked for as the menu opens: a new player's first look at it is where their count starts.
func _load_events() -> void:
	_events = await EventPage.fetch()
	_events_known = true
	if is_inside_tree():
		_tag_events()


## An event they haven't been shown opens by itself, once.
func _event_news() -> void:
	for i in 30:
		if _events_known:
			break
		await get_tree().create_timer(0.1).timeout
		if not is_inside_tree():
			return
	var seen: Array = Game.settings.get("events_seen", [])
	var fresh: Array = _events.filter(func(e): return not str(e.get("key", "")) in seen)
	if fresh.is_empty() or int(Game.player.get("level", 1)) < 2:
		return
	await get_tree().create_timer(0.7).timeout
	if not is_inside_tree() or UI.dialog_open(self):
		return
	_open_events(_events.find(fresh[0]))


func _open_events(which := 0) -> void:
	if _events.is_empty():
		return
	var seen: Array = Game.settings.get("events_seen", []).duplicate()
	for e in _events:   # (the others are a tab away)
		if not str(e.get("key", "")) in seen:
			seen.append(str(e.get("key", "")))
	Game.set_setting("events_seen", seen.slice(-12))
	EventPage.open(self, _events, which, func(list: Array):
		_events = list
		_contraband.text = str(int(Game.player.get("contraband", 0)))
		_karat.text = str(int(Game.player.get("karat", 0)))
		_free_tag()
		_tag_events())


## Its name on FIGHT's sign, left of the day's puzzle, and how much is waiting in it.
func _tag_events() -> void:
	if _event_tag and is_instance_valid(_event_tag):
		_event_tag.queue_free()
		_event_tag = null
	if _events.is_empty() or _fight_sign == null or int(Game.player.get("level", 1)) < 2:
		return
	var first: Dictionary = _events[0]
	var look: Dictionary = EventPage.about(first)
	var col := Color(str(look.get("color", "#7fb8ff")))
	var tag := PanelContainer.new()
	tag.add_theme_stylebox_override("panel", UI.box(Color(0.03, 0.04, 0.09).lerp(col, 0.34), Color.WHITE, 2, 14))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var pic := UI.icon(str(look.get("gift", "star")), 31)
	if pic:
		row.add_child(pic)
	row.add_child(UI.label(EventPage.title(first).get_slice(": ", EventPage.title(first).count(": ")), 20, Color.WHITE, true))
	var waiting := 0
	for e in _events:
		waiting += int(e.get("waiting", 0))
	if waiting > 0:
		var dot := PanelContainer.new()
		var round_ := UI.box(UI.RED, Color.WHITE, 2, 13)
		round_.content_margin_left = 9
		round_.content_margin_right = 9
		round_.content_margin_top = 0
		round_.content_margin_bottom = 0
		dot.add_theme_stylebox_override("panel", round_)
		dot.add_child(UI.label(str(waiting), 18, Color.WHITE, true))
		dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(dot)
	tag.add_child(row)
	tag.tooltip_text = "What's on: %s" % "  ·  ".join(_events.map(func(e): return EventPage.title(e)))
	add_child(tag)
	tag.position = _fight_sign.position + Vector2(252.0 - tag.get_combined_minimum_size().x, 14)   # (measured once it has the screen's own text sizes)
	var b := Button.new()   # (the whole of it; a gamepad finds it too)
	b.flat = true
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.16), Color.WHITE, 2, 14))
	b.pressed.connect(func():
		Sfx.play("click")
		_open_events())
	tag.add_child(b)
	_event_tag = tag


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		SettingsPanel.open(self)


## Position on the bar artwork (in its 2400-wide pixels) → screen.
static func _bar(x: float, y: float) -> Vector2:
	return Vector2(x, y) * BAR_SCALE


## The game's version, small in the bottom-left corner: the signs and messages have the other (what to quote when something goes
## wrong). Clicked, it shows what the last few versions brought.
func _version_label() -> void:
	var b := Button.new()
	b.flat = true
	b.text = "v%s  ·  WHAT'S NEW" % str(ProjectSettings.get_setting("application/config/version", ""))
	b.add_theme_font_size_override("font_size", 18)
	b.add_theme_color_override("font_color", Color(1, 1, 1, 0.5))
	b.add_theme_color_override("font_hover_color", UI.GOLD)
	for state in ["normal", "hover", "pressed", "focus"]:
		b.add_theme_stylebox_override(state, StyleBoxEmpty.new())
	b.position = Vector2(20 if UI.cut() < 60.0 else 610, UI.frame().y - 42)   # (a phone's menu is lower: beside DAILY QUESTS, not under it)
	b.size = Vector2(190, 34)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.pressed.connect(func():
		Sfx.play("click")
		WhatsNew.open(self, WhatsNew.latest()))
	add_child(b)


func _build_bar(p: Dictionary) -> void:
	var bar := UI.texture_rect(UI.tex("main_menu_bar.png"), Vector2(1920, 208))
	add_child(bar)
	# (inside the neon frame in the bar artwork, its glow showing evenly all round)
	var av := UI.texture_rect(UI.avatar(p.get("avatar_url")), Vector2(120, 120), true)
	UI.season_border(av, p.get("border_tier"), 120.0)
	av.position = _bar(182, 134) - Vector2(60, 60)
	av.mouse_filter = Control.MOUSE_FILTER_STOP
	av.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			Game.go("profile"))
	av.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	add_child(av)
	_text(str(p.get("username", "")).to_upper(), _bar(540, 92), 30, Color.WHITE)
	# (the badge shows the level number itself)
	var lv_icon := UI.texture_rect(UI.level_icon(int(p.get("level", 1))), Vector2(58, 58))
	lv_icon.position = _bar(1192, 90) - Vector2(29, 29)
	lv_icon.tooltip_text = "Level %d" % int(p.get("level", 1))
	lv_icon.mouse_filter = Control.MOUSE_FILTER_PASS
	add_child(lv_icon)
	_text(UI.shown_title(p), _bar(420, 170), 24, UI.RED)
	var xp := UI.xp_progress(p)
	_text("%d / %d" % [xp.current, xp.needed], _bar(1090, 158), 18, UI.BLUE)
	var track := ColorRect.new()
	track.color = Color("1a1a3a")
	track.position = _bar(990, 183)
	track.size = Vector2(260 * BAR_SCALE, 7)
	add_child(track)
	var fill := ColorRect.new()
	fill.color = UI.BLUE
	fill.size = Vector2(0, 7)
	track.add_child(fill)
	_fill_xp(p, track, fill)
	_contraband = _text("0", _bar(1960, 100), 26, UI.PURPLE)
	_karat = _text("0", _bar(2110, 104), 26, UI.GOLD)
	# (currencies count up as the menu opens: from a bit below, so it's quick)
	var c := int(p.get("contraband", 0))
	var k := int(p.get("karat", 0))
	UI.count_up(_contraband, int(c * 0.6), c, 0.8)
	UI.count_up(_karat, int(k * 0.6), k, 0.8)
	_hotspot(_bar(1392, 124), func(): SettingsPanel.open(self))
	var mail := _hotspot(_bar(1524, 126), func(): Game.go("mailbox"))
	var friends := _hotspot(_bar(1656, 126), func(): Game.go("social"))
	_hotspot(_bar(1858, 126), func(): Game.go("contraband"))   # the briefcase and the Contraband count: the CB store
	_hotspot(_bar(1975, 112), func(): Game.go("contraband"))
	if not Game.offline:
		_mail_badge(mail)
		_crew_badge(friends)


## The XP bar fills from where it last stood: from empty the first time, else from the XP before this
## visit, with "+N XP" over it (and a flash through a new level).
func _fill_xp(p: Dictionary, track: ColorRect, fill: ColorRect) -> void:
	var total := int(p.get("xp", 0))
	var xp := UI.xp_progress(p)
	var seen := Game.xp_seen
	Game.xp_seen = total
	var gained := total - seen if seen >= 0 else 0
	var tw := fill.create_tween()
	tw.tween_interval(0.3)
	if gained <= 0:
		tw.tween_property(fill, "size:x", track.size.x * xp.pct, 0.9).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		return
	var before := UI.xp_progress({"level": int(p.get("level", 1)), "xp": seen})
	var levelled: bool = xp.current < gained   # (the bar wrapped round: this visit crossed a level)
	fill.size.x = 0.0 if levelled else track.size.x * before.pct
	var pop := UI.label("+%d XP" % gained, 22, UI.BLUE, true)
	pop.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	pop.add_theme_constant_override("outline_size", 6)
	pop.position = track.position + Vector2(track.size.x - 90, -40)
	pop.modulate.a = 0.0
	add_child(pop)
	var pt := pop.create_tween()
	pt.tween_interval(0.45)
	pt.tween_property(pop, "modulate:a", 1.0, 0.15)
	pt.parallel().tween_property(pop, "position:y", pop.position.y - 14, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	pt.tween_interval(1.2)
	pt.tween_property(pop, "modulate:a", 0.0, 0.4)
	pt.tween_callback(pop.queue_free)
	if levelled:
		var glow := ColorRect.new()
		glow.color = Color(1, 1, 1, 0)
		glow.size = track.size
		glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
		track.add_child(glow)
		tw.tween_callback(func(): Sfx.play("level_up", 1.0, -6.0))
		tw.tween_property(glow, "color:a", 0.9, 0.12)
		tw.tween_property(glow, "color:a", 0.0, 0.5)
	tw.tween_property(fill, "size:x", track.size.x * xp.pct, 1.1).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_callback(func(): Sfx.play("karat", 1.4, -12.0))


func _text(t: String, at: Vector2, font_size: int, color: Color) -> Label:
	var l := UI.label(t, font_size, color, true)
	l.position = at - Vector2(0, font_size * 0.7)
	add_child(l)
	return l


## An invisible click zone over an icon drawn on the bar artwork.
func _hotspot(center: Vector2, cb: Callable) -> Control:
	var b := Button.new()
	b.flat = true
	b.position = center - Vector2(42, 42)
	b.size = Vector2(84, 84)
	b.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
	b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.08), Color(1, 1, 1, 0.25), 2, 12))
	b.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.15), UI.HOVER, 2, 12))
	b.pressed.connect(func():
		Sfx.play("click")
		cb.call())
	add_child(b)
	return b


func _mail_badge(anchor: Control) -> void:
	var r := await Api.request("GET", "/api/mail")
	if not r.ok or int(r.data.get("unread", 0)) <= 0 or not is_instance_valid(anchor):
		return
	_dot(anchor, str(int(r.data.unread)), UI.RED)


## Attacks still to make in the week's crew battle, or its pay waiting (backend/economy/crewBattles.js), on the friends' sign.
func _crew_badge(anchor: Control) -> void:
	if not (Game.player.get("crew") is Dictionary):
		return
	var r := await Api.request("GET", "/api/crews")
	if not r.ok or not (r.data is Dictionary) or not (r.data.get("battle") is Dictionary) or not is_instance_valid(anchor):
		return
	var b: Dictionary = r.data.battle
	if int(b.get("reward", 0)) > 0:
		_dot(anchor, "!", UI.GREEN)
	elif int(b.get("left", 0)) > 0:
		_dot(anchor, str(int(b.left)), UI.RED)


func _dot(anchor: Control, words: String, col: Color) -> void:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UI.box(col, Color.WHITE, 2, 14))
	p.add_child(UI.label(words, 18, Color.WHITE, true))
	p.position = anchor.position + Vector2(56, -4)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(p)


func _build_center() -> void:
	var fight := UI.image_button("fight_menu.png", Vector2(560, 306), func(): Game.go("fight_mode"), "FIGHT")
	fight.position = Vector2(760, UI.low(236, 170))   # (lower: closer together, the pictures have room round their signs)
	add_child(fight)
	_fight_sign = fight
	_puzzle_tag(fight)
	_load_events()
	var deck := UI.image_button("deck_editor.png", Vector2(560, 306), func(): Game.go("deck_builder"), "DECK EDITOR")
	deck.position = Vector2(760, UI.low(560, 404))
	add_child(deck)
	# A wide neon sign under DECK EDITOR once assets/achievements_menu.png exists, a button until then
	var go_ach := func(): Game.go("achievements")
	if UI.tex("achievements_menu.png"):
		var sign := UI.image_button("achievements_menu.png", Vector2(560, 170), go_ach, "ACHIEVEMENTS")
		sign.position = Vector2(760, UI.low(878, 686))
		sign.disabled = Game.offline
		add_child(sign)
	else:
		var ach := UI.button("ACHIEVEMENTS", go_ach, Vector2(272, 68), UI.GOLD)
		ach.position = Vector2(904, 895)
		ach.disabled = Game.offline
		add_child(ach)


## Today's puzzle still to be solved (duel/puzzle.gd): a tag on FIGHT's sign, straight to it.
func _puzzle_tag(sign: Control) -> void:
	if Game.offline or int(Game.player.get("level", 1)) < 2:   # (a brand-new player has enough to look at)
		return
	var s: Dictionary = await Puzzle.fetch()
	if s.is_empty() or s.has("error") or s.get("solved", false) or not is_inside_tree():
		return
	var tag := PanelContainer.new()
	var plain := UI.box(Color(0.30, 0.16, 0.55), Color.WHITE, 2, 14)
	tag.add_theme_stylebox_override("panel", plain)
	tag.add_child(UI.sign_line("🧩 DAILY PUZZLE  ·  %d KARAT" % int(s.get("reward", {}).get("karat", 0)), 20, Color.WHITE))
	tag.position = sign.position + Vector2(262, 14)
	tag.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	tag.tooltip_text = "One board, one turn to win it"
	add_child(tag)
	var b := Button.new()   # (the whole of it; a gamepad finds it too)
	b.flat = true
	b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.16), Color.WHITE, 2, 14))
	b.pressed.connect(func():
		Sfx.play("click")
		Puzzle.open(s))
	tag.add_child(b)
	tag.pivot_offset = tag.get_combined_minimum_size() / 2.0
	tag.scale = Vector2.ONE * 0.6
	tag.modulate.a = 0.0
	var t := tag.create_tween().set_parallel()
	t.tween_property(tag, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(tag, "modulate:a", 1.0, 0.2)


func _build_right() -> void:
	# The turf map (screens/territory.gd) as a fourth neon sign once assets/turf_map_menu.png exists
	# (the four packed closer: the signs' frames fill only the middle of their pictures), a button until then
	var items := [["shop_menu.png", "SHOP", "shop"], ["auction_house_menu.png", "AUCTION HOUSE", "auction_house"], ["library_menu.png", "CARD LIBRARY", "card_library"]]   # Social is the chat bubble on the bar, Profile the avatar (library_menu: patches skip names starting with c)
	var sign := UI.tex("turf_map_menu.png") != null
	if sign:
		items.append(["turf_map_menu.png", "TURF MAP", "territory"])
	else:
		var map := UI.button("🗺  TURF MAP", func(): Game.go("territory"), Vector2(380, 72), UI.RED)
		map.position = Vector2(1490, 966)
		map.disabled = Game.offline
		add_child(map)
	var top := UI.low(222, 153) if sign else 236.0
	var step := UI.low(200, 178) if sign else 244.0
	for i in items.size():
		var it: Array = items[i]
		var b := UI.image_button(it[0], Vector2(420, 229), func(): Game.go(it[2]), it[1])
		b.position = Vector2(1470, top + i * step)
		if it[2] in ["territory", "auction_house"]:
			b.disabled = Game.offline
		add_child(b)
		if it[2] == "shop":
			_shop_sign = b
			_free_tag()


## Free packs waiting (levels, the tutorial, quests): a tag on the shop's sign.
func _free_tag() -> void:
	if _pack_tag and is_instance_valid(_pack_tag):
		_pack_tag.queue_free()
	var free := int(Game.player.get("free_packs", 0))
	if free <= 0 or Game.offline or _shop_sign == null:
		return
	_pack_tag = PanelContainer.new()
	_pack_tag.add_theme_stylebox_override("panel", UI.box(UI.GREEN, Color.WHITE, 2, 14))
	_pack_tag.add_child(UI.sign_line("🎁 %d FREE PACK%s" % [free, "" if free == 1 else "S"], 20, Color.WHITE))
	_pack_tag.position = _shop_sign.position + Vector2(250, 6)
	_pack_tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_pack_tag)
	var pulse := _pack_tag.create_tween().set_loops()
	pulse.tween_property(_pack_tag, "modulate:a", 0.6, 0.6)
	pulse.tween_property(_pack_tag, "modulate:a", 1.0, 0.6)


# ── Quests ───────────────────────────────────────────────────────────────────
# quests.png is 2400×1309 with wide empty margins: only its frame region is drawn.

const QUEST_REGION := Rect2(660, 36, 1068, 1212)
const QUEST_SCALE := 0.62
const QUEST_X := 93.0   # the rows, inside its tubes
const QUEST_W := 482.0


func _build_quests() -> void:
	var at := AtlasTexture.new()
	at.atlas = UI.tex("quests.png")
	var k := at.atlas.get_width() / 2400.0 if at.atlas else 1.0   # (a build with the picture made smaller)
	at.region = Rect2(QUEST_REGION.position * k, QUEST_REGION.size * k)
	var frame := UI.texture_rect(at if at.atlas else null, QUEST_REGION.size * QUEST_SCALE)
	frame.position = Vector2(40, UI.low(236, 204))
	frame.scale = Vector2.ONE * UI.low(1.0, 0.86)
	add_child(frame)
	_quest_box = Control.new()
	_quest_box.position = frame.position
	_quest_box.scale = frame.scale
	add_child(_quest_box)
	if Game.offline:
		_offline_board()
		return
	_load_quests()


## Playing offline: the board says what that means, and is the way back.
func _offline_board() -> void:
	_board_words("YOU'RE OFFLINE", "Fight the CPU, or friends nearby: FIGHT, then NEARBY. Nothing you win is saved.", 168, UI.PURPLE)
	_board_words("", "Your quests, cards and rewards are there when you're online.", 406, UI.GOLD)
	var b := UI.button("GO ONLINE", Game.go_online, Vector2(280, 60), UI.GREEN)
	b.position = Vector2(QUEST_X + (QUEST_W - 280) / 2.0, 508)
	_quest_box.add_child(b)


func _board_words(heading: String, text: String, y: float, color: Color) -> void:
	var p := PanelContainer.new()   # (dark behind the words: the alley's own signs are there)
	p.add_theme_stylebox_override("panel", UI.box(Color(0.02, 0.02, 0.07, 0.72), Color(color, 0.35), 1, 8))
	p.position = Vector2(QUEST_X, y)
	p.custom_minimum_size = Vector2(QUEST_W, 0)
	_quest_box.add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	p.add_child(col)
	if heading != "":
		var h := UI.label(heading, 32, color, true)
		h.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		col.add_child(h)
	var t := UI.label(text, 22, Color(0.9, 0.9, 1.0))
	t.autowrap_mode = TextServer.AUTOWRAP_WORD
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.custom_minimum_size = Vector2(QUEST_W - 40, 0)
	col.add_child(t)


## The board: a new player's first steps (backend/economy/first_steps.js) on top until they're all claimed, then
## the main goals; the day's quests below. Asked for again after a claim: the next one slides in.
func _load_quests() -> void:
	var r := await Api.request("GET", "/api/quests")
	_first_known = true
	if not is_inside_tree():
		return
	if not r.ok:
		if _quests_shown.is_empty():   # (else what's on the board stays there)
			for c in _quest_box.get_children():
				c.queue_free()
			_board_words("", "Your quests couldn't be loaded.", 200, UI.RED)
			var b := UI.button("TRY AGAIN", _load_quests, Vector2(240, 52), UI.GREEN)
			b.position = Vector2(QUEST_X + (QUEST_W - 240) / 2.0, 270)
			_quest_box.add_child(b)
		return
	Game.first_steps = r.data.get("first", []) if r.data.get("first") is Array else []
	for c in _quest_box.get_children():
		c.queue_free()
	var top: Array = Game.first_steps.filter(func(q): return not q.claimed)
	var steps := not top.is_empty()
	if steps:
		_steps_plaque(Game.first_steps.size() - top.size(), Game.first_steps.size())
	else:
		top = r.data.get("main", []).filter(func(q): return not q.claimed)
		top.sort_custom(func(a, b): return float(a.progress) / a.target > float(b.progress) / b.target)
	var n := 0
	for i in mini(3, top.size()):
		_quest_row(top[i], Vector2(QUEST_X, 164 + i * 62), n, steps and i == 0)
		n += 1
	var daily: Array = r.data.get("daily", [])
	for i in mini(4, daily.size()):
		_quest_row(daily[i], Vector2(QUEST_X, 409 + i * 53), n)
		n += 1


## "FIRST STEPS  2 / 5", over the frame's top tube.
func _steps_plaque(done: int, total: int) -> void:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UI.box(Color(0.03, 0.05, 0.1, 0.96), UI.GOLD, 2, 8))
	p.add_child(UI.label("  FIRST STEPS  ·  %d / %d  " % [done, total], 18, UI.GOLD, true))
	p.position = Vector2(QUEST_X + (QUEST_W - p.get_combined_minimum_size().x) / 2.0, 126)
	_quest_box.add_child(p)


## A quest: it slides in the first time it's shown (n: its place in the list), its bar fills; one ready to claim
## pulses. A first step has what it pays and GO, which leads there (lead: the next one to do, which glows).
func _quest_row(q: Dictionary, at: Vector2, n := 0, lead := false) -> void:
	var w := QUEST_W
	var done: bool = int(q.progress) >= int(q.target)
	var claimed: bool = q.get("claimed", false)
	var new: bool = not _quests_shown.has(q.id)
	_quests_shown[q.id] = true
	var row := Control.new()
	row.position = at
	_quest_box.add_child(row)
	if new:
		row.position = at - Vector2(40, 0)
		row.modulate.a = 0.0
		var slide := row.create_tween().set_parallel()
		slide.tween_property(row, "position", at, 0.35).set_delay(0.2 + n * 0.07).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		slide.tween_property(row, "modulate:a", 1.0, 0.25).set_delay(0.2 + n * 0.07)
	var bg := ColorRect.new()
	bg.color = Color(0, 0, 0, 0.62)
	bg.size = Vector2(w, 50)
	row.add_child(bg)
	var name := UI.label(str(q.label), 20, Color(0.45, 0.45, 0.5) if claimed else UI.GREEN if done else Color.WHITE, true)
	name.position = Vector2(10, 1)
	row.add_child(name)
	if q.has("go"):
		var pays: Dictionary = q.get("reward", {})
		var words: Array = []
		if int(pays.get("packs", 0)) > 0:
			words.append("%d FREE PACK%s" % [int(pays.packs), "" if int(pays.packs) == 1 else "S"])
		if int(pays.get("karat", 0)) > 0:
			words.append("%d KARAT" % int(pays.karat))
		if int(pays.get("dust", 0)) > 0:
			words.append("%d DUST" % int(pays.dust))
		if int(q.target) > 1:
			words.append("%d / %d" % [int(q.progress), int(q.target)])
		var line := UI.label("  ·  ".join(words), 16, UI.GOLD)
		line.position = Vector2(10, 26)
		row.add_child(line)
	else:
		var track := ColorRect.new()
		track.color = Color("111133")
		track.position = Vector2(10, 34)
		track.size = Vector2(w - 160, 8)
		row.add_child(track)
		var fill := ColorRect.new()
		fill.color = UI.GREEN if done else UI.BLUE
		fill.size = Vector2(0, 8)
		track.add_child(fill)
		var full: float = track.size.x * clampf(float(q.progress) / float(q.target), 0, 1)
		if new:
			fill.create_tween().tween_property(fill, "size:x", full, 0.7).set_delay(0.35 + n * 0.07).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		else:
			fill.size.x = full
	if done and not claimed:
		var reward := "" if q.has("go") else " +%dK" % int(q.rewardKarat) if int(q.get("rewardKarat", 0)) > 0 else " +%dC" % int(q.get("rewardContraband", 0))
		var b := _row_button(row, "CLAIM" + reward, UI.GREEN, true)
		b.pressed.connect(_claim.bind(q, b))
	elif q.has("go"):
		var go := _row_button(row, "GO  ▶", UI.GOLD if lead else UI.BLUE, lead)
		go.pressed.connect(_go_to.bind(str(q.go)))
		go.disabled = str(q.go) == "shop" and int(Game.player.get("free_packs", 0)) == 0   # (their free pack comes with the tutorial)
	else:
		var prog := UI.label("%d / %d" % [int(q.progress), int(q.target)], 18, UI.MUTED)
		prog.position = Vector2(w - 130, 22)
		row.add_child(prog)


## The button at the end of a quest's row (glow: it breathes, waiting to be pressed).
func _row_button(row: Control, text: String, col: Color, glow: bool) -> Button:
	var b := UI.button(text, func(): pass, Vector2(140, 40), col)
	b.add_theme_font_size_override("font_size", 16)
	b.position = Vector2(QUEST_W - 146, 5)
	row.add_child(b)
	if glow:
		var pulse := b.create_tween().set_loops()
		pulse.tween_property(b, "self_modulate", Color(1.35, 1.35, 1.35), 0.6).set_trans(Tween.TRANS_SINE)
		pulse.tween_property(b, "self_modulate", Color.WHITE, 0.6).set_trans(Tween.TRANS_SINE)
	return b


## Where a first step's GO leads (backend/economy/first_steps.js `go`).
func _go_to(where: String) -> void:
	match where:
		"tutorial":
			Game.start_tutorial()
		"cpu":
			Game.start_now = "cpu"   # (fight_mode.gd: straight to choosing how hard)
			Game.go("fight_mode")
		"fight":
			Game.go("fight_mode")
		_:
			Game.go(where)


func _claim(q: Dictionary, b: Button) -> void:
	b.disabled = true
	b.text = "…"
	var r := await Api.request("POST", "/api/quests/claim/%s" % q.id)
	if not r.ok:
		b.text = "ERROR"
		UI.toast(self, r.error, UI.RED)
		return
	var from := b.get_global_rect().get_center()
	b.queue_free()
	if q.has("go"):   # (a first step can pay packs and Dust too)
		Game.player.free_packs = int(r.data.get("free_packs", Game.player.get("free_packs", 0)))
		Game.player.dust = int(r.data.get("dust", Game.player.get("dust", 0)))
		_free_tag()
	get_tree().create_timer(1.3).timeout.connect(func():
		if is_inside_tree():
			_load_quests())   # (the next one takes its place)
	if int(q.get("reward", {}).get("packs", 0)) > 0:
		Sfx.play("promote", 1.2, -4.0)
		UI.toast(self, "A free pack! It's waiting in the Shop.", UI.GREEN)
		if int(q.reward.get("karat", 0)) == 0:
			return
	var k0 := int(Game.player.get("karat", 0))
	var c0 := int(Game.player.get("contraband", 0))
	Game.player.karat = r.data.get("karat", Game.player.get("karat", 0))
	Game.player.contraband = r.data.get("contraband", Game.player.get("contraband", 0))
	# Coins fly from the quest to the counter, which counts up as they land
	var to: Label = _karat if int(Game.player.karat) != k0 else _contraband
	_coins(from, to.get_global_rect().get_center(), UI.GOLD if to == _karat else UI.PURPLE)
	await get_tree().create_timer(0.5).timeout
	Sfx.play("karat", 1.0, -2.0)
	UI.count_up(_karat, k0, int(Game.player.karat), 0.7, "%d", "click")
	UI.count_up(_contraband, c0, int(Game.player.contraband), 0.7, "%d", "click")
	to.pivot_offset = to.size / 2
	var pop := to.create_tween()
	pop.tween_property(to, "scale", Vector2.ONE * 1.3, 0.1)
	pop.tween_property(to, "scale", Vector2.ONE, 0.4).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	Sfx.play("promote", 1.2, -6.0)
	UI.toast(self, "Quest reward claimed!", UI.GREEN)


## A spray of coins from one point that curve up and into another.
func _coins(from: Vector2, to: Vector2, col: Color) -> void:
	for i in 14:
		var dot := UI.icon("karat" if col == UI.GOLD else "contraband", 34)
		dot.size = Vector2(34, 34)
		dot.pivot_offset = dot.size / 2
		dot.rotation = randf_range(-0.6, 0.6)
		dot.top_level = true
		dot.z_index = 100
		dot.position = from - dot.size / 2
		add_child(dot)
		var mid := from.lerp(to, 0.5) + Vector2(randf_range(-160, 160), randf_range(-220, -60))
		var t := dot.create_tween()
		var d := 0.45 + randf() * 0.25
		t.tween_method(func(k: float):
			var a := from.lerp(mid, k)
			var b2 := mid.lerp(to, k)
			dot.position = a.lerp(b2, k) - dot.size / 2, 0.0, 1.0, d).set_delay(i * 0.025).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
		t.tween_callback(dot.queue_free)
