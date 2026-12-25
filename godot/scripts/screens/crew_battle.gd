extends Screen
## CREW BATTLE (backend/economy/crewBattles.js, GET /api/crews/battle): the week's fight between your crew and another.
## Three attacks each: a match against a rival's own deck, played by the CPU (mp:crew), for up to three stars. The crew with
## more stars when the week ends wins, and everyone who attacked is paid.

const Badge := preload("res://scripts/ui/crew_badge.gd")
const Clash := preload("res://scripts/ui/crew_clash.gd")
const LEFT_W := 1240.0
const RIGHT_W := 560.0
const PLATE_W := 283.0

var _data := {}
var _body: Control
var _tab := "crew"      # the right panel: crew | fights
var _starting := false
var _spin: Label


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "crew"
	var own := UI.tex("bg_crew_battle.jpg") != null
	UI.background(self, "menu_background.jpg" if own else "arena_rooftop.jpg", 0.3 if own else 0.45)
	Game.play_menu_music()
	UI.title(self, "CREW BATTLE", UI.RED)
	var back := UI.back_button(self, func(): Game.go("crew"))
	back.position = Vector2(50, UI.low(26, 7))   # (the panels need the bottom)
	if not needs_server("Crew battles"):
		return
	Net.connect_to_server()
	_load()


func _load(quiet := false) -> void:
	var r := await Api.request("GET", "/api/crews/battle")
	if not is_inside_tree():
		return
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, r.error if r.error != "" else "Couldn't load the battle.", UI.RED)
		return
	_data = r.data
	_build(quiet)


func _build(quiet := false) -> void:
	if _body:
		_body.queue_free()
	_body = Control.new()
	_body.size = UI.frame()
	_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_body)
	if not (_data.get("battle") is Dictionary):
		_none()
		return
	var b: Dictionary = _data.battle
	var top := UI.low(104, 70)
	var tall := UI.low(196, 150)
	var rec: Dictionary = b.get("record", {})
	var clash: Control = Clash.make(b.us, b.them, Vector2(1820, tall), ["%d member%s  ·  %s" % [b.us.members.size(), "" if b.us.members.size() == 1 else "s", _record(rec)],
		"A street gang" if b.gang else "%d member%s" % [_people(b), "" if _people(b) == 1 else "s"]])
	clash.position = Vector2(50, top)
	_body.add_child(clash)
	if quiet:
		clash._at(Clash.meet(int(b.us.stars), int(b.them.stars)))
		clash._count.us.text = str(int(b.us.stars))
		clash._count.them.text = str(int(b.them.stars))
	else:
		clash.play(0.35)
		UI.later(clash, 0.35, func(): Sfx.play("slam", 0.9, -8.0))
	var left := int(Time.get_unix_time_from_datetime_string(str(b.endsAt).left(19)) - Time.get_unix_time_from_system())
	var line := UI.label("ENDS IN %dD %dH   ·   EACH SIDE'S BEST %d ATTACKS COUNT   ·   MOST STARS WINS" % [maxi(0, left) / 86400, maxi(0, left) % 86400 / 3600, int(b.counted)], 20, Color(1, 1, 1, 0.86), true)
	line.size = Vector2(1920, 30)
	line.position = Vector2(0, top + tall + UI.low(8, 4))
	line.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	line.label_settings.outline_size = 6
	line.label_settings.outline_color = Color(0.02, 0.02, 0.05, 0.85)
	_body.add_child(line)
	var y := top + tall + UI.low(48, 38)
	_rivals(_panel(Rect2(50, y, LEFT_W, UI.frame().y - y - UI.low(24, 14)), Badge.tint(b.them)), b, quiet)
	_side(_panel(Rect2(50 + LEFT_W + 20, y, RIGHT_W, UI.frame().y - y - UI.low(24, 14)), Badge.tint(b.us)), b)


func _people(b: Dictionary) -> int:
	return b.them.members.filter(func(m): return not m.get("hired", false)).size()


