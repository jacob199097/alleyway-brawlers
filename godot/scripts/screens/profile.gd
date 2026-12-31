extends Screen
## Profile: avatar, name, title, rank, level/XP, stats and recent matches. The avatar, title and
## card back are chosen on the Achievements screen, which unlocks them.
## Opened from the friends list (Game.view_player_id), it shows that friend's profile instead:
## the same stats without currencies or the look button, their clan mastery, best cards and recent
## matches (watched as a spectator sees them).

const CrewBadge := preload("res://scripts/ui/crew_badge.gd")
const DeckRecord := preload("res://scripts/ui/deck_record.gd")
const GhostLook := preload("res://scripts/ui/ghost_look.gd")
const Seasons := preload("res://scripts/ui/seasons.gd")
const Banner := preload("res://scripts/ui/player_banner.gd")
const PlatePicker := preload("res://scripts/ui/plate_picker.gd")
const CardSort := preload("res://scripts/ui/card_sort.gd")
const TileFill := preload("res://scripts/ui/tile_fill.gd")

const CARD_W := 700.0     # the player card, on the left
const RX := 820.0         # where the pages on the right begin, how wide they are, and between one thing and the next
const RW := 1020.0
const GAP := 14.0
const CASE_W := 712.0     # the showcase

var _friend := false
var _friend_id := ""
var _p := {}          # the profile shown
var _views := {}       # tab -> its Control (built when first opened)
var _tabs := {}
var _case_at := Rect2()    # where the showcase stands
var _looks := {}           # (how the showcase's cards are shown: {id: {anim, cover}}, the server's word)
var _covers := {}          # (a friend's profile: the variant covers their cards wear)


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
		if Game.start_now == "decks":   # (from the menu's news of your ghost)
			Game.start_now = ""
			if _tabs.has("decks"):
				_tab("decks")
		return
	var spin := UI.spinner(self, UI.frame() / 2, "LOADING PROFILE…")
	var r := await Api.request("GET", "/api/profile/player/" + id)
	spin.queue_free()
	if not r.ok or not (r.data is Dictionary):
		couldnt_load(r, func():
			Game.view_player_id = id
			Game.go("profile"))
		return
	_render(r.data)


func _render(p: Dictionary) -> void:
	_p = p
	_player_card(p, CardDB.clan(str(p.get("chosen_clan", ""))).get("color", UI.GOLD))
	var stats_view := Control.new()
	stats_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(stats_view)
	_views["stats"] = stats_view
	if not Game.offline:
		var bar := HBoxContainer.new()
		bar.position = Vector2(RX, UI.low(50, 14))
		bar.add_theme_constant_override("separation", 12)
		add_child(bar)
		var tabs := [["stats", "STATS"], ["mastery", "CLAN MASTERY"]] + ([] if _friend else [["decks", "DECKS"]])
		for t in tabs:
			var b := UI.tab(UI.button(t[1], _tab.bind(t[0]), Vector2(280, 54), UI.BLUE))
			b.set_pressed_no_signal(t[0] == "stats")
			bar.add_child(b)
			_tabs[t[0]] = b
	var y := _top()
	var record := _record_panel(p)
	record.position = Vector2(RX, y)
	stats_view.add_child(record)
	y += record.size.y + GAP
	var tiles := _tiles(p)
	if Game.offline:
		return
	# The showcase, and what they have beside it
	var tall := UI.low(352, 286)
	var side := VBoxContainer.new()
	side.position = Vector2(RX + CASE_W + GAP, y)
	side.size = Vector2(RW - CASE_W - GAP, tall)
	side.add_theme_constant_override("separation", int(GAP))
	stats_view.add_child(side)
	for t in tiles:
		side.add_child(_tile(t[0], t[1], t[2]))
	UI.stagger(side.get_children(), 0.2, 0.07)
	_case_at = Rect2(RX, y, CASE_W, tall)
	if not _friend:
		_showcase(stats_view)
	else:
		var shown: Array = p.get("showcase", []) if p.get("showcase") is Array else []
		_covers = p.get("covers", {}) if p.get("covers") is Dictionary else {}
		_looks = p.get("showcase_looks", {}) if p.get("showcase_looks") is Dictionary else {}
		if shown.is_empty():
			_friend_cards(stats_view, p.get("best_cards", []) if p.get("best_cards") is Array else [])
		else:
			_showcase_row(stats_view, shown, "THEIR SHOWCASE", false)
	_recent_matches(stats_view, y + tall + GAP, _friend_id if _friend else "")


## Where the pages under the tabs begin.
static func _top() -> float:
	return UI.low(124, 80)


