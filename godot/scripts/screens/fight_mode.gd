extends Screen
## Pick a battle mode. Duels use the player's saved active deck (checked for 40 cards first).

const RANK_COLORS := {
	"rookie": Color("9aa7b8"), "street_tough": Color("4ade80"), "enforcer": Color("38bdf8"),
	"underboss": Color("a46bff"), "kingpin": Color("ff3b3b"), "legend": Color("ffd34d"),
}

const FAN_Y := 30.0
const CARD := Vector2(150, 212)   # a card in a mode's picture (the card art's shape)
const TILE_W := 344.0             # a mode's tile (five side by side)
const TILE_Y := 318.0             # (under Story Mode's strip)
const ART_H := 316.0
const ART_W := TILE_W - 40.0      # its picture

var _starting := false
var _spin: Label = null
var _arena: Control = null   # the arena roulette while a CPU match starts
const ArenaRoulette := preload("res://scripts/ui/arena_roulette.gd")
const City := preload("res://scripts/ui/city_view.gd")
const Seasons := preload("res://scripts/ui/seasons.gd")
const Puzzle := preload("res://scripts/duel/puzzle.gd")
const PUZZLE_W := 590.0           # the Daily Puzzle's plate, beside Story Mode's
const NearDecks := preload("res://scripts/near/near_decks.gd")   # (the decks this device keeps for when there's no server)


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "main_menu"
	UI.background(self, "arena_rooftop.jpg" if UI.tex("arena_rooftop.jpg") else "menu_background.jpg", 0.4 if UI.tex("arena_rooftop.jpg") else 0.62)
	Game.sound.ambience("rooftop")   # (the rooftop over the city)
	UI.prefetch("arena_lobby.jpg")   # (the next screens': matchmaking, rock-paper-scissors, the FFA lobby)
	UI.title(self, "SELECT BATTLE MODE")
	if Game.player.get("first_win_ready", false) and not Game.offline:
		var chip := UI.sign_line("★  FIRST WIN OF THE DAY: +%d XP BONUS WAITING  ★" % int(Game.player.get("first_win_xp", 75)), 22, UI.GOLD)
		chip.size = Vector2(1920, 34)
		chip.position = Vector2(0, UI.low(100, 82))
		add_child(chip)
		var glow := chip.create_tween().set_loops()
		glow.tween_property(chip, "modulate", Color(1.3, 1.25, 1.0), 0.9).set_trans(Tween.TRANS_SINE)
		glow.tween_property(chip, "modulate", Color.WHITE, 0.9).set_trans(Tween.TRANS_SINE)
	var level := int(Game.player.get("level", 1))
	var modes := [
		{"id": "casual", "title": "CASUAL BRAWL", "color": UI.BLUE,
			"sub": "Online vs another player\nNo Rank Points at stake",
			"locked": Game.offline, "lock_text": "Needs the server"},
		{"id": "ranked", "title": "RANKED BRAWL", "color": UI.GOLD,
			"sub": "Online vs another player\nWin Rank Points, lose some" if level >= 5 else "Unlocks at Level 5 (you are Lv %d)" % level,
			"locked": Game.offline or level < 5, "lock_text": "Needs the server" if Game.offline else "Locked until Level 5"},
		{"id": "cpu", "title": "VS CPU", "color": Color("b388ff"),
			"sub": "Practice against the AI" + ("\nOffline: no rewards" if Game.offline else ""),
			"locked": false},
		{"id": "ffa", "title": "FREE-FOR-ALL", "color": Color("ff9f43"),
			"sub": "4 players · CPUs fill seats\nLast one standing wins",
			"locked": Game.offline, "lock_text": "Needs the server"},
		{"id": "turf", "title": "TURF DEFENSE", "color": Color("ff4d6d"),
			"sub": "2 players vs a clan boss\nBeat it for its prize card",
			"locked": Game.offline, "lock_text": "Needs the server"},
	]
	for i in modes.size():
		_card(modes[i], Vector2(960 - (modes.size() * (TILE_W + 22.0) - 22.0) / 2.0 + i * (TILE_W + 22.0), UI.low(TILE_Y, 240)))
	_story_strip()
	_puzzle_plate()
	UI.back_button(self, func(): Game.go("main_menu"))
	var row: Array[Button] = [UI.button("NEARBY  ·  NO INTERNET", func(): Game.go("nearby"), Vector2(300, 60), UI.BLUE)]   # (screens/nearby.gd)
	if not Game.offline:
		row.append(UI.button("🏆  LEADERBOARD", func(): Game.go("leaderboard"), Vector2(260, 60), UI.GOLD))
	row.append(UI.button("HOW TO PLAY  ·  TUTORIAL", Game.start_tutorial, Vector2(340, 60), UI.GREEN))
	var x := 256.0   # (between BACK and the weekly challenge)
	for b in row:
		b.position = Vector2(x, UI.frame().y - 86)
		add_child(b)
		x += b.custom_minimum_size.x + 16.0
	if not Game.offline:
		_weekly()
	if Game.start_now != "":   # (the main menu's first steps: straight in)
		var mode := Game.start_now
		Game.start_now = ""
		await get_tree().create_timer(0.35).timeout
		if is_inside_tree():
			_start(mode)


