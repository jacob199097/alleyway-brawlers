extends Screen
## CREWS (backend/economy/crews.js, GET /api/crews): the players you run with. The influence you win on the turf map
## counts for your crew too: towards the week's goal, which pays everyone who put enough in, and towards its standing
## among the crews and the districts it runs. In no crew: start one, or join one.

const Badge := preload("res://scripts/ui/crew_badge.gd")
const Clash := preload("res://scripts/ui/crew_clash.gd")
const LEFT := Rect2(60, 0, 700, 0)
const RIGHT := Rect2(790, 0, 1070, 0)   # (how high they stand: _panel)

var _data := {}
var _body: Control           # both panels, built again whenever something changed
var _tab := "members"        # your crew's right panel: members | crews
var _look := {"color": Badge.COLORS[5], "shape": 0, "tag": "TAG", "name": ""}   # the one being made or changed
var _words := ""             # what was searched for
var _busy := false


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "social"
	UI.background(self, "menu_background.jpg", 0.1)
	Game.play_menu_music()
	UI.title(self, "CREWS")
	UI.back_button(self, func(): Game.go("social"))
	if not needs_server("Crews"):
		return
	_load()


func _load() -> void:
	var r := await Api.request("GET", "/api/crews")
	if not is_inside_tree():
		return
	if not r.ok or not (r.data is Dictionary):
		UI.toast(self, r.error if r.error != "" else "Couldn't load your crew.", UI.RED)
		return
	_data = r.data
	_build()


func _build() -> void:
	if _body:
		_body.queue_free()
	_body = Control.new()
	_body.size = UI.frame()
	_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_body)
	if _data.get("crew") is Dictionary:
		Game.player.crew = {"name": _data.crew.name, "tag": _data.crew.tag, "color": _data.crew.color, "shape": _data.crew.shape}
		_yours(_data.crew)
	else:
		Game.player.crew = null
		_start_one()


## Asks the server for something, says how it went, and shows the crew as it is now.
func _do(method: String, path: String, body := {}, done := "") -> Dictionary:
	if _busy:
		return {}
	_busy = true
	var r := await Api.request(method, path, body)
	_busy = false
	if not is_inside_tree():
		return {}
	if not r.ok:
		UI.toast(self, r.error if r.error != "" else "That didn't work.", UI.RED)
		return {}
	if done != "":
		UI.toast(self, done, UI.GREEN)
	await _load()
	return r.data if r.data is Dictionary else {}


# ── Pieces ───────────────────────────────────────────────────────────────────

func _panel(r: Rect2, accent := Color(1, 1, 1, 0.14)) -> VBoxContainer:
	var p := UI.glass(UI.panel(accent, Color(0, 0, 0, 0.55)))
	p.position = Vector2(r.position.x, UI.low(130, 92))
	p.custom_minimum_size = Vector2(r.size.x, UI.low(840, 676))
	p.size = p.custom_minimum_size
	_body.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	p.add_child(v)
	return v


func _scroll(into: VBoxContainer) -> VBoxContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	into.add_child(s)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.add_child(v)
	return v


func _text(into: Control, words: String, px: int, col := Color.WHITE, heading := false, centre := false) -> Label:
	var l := UI.label(words, px, col, heading)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	if centre:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	into.add_child(l)
	return l


func _row(into: Control, accent := Color("333355")) -> HBoxContainer:
	var p := UI.panel(accent, Color(0.1, 0.1, 0.18, 0.62))
	into.add_child(p)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 16)
	p.add_child(h)
	return h


func _names(row: HBoxContainer, big: String, small: String, col := UI.MUTED) -> void:
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(v)
	v.add_child(UI.label(big, 26, Color.WHITE, true))
	if small != "":
		v.add_child(UI.label(small, 18, col))


# ── Your crew ────────────────────────────────────────────────────────────────