## Who they are: their picture's card printed wide across the top in their clan's ink, the picture and name over it, then their
## level, rank, clan and crew, a line each.
func _player_card(p: Dictionary, col: Color) -> void:
	var card := UI.glass(UI.panel(Color(col, 0.9), Color(0.05, 0.05, 0.1, 0.9)), Color(0.04, 0.03, 0.08, 0.66))
	card.position = Vector2(80, UI.low(50, 14))
	card.custom_minimum_size = Vector2(CARD_W, 0)
	add_child(card)
	var left := VBoxContainer.new()
	left.custom_minimum_size = Vector2(CARD_W - 28.0, 0)
	left.add_theme_constant_override("separation", int(UI.low(14, 9)))
	card.add_child(left)
	var face := UI.low(208, 158)
	var tall := UI.low(262, 190)
	var top := Control.new()
	top.custom_minimum_size = Vector2(0, tall + face * 0.22)
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	left.add_child(top)
	var banner := Banner.make(p, col, Vector2(CARD_W - 3.0, tall))   # (their background; "none": the panel as it is)
	banner.position = Vector2(-12.5, -6.5)   # (out to the panel's edge)
	top.add_child(banner)
	var av := UI.texture_rect(UI.avatar(p.get("avatar_url")), Vector2(face, face), true)
	UI.season_border(av, p.get("border_tier"), face)   # (a season border: economy/seasons.js)
	var frame := PanelContainer.new()
	var fb := UI.box(Color(0.02, 0.02, 0.05, 1.0), col, 4, 12)
	for m in ["content_margin_left", "content_margin_right", "content_margin_top", "content_margin_bottom"]:
		fb.set(m, 6)
	frame.add_theme_stylebox_override("panel", UI._glow(fb, col, 0.9))
	frame.add_child(av)
	frame.position = Vector2(8, tall - face * 0.78 - 12.0)
	top.add_child(frame)
	# The name and title, printed over the picture's foot
	var x := face + 42.0
	var room := CARD_W - 28.0 - x
	var name_l := UI.label(str(p.get("username", "")), 56, UI.GOLD, true)
	while name_l.label_settings.font_size > 26 and name_l.label_settings.font.get_string_size(name_l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, name_l.label_settings.font_size).x > room:
		name_l.label_settings.font_size -= 2
	var title_l := UI.label(UI.shown_title(p), 28, Color("ff6b6b"), true)
	var y := tall - 74.0
	for l in [name_l, title_l]:
		l.label_settings.outline_size = 12
		l.label_settings.outline_color = Color(0.02, 0.02, 0.06, 0.95)
		l.position = Vector2(x, y)
		l.size = Vector2(room, 62 if l == name_l else 36)
		l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM if l == name_l else VERTICAL_ALIGNMENT_TOP
		l.clip_text = l == title_l
		top.add_child(l)
		y += 64.0
	# Level
	var xp := UI.xp_progress(p)
	var level := int(p.get("level", 1))
	left.add_child(_line(UI.texture_rect(UI.level_icon(level), Vector2(68, 68)), "LEVEL %d" % level, Color.WHITE,
		"%d / %d XP" % [xp.current, xp.needed], UI.BLUE, xp.pct))
	# Rank, and how far to the next one (rank_next: the server's)
	var rank := str(p.get("rank", "rookie"))
	var rank_col: Color = Seasons.RANK_COLORS.get(rank, UI.BLUE)
	var rp := int(p.get("rank_points", 0))
	var next = p.get("rank_next")
	var far := 1.0
	var says := "%d Rank Points" % rp
	if next is Dictionary:
		far = clampf(float(rp - int(next.from)) / maxf(1.0, float(int(next.min) - int(next.from))), 0.0, 1.0)
		says = "%d RP  ·  %d to %s" % [rp, maxi(0, int(next.min) - rp), str(next.tier).replace("_", " ").capitalize()]
	left.add_child(_line(UI.texture_rect(UI.tex("ranks/%s.png" % rank), Vector2(68, 68)), rank.replace("_", " ").to_upper(), rank_col, says, rank_col, far))
	var mp = p.get("most_played")
	if mp is Dictionary and mp.has("clan"):   # the clan they play most, and their mastery with it
		var mc: Color = Color(str(mp.color)) if mp.get("color") is String else CardDB.clan(str(mp.clan)).get("color", UI.GOLD)
		left.add_child(_line(UI.texture_rect(UI.clan_emblem(str(mp.clan)), Vector2(56, 56)), str(mp.get("name", mp.clan)).to_upper(), mc,
			"Most played  ·  Mastery level %d" % int(mp.get("level", 1)), mc))
	if p.get("crew") is Dictionary:   # who they run with (yours opens it)
		left.add_child(_line(CrewBadge.make(p.crew, 56), str(p.crew.name).to_upper(), CrewBadge.tint(p.crew).lightened(0.3),
			"Crew", CrewBadge.tint(p.crew), -1.0, null if _friend else UI.button("OPEN", func(): Game.go("crew"), Vector2(120, 46), UI.GOLD)))
	var bio = p.get("profile_bio")
	if bio is String and bio != "":
		var b := UI.label("\"%s\"" % bio, 22, Color(0.86, 0.87, 0.96))
		b.autowrap_mode = TextServer.AUTOWRAP_WORD
		b.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.custom_minimum_size = Vector2(CARD_W - 60.0, 0)
		left.add_child(b)
	if p.has("last_played_at"):   # (online now, or when they last finished a match)
		var online: bool = _friend and p.get("is_online", false)
		var seen := UI.label("● Online now" if online else "Last played %s" % UI.ago(p.get("last_played_at")),
			20, UI.GREEN if online else UI.MUTED)
		seen.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		left.add_child(seen)
	if not Game.offline and not _friend:
		var does := HBoxContainer.new()
		does.alignment = BoxContainer.ALIGNMENT_CENTER
		does.add_theme_constant_override("separation", 14)
		does.add_child(UI.button("CUSTOMIZE", func(): PlatePicker.open(self, func(): Game.go("profile")), Vector2(200, 52), UI.GOLD))
		does.add_child(UI.button("ACHIEVEMENTS", func(): Game.go("achievements"), Vector2(210, 52), UI.GOLD))
		does.add_child(UI.button("🏆  LEADERBOARD", func(): Game.go("leaderboard"), Vector2(230, 52), UI.GOLD))
		left.add_child(does)
	UI.fit(card, UI.frame().y - card.position.y - 92.0)   # (above BACK)
	UI.stagger(left.get_children().slice(1), 0.12, 0.05)