## Story Mode, across the top beside the Daily Puzzle: the city itself behind its name.
func _story_strip() -> void:
	var tall := UI.low(162, 116)
	var row := 5 * (TILE_W + 22.0) - 22.0
	var wide := row - PUZZLE_W - 22.0
	var col := Color("7ad7ff")
	var p := Panel.new()
	p.position = Vector2(960 - row / 2.0, UI.low(142, 114))
	p.size = Vector2(wide, tall)
	p.pivot_offset = p.size / 2.0
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.02, 0.02, 0.06, 0.95), col, 3, 12), col, 0.7))
	add_child(p)
	var window := Control.new()   # (what's seen of it)
	window.position = Vector2(4, 4)
	window.size = p.size - Vector2(8, 8)
	window.clip_contents = true
	window.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(window)
	var city := City.make(Rect2(0, -wide * 0.255, wide, wide * 0.5625))   # (its middle, a strip of it)
	if city:
		window.add_child(city)
	else:
		var r := UI.texture_rect(UI.tex("arena_rooftop.jpg"), Vector2(wide, wide * 0.5625), true)
		r.position = Vector2(0, -340)
		r.modulate = Color(0.6, 0.6, 0.75)
		window.add_child(r)
	var shade := TextureRect.new()
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.offsets = PackedFloat32Array([0.0, 0.55, 0.8, 1.0])
	g.gradient.colors = PackedColorArray([Color(0.01, 0.01, 0.04, 0.95), Color(0.01, 0.01, 0.04, 0.6), Color(0.01, 0.01, 0.04, 0.12), Color(0.01, 0.01, 0.04, 0.5)])
	shade.texture = g
	shade.size = window.size
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	window.add_child(shade)
	var t := UI.label("STORY MODE", 64, Color.WHITE, true)
	t.label_settings.font = UI.font_of("title")
	t.label_settings.outline_color = Color(col.darkened(0.6), 0.9)
	t.label_settings.outline_size = 12
	t.position = Vector2(40, UI.low(16, 0))
	p.add_child(t)
	var s := UI.label("THE BLACKOUT  ·  A city with its lights out, a campaign for every clan", 22, Color(0.86, 0.9, 1.0))
	s.label_settings.outline_color = Color(0, 0, 0, 0.8)
	s.label_settings.outline_size = 6
	s.position = Vector2(42, UI.low(104, 74))
	p.add_child(s)
	var b := UI.button("PLAY" if not Game.offline else "🔒  NEEDS THE SERVER", func(): Game.go("story"), Vector2(260, 84), col if not Game.offline else UI.MUTED)
	b.disabled = Game.offline
	b.position = Vector2(wide - 300, UI.low(18, 10))
	p.add_child(b)