func _record(r: Dictionary) -> String:
	var n := int(r.get("wins", 0)) + int(r.get("losses", 0)) + int(r.get("draws", 0))
	return "First battle" if n == 0 else "Won %d of %d battles" % [int(r.wins), n]


func _panel(r: Rect2, accent: Color) -> VBoxContainer:
	var p := UI.glass(UI.panel(accent, Color(0, 0, 0, 0.55)))
	p.position = r.position
	p.custom_minimum_size = r.size
	p.size = r.size
	_body.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", int(UI.low(12, 8)))
	p.add_child(v)
	return v


func _scroll(into: VBoxContainer) -> ScrollContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	into.add_child(s)
	return s


## In no crew: what battles are, and where to find one.
func _none() -> void:
	var p := UI.glass(UI.panel(UI.GOLD, Color(0, 0, 0, 0.55)))
	p.custom_minimum_size = Vector2(860, 0)
	_body.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 22)
	p.add_child(v)
	v.add_child(UI.panel_title("NO CREW, NO BATTLE", 40, UI.GOLD))
	var l := UI.label("Every week your crew is drawn against another. Each member makes three attacks on the rivals' decks, and the crew that takes the most stars wins Karat for everyone who fought.", 24)
	l.custom_minimum_size = Vector2(810, 0)   # (its width first: how tall it is goes by that)
	l.size = Vector2(810, 0)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(l)
	_reward(v)
	var mid := CenterContainer.new()
	mid.add_child(UI.button("FIND A CREW", func(): Game.go("crew"), Vector2(320, 64), UI.GOLD))
	v.add_child(mid)
	var fit := func():
		p.size = p.get_combined_minimum_size()
		p.position = (UI.frame() - p.size) / 2.0
	p.minimum_size_changed.connect(fit)
	fit.call_deferred()


# ── The rivals ───────────────────────────────────────────────────────────────

func _rivals(v: VBoxContainer, b: Dictionary, quiet: bool) -> void:
	var left := int(b.left)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 14)
	v.add_child(h)
	var head := UI.label("PICK A RIVAL" if left > 0 else "YOU'VE MADE YOUR ATTACKS", 30, Color.WHITE, true)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(head)
	h.add_child(_ticks(int(_data.attacks) - left, int(_data.attacks), 30.0))
	h.add_child(UI.label("%d ATTACK%s LEFT" % [left, "" if left == 1 else "S"], 24, UI.GOLD if left > 0 else UI.MUTED, true))
	var s := _scroll(v)
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 14)
	s.add_child(UI.headroom(grid, 8))
	for m in b.them.members:
		grid.add_child(_plate(m, b))
	if not quiet:
		UI.stagger(grid.get_children(), 0.25)
	var need: Array = _data.starMorale
	var rule := HBoxContainer.new()
	rule.alignment = BoxContainer.ALIGNMENT_CENTER
	rule.add_theme_constant_override("separation", 12)
	v.add_child(rule)
	for part in [[1, "for a win"], [2, "with %d Morale left" % int(need[0])], [3, "with %d or more" % int(need[1])]]:
		rule.add_child(Clash.stars(part[0], part[0], 9.0))
		rule.add_child(UI.label(part[1], 18, UI.MUTED))
		var gap := Control.new()
		gap.custom_minimum_size = Vector2(16, 0)
		rule.add_child(gap)


## Attacks made and still to make: a slash each, struck through once it's gone.
func _ticks(made: int, of: int, tall: float) -> Control:
	var c := Control.new()
	c.custom_minimum_size = Vector2(of * tall * 0.62 + 8.0, tall)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.draw.connect(func():
		for i in of:
			var x := i * tall * 0.62
			var pts := PackedVector2Array([Vector2(x + tall * 0.24, tall * 0.08), Vector2(x + tall * 0.62, tall * 0.08), Vector2(x + tall * 0.38, tall * 0.92), Vector2(x, tall * 0.92)])
			var gone := i < made
			c.draw_colored_polygon(pts, Color(0.12, 0.12, 0.18) if gone else UI.RED)
			if not gone:
				c.draw_colored_polygon(PackedVector2Array([pts[0], pts[0].lerp(pts[1], 0.4), pts[3].lerp(pts[2], 0.4), pts[3]]), UI.RED.lightened(0.35))
			pts.append(pts[0])
			c.draw_polyline(pts, Color(0.02, 0.02, 0.05), 3.0, true))
	return c