func _yours(c: Dictionary) -> void:
	var col := Badge.tint(c)
	var v := _panel(LEFT, col)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 22)
	v.add_child(top)
	var tight := UI.cut() > 100.0   # (a phone: the explaining makes way)
	top.add_child(Badge.make(c, 104 if tight else 150))
	var head := VBoxContainer.new()
	head.alignment = BoxContainer.ALIGNMENT_CENTER
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	_text(head, str(c.name), 44, Color.WHITE, true)
	head.add_child(UI.label("%d of %d members  ·  %s" % [c.members.size(), int(_data.max), "anyone can join" if c.open else "by invite or request"], 19, UI.MUTED))
	head.add_child(UI.label("#%d OF %d CREWS THIS WEEK" % [int(c.rank), int(c.crews)] if c.get("rank") != null else "NO INFLUENCE YET THIS WEEK", 24, col.lightened(0.3), true))
	if not c.runs.is_empty():
		_text(v, "RUNS  %s" % ", ".join(c.runs), 20, UI.GOLD, true)
	_goal(v, int(c.points), col)
	_reward(v)
	_battle(v)
	var gap := Control.new()
	gap.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(gap)
	if not tight:
		_text(v, "Every match that wins influence on the turf map wins the same for your crew: online, Turf Defense and VS CPU. The most influence in a district runs it.", 17, UI.MUTED)
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 12)
	v.add_child(foot)
	foot.add_child(UI.button("TURF MAP", func(): Game.go("territory"), Vector2(210, 56), UI.GOLD))
	if c.role == "boss":
		foot.add_child(UI.button("BADGE & DOOR", _edit.bind(c), Vector2(230, 56), UI.BLUE))
	foot.add_child(UI.button("LEAVE", _leave.bind(c), Vector2(180, 56), UI.RED))

	var w := _panel(RIGHT)
	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 12)
	w.add_child(tabs)
	for t in [["members", "MEMBERS"], ["crews", "ALL CREWS"]]:
		var b := UI.button(t[1], func():
			_tab = t[0]
			_build(), Vector2(220, 52), UI.GOLD if _tab == t[0] else UI.BLUE)
		tabs.add_child(b)
	if _tab == "crews":
		_crews(w, false)
		return
	if c.role != "member":
		var asking := LineEdit.new()
		asking.placeholder_text = "Username to invite…"
		asking.custom_minimum_size = Vector2(330, 52)
		asking.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tabs.add_child(asking)
		var ask := func():
			var who := asking.text.strip_edges()
			if who != "":
				_do("POST", "/api/crews/invite", {"username": who}, "%s is invited." % who)
		asking.text_submitted.connect(func(_t): ask.call())
		tabs.add_child(UI.button("+ INVITE", ask, Vector2(160, 52), UI.GREEN))
	var list := _scroll(w)
	for r in c.get("requests", []):
		var h := _row(list, UI.GOLD)
		h.add_child(UI.texture_rect(UI.avatar(r.get("avatar")), Vector2(56, 56), true))
		_names(h, str(r.username), "Lv.%d  ·  Wants to join" % int(r.level), UI.GOLD)
		h.add_child(UI.button("✓ LET IN", func(): _do("POST", "/api/crews/requests/%s" % r.id, {"yes": true}, "%s is in." % r.username), Vector2(170, 52), UI.GREEN))
		h.add_child(UI.button("✕", func(): _do("POST", "/api/crews/requests/%s" % r.id, {"yes": false}), Vector2(60, 52), UI.RED))
	for m in c.members:
		_member(list, m, c, col)
	for r in c.get("invites", []):
		var h := _row(list)
		h.add_child(UI.texture_rect(UI.avatar(r.get("avatar")), Vector2(56, 56), true))
		_names(h, str(r.username), "Invited: hasn't answered yet")
		h.add_child(UI.button("TAKE BACK", func(): _do("POST", "/api/crews/requests/%s" % r.id, {"yes": false}), Vector2(170, 52)))
	UI.stagger(list.get_children())


## Karat waiting from a finished week (also for someone who has left their crew since).
func _reward(v: VBoxContainer) -> void:
	if _data.get("reward") is Dictionary:
		v.add_child(UI.button("GOAL REACHED  ·  CLAIM %d KARAT" % int(_data.reward.karat), _claim, Vector2(0, 58), UI.GREEN))