## The Daily Puzzle (duel/puzzle.gd), at the end of Story Mode's row: today's, how hard it is, what it pays and the days in a
## row; its rival's leader in the picture. Solved: how, and when the next one comes.
func _puzzle_plate() -> void:
	var tall := UI.low(162, 116)
	var row := 5 * (TILE_W + 22.0) - 22.0
	var p := Panel.new()
	p.position = Vector2(960 + row / 2.0 - PUZZLE_W, UI.low(142, 114))
	p.size = Vector2(PUZZLE_W, tall)
	var col := UI.GOLD
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.05, 0.03, 0.09, 0.95), col, 3, 12), col, 0.6))
	add_child(p)
	var window := Control.new()
	window.position = Vector2(4, 4)
	window.size = p.size - Vector2(8, 8)
	window.clip_contents = true
	window.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(window)
	var pic := UI.icon("puzzle", UI.low(112, 88))
	if pic:
		pic.position = Vector2(16, (tall - UI.low(112, 88)) / 2.0)
		p.add_child(pic)
		var rock := pic.create_tween().set_loops()
		pic.pivot_offset = Vector2.ONE * UI.low(56, 44)
		rock.tween_property(pic, "rotation", 0.07, 1.5).set_trans(Tween.TRANS_SINE)
		rock.tween_property(pic, "rotation", -0.07, 1.5).set_trans(Tween.TRANS_SINE)
	var x := UI.low(144, 118)
	var t := UI.label("DAILY PUZZLE", 40, Color.WHITE, true)
	t.label_settings.font = UI.font_of("title")
	t.label_settings.outline_color = Color(0.1, 0.03, 0.02, 0.9)
	t.label_settings.outline_size = 10
	t.position = Vector2(x, UI.low(14, 2))
	p.add_child(t)
	var line := UI.label("Needs the server" if Game.offline else "", 21, UI.MUTED)
	line.position = Vector2(x + 2, UI.low(66, 46))
	line.label_settings.outline_color = Color(0, 0, 0, 0.85)
	line.label_settings.outline_size = 6
	p.add_child(line)
	var more := UI.label("", 18, Color(0.86, 0.88, 1.0))
	more.position = Vector2(x + 2, UI.low(100, 74))
	more.label_settings.outline_color = Color(0, 0, 0, 0.85)
	more.label_settings.outline_size = 6
	p.add_child(more)
	if Game.offline:
		return
	var s: Dictionary = await Puzzle.fetch()
	if not is_inside_tree():
		return
	if s.has("error"):
		line.text = "It couldn't be loaded."
		more.text = "Open this page again in a moment."
		return
	if s.is_empty():
		line.text = "None today. Come back tomorrow."
		return
	var art := CardDB.art(str(s.puzzle.sides.opponent.leader.id))
	if art:   # (who's across the table, fading in from the right)
		var r := UI.texture_rect(art, Vector2(330, 330.0 * art.get_height() / maxf(1.0, art.get_width())), true)
		r.position = Vector2(window.size.x - 330, -84)
		window.add_child(r)
		var shade := TextureRect.new()
		var g := GradientTexture2D.new()
		g.gradient = Gradient.new()
		g.gradient.colors = PackedColorArray([Color(0.05, 0.03, 0.09, 1.0), Color(0.05, 0.03, 0.09, 0.25)])
		shade.texture = g
		shade.position = Vector2(window.size.x - 331, 0)
		shade.size = Vector2(331, window.size.y)
		window.add_child(shade)
	var solved: bool = s.get("solved", false)
	var streak := int(s.get("streak", 0))
	line.text = "%s  ·  " % str(s.level).to_upper() + ("SOLVED" if solved else UI.reward_text(s.get("reward", {})))
	line.label_settings.font_color = UI.GREEN if solved else Puzzle.color(str(s.level))
	var row_of := "%d day%s in a row" % [streak, "" if streak == 1 else "s"]
	if solved:
		more.text = "Next in %s  ·  %s" % [_span(int(s.get("seconds_left", 0))), row_of]
	else:
		more.text = "Win it in one turn" + ("  ·  " + row_of if streak > 0 else "")
	var b := UI.button("AGAIN" if solved else "SOLVE", func(): Puzzle.open(s), Vector2(150, 64), UI.BLUE if solved else UI.GOLD)
	b.position = Vector2(PUZZLE_W - 170, UI.low(14, 8))
	p.add_child(b)