func _plate(m: Dictionary, b: Dictionary) -> Control:
	var tall := UI.low(282, 236)
	var pic_h := UI.low(154, 104)
	var clan: Dictionary = CardDB.clan(str(m.get("clan", "")))
	var tint: Color = clan.get("color", Badge.tint(b.them))
	var done: bool = m.get("mine") != null
	var p := UI.panel(tint if not done else Color("333355"), Color(0.05, 0.05, 0.1, 0.92))
	p.custom_minimum_size = Vector2(PLATE_W, tall)
	var room := Control.new()
	room.custom_minimum_size = Vector2(PLATE_W, tall)
	room.mouse_filter = Control.MOUSE_FILTER_PASS
	room.clip_contents = true
	var sb: StyleBox = p.get_theme_stylebox("panel").duplicate()
	for side in ["left", "right", "top", "bottom"]:
		sb.set("content_margin_" + side, 0.0)
	p.add_theme_stylebox_override("panel", sb)
	p.add_child(room)
	# Their leader's art behind their face, if it's their own deck
	var art: Texture2D = UI.card_crop(str(m.leader)) if m.get("leader") is String else null
	if art:
		var back := UI.texture_rect(art, Vector2(PLATE_W - 8, pic_h), true)
		back.position = Vector2(4, 4)
		back.modulate = Color(0.62, 0.62, 0.68)
		room.add_child(back)
	else:
		var wash := ColorRect.new()
		wash.color = tint.darkened(0.62)
		wash.position = Vector2(4, 4)
		wash.size = Vector2(PLATE_W - 8, pic_h)
		wash.mouse_filter = Control.MOUSE_FILTER_IGNORE
		room.add_child(wash)
		var mark := UI.texture_rect(UI.clan_emblem(str(m.get("clan", ""))), Vector2(pic_h, pic_h) * 0.86)
		mark.position = Vector2(PLATE_W - pic_h * 0.92, pic_h * 0.09)
		mark.modulate = Color(1, 1, 1, 0.30)
		room.add_child(mark)
	var face := UI.texture_rect(UI.avatar(m.get("avatar")), Vector2(pic_h, pic_h) * 0.90, true)
	face.position = Vector2(12, pic_h * 0.07 + 2)
	room.add_child(face)
	var edge := Control.new()
	edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	edge.draw.connect(func():
		edge.draw_rect(Rect2(face.position, face.size), Color(0.02, 0.02, 0.05), false, 6.0)
		edge.draw_rect(Rect2(face.position, face.size).grow(-2.0), tint.lightened(0.3), false, 2.0)
		edge.draw_line(Vector2(4, pic_h + 4), Vector2(PLATE_W - 4, pic_h + 4), Color(0.02, 0.02, 0.05), 5.0))
	room.add_child(edge)
	# What the crew has got off them so far
	var got := Clash.stars(int(m.get("best", 0)), 3, 11.0)
	got.position = Vector2(PLATE_W - got.size.x - 10, 10)
	got.tooltip_text = "Your crew's best against them: %d of 3 (%d attack%s)" % [int(m.get("best", 0)), int(m.get("tries", 0)), "" if int(m.get("tries", 0)) == 1 else "s"]
	got.mouse_filter = Control.MOUSE_FILTER_PASS
	room.add_child(got)
	var name_l := UI.label(str(m.username), 24, Color.WHITE, true)
	name_l.position = Vector2(14, pic_h + 8)
	name_l.size = Vector2(PLATE_W - 28, 32)
	name_l.clip_text = true
	name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	room.add_child(name_l)
	var what := "%s%s" % ["" if m.get("level") == null else "Lv.%d  ·  " % int(m.level), str(clan.get("name", "")) + (" starter" if m.get("hired", false) or m.get("standin", false) else "")]
	var deck := UI.label(what, 17, tint.lightened(0.35))
	deck.position = Vector2(14, pic_h + 39)
	deck.size = Vector2(PLATE_W - 28, 24)
	deck.clip_text = true
	room.add_child(deck)
	var by := tall - UI.low(62, 58)
	if done:
		var n := int(m.mine)
		var say := UI.label("YOU TOOK" if n > 0 else "THEY HELD YOU OFF", 20, UI.GOLD if n > 0 else UI.MUTED, true)
		say.position = Vector2(14, by + 12)
		room.add_child(say)
		if n > 0:
			var took := Clash.stars(n, n, 12.0)
			took.position = Vector2(108, by + 11)
			room.add_child(took)
		face.modulate = Color(0.6, 0.6, 0.66)
		return p
	var go := UI.button("ATTACK", func(): _ask(m, b, p), Vector2(PLATE_W - 28, UI.low(50, 48)), UI.RED)
	go.position = Vector2(14, by)
	go.disabled = int(b.left) <= 0
	room.add_child(go)
	p.pivot_offset = Vector2(PLATE_W, tall) / 2.0
	return p