## This week's battle with another crew, in short (screens/crew_battle.gd): the score, and a way in.
func _battle(v: VBoxContainer) -> void:
	if not (_data.get("battle") is Dictionary) or not (_data.battle.get("us") is Dictionary):   # (a server without them)
		return
	var b: Dictionary = _data.battle
	var strip: Control = Clash.make(b.us, b.them, Vector2(LEFT.size.x - 44, UI.low(88, 74)))
	v.add_child(strip)
	strip.play(0.5)
	var words := "CREW BATTLE  ·  CLAIM %d KARAT" % int(b.reward) if int(b.reward) > 0 else "CREW BATTLE  ·  %s" % ("%d ATTACK%s LEFT" % [int(b.left), "" if int(b.left) == 1 else "S"] if int(b.left) > 0 else "SEE HOW IT'S GOING")
	v.add_child(UI.button(words, func(): Game.go("crew_battle"), Vector2(0, 58), UI.GREEN if int(b.reward) > 0 else UI.RED))


## The week's goal: how far the crew is, and what each step pays.
func _goal(v: VBoxContainer, points: int, col: Color) -> void:
	var goals: Array = _data.goals
	var most := float(goals.back().at)
	var left := int(Time.get_unix_time_from_datetime_string(str(_data.endsAt).left(19)) - Time.get_unix_time_from_system())
	v.add_child(HSeparator.new())
	var h := HBoxContainer.new()
	v.add_child(h)
	var name_l := UI.label("THIS WEEK'S GOAL", 24, UI.GOLD, true)
	name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(name_l)
	h.add_child(UI.label("%dd %dh left" % [maxi(0, left) / 86400, maxi(0, left) % 86400 / 3600], 20, UI.MUTED))
	var bar := Control.new()
	bar.custom_minimum_size = Vector2(0, 92)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(bar)
	var st := {"p": 0.0}
	bar.draw.connect(func():
		var f := UI.font_of("title")
		var wide := bar.size.x
		bar.draw_rect(Rect2(0, 8, wide, 30), Color(0.02, 0.02, 0.05, 0.9))
		bar.draw_rect(Rect2(0, 8, wide * minf(1.0, st.p / most), 30), col)
		bar.draw_rect(Rect2(0, 8, wide * minf(1.0, st.p / most), 9), col.lightened(0.35))
		bar.draw_rect(Rect2(0, 8, wide, 30), Color(1, 1, 1, 0.25), false, 2.0)
		for g in goals:
			var x: float = wide * float(g.at) / most
			var got: bool = st.p >= float(g.at)
			bar.draw_line(Vector2(x - 1.5, 4), Vector2(x - 1.5, 42), UI.GOLD if got else Color(1, 1, 1, 0.6), 3.0)
			var words := "%d" % int(g.at)
			var pays := "%d KARAT" % int(g.karat)
			for line in [[words, 58, 20, Color.WHITE if got else UI.MUTED], [pays, 80, 18, UI.GOLD if got else UI.MUTED]]:
				var w := f.get_string_size(line[0], HORIZONTAL_ALIGNMENT_LEFT, -1, line[2]).x
				bar.draw_string(f, Vector2(clampf(x - w / 2.0, 0.0, wide - w), line[1]), line[0], HORIZONTAL_ALIGNMENT_LEFT, -1, line[2], line[3])
		var mine := "%d" % int(st.p)
		bar.draw_string_outline(f, Vector2(10, 31), mine, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, 6, Color(0, 0, 0, 0.8))
		bar.draw_string(f, Vector2(10, 31), mine, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color.WHITE))
	bar.create_tween().tween_method(func(x: float):
		st.p = x
		bar.queue_redraw(), 0.0, float(points), 0.9).set_delay(0.25).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if UI.cut() > 100.0 and _data.get("reward") is Dictionary:
		return
	_text(v, "Paid when the week ends to every member who put in %d or more. The week's top crew gets %d Karat each on top." % [int(_data.minOwn), int(_data.topKarat)], 17, UI.MUTED)