## "5 h 12 min", "12 min".
static func _span(secs: int) -> String:
	var mins := maxi(1, int(ceil(secs / 60.0)))
	return "%d min" % mins if mins < 60 else "%d h %d min" % [int(mins / 60.0), mins % 60]


## This week's challenge (GET /api/challenge): its twist, its reward, and PLAY (or WON).
func _weekly() -> void:
	var r := await Api.request("GET", "/api/challenge")
	if not r.ok or not (r.data is Dictionary) or not is_inside_tree():
		return
	var c: Dictionary = r.data
	var p := UI.panel(UI.RED, Color(0.08, 0.03, 0.05, 0.94))
	p.position = Vector2(1210, UI.low(940, 746))
	p.custom_minimum_size = Vector2(680, 110)
	add_child(p)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	p.add_child(row)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 2)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(v)
	v.add_child(UI.label("WEEKLY CHALLENGE  ·  %s" % str(c.get("name", "")).to_upper(), 22, UI.RED, true))
	var t := UI.label(str(c.get("text", "")), 17, Color.WHITE)
	t.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	t.custom_minimum_size = Vector2(440, 0)
	v.add_child(t)
	var reward := UI.reward_text(c.get("reward", {}) if c.get("reward") is Dictionary else {})
	v.add_child(UI.label(("Won this week  ·  a new one each Monday") if c.get("won", false) else "Beat the Hard CPU: " + reward, 16, UI.MUTED))
	var b := UI.button("PLAY AGAIN" if c.get("won", false) else "PLAY", _start.bind("challenge"), Vector2(170, 64), UI.RED)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(b)


func _card(m: Dictionary, at: Vector2) -> void:
	var col: Color = m.color
	var locked: bool = m.locked
	var p := UI.panel(Color(col, 0.4 if locked else 0.95), Color(0.05, 0.05, 0.12, 0.92))
	p.position = at
	p.custom_minimum_size = Vector2(TILE_W, UI.low(600, 496))
	p.modulate = Color(1, 1, 1, 0.55) if locked else Color.WHITE
	add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	p.add_child(v)
	var strip := ColorRect.new()
	strip.color = col
	strip.custom_minimum_size = Vector2(0, 8)
	v.add_child(strip)
	var t := UI.label(m.title, 40, col, true)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var s := UI.label(m.sub, 20, UI.MUTED)
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	s.custom_minimum_size = Vector2(ART_W, 64)
	s.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART   # (five tiles: long lines wrap)
	v.add_child(s)
	var room := Control.new()
	var k := UI.low(1.0, 0.7)   # (a phone's lower tile: its picture smaller)
	room.custom_minimum_size = Vector2(ART_W, ART_H * k)
	v.add_child(room)
	var art := Control.new()
	art.size = Vector2(ART_W, ART_H)
	art.scale = Vector2.ONE * k
	art.position.x = ART_W * (1.0 - k) / 2.0
	room.add_child(art)
	var fan: Array = []
	if m.id == "ranked" and not locked:
		_rank_art(art)
	else:
		fan = _mode_art(art, m.id, col)
		var icon := UI.label({"casual": "VS", "ranked": "🔒", "cpu": "CPU", "ffa": "FFA", "turf": "BOSS"}[m.id], 120 if fan.is_empty() else 84, col, true)
		icon.size = Vector2(ART_W, ART_H)
		if not fan.is_empty():   # (over the cards, low down: the cards are the picture)
			icon.size = Vector2(ART_W, 120)
			icon.position = Vector2(0, 208 if m.id != "casual" else 88)
		icon.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		icon.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		art.add_child(icon)
		var padlock := UI.icon("lock", 170) if icon.text == "🔒" else null
		if padlock:
			icon.text = ""
			padlock.position = icon.position + icon.size / 2 - Vector2(85, 85)
			art.add_child(padlock)
		if not locked:
			# A neon sign: glowing outline and a slow pulse
			icon.label_settings.outline_color = Color(col, 0.6)
			icon.label_settings.outline_size = 18
			var pulse := icon.create_tween().set_loops()
			pulse.tween_property(icon, "modulate", Color(1.25, 1.25, 1.25), 1.2).set_trans(Tween.TRANS_SINE)
			pulse.tween_property(icon, "modulate", Color.WHITE, 1.2).set_trans(Tween.TRANS_SINE)
	if locked:
		v.add_child(UI.sign_line("🔒  " + str(m.lock_text).to_upper(), 24, UI.MUTED))
	else:
		v.add_child(UI.button("SELECT", _start.bind(m.id), Vector2(ART_W, 70), col))
		# The whole tile lifts toward you on hover
		p.pivot_offset = Vector2(TILE_W / 2.0, UI.low(300, 248))
		p.mouse_entered.connect(func():
			p.create_tween().tween_property(p, "scale", Vector2.ONE * 1.03, 0.15).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			_spread(fan, 1.0))
		p.mouse_exited.connect(func():
			if not p.get_global_rect().has_point(Game.pad.pointer(p)):
				p.create_tween().tween_property(p, "scale", Vector2.ONE, 0.15)
				_spread(fan, 0.0))


