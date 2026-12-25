extends RefCounted
## A deck's record (backend/economy/deckRecords.js, on every deck of GET /api/deck): how often it wins, its last ten
## matches and how it does against each clan, players apart from CPUs. open() shows all of it; line() and pips() are the
## short of it for the Deck Builder, the profile and the plate shown while finding a match.

const ENOUGH := 3        # a clan met fewer times than this says nothing yet
const WON := Color("4fd06a")
const LOST := Color("ff5264")
const DREW := Color("9aa4c4")
const KINDS := [["all", "ALL"], ["players", "PLAYERS"], ["cpu", "CPU & GHOSTS"]]


static func _n(d: Dictionary, k: String) -> int:
	return int(d.get(k, 0)) if d.get(k) != null else 0


static func percent(d: Dictionary) -> int:
	return roundi(100.0 * _n(d, "wins") / maxi(1, _n(d, "games")))


## "7 – 4" won and lost, and draws when there are any ("7 – 4 – 1").
static func score(d: Dictionary) -> String:
	var draws := _n(d, "draws")
	return "%d – %d%s" % [_n(d, "wins"), maxi(0, _n(d, "games") - _n(d, "wins") - draws), " – %d" % draws if draws > 0 else ""]


## "12 matches  ·  58% won" (or "No matches yet").
static func line(d: Dictionary) -> String:
	var g := _n(d, "games")
	return "No matches yet" if g == 0 else "%d match%s  ·  %d%% won" % [g, "" if g == 1 else "es", percent(d)]


## Its last matches, oldest first: a chip each, W, L or D.
static func pips(d: Dictionary, px := 22.0) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", int(px * 0.2))
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for r in str(d.get("recent", "")):
		var col: Color = {"W": WON, "L": LOST}.get(r, DREW)
		var chip := Panel.new()
		chip.custom_minimum_size = Vector2(px, px * 1.16)
		chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		chip.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		chip.add_theme_stylebox_override("panel", UI.box(Color(col, 0.9) if r == "W" else Color(col.darkened(0.55), 0.9), col, 2, 4))
		var l := UI.label(r, int(px * 0.72), Color(0.02, 0.09, 0.04) if r == "W" else col.lightened(0.35), true)
		l.set_anchors_preset(Control.PRESET_FULL_RECT)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		chip.add_child(l)
		row.add_child(chip)
	return row


## The run it's on, from its last matches: 3 won in a row is 3, two lost -2.
static func streak(d: Dictionary) -> int:
	var s := str(d.get("recent", ""))
	if s == "" or s[-1] == "D":
		return 0
	var n := 0
	for i in range(s.length() - 1, -1, -1):
		if s[i] != s[-1]:
			break
		n += 1
	return n if s[-1] == "W" else -n


## Against each clan it has met: [{clan, games, wins, draws}], the best first. kind: "all", "players" or "cpu".
static func against(d: Dictionary, kind := "all") -> Array:
	var by := {}
	for m in d.get("matchups", []) if d.get("matchups") is Array else []:
		if not m is Dictionary or kind != "all" and m.get("kind") != kind:
			continue
		var c: Dictionary = by.get_or_add(str(m.get("clan", "")), {"clan": str(m.get("clan", "")), "games": 0, "wins": 0, "draws": 0})
		for k in ["games", "wins", "draws"]:
			c[k] += _n(m, k)
	var out: Array = by.values().filter(func(c): return c.games > 0)
	out.sort_custom(func(a, b): return percent(a) > percent(b) if percent(a) != percent(b) else a.games > b.games)
	return out


## The clans it does best and worst against, once it has met them ENOUGH times: {best, worst} ({} where there's none:
## a best is one it beats more than half the time, a worst one that beats it more than half).
static func extremes(d: Dictionary, kind := "all") -> Dictionary:
	var met := against(d, kind).filter(func(c): return c.games >= ENOUGH)
	return {"best": met[0] if not met.is_empty() and percent(met[0]) > 50 else {},
		"worst": met[-1] if not met.is_empty() and percent(met[-1]) < 50 else {}}