## A line of the player card: a picture, what it is, a few words, and a bar when there's somewhere to get to (far: 0 to 1; -1: none).
func _line(pic: Control, head: String, head_col: Color, says: String, col: Color, far := -1.0, does: Control = null) -> Control:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UI.box(Color(0.015, 0.015, 0.05, 0.62), Color(col, 0.38), 2, 8))
	p.custom_minimum_size = Vector2(0, UI.low(88, 74))
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 16)
	p.add_child(h)
	var at := CenterContainer.new()
	at.custom_minimum_size = Vector2(76, 0)
	at.add_child(pic)
	h.add_child(at)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 6 if far >= 0.0 else 0)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(v)
	var words: BoxContainer = HBoxContainer.new() if far >= 0.0 else VBoxContainer.new()   # (over a bar, side by side)
	words.add_theme_constant_override("separation", 0)
	v.add_child(words)
	var a := UI.label(head, 28, head_col, true)
	a.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(a)
	var b := UI.label(says, 20, Color(0.80, 0.82, 0.93))
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	words.add_child(b)
	if far >= 0.0:
		var bar := Bar.new()
		bar.custom_minimum_size = Vector2(0, 14)
		bar.col = col
		bar.far = far
		v.add_child(bar)
	if does:
		does.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		h.add_child(does)
	return p


## How they do: the share they win on a dial, and the numbers behind it.
func _record_panel(p: Dictionary) -> Control:
	var wins := int(p.get("wins", 0))
	var losses := int(p.get("losses", 0))
	var draws := int(p.get("draws", 0)) if p.get("draws") != null else 0
	var tall := UI.low(196, 158)
	var box := UI.glass(UI.panel(Color(UI.BLUE, 0.7)), Color(0.03, 0.03, 0.09, 0.66))
	box.size = Vector2(RW, tall)
	var side := tall - 26.0
	var dial := DeckRecord.Dial.new()
	dial.custom_minimum_size = Vector2(side, side)
	dial.size = dial.custom_minimum_size
	dial.leader = UI.avatar(p.get("avatar_url"))
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 26)
	box.add_child(h)
	h.add_child(dial)
	dial.run(float(wins) / maxi(1, wins + losses), wins + losses > 0)
	var pct := float(p.get("collection_pct", 0) if p.get("collection_pct") != null else 0)
	var nums := [["WINS", str(wins), DeckRecord.WON], ["LOSSES", str(losses), DeckRecord.LOST], ["MATCHES", str(wins + losses + draws), Color.WHITE], ["COLLECTION", ("%.1f%%" % pct).replace(".0%", "%"), UI.GOLD]]
	for i in nums.size():
		if i > 0:
			var rule := ColorRect.new()
			rule.color = Color(UI.STEEL, 0.28)
			rule.custom_minimum_size = Vector2(2, tall * 0.5)
			rule.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			h.add_child(rule)
		var v := VBoxContainer.new()
		v.alignment = BoxContainer.ALIGNMENT_CENTER
		v.add_theme_constant_override("separation", 0)
		v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(v)
		var val := UI.label(nums[i][1], 54, nums[i][2], true)
		val.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(val)
		var cap := UI.label(nums[i][0], 20, Color(0.72, 0.75, 0.9), true)
		cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(cap)
		_count_in(val, nums[i][1])
	return box


## What goes beside the showcase: your money, or a friend's clan and how long they've been around (their money is their own business).
func _tiles(p: Dictionary) -> Array:
	if not _friend:
		return [["KARAT", str(int(p.get("karat", 0))), "karat"], ["CONTRABAND", str(int(p.get("contraband", 0))), "contraband"], ["DUST", str(int(p.get("dust", 0))), "dust"]]
	var clan := CardDB.clan(str(p.get("chosen_clan", "")))
	return [["CLAN", str(clan.get("name", "—")).to_upper(), UI.clan_emblem(str(p.get("chosen_clan", ""))) if not clan.is_empty() else "crew"],
		["ACHIEVEMENTS", str(int(p.get("achievements", 0))), "star"], ["PLAYING SINCE", _day(p.get("created_at")), "clash"]]


## "2 September 2026", from a server time.
static func _day(iso) -> String:
	var bits := str(iso).left(10).split("-")
	const MONTHS := ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
	if bits.size() != 3 or int(bits[1]) < 1 or int(bits[1]) > 12:
		return "—"
	return "%d %s %s" % [int(bits[2]), MONTHS[int(bits[1]) - 1].left(3), bits[0]]


func _tile(cap: String, value: String, pic) -> Control:
	var cell := UI.glass(UI.panel(Color(UI.BLUE, 0.45)), Color(0.03, 0.03, 0.09, 0.66))
	cell.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 16)
	cell.add_child(h)
	var art: TextureRect = UI.icon(pic, 64) if pic is String else UI.texture_rect(pic, Vector2(64, 64))
	if art:
		art.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		h.add_child(art)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", -4)
	h.add_child(v)
	v.add_child(UI.label(cap, 18, Color(0.72, 0.75, 0.9), true))
	var val := UI.label(value, 40 if value.length() < 8 else 28, UI.GOLD, true)
	v.add_child(val)
	_count_in(val, value)
	return cell