func _ask(m: Dictionary, b: Dictionary, plate: Control) -> void:
	if _starting:
		return
	var need: Array = _data.starMorale
	var left := int(b.left)
	UI.dialog(self, "ATTACK %s?" % str(m.username).to_upper(),
		"You play %s, run by the CPU. Win for a star: two with %d Morale left, three with %d.\n\nIt uses %s.\nQuitting counts as a loss." % [
			"their own deck" if m.get("leader") is String else "a %s starter deck" % str(CardDB.clan(str(m.get("clan", ""))).get("name", "")), int(need[0]), int(need[1]),
			"one of your %d attacks left" % left if left > 1 else "your last attack this week"],
		[["ATTACK", func(): _attack(m, plate), UI.RED], ["NOT YET", func(): pass]], UI.RED)


func _attack(m: Dictionary, plate: Control) -> void:
	if _starting:
		return
	if not Net.send("mp:crew", {"target": str(m.id)}):
		UI.toast(self, "Not connected yet. Try again in a moment.", UI.RED)
		return
	_starting = true
	Sfx.play("slam", 0.85, -3.0)
	Game.buzz(30)
	if is_instance_valid(plate):
		plate.z_index = 5
		var t := plate.create_tween()
		t.tween_property(plate, "scale", Vector2.ONE * 1.12, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(plate, "scale", Vector2.ONE * 1.04, 0.2)
	_spin = UI.spinner(self, Vector2(960, UI.frame().y - 90), "STARTING THE ATTACK…")
	await get_tree().create_timer(15.0).timeout
	if is_inside_tree() and _starting:
		on_online_error("The server didn't start the match. Try again in a moment.")


## mp:start (net.gd calls this on the current screen).
func on_online_start(_start) -> void:
	await get_tree().create_timer(0.45).timeout
	Game.go("duel")


func on_online_error(message: String) -> void:
	_starting = false
	if _spin and is_instance_valid(_spin):
		_spin.queue_free()
	_spin = null
	UI.dialog(self, "NO ATTACK", message, [["CLOSE", func(): _load(true)]], UI.RED)


# ── Your crew, what's happened, pay ──────────────────────────────────────────

func _side(v: VBoxContainer, b: Dictionary) -> void:
	_reward(v)
	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 10)
	v.add_child(tabs)
	for t in [["crew", "YOUR CREW"], ["fights", "FIGHTS"]]:
		tabs.add_child(UI.button(t[1], func():
			_tab = t[0]
			_build(true), Vector2(200, 48), UI.GOLD if _tab == t[0] else UI.BLUE))
	var s := _scroll(v)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 6)
	s.add_child(list)
	if _tab == "crew":
		for m in b.us.members:
			_member(list, m, b)
	else:
		for x in b.log:
			_fight(list, x, b)
		if b.log.is_empty():
			_text(list, "Nobody has attacked yet. Be the first.", 22, UI.MUTED, true)
	var pays: Dictionary = _data.pays
	_text(v, "When the week ends, everyone who attacked gets %d Karat for a win, %d for a draw, %d for a loss. Beating one of them online, Casual or Ranked, is a star too (up to %d)." % [int(pays.win), int(pays.draw), int(pays.loss), int(_data.streetMax)], 17, UI.MUTED)