func _member(list: VBoxContainer, m: Dictionary, c: Dictionary, col: Color) -> void:
	var me := str(m.id) == str(Game.player.get("id", ""))
	var h := _row(list, col if me else Color("333355"))
	h.add_child(UI.texture_rect(UI.avatar(m.get("avatar")), Vector2(60, 60), true))
	var role: String = {"boss": "Boss", "captain": "Captain"}.get(m.role, "Member")
	_names(h, str(m.username) + ("  (you)" if me else ""), "%s  ·  Lv.%d  ·  %s" % [role, int(m.level), "Online" if m.online else "Offline"], UI.GREEN if m.online else UI.MUTED)
	if m.role in ["boss", "captain"]:
		h.add_child(UI.icon("crown" if m.role == "boss" else "star", 44))
	var enough := int(m.points) >= int(_data.minOwn)
	var pts := UI.label("+%d" % int(m.points), 32, UI.GOLD if enough else UI.MUTED, true)
	pts.tooltip_text = "Influence won for the crew this week%s" % ("" if enough else " (%d to be paid)" % int(_data.minOwn))
	pts.mouse_filter = Control.MOUSE_FILTER_PASS
	pts.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(pts)
	if me:
		return
	h.add_child(UI.button("PROFILE", func():
		Game.view_player_id = str(m.id)
		Game.go("profile"), Vector2(140, 52)))
	if (c.role == "boss" and m.role != "boss") or (c.role == "captain" and m.role == "member"):
		h.add_child(UI.button("⋯", _manage.bind(m, c), Vector2(60, 52), UI.GOLD))


func _manage(m: Dictionary, c: Dictionary) -> void:
	var path := "/api/crews/members/%s" % m.id
	var options: Array = []
	if c.role == "boss":
		if m.role == "captain":
			options.append(["MAKE MEMBER", func(): _do("POST", path, {"role": "member"}, "%s is a member again." % m.username), UI.BLUE])
		else:
			options.append(["MAKE CAPTAIN", func(): _do("POST", path, {"role": "captain"}, "%s is a captain." % m.username), UI.GOLD])
		options.append(["MAKE BOSS", func(): UI.dialog(self, "HAND OVER THE CREW?", "%s becomes the boss, and you a captain." % m.username,
			[["HAND OVER", func(): _do("POST", path, {"role": "boss"}, "%s runs the crew now." % m.username), UI.RED], ["CANCEL", func(): pass]]), UI.RED])
	options.append(["KICK", func(): _do("POST", path, {"kick": true}, "%s is out." % m.username), UI.RED])
	options.append(["CANCEL", func(): pass])
	UI.dialog(self, str(m.username).to_upper(), "Captains can invite players, let people in and kick members." if c.role == "boss" else "Kick them from the crew?", options)


func _claim() -> void:
	var r := await _do("POST", "/api/crews/claim")
	if r.is_empty():
		return
	if r.get("newKarat") != null:
		Game.player.karat = int(r.newKarat)
	Sfx.play("karat")
	UI.toast(self, "+%d KARAT" % int(r.get("karat", 0)), UI.GOLD)


func _leave(c: Dictionary) -> void:
	var last: bool = c.members.size() == 1
	UI.dialog(self, "LEAVE %s?" % str(c.name).to_upper(), "You're the last one in: the crew ends, with its name and its week." if last else "The influence you won for it stays with the crew." + (" The longest-serving captain, or member, becomes the boss." if c.role == "boss" else ""),
		[["LEAVE", func():
			var r := await _do("POST", "/api/crews/leave", {}, "You left %s." % c.name)
			if r.get("newKarat") != null:
				Game.player.karat = int(r.newKarat), UI.RED], ["STAY", func(): pass]])


# ── Making one, or changing its badge ────────────────────────────────────────