## A line about one of those: its emblem, what it is, the clan and how often it's beaten.
static func call_out(what: String, c: Dictionary, col: Color, px := 20) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var clan := CardDB.clan(c.clan)
	row.add_child(UI.label(what, px, col, true))
	row.add_child(UI.texture_rect(UI.clan_emblem(c.clan), Vector2(px * 1.6, px * 1.6)))
	row.add_child(UI.label("%s  %d%%" % [str(clan.get("name", c.clan.capitalize())).to_upper(), percent(c)], px, clan.get("color", Color.WHITE), true))
	return row


## All of it, over the screen. on_reset: called once the record has been started again.
static func open(parent: Control, d: Dictionary, on_reset := Callable()) -> void:
	var name := str(d.get("name", "Deck"))
	var buttons: Array = [["CLOSE", func(): pass, UI.GOLD]]
	if _n(d, "games") > 0:
		buttons.push_front(["START AGAIN", func(): _reset(parent, d, on_reset), UI.RED])
	var dlg := UI.dialog(parent, name.to_upper(), "", buttons, UI.GOLD)
	var p: Control = dlg.get_child(0)
	var col: VBoxContainer = p.get_child(0)
	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 40)
	col.add_child(body)
	col.move_child(body, 1)
	body.add_child(_totals(d))
	body.add_child(_clans(d))
	var note := UI.label("One-on-one matches count here clan by clan. Free-for-alls, Turf Defense and Story Mode only count in the totals.", 16, UI.MUTED)
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(note)
	col.move_child(note, 2)
	await parent.get_tree().process_frame
	if is_instance_valid(p):
		p.reset_size()
		p.position = (UI.frame() - p.size) / 2
		p.pivot_offset = p.size / 2.0


static func _reset(parent: Control, d: Dictionary, done: Callable) -> void:
	UI.dialog(parent, "START ITS RECORD AGAIN?", "%s goes back to no matches played, for when you've rebuilt it. Your own record, clan mastery and veteran cards stay as they are." % str(d.get("name", "This deck")),
		[["START AGAIN", func():
			var r := await Api.request("POST", "/api/deck/%s/record/reset" % d.id)
			if not is_instance_valid(parent):
				return
			if not r.ok:
				UI.toast(parent, r.error, UI.RED)
				return
			d.merge({"games": 0, "wins": 0, "draws": 0, "recent": "", "matchups": []}, true)
			UI.toast(parent, "%s starts again from nothing." % str(d.get("name", "The deck")), UI.GREEN)
			if done.is_valid():
				done.call(), UI.RED], ["CANCEL", func(): pass]], UI.RED)


## The left side: how often it wins on a dial, won and lost, its last matches.
static func _totals(d: Dictionary) -> Control:
	var v := VBoxContainer.new()
	v.custom_minimum_size = Vector2(330, 0)
	v.add_theme_constant_override("separation", 12)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	var games := _n(d, "games")
	var dial := Dial.new()
	dial.custom_minimum_size = Vector2(230, 230)
	dial.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	dial.leader = UI.card_crop(str(d.leader)) if d.get("leader") is String else null
	v.add_child(dial)
	dial.run(percent(d) / 100.0 if games > 0 else 0.0, games > 0)
	for l in [UI.label(score(d) if games > 0 else "NO MATCHES YET", 40 if games > 0 else 28, Color.WHITE, true),
			UI.label("WON – LOST%s  ·  %d PLAYED" % [" – DRAWN" if _n(d, "draws") > 0 else "", games] if games > 0 else "Take it into a match and it shows up here.", 16, UI.MUTED)]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(l)
	if str(d.get("recent", "")) != "":
		var row := pips(d, 26.0)
		row.alignment = BoxContainer.ALIGNMENT_CENTER
		v.add_child(row)
		UI.stagger(row.get_children(), 0.35, 0.05)
		var run := streak(d)
		var says := UI.label("LAST %d%s" % [str(d.recent).length(), "  ·  %d %s IN A ROW" % [absi(run), "WON" if run > 0 else "LOST"] if absi(run) >= 2 else ""], 18,
			WON if run >= 2 else LOST if run <= -2 else UI.MUTED, true)
		says.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(says)
	return v