## A mode's picture made of real cards, fanned from a point below them, over a glow in the mode's
## colour. Returns the cards (for _spread). Casual: the clans' leaders lean in at each other; the CPU:
## one strong card of the other clan beside a card face down; FFA: the top card of each clan, fanned;
## Turf Defense: the bosses (each clan's leader), fanned.
func _mode_art(parent: Control, id: String, col: Color) -> Array:
	var picks := _mode_cards(id)
	if picks.is_empty():
		return []
	var glow := TextureRect.new()
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.colors = PackedColorArray([Color(col, 0.55), Color(col, 0.0)])
	g.fill = GradientTexture2D.FILL_RADIAL
	g.fill_from = Vector2(0.5, 0.5)
	g.fill_to = Vector2(1.0, 0.5)
	glow.texture = g
	glow.size = Vector2(ART_W + 40.0, 320)
	glow.position = Vector2(-20, -8)
	glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(glow)
	var n := picks.size()
	# [x offset, degrees]: casual leans the two in at each other; the others fan out
	var lay: Array = {"casual": [[-70.0, 8.0], [70.0, -8.0]], "cpu": [[-46.0, -7.0], [38.0, 5.0]],
		"ffa": [[-84.0, -12.0], [-28.0, -4.0], [28.0, 4.0], [84.0, 12.0]],
		"turf": [[-84.0, -12.0], [-28.0, -4.0], [28.0, 4.0], [84.0, 12.0]]}.get(id, [])
	var out: Array = []
	for i in n:
		var tex: Texture2D = picks[i]
		var holder := Control.new()
		holder.size = CARD
		holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
		holder.pivot_offset = CARD / 2
		var base: Array = lay[i] if i < lay.size() else [0.0, 0.0]
		holder.position = Vector2(ART_W / 2.0 - CARD.x / 2 + base[0], FAN_Y)
		holder.rotation_degrees = base[1]
		holder.set_meta("base", base)
		var shadow := ColorRect.new()
		shadow.color = Color(0, 0, 0, 0.45)
		shadow.size = CARD
		shadow.position = Vector2(8, 10)
		shadow.mouse_filter = Control.MOUSE_FILTER_IGNORE
		holder.add_child(shadow)
		var r := UI.texture_rect(tex, CARD)
		r.stretch_mode = TextureRect.STRETCH_SCALE
		holder.add_child(r)
		parent.add_child(holder)
		out.append(holder)
		# A slow sway, out of step card to card
		var sway := holder.create_tween().set_loops()
		sway.tween_property(r, "position:y", -5.0, 1.6 + i * 0.3).set_trans(Tween.TRANS_SINE)
		sway.tween_property(r, "position:y", 0.0, 1.6 + i * 0.3).set_trans(Tween.TRANS_SINE)
	return out