## A stat's number counting up to what it says ("1200", "63.2%"; anything else is left as it is).
func _count_in(l: Label, text: String) -> void:
	var pct := text.ends_with("%")
	var num := text.trim_suffix("%")
	if not num.is_valid_float():
		return
	var to := float(num)
	l.text = "0%" if pct else "0"
	l.create_tween().tween_method(func(x: float):
		l.text = ("%.1f%%" % x).replace(".0%", "%") if pct else str(int(round(x))), 0.0, to, 0.9).set_delay(0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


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
	scroll.position = Vector2(RX, _top())
	scroll.size = Vector2(RW, UI.frame().y - scroll.position.y - UI.low(50, 20))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	view.add_child(scroll)
	var col := VBoxContainer.new()
	col.custom_minimum_size = Vector2(RW - 32.0, 0)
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
		p.custom_minimum_size = Vector2(RW - 32.0, 0)
		col.add_child(p)
		var v := VBoxContainer.new()
		v.add_theme_constant_override("separation", 8)
		p.add_child(v)
		var top := HBoxContainer.new()
		v.add_child(top)
		var name := UI.label("%s  ·  LEVEL %d / %d" % [str(m.name).to_upper(), int(m.level), int(m.max)], 30, Color(str(m.get("color", "#b388ff"))), true)
		name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		top.add_child(name)
		top.add_child(UI.label("%s · %s" % [UI.many(int(m.wins), "win"), UI.many(int(m.games), "game")], 20, UI.MUTED))
		var next = m.get("next")
		var track := ColorRect.new()
		track.color = Color("1a1a3a")
		track.custom_minimum_size = Vector2(RW - 60.0, 14)
		v.add_child(track)
		var fill := ColorRect.new()
		fill.color = Color(str(m.get("color", "#b388ff")))
		var pct := 1.0 if next == null else clampf(float(int(m.xp) - int(m.floor)) / maxf(1.0, float(int(next) - int(m.floor))), 0.0, 1.0)
		fill.size = Vector2((RW - 60.0) * pct, 14)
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
	var cover := " and a free %s cover" % UI.CoverLook.title(r.cover) if r.get("cover") is String else ""
	if r.get("title") is String:
		return "the title \"%s\"%s" % [r.title, cover]
	if r.get("avatar") is String:
		var c := CardDB.get_card(str(r.avatar).substr(5))
		return "%s's profile picture%s" % [str(c.get("name", "a card")), cover]
	return UI.reward_text(r)


## Each deck's record (ui/deck_record.gd), and your ghost: your active deck, standing in for other players' empty queues.
func _decks(view: Control) -> void:
	var scroll := ScrollContainer.new()
	scroll.position = Vector2(RX, _top())
	scroll.size = Vector2(RW, UI.frame().y - scroll.position.y - UI.low(50, 20))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	view.add_child(scroll)
	var col := VBoxContainer.new()
	col.custom_minimum_size = Vector2(RW - 32.0, 0)
	col.add_theme_constant_override("separation", 12)
	scroll.add_child(col)
	if _p.get("ghost") is Dictionary:
		col.add_child(_ghost_panel(_p.ghost))
	var wait := UI.label("Loading…", 22, UI.MUTED)
	col.add_child(wait)
	var r := await Api.request("GET", "/api/deck")
	if not is_instance_valid(col):
		return
	wait.queue_free()
	if not r.ok or not (r.data is Array) or r.data.is_empty():
		col.add_child(UI.label("No decks yet: build one in the Deck Builder." if r.ok else "Your decks couldn't be loaded. %s" % r.error, 22, UI.MUTED))
		return
	var rows: Array = []
	for d in r.data:
		var row := _deck_row(d)
		col.add_child(row)
		rows.append(row)
	UI.stagger(rows, 0.05, 0.05)


## One deck: its leader, how often it wins, its last matches, who it beats and who beats it; RECORD opens all of it.
func _deck_row(d: Dictionary) -> Control:
	var on: bool = d.get("is_active", false)
	var p := UI.panel(UI.GOLD if on else UI.STEEL, Color(0.05, 0.05, 0.12, 0.92))
	p.custom_minimum_size = Vector2(RW - 32.0, 0)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 18)
	p.add_child(h)
	var face: Texture2D = UI.card_crop(str(d.leader)) if d.get("leader") is String else null
	var pic := UI.texture_rect(face if face else UI.tex("icons/clash.png"), Vector2(92, 92), face != null)
	pic.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(pic)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(v)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 14)
	v.add_child(top)
	var n := UI.label(str(d.get("name", "Deck")).to_upper(), 26, UI.GOLD if on else Color.WHITE, true)
	n.clip_text = true
	n.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	n.custom_minimum_size = Vector2(300, 0)
	top.add_child(n)
	if on:
		top.add_child(UI.label("ACTIVE", 16, UI.GOLD, true))
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 16)
	v.add_child(line)
	line.add_child(UI.label(DeckRecord.line(d), 20, Color(0.85, 0.87, 0.97)))
	line.add_child(DeckRecord.pips(d, 18.0))
	var x := DeckRecord.extremes(d)
	if not x.best.is_empty() or not x.worst.is_empty():
		var says := HBoxContainer.new()
		says.add_theme_constant_override("separation", 26)
		v.add_child(says)
		if not x.best.is_empty():
			says.add_child(DeckRecord.call_out("BEATS", x.best, DeckRecord.WON, 16))
		if not x.worst.is_empty():
			says.add_child(DeckRecord.call_out("LOSES TO", x.worst, DeckRecord.LOST, 16))
	var b := UI.button("RECORD", func(): DeckRecord.open(self, d, func():
		var again := _deck_row(d)   # (its record's been started again)
		p.add_sibling(again)
		p.queue_free()), Vector2(150, 52), UI.BLUE)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(b)
	return p