## The right side: every clan, best first, with a switch for who they were against.
static func _clans(d: Dictionary) -> Control:
	var v := VBoxContainer.new()
	v.custom_minimum_size = Vector2(700, 0)
	v.add_theme_constant_override("separation", 12)
	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 10)
	v.add_child(tabs)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 6)
	var known := CardDB.clans().filter(func(c): return c.id != "neutral")
	list.custom_minimum_size = Vector2(700, 0)
	var room := known.size() * 64.0   # (as tall with one clan met as with all; many clans scroll)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size = Vector2(714, minf(room, UI.low(520, 384)))
	scroll.add_child(list)
	v.add_child(scroll)
	var says := VBoxContainer.new()
	says.add_theme_constant_override("separation", 2)
	says.custom_minimum_size = Vector2(0, 72)
	says.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_child(says)
	var show := func(kind: String):
		for c in list.get_children() + says.get_children():
			c.queue_free()
		var met := against(d, kind)
		for c in met:
			list.add_child(_clan_row(c))
		for c in known:
			if not met.any(func(m): return m.clan == c.id):
				list.add_child(_clan_row({"clan": c.id, "games": 0}))
		UI.stagger(list.get_children().filter(func(c): return not c.is_queued_for_deletion()), 0.0, 0.035)
		var x := extremes(d, kind)
		if not x.best.is_empty():
			says.add_child(call_out("BEST AGAINST", x.best, WON))
		if not x.worst.is_empty():
			says.add_child(call_out("WATCH OUT FOR", x.worst, LOST))
		if says.get_children().all(func(c): return c.is_queued_for_deletion()):
			says.add_child(UI.label("Meet a clan %d times and this says who the deck beats, and who beats it." % ENOUGH if x.best.is_empty() and x.worst.is_empty() and not met.any(func(m): return m.games >= ENOUGH)
				else "Even against everyone so far: no clan has the better of it.", 18, UI.MUTED))
	for k in KINDS:
		var b := UI.button(k[1], func(): pass, Vector2(160 if k[0] != "cpu" else 220, 46), UI.BLUE)
		UI.tab(b)
		b.set_pressed_no_signal(k[0] == "all")
		b.pressed.connect(func():
			for o in tabs.get_children():
				o.set_pressed_no_signal(o == b)
			show.call(k[0]))
		tabs.add_child(b)
	show.call("all")
	return v