func _start_one() -> void:
	var v := _panel(LEFT, UI.GOLD)
	_text(v, "START A CREW", 34, UI.GOLD, true, true)
	_reward(v)
	_look.erase("open")
	var preview := _designer(v, true)
	var gap := Control.new()
	gap.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(gap)
	_text(v, "Up to %d players. Influence you win on the turf map counts for the crew: a goal everyone adds to each week, and districts to run." % int(_data.max), 17, UI.MUTED)
	v.add_child(UI.button("START IT", func():
		_do("POST", "/api/crews", {"name": _look.name, "tag": preview.crew.tag if _look.tag != "TAG" else "", "color": _look.color, "shape": _look.shape, "open": _look.get("open", true)}, "Your crew's on the map."), Vector2(0, 66), UI.GREEN))
	var w := _panel(RIGHT)
	for i in _data.get("invites", []):
		var h := _row(w, UI.GOLD)
		h.add_child(Badge.make(i, 60))
		_names(h, str(i.name), "Wants you in  ·  %d members" % int(i.members), UI.GOLD)
		h.add_child(UI.button("✓ JOIN", func(): _do("POST", "/api/crews/%s/join" % i.id, {}, "You're in %s." % i.name), Vector2(170, 52), UI.GREEN))
		h.add_child(UI.button("✕", func(): _do("POST", "/api/crews/%s/decline" % i.id), Vector2(60, 52), UI.RED))
	_crews(w, true)


## Picks a badge (and, for a new crew, its name and tag): changes _look as it goes. → the badge shown.
func _designer(v: VBoxContainer, fresh: bool) -> Control:
	var mid := CenterContainer.new()
	v.add_child(mid)
	var preview := Badge.make(_look, 170)
	mid.add_child(preview)
	if fresh:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 12)
		v.add_child(h)
		var name_e := LineEdit.new()
		name_e.placeholder_text = "Crew name"
		name_e.max_length = 20
		name_e.text = _look.name
		name_e.custom_minimum_size = Vector2(0, 56)
		name_e.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		name_e.text_changed.connect(func(t): _look.name = t)
		h.add_child(name_e)
		var tag := LineEdit.new()
		tag.placeholder_text = "TAG"
		tag.max_length = 4
		tag.text = _look.tag if _look.tag != "TAG" else ""
		tag.custom_minimum_size = Vector2(130, 56)
		tag.text_changed.connect(func(t: String):
			_look.tag = t.to_upper() if t != "" else "TAG"
			preview.queue_redraw())
		h.add_child(tag)
	for kind in ["color", "shape"]:
		var g := HBoxContainer.new()
		g.alignment = BoxContainer.ALIGNMENT_CENTER
		g.add_theme_constant_override("separation", 8)
		v.add_child(g)
		for i in (Badge.COLORS.size() if kind == "color" else Badge.SHAPES):
			var value = Badge.COLORS[i] if kind == "color" else i
			var b := Button.new()
			b.custom_minimum_size = Vector2(56, 56) if kind == "color" else Vector2(84, 84)
			b.tooltip_text = "Colour %d" % (i + 1) if kind == "color" else "Badge %d" % (i + 1)
			b.focus_mode = Control.FOCUS_NONE
			b.draw.connect(func():
				var on: bool = _look[kind] == value
				var c := Color(str(value)) if kind == "color" else Color(str(_look.color))
				var pts := PackedVector2Array()
				for p in Badge.outline(1 if kind == "color" else i):
					pts.append(b.size / 2.0 + p * b.size.x * (0.4 if on else 0.32))
				b.draw_colored_polygon(pts, c)
				pts.append(pts[0])
				b.draw_polyline(pts, Color.WHITE if on else Color(0, 0, 0, 0.6), 4.0 if on else 2.0, true))
			b.pressed.connect(func():
				Sfx.play("click")
				_look[kind] = value
				preview.queue_redraw()
				for row in v.get_children():
					if row is HBoxContainer:
						for x in row.get_children():
							x.queue_redraw())
			g.add_child(b)
	var door := CenterContainer.new()
	v.add_child(door)
	var say := func() -> String: return "ANYONE CAN JOIN" if _look.get("open", true) else "PLAYERS ASK TO JOIN"
	var toggle: Button
	toggle = UI.button(say.call(), func():
		_look.open = not _look.get("open", true)
		toggle.text = say.call(), Vector2(330, 52), UI.BLUE)
	door.add_child(toggle)
	return preview