## Your ghost (backend/economy/ghosts.js): how it's done, and whether it may be used at all.
func _ghost_panel(g: Dictionary) -> Control:
	var p := UI.panel(GhostLook.TINT, Color(0.02, 0.06, 0.09, 0.94))
	p.custom_minimum_size = Vector2(RW - 32.0, 0)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 18)
	p.add_child(h)
	var pic := UI.texture_rect(UI.avatar(_p.get("avatar_url")), Vector2(92, 92), true)
	pic.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(pic)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(v)
	v.add_child(UI.label("YOUR GHOST", 26, GhostLook.TINT, true))
	var says := UI.label("", 20, Color(0.85, 0.87, 0.97))
	v.add_child(says)
	var about := UI.label("When nobody's in the queue, another player can take on your active deck, played by the CPU. It costs you nothing.", 16, UI.MUTED)
	about.autowrap_mode = TextServer.AUTOWRAP_WORD
	about.custom_minimum_size = Vector2(640, 0)
	v.add_child(about)
	var b := UI.button("", func(): pass, Vector2(150, 52), UI.GREEN)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(b)
	var show := func():
		var on: bool = _p.ghost.get("on", true)
		b.text = "ON" if on else "OFF"
		UI.tint_button(b, UI.GREEN if on else UI.RED)
		says.text = GhostLook.record(int(_p.ghost.get("wins", 0)), int(_p.ghost.get("losses", 0))) if on else "RESTING: NOBODY MEETS IT"
		if on:
			GhostLook.on(pic)
			pic.modulate = Color.WHITE
		else:
			GhostLook.off(pic)
			pic.modulate = Color(0.45, 0.45, 0.5)
	show.call()
	b.pressed.connect(func():
		b.disabled = true
		var r := await Api.request("PUT", "/api/profile/ghost", {"on": not _p.ghost.get("on", true)})
		if not is_instance_valid(b):
			return
		b.disabled = false
		if not r.ok or not r.data is Dictionary or not r.data.get("ghost") is Dictionary:
			UI.toast(self, r.error if not r.ok else "Something went wrong. Try again.", UI.RED)
			return
		_p.ghost = r.data.ghost
		if _p.ghost.on:
			Sfx.play("ghost", 1.1, -6.0)
		show.call())
	return p


## Your showcase: the three cards you picked to show off (backend/economy/showcase.js), in a lit case.
## Friends see it on your profile, and opponents see it under your leader in the match intro. EDIT picks them.
func _showcase(parent: Control) -> void:
	_looks = Game.player.get("showcase_looks", {}) if Game.player.get("showcase_looks") is Dictionary else {}
	_showcase_row(parent, Game.player.get("showcase", []) if Game.player.get("showcase") is Array else [], "YOUR SHOWCASE", true)


## A showcase: up to three cards (game ids) under a heading; your own has EDIT, and empty slots to fill.
func _showcase_row(parent: Control, ids: Array, heading: String, mine: bool) -> void:
	var box := _case(parent, heading, "EDIT" if mine else "")
	var row: Array = []
	for i in 3:
		var at := _case_slot(i)
		var c := CardDB.get_card(str(ids[i])) if i < ids.size() else {}
		if not c.is_empty():
			c = c.duplicate() if mine else c.merged({"cover": str(_covers.get(str(ids[i]), "")), "anim": false}, true)
			UI.show_as(c, _looks.get(str(ids[i])))
			var t := CardTile.make(c, at.size)
			t.position = at.position
			t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
			t.pressed.connect(func(tt): UI.card_zoom(self, tt.card))
			box.add_child(t)
			row.append(t)
		elif mine:   # an empty slot: click to pick
			var slot := UI.button("+", _pick_showcase.bind(box), at.size, UI.STEEL)
			slot.position = at.position
			slot.add_theme_font_size_override("font_size", 54)
			slot.tooltip_text = "Pick a card to show off"
			box.add_child(slot)
	CardTile.cascade(row, 0.5)