## Opens the fan (hovered: 1) or closes it back (0).
func _spread(fan: Array, open: float) -> void:
	for h in fan:
		if not is_instance_valid(h):
			continue
		var base: Array = h.get_meta("base")
		var t: Tween = h.create_tween().set_parallel().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(h, "rotation_degrees", base[1] * (1.0 + 0.45 * open), 0.25)
		t.tween_property(h, "position:x", ART_W / 2.0 - CARD.x / 2 + base[0] * (1.0 + 0.18 * open), 0.25)
		t.tween_property(h, "position:y", FAN_Y - 14.0 * open, 0.25)


## The card art for a mode's picture (none if the art isn't there).
func _mode_cards(id: String) -> Array:
	var mine := str(Game.player.get("chosen_clan", ""))
	var leaders := {}
	var top := {}   # clan -> its rarest, then strongest, character
	for cid in CardDB.all():
		var c: Dictionary = CardDB.all()[cid]
		var clan := str(c.get("clan", ""))
		if clan == "" or c.get("token", false) or int(c.get("level", 1)) > 1:   # (a Striver shows at its first level)
			continue
		if c.get("cardType") == "leader":
			leaders[clan] = cid
		elif c.get("cardType") == "gang_member":
			var best: Dictionary = CardDB.get_card(top.get(clan, ""))
			var score := int(c.get("rarity", 1)) * 100000 + int(c.get("attack", 0))
			if best.is_empty() or score > int(best.get("rarity", 1)) * 100000 + int(best.get("attack", 0)):
				top[clan] = cid
	var clans: Array = top.keys()
	clans.sort()
	if clans.has(mine):   # (yours first)
		clans.erase(mine)
		clans.push_front(mine)
	var other: String = clans[1] if clans.size() > 1 else (clans[0] if clans.size() > 0 else "")
	var ids: Array = []
	match id:
		"casual":
			for k in clans.slice(0, 2):
				ids.append(leaders.get(k, top.get(k, "")))
		"cpu":
			ids = ["back:" + other, top.get(other, "")]
		"ffa":
			for k in clans:
				ids.append(top[k])
				ids.append(leaders.get(k, ""))
			ids = ids.filter(func(x): return x != "").slice(0, 4)
		"turf":
			for k in clans:
				ids.append(leaders.get(k, ""))
			ids = ids.filter(func(x): return x != "").slice(0, 4)
	var out: Array = []
	for cid in ids:
		var t: Texture2D = CardDB.back(str(CardDB.clan(cid.substr(5)).get("tag", ""))) if str(cid).begins_with("back:") else CardDB.art(str(cid))
		if t:
			out.append(t)
	return out if out.size() >= 2 else []