## One clan: its emblem and name, a bar of how often it's beaten (a mark at half), the score. Not met yet: dimmed.
static func _clan_row(c: Dictionary) -> Control:
	var clan := CardDB.clan(c.clan)
	var col: Color = clan.get("color", Color("b388ff"))
	var met := _n(c, "games") > 0
	var row := PanelContainer.new()
	row.add_theme_stylebox_override("panel", UI.box(Color(col, 0.10 if met else 0.03), Color(col, 0.35 if met else 0.12), 1, 8))
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	row.add_child(h)
	h.add_child(UI.texture_rect(UI.clan_emblem(c.clan), Vector2(34, 34)))
	var n := UI.label(str(clan.get("name", c.clan.capitalize())).to_upper(), 20, col, true)
	n.custom_minimum_size = Vector2(172, 0)
	n.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	n.clip_text = true
	h.add_child(n)
	if not met:
		h.modulate = Color(1, 1, 1, 0.45)
		var none := UI.label("NOT MET YET", 16, UI.MUTED)
		none.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		h.add_child(none)
		return row
	var pct := percent(c)
	var track := Panel.new()
	track.custom_minimum_size = Vector2(250, 16)
	track.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	track.add_theme_stylebox_override("panel", UI.box(Color(0, 0, 0, 0.55), Color(1, 1, 1, 0.10), 1, 4))
	var fill := Panel.new()
	fill.size = Vector2(maxf(4.0, 250.0 * pct / 100.0), 16)
	fill.add_theme_stylebox_override("panel", UI.box(col, col.lightened(0.35), 1, 4))
	track.add_child(fill)
	UI.grow_bar(fill, 0.1, 0.5)
	var half := ColorRect.new()   # (half: above it, the deck has the better of them)
	half.color = Color(1, 1, 1, 0.55)
	half.position = Vector2(124, -3)
	half.size = Vector2(2, 22)
	track.add_child(half)
	h.add_child(track)
	var pl := UI.label("%d%%" % pct, 22, WON if pct > 50 else LOST if pct < 50 else Color.WHITE, true)
	pl.custom_minimum_size = Vector2(64, 0)
	pl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	h.add_child(pl)
	var sc := UI.label(score(c), 18, Color(0.82, 0.86, 0.98))
	sc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	sc.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(sc)
	return row


## How often it wins, round its leader's picture: won in green from the top, the rest in red.
class Dial extends Control:
	var leader: Texture2D
	var _to := 0.0
	var _on := false
	var _at := 0.0
	var _l: Label

	func run(to: float, on: bool) -> void:
		_to = to
		_on = on
		if leader:
			var pic := UI.texture_rect(leader, custom_minimum_size * 0.62, true)
			pic.position = custom_minimum_size * 0.19
			pic.modulate = Color(0.5, 0.5, 0.62)
			var m := ShaderMaterial.new()
			m.shader = Shader.new()
			m.shader.code = "shader_type canvas_item; uniform float s = 1.0; varying vec2 a; void vertex() { a = VERTEX / s - 0.5; } void fragment() { float r = length(a); COLOR.a *= 1.0 - smoothstep(0.49, 0.5, r); COLOR.rgb *= 1.0 - 0.55 * smoothstep(0.2, 0.5, r); }"
			m.set_shader_parameter("s", custom_minimum_size.x * 0.62)
			pic.material = m
			add_child(pic)
		_l = UI.label("–", 54, Color.WHITE, true)
		_l.set_anchors_preset(Control.PRESET_FULL_RECT)
		_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_l.label_settings.outline_size = 12
		_l.label_settings.outline_color = Color(0.02, 0.02, 0.06, 0.95)
		add_child(_l)
		if on:
			var t := create_tween()
			t.tween_method(func(x: float):
				_at = x
				_l.text = "%d%%" % roundi(100.0 * x * _to)
				queue_redraw(), 0.0, 1.0, 0.8).set_delay(0.15).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)

	func _draw() -> void:
		var c := size / 2.0
		var r := minf(size.x, size.y) / 2.0 - 12.0
		draw_arc(c, r, 0, TAU, 96, Color(0.02, 0.02, 0.05, 0.95), 24.0, true)   # (its ink line)
		draw_arc(c, r, 0, TAU, 96, Color(0.16, 0.17, 0.27) if not _on else Color(0.42, 0.10, 0.16), 17.0, true)
		if not _on:
			return
		var end := -PI / 2.0 + TAU * _to * _at
		if _to * _at > 0.002:
			draw_arc(c, r, -PI / 2.0, end, 96, DeckWon, 17.0, true)
			draw_arc(c, r + 5.0, -PI / 2.0, end, 96, DeckWon.lightened(0.5), 2.5, true)
		for i in 12:   # (notches, like a gauge's)
			var d := Vector2.from_angle(TAU * i / 12.0 - PI / 2.0)
			draw_line(c + d * (r - 8.0), c + d * (r + 8.0), Color(0.02, 0.02, 0.05, 0.8), 2.5, true)

	const DeckWon := Color("4fd06a")