## The case itself: dark, with a lamp over each of its three places and a shelf under them.
func _case(parent: Control, heading: String, edit := "") -> Control:
	var box := UI.glass(UI.panel(Color(UI.GOLD, 0.7)), Color(0.05, 0.035, 0.05, 0.72))
	box.name = "Showcase"
	box.position = _case_at.position
	box.size = _case_at.size
	parent.add_child(box)
	var inside := Control.new()   # (a panel lays out what's in it: what goes in the case is placed by hand)
	inside.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(inside)
	var hold := Control.new()
	hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hold.position = Vector2(-14, -8)   # (the panel's own margins)
	hold.draw.connect(func():
		var shelf := _case_at.size.y - 22.0
		for i in 3:
			var at := _case_slot(i)
			var x := at.get_center().x
			var glow := Color(1.0, 0.86, 0.6, 0.20)
			hold.draw_polygon(PackedVector2Array([Vector2(x - 26, 4), Vector2(x + 26, 4), Vector2(x + at.size.x * 0.72, shelf), Vector2(x - at.size.x * 0.72, shelf)]),
				PackedColorArray([glow, glow, Color(glow, 0.02), Color(glow, 0.02)]))
			hold.draw_rect(Rect2(x - 26, 1, 52, 4), Color(1.0, 0.93, 0.78, 0.95))
			hold.draw_set_transform(Vector2(x, shelf), 0.0, Vector2(1.0, 0.10))
			hold.draw_circle(Vector2.ZERO, at.size.x * 0.66, Color(1.0, 0.86, 0.6, 0.16))
			hold.draw_set_transform(Vector2.ZERO)
		hold.draw_rect(Rect2(14, shelf, _case_at.size.x - 28, 3), Color(UI.GOLD, 0.55))
		hold.draw_rect(Rect2(14, shelf + 3, _case_at.size.x - 28, 8), Color(0, 0, 0, 0.45)))
	inside.add_child(hold)
	var head := UI.label(heading, 22, UI.GOLD, true)
	head.position = Vector2(22, 10)
	hold.add_child(head)
	if edit != "":
		var b := UI.button(edit, func(): _pick_showcase(hold), Vector2(104, 38), UI.GOLD)
		b.add_theme_font_size_override("font_size", 18)
		b.position = Vector2(_case_at.size.x - 118.0, 9)
		hold.add_child(b)
	return hold


## Where one of the case's three cards stands, in the case.
func _case_slot(i: int) -> Rect2:
	var h := _case_at.size.y - 80.0
	var w := h * 0.71
	var step := maxf(w + _case_at.size.x * 0.045, _case_at.size.x * 0.30)
	return Rect2(_case_at.size.x / 2.0 + (i - 1) * step - w / 2.0, 56.0, w, h)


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
	cards = CardSort.sorted(cards, "rarity")
	var picked: Array = (Game.player.get("showcase", []) as Array).duplicate() if Game.player.get("showcase") is Array else []
	if Game.variants.is_empty() or Game.animated.is_empty():
		await Game.load_looks()
	var looks: Dictionary = (Game.player.showcase_looks as Dictionary).duplicate(true) if Game.player.get("showcase_looks") is Dictionary else {}
	for id in picked.duplicate():
		if CardDB.get_card(str(id)).is_empty():
			picked.erase(id)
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
	var sub := UI.label("Pick up to three cards to show off, animated or in any cover you own: friends see them on your profile, and opponents see them under your leader as a match begins.", 20, UI.MUTED)
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD
	sub.custom_minimum_size = Vector2(1440, 0)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(sub)
	# The three places: each card as it'll be seen, and how it's shown
	var places := HBoxContainer.new()
	places.add_theme_constant_override("separation", 18)
	places.alignment = BoxContainer.ALIGNMENT_CENTER
	places.custom_minimum_size = Vector2(1440, 196)
	col.add_child(places)
	var search := LineEdit.new()
	search.placeholder_text = "Search your cards"
	search.clear_button_enabled = true
	search.custom_minimum_size = Vector2(500, 46)
	search.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	col.add_child(search)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1440, UI.low(420, 262))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	col.add_child(scroll)
	var grid := GridContainer.new()
	grid.columns = 11
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	var pad := MarginContainer.new()   # (room for the first row's stars)
	pad.add_theme_constant_override("margin_top", 12)
	pad.add_theme_constant_override("margin_left", 6)
	pad.add_child(grid)
	scroll.add_child(pad)
	var again: Array[Callable] = []   # (what shows the picks again: mark itself)
	var show_pick := func(t: CardTile):
		var n: int = picked.find(str(t.card.get("id", "")))
		t.selected = n >= 0
		t.badge = str(n + 1) if n >= 0 else ""
	var mark := func():
		for t in grid.get_children():
			show_pick.call(t)
			t.refresh()
		for x in places.get_children():
			x.queue_free()
		for i in 3:
			places.add_child(_place(str(picked[i]) if i < picked.size() else "", looks, func(): again[0].call()))
	var tile := func(c: Dictionary) -> Control:
		var t := CardTile.make(c, Vector2(118, 167))
		var id := str(c.get("id", ""))
		show_pick.call(t)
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
		return t
	again.append(mark)
	TileFill.into(grid, cards, tile, Vector2(118, 167))
	mark.call()
	search.text_changed.connect(func(q: String):
		scroll.scroll_vertical = 0
		TileFill.into(grid, cards.filter(func(c): return CardDB.search_hit(c, q)), tile, Vector2(118, 167), false))
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 20)
	col.add_child(row)
	row.add_child(UI.button("CANCEL", func(): UI.pop_close(veil, p), Vector2(220, 56)))
	row.add_child(UI.button("SAVE", func():
		var s := await Api.request("PUT", "/api/profile/showcase", {"cards": picked, "looks": looks})
		if not s.ok:
			UI.toast(self, str(s.get("error", "That couldn't be saved.")), UI.RED)
			return
		Game.player["showcase"] = s.data.get("showcase", picked) if s.data is Dictionary else picked
		Game.player["showcase_looks"] = s.data.get("showcase_looks", looks) if s.data is Dictionary else looks
		UI.pop_close(veil, p)
		if is_instance_valid(old_box):
			var case: Node = old_box
			while case and case.name != &"Showcase":
				case = case.get_parent()
			if case:
				var parent: Control = case.get_parent()
				case.name = &"Old"
				case.queue_free()
				_showcase(parent)
		UI.toast(self, "Showcase saved.", UI.GOLD), Vector2(220, 56), UI.GOLD))
	UI.pop_open(p, veil)