func _rank_art(parent: Control) -> void:
	var rank := str(Game.player.get("rank", "rookie"))
	var col: Color = RANK_COLORS.get(rank, Color.WHITE)
	var glow := TextureRect.new()   # (its colour glowing behind it)
	var g := GradientTexture2D.new()
	g.gradient = Gradient.new()
	g.gradient.colors = PackedColorArray([Color(col, 0.45), Color(col, 0.0)])
	g.fill = GradientTexture2D.FILL_RADIAL
	g.fill_from = Vector2(0.5, 0.5)
	g.fill_to = Vector2(1.0, 0.5)
	glow.texture = g
	glow.size = Vector2(ART_W + 40.0, 260)
	glow.position = Vector2(-20, 0)
	glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(glow)
	var img := UI.texture_rect(UI.tex("ranks/%s.png" % rank), Vector2(196, 196))
	img.position = Vector2((ART_W - 196.0) / 2.0, 8)
	parent.add_child(img)
	var bob := img.create_tween().set_loops()   # (it floats)
	bob.tween_property(img, "position:y", 0.0, 1.8).set_trans(Tween.TRANS_SINE)
	bob.tween_property(img, "position:y", 8.0, 1.8).set_trans(Tween.TRANS_SINE)
	var pulse := glow.create_tween().set_loops()
	pulse.tween_property(glow, "modulate:a", 0.55, 1.8).set_trans(Tween.TRANS_SINE)
	pulse.tween_property(glow, "modulate:a", 1.0, 1.8).set_trans(Tween.TRANS_SINE)
	var name := UI.label(rank.replace("_", " ").to_upper(), 30, RANK_COLORS.get(rank, Color.WHITE), true)
	name.size = Vector2(ART_W, 40)
	name.position = Vector2(0, 202)
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(name)
	var rp := UI.label("%d RP" % int(Game.player.get("rank_points", 0)), 22, UI.MUTED)
	rp.size = Vector2(ART_W, 30)
	rp.position = Vector2(0, 236)
	rp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(rp)
	# The season (ui/seasons.gd): its name and end, opening what each rank pays
	var s: Dictionary = await Seasons.fetch()
	if s.is_empty() or not is_instance_valid(parent):
		return
	var season: Dictionary = s.get("season", {}) if s.get("season") is Dictionary else {}
	var b := UI.button("%s  ·  REWARDS" % str(season.get("name", "SEASON")).to_upper(), func(): Seasons.rewards(self, s), Vector2(ART_W - 40.0, 44), UI.GOLD)
	b.add_theme_font_size_override("font_size", 18)
	b.tooltip_text = Seasons.ends_text(season)
	b.position = Vector2(20, 270)
	parent.add_child(b)


func _start(mode: String) -> void:
	if _starting:
		return
	var difficulty := "hard" if mode == "challenge" else "normal"
	if mode == "cpu":
		difficulty = await _pick_difficulty()
		if difficulty == "":
			return
	if Game.offline:
		var mine := await _pick_deck()
		if mine.is_empty():
			return
		Game.duel_setup = {"mode": mode, "difficulty": difficulty, "deck": mine.deck, "hideout": mine.hideout, "leader": mine.leader}
		var others := NearDecks.rivals(mine.clan)
		if not others.is_empty():
			Game.duel_setup.rival = others.pick_random()
		Game.go("rps")
		return
	if mode in ["casual", "ranked"]:   # (both against players: screens/matchmaking.gd queues for the one chosen)
		Game.queue_ranked = mode == "ranked"
		Game.go("matchmaking")
		return
	_starting = true
	var spin := UI.spinner(self, Vector2(960, UI.frame().y - 100), "LOADING YOUR DECK…")
	var deck := await Game.load_duel_deck()
	spin.queue_free()
	_starting = false
	if deck.has("error"):
		var buttons := [["CLOSE", func(): pass]]
		if deck.get("gate", false):
			buttons.push_front(["DECK EDITOR", func(): Game.go("deck_builder"), UI.BLUE])
		UI.dialog(self, "CAN'T START DUEL", deck.error, buttons, UI.RED)
		return
	if mode == "ffa":   # the lobby (screens/ffa_lobby.gd) joins the queue and starts the match
		Game.go("ffa_lobby")
		return
	if mode == "turf":   # pick a boss (screens/turf_defense.gd), then quick match
		Game.go("turf_defense")
		return
	# The server runs the match (and decides who goes first)
	_starting = true
	_spin = UI.spinner(self, Vector2(960, UI.frame().y - 100), "STARTING MATCH…")
	var arena := ArenaRoulette.random_id()
	_arena = ArenaRoulette.spin(self, arena, Vector2(1460, UI.low(784, 568)), false, false, mode != "challenge")   # (the weekly challenge keeps its own rules)
	var why := await Game.request_cpu_match(false, difficulty, mode == "challenge", arena)
	if why != "":
		on_online_error(why)
		return
	# mp:start normally arrives within a second; an older server doesn't know CPU matches
	await get_tree().create_timer(12.0).timeout
	if is_inside_tree() and _starting:
		on_online_error("The server didn't start the match. It may need updating (git pull, then restart alleyway-backend).")