func _edit(c: Dictionary) -> void:
	_look = {"name": c.name, "tag": c.tag, "color": c.color, "shape": int(c.shape), "open": c.open}
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.75)
	veil.size = UI.frame()
	add_child(veil)
	var p := UI.panel(Badge.tint(c), Color(0.04, 0.04, 0.1, 0.98))
	p.custom_minimum_size = Vector2(760, 0)
	p.position = Vector2(580, UI.low(200, 60))
	veil.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 16)
	p.add_child(v)
	_designer(v, false)
	var h := HBoxContainer.new()
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	h.add_theme_constant_override("separation", 16)
	v.add_child(h)
	h.add_child(UI.button("SAVE", func():
		UI.pop_close(veil, p)
		_do("PATCH", "/api/crews", {"color": _look.color, "shape": _look.shape, "open": _look.open}, "Saved."), Vector2(240, 60), UI.GREEN))
	h.add_child(UI.button("CANCEL", func(): UI.pop_close(veil, p), Vector2(240, 60)))
	UI.pop_open(p, veil)


# ── All of them ──────────────────────────────────────────────────────────────

func _crews(v: VBoxContainer, joining: bool) -> void:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	v.add_child(h)
	var find := LineEdit.new()
	find.placeholder_text = "Find a crew by name or tag…"
	find.text = _words
	find.custom_minimum_size = Vector2(0, 52)
	find.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(find)
	var list := _scroll(v)
	var look := func():
		_words = find.text.strip_edges()
		_fill(list, joining)
	find.text_submitted.connect(func(_t): look.call())
	h.add_child(UI.button("FIND", look, Vector2(140, 52), UI.BLUE))
	_fill(list, joining)


func _fill(list: VBoxContainer, joining: bool) -> void:
	var r := await Api.request("GET", "/api/crews/search?q=%s" % _words.uri_encode())
	if not is_instance_valid(list) or not list.is_inside_tree():
		return
	for x in list.get_children():
		x.queue_free()
	if not r.ok or not (r.data is Array):
		_text(list, r.error, 22, UI.RED)
		return
	if r.data.is_empty():
		_text(list, "No crews yet: start the first." if _words == "" else "No crew by that name.", 24, UI.MUTED, true, true)
		return
	var asked: Array = _data.get("asked", []).map(func(a): return str(a.id))
	for i in r.data.size():
		var c: Dictionary = r.data[i]
		var h := _row(list, Badge.tint(c) if _data.get("crew") is Dictionary and str(_data.crew.id) == str(c.id) else Color("333355"))
		if _words == "":
			var n := UI.label("%d" % (i + 1), 28, UI.GOLD if i < 3 else UI.MUTED, true)
			n.custom_minimum_size = Vector2(40, 0)
			n.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			h.add_child(n)
		h.add_child(Badge.make(c, 60))
		_names(h, str(c.name), "%d of %d members  ·  %s" % [int(c.members), int(_data.max), "open" if c.open else "ask to join"])
		var pts := UI.label("%d" % int(c.points), 30, UI.GOLD, true)
		pts.tooltip_text = "Influence this week"
		pts.mouse_filter = Control.MOUSE_FILTER_PASS
		pts.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		h.add_child(pts)
		if not joining:
			continue
		if str(c.id) in asked:
			h.add_child(UI.button("ASKED  ✕", func(): _do("POST", "/api/crews/%s/decline" % c.id, {}, "Taken back."), Vector2(170, 52)))
		else:
			var b := UI.button("FULL" if c.full else "JOIN" if c.open else "ASK", func():
				_do("POST", "/api/crews/%s/join" % c.id, {}, ("You're in %s." if c.open else "Asked to join %s.") % c.name), Vector2(170, 52), UI.GREEN)
			b.disabled = c.full
			h.add_child(b)
	UI.stagger(list.get_children())