## One of the picker's three places: the card as it'll be seen, and what it's shown as (looks[id]: {anim, cover}): animated
## or still, and in which of the covers you have. redo: something was changed.
func _place(id: String, looks: Dictionary, redo: Callable) -> Control:
	var box := UI.panel(Color(UI.GOLD, 0.5 if id != "" else 0.2), Color(0.06, 0.05, 0.1, 0.9))
	box.custom_minimum_size = Vector2(468, 196)
	var hold := Control.new()
	hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(hold)
	if id == "":
		var empty := UI.label("EMPTY\nPick a card below", 20, UI.MUTED, true)
		empty.size = Vector2(440, 176)
		empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		empty.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		hold.add_child(empty)
		return box
	var c := CardDB.get_card(id).duplicate()
	var anims: bool = Game.animated.has(id)
	var covers: Array[String] = [""]
	for o in Game.variants.get("owned", []):
		if o is Dictionary and str(o.get("card", "")) == id and not covers.has(str(o.get("style", ""))):
			covers.append(str(o.style))
	if not (looks.get(id) is Dictionary):   # (until something else is picked: as your copy looks)
		looks[id] = {"anim": anims, "cover": Game.cover_of(c)}
	var look: Dictionary = looks[id]
	if not covers.has(str(look.get("cover", ""))):
		look.cover = Game.cover_of(c)
	UI.show_as(c, {"anim": anims and bool(look.get("anim", true)), "cover": look.get("cover", "")})
	var t := CardTile.make(c, Vector2(122, 172))
	t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
	t.pressed.connect(func(tt): UI.card_zoom(self, tt.card))
	hold.add_child(t)
	var who := UI.label(str(c.get("name", "?")).to_upper(), 22, UI.rarity_color(c.get("rarity")), true)
	who.position = Vector2(140, 0)
	who.size = Vector2(300, 30)
	who.clip_text = true
	who.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	hold.add_child(who)
	var moves := UI.button(("ANIMATED" if look.get("anim", true) else "STILL") if anims else "NOT ANIMATED YET", func():
		look.anim = not bool(look.get("anim", true))
		Sfx.play("click")
		redo.call(), Vector2(300, 54), UI.PURPLE if anims and look.get("anim", true) else UI.STEEL)
	moves.position = Vector2(140, 42)
	moves.disabled = not anims
	moves.tooltip_text = "Shown moving, or still" if anims else "You don't own this card's animated version: craft or buy it, and it can be shown moving"
	hold.add_child(moves)
	var style := str(look.get("cover", ""))
	var name_of := str(UI.CoverLook.data().get("styles", {}).get(style, {}).get("name", "OWN PICTURE")).to_upper() if style != "" else "OWN PICTURE"
	var cover := UI.button(name_of if covers.size() > 1 else "NO COVERS YET", func():
		look.cover = covers[(covers.find(style) + 1) % covers.size()]
		Sfx.play("click")
		redo.call(), Vector2(300, 54), UI.GOLD if style != "" else UI.STEEL)
	cover.position = Vector2(140, 108)
	cover.disabled = covers.size() < 2
	cover.tooltip_text = "The next of your covers for it (%d of %d)" % [covers.find(style) + 1, covers.size()] if covers.size() > 1 else "You have no variant cover for this card: the shop sells them, and mastery and achievements give free ones"
	hold.add_child(cover)
	return box


## A friend's best cards, in the case: the ones they've played most and won most with (card XP), with their records.
func _friend_cards(parent: Control, best: Array) -> void:
	var box := _case(parent, "THEIR BEST CARDS")
	var row: Array = []
	for b in best:
		var c := CardDB.get_card(str(b.get("id", "")))
		if c.is_empty() or row.size() >= 3:
			continue
		c = c.merged({"cover": str(_covers.get(str(b.get("id", "")), ""))})
		var at := _case_slot(row.size())
		var t := CardTile.make(c, at.size)
		t.position = at.position
		t.zoomed.connect(func(tt): UI.card_zoom(self, tt.card))
		t.pressed.connect(func(tt): UI.card_zoom(self, tt.card))
		t.tooltip_text = "%s · %s" % [UI.many(int(b.get("plays", 0)), "game"), UI.many(int(b.get("wins", 0)), "win")]
		box.add_child(t)
		row.append(t)
	if row.is_empty():
		var none := UI.label("Nothing on show yet.", 24, UI.MUTED)
		none.size = _case_at.size
		none.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		none.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		box.add_child(none)
	CardTile.cascade(row, 0.5)