func _text(into: Control, words: String, px: int, col := Color.WHITE, centre := false) -> Label:
	var l := UI.label(words, px, col)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	if centre:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	into.add_child(l)
	return l


func _member(list: VBoxContainer, m: Dictionary, b: Dictionary) -> void:
	var me := str(m.id) == str(Game.player.get("id", ""))
	var p := UI.panel(Badge.tint(b.us) if me else Color("333355"), Color(0.1, 0.1, 0.18, 0.62))
	list.add_child(p)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	p.add_child(h)
	h.add_child(UI.texture_rect(UI.avatar(m.get("avatar")), Vector2(46, 46), true))
	var n := UI.label(str(m.username) + ("  (you)" if me else ""), 22, Color.WHITE, true)
	n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	n.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	n.clip_text = true
	h.add_child(n)
	var made := _ticks(int(m.made), int(_data.attacks), 26.0)
	made.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	made.tooltip_text = "%d of %d attacks made" % [int(m.made), int(_data.attacks)]
	made.mouse_filter = Control.MOUSE_FILTER_PASS
	h.add_child(made)
	var one := Clash.stars(1, 1, 11.0)
	one.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(one)
	var got := UI.label(str(int(m.stars)), 28, UI.GOLD if int(m.stars) > 0 else UI.MUTED, true)
	got.custom_minimum_size = Vector2(34, 0)
	got.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(got)


func _fight(list: VBoxContainer, x: Dictionary, b: Dictionary) -> void:
	var ours: bool = x.side == "us"
	var c: Dictionary = b.us if ours else b.them
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 10)
	list.add_child(h)
	h.add_child(Badge.make(c, 40))
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 0)
	h.add_child(v)
	var n := int(x.stars)
	var words := "%s beat %s online" % [x.who, x.target] if x.kind == "street" else "%s beat %s" % [x.who, x.target] if n > 0 else "%s held off %s" % [x.target, x.who]
	var l := UI.label(words, 20, Color.WHITE if ours else Color(1, 1, 1, 0.8))
	l.clip_text = true
	l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	v.add_child(l)
	v.add_child(UI.label(UI.ago(x.at), 16, UI.MUTED))
	if n > 0:
		var got := Clash.stars(n, n, 10.0)
		got.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		h.add_child(got)


## A battle that's over, not paid yet.
func _reward(v: VBoxContainer) -> void:
	if not (_data.get("reward") is Dictionary):
		return
	var w: Dictionary = _data.reward.weeks[0]
	var words: String = {"win": "LAST BATTLE WON", "draw": "LAST BATTLE DRAWN", "loss": "LAST BATTLE LOST"}.get(w.result, "LAST BATTLE")
	var col: Color = {"win": UI.GREEN, "loss": UI.RED}.get(w.result, UI.GOLD)
	var strip: Control = Clash.make(w.us, w.them, Vector2(RIGHT_W - 48, 74))
	var mid := CenterContainer.new()
	mid.add_child(strip)
	var head := UI.label("%s  ·  %s" % [words, str(w.them.name).to_upper()], 20, col, true)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.clip_text = true
	v.add_child(head)
	v.add_child(mid)
	strip.play(0.6)
	v.add_child(UI.button("CLAIM %d KARAT" % int(_data.reward.karat), _claim, Vector2(0, 58), UI.GREEN))


func _claim() -> void:
	var r := await Api.request("POST", "/api/crews/battle/claim")
	if not is_inside_tree():
		return
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, r.error if r.error != "" else "That didn't work.", UI.RED)
		return
	if r.data.get("newKarat") != null:
		Game.player.karat = int(r.data.newKarat)
	Sfx.play("karat")
	UI.toast(self, "+%d KARAT" % int(r.data.get("karat", 0)), UI.GOLD)
	_load(true)