## Easy / Normal / Hard for VS CPU; "" when cancelled. Rewards scale with it on the server.
func _pick_difficulty() -> String:
	var choice := [""]
	var rewards := "" if Game.offline else "

Easy pays half rewards, Hard pays 50% more."
	if int(Game.player.get("wins", 0)) == 0:
		rewards += "\n\nFirst time out? Start with Easy."
	UI.dialog(self, "CHOOSE DIFFICULTY",
		"Easy: a forgetful CPU that misses chances.
Normal: the standard CPU.
Hard: sacrifices cleverly and trades up." + rewards,
		[["EASY", func(): choice[0] = "easy", UI.GREEN], ["NORMAL", func(): choice[0] = "normal", UI.BLUE],
		["HARD", func(): choice[0] = "hard", UI.RED], ["CANCEL", func(): choice[0] = "cancel"]], Color("b388ff"))
	var tree := get_tree()
	while choice[0] == "":
		await tree.process_frame
		if not is_inside_tree():   # (the screen was left: nothing to start)
			return ""
	return "" if choice[0] == "cancel" else choice[0]


## Offline: which deck to play with, of your own (as this device last saw them) and every clan's starter. {} if none was picked.
func _pick_deck() -> Dictionary:
	var decks := NearDecks.all()
	if decks.size() < 2:
		return decks[0] if not decks.is_empty() else {}
	var choice := [-1]
	var veil := UI.dialog(self, "CHOOSE YOUR DECK", "", [["CANCEL", func(): choice[0] = -2]], UI.GOLD)
	var p: Control = veil.get_child(0)
	var col: VBoxContainer = p.get_child(0)
	var across := mini(6, decks.size())
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size = Vector2(across * 216 + 14, 300 if decks.size() <= 6 else 620)
	var grid := GridContainer.new()
	grid.columns = across
	for k in ["h_separation", "v_separation"]:
		grid.add_theme_constant_override(k, 16)
	scroll.add_child(grid)
	col.add_child(scroll)
	col.move_child(scroll, 1)
	for i in decks.size():
		var d: Dictionary = decks[i]
		var tint: Color = CardDB.clan(d.clan).get("color", UI.GOLD)
		var b := UI.button("", func():
			choice[0] = i
			UI.pop_close(veil, p), Vector2(200, 296), tint)
		var art := UI.texture_rect(CardDB.art(d.leader if d.leader != "" else d.deck[0]), Vector2(150, 212))
		art.position = Vector2(25, 14)
		art.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(art)
		for line in [[str(d.name).to_upper(), 232, 19, Color.WHITE, true], ["YOUR DECK" if d.own else str(CardDB.clan(d.clan).get("name", "")), 262, 16, tint, false]]:
			var l := UI.label(line[0], line[2], line[3], line[4])
			l.position = Vector2(8, line[1])
			l.size = Vector2(184, 26)
			l.clip_text = true
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			b.add_child(l)
		grid.add_child(b)
	p.reset_size()
	p.position = (UI.frame() - p.get_combined_minimum_size()) / 2
	p.pivot_offset = p.get_combined_minimum_size() / 2
	var tree := get_tree()
	while choice[0] == -1:
		await tree.process_frame
		if not is_inside_tree():
			return {}
	return decks[choice[0]] if choice[0] >= 0 else {}


## mp:start for the CPU match: the duel opens once the arena has landed.
func on_online_start(_data) -> void:
	if _arena and is_instance_valid(_arena) and not _arena.done:
		await _arena.landed
	Game.go("duel")


## mp:error while starting a CPU match (net.gd calls this on the current screen).
func on_online_error(message: String) -> void:
	if _spin and is_instance_valid(_spin):
		_spin.queue_free()
	_spin = null
	if _arena and is_instance_valid(_arena):
		_arena.queue_free()
	_arena = null
	_starting = false
	UI.dialog(self, "CAN'T START DUEL", message, [["CLOSE", func(): pass]], UI.RED)