## Your last matches, each with a replay (routes/replays.js on the server). who: a friend's (their profile), else your own
func _recent_matches(parent: Control, y: float, who := "") -> void:
	var tall := UI.frame().y - y - UI.low(56, 14)
	var back := UI.glass(UI.panel(Color(UI.BLUE, 0.45)), Color(0.03, 0.03, 0.09, 0.66))
	back.position = Vector2(RX, y)
	back.size = Vector2(RW, tall)
	parent.add_child(back)
	var head := UI.label("RECENT MATCHES", 24, UI.GOLD, true)
	head.position = Vector2(RX + 22, y + 10)
	parent.add_child(head)
	var note := UI.label("Watched as a spectator sees it: both hands hidden." if who != "" else "The server keeps your last 3: SAVE one to keep it here.", 18, UI.MUTED)
	note.position = Vector2(RX + 200, y + 15)
	parent.add_child(note)
	var open := UI.button("OPEN SAVED REPLAY", _open_saved, Vector2(240, 40), UI.GOLD)
	open.position = Vector2(RX + RW - 256.0, y + 9)
	open.add_theme_font_size_override("font_size", 18)
	parent.add_child(open)
	var scroll := ScrollContainer.new()
	scroll.position = Vector2(RX + 14, y + 56)
	scroll.size = Vector2(RW - 28.0, tall - 66.0)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	parent.add_child(scroll)
	var list := VBoxContainer.new()
	list.custom_minimum_size = Vector2(RW - 40.0, 0)
	list.add_theme_constant_override("separation", int(UI.low(8, 6)))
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
	var rows: Array = []
	for m in r.data:
		rows.append(_match_row(m))
		list.add_child(rows.back())
	UI.stagger(rows, 0.3, 0.06)


const MODES := {"casual": "Casual", "ranked": "Ranked", "friendly": "Friendly", "cpu": "VS CPU", "cpu_ranked": "Ranked vs CPU",
	"cpu_challenge": "Weekly Challenge", "cpu_story": "Story Mode", "cpu_ghost": "Ghost", "cpu_crew": "Crew Battle"}


## One match: how it went, against whom, and when; WATCH plays it, SAVE keeps it.
func _match_row(m: Dictionary) -> Control:
	var col: Color = {"win": DeckRecord.WON, "loss": DeckRecord.LOST}.get(m.get("result"), DeckRecord.DREW)
	var p := PanelContainer.new()
	var sb := UI.box(Color(0.015, 0.015, 0.05, 0.62), Color(col, 0.42), 2, 8)
	sb.content_margin_top = 5
	sb.content_margin_bottom = 5
	p.add_theme_stylebox_override("panel", sb)
	p.custom_minimum_size = Vector2(0, UI.low(72, 60))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	p.add_child(row)
	var res := UI.label({"win": "WIN", "loss": "LOSS"}.get(m.get("result"), "DRAW"), 28, col, true)
	res.custom_minimum_size = Vector2(66, 0)
	row.add_child(res)
	var opp: Dictionary = m.get("opponent", {}) if m.get("opponent") is Dictionary else {}
	var side := UI.low(56, 46)
	var pic := UI.texture_rect(UI.avatar(opp.get("avatar_url") if opp.get("avatar_url") else "cpu" if opp.get("bot", false) else null), Vector2(side, side), true)
	pic.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	if GhostLook.is_ghost(opp):
		GhostLook.on(pic)
	row.add_child(pic)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", -2)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(v)
	var name_l := UI.label("vs %s" % opp.get("username", "?"), 24, Color.WHITE, true)
	name_l.clip_text = true
	v.add_child(name_l)
	var turns := int(m.get("turns", 0))
	v.add_child(UI.label("%s  ·  %d turn%s  ·  %s" % [MODES.get(m.get("mode"), "Match"), turns, "" if turns == 1 else "s", UI.ago(m.get("created_at"))], 18, Color(0.74, 0.77, 0.9)))
	var id := str(m.id)
	var watch := UI.button("WATCH", func(): _watch(id), Vector2(124, 44), UI.BLUE)
	var label_text := "vs %s %s" % [str(opp.get("username", "")), str(m.get("created_at", "")).left(10)]
	var keep := UI.button("SAVE", func(): _save(id, label_text), Vector2(104, 44), UI.GREEN)
	for b in [watch, keep]:
		b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		row.add_child(b)
	return p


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


## A bar on the player card: a sunk track, its fill lit along the top, a notch at every tenth.
class Bar extends Control:
	var col := Color.WHITE
	var far := 0.0
	var _at := 0.0

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		create_tween().tween_method(func(x: float):
			_at = x
			queue_redraw(), 0.0, 1.0, 0.9).set_delay(0.35).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)

	func _draw() -> void:
		var lean := size.y * 0.5   # (its ends lean, as the panels' corners are cut)
		draw_colored_polygon(PackedVector2Array([Vector2(lean, 0), Vector2(size.x, 0), Vector2(size.x - lean, size.y), Vector2(0, size.y)]), Color(0.09, 0.10, 0.20))
		var w := (size.x - lean) * far * _at
		if w > 1.0:
			var deep := col.darkened(0.35)
			draw_polygon(PackedVector2Array([Vector2(lean, 0), Vector2(w + lean, 0), Vector2(w, size.y), Vector2(0, size.y)]), PackedColorArray([col.lightened(0.12), col.lightened(0.12), deep, deep]))
			draw_line(Vector2(lean, 1), Vector2(w + lean, 1), Color(col.lightened(0.6), 0.8), 1.5)
		for i in range(1, 10):
			var x := (size.x - lean) * i / 10.0
			draw_line(Vector2(x + lean, 0), Vector2(x, size.y), Color(0.02, 0.02, 0.06, 0.55), 1.5)
