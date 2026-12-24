extends Screen
## NEARBY: play the people around you with no internet (scripts/near/near.gd): one device hosts, the others find it on the
## same network (Wi-Fi, a phone's hotspot, Bluetooth tethering) or type its code. One on one, or a free-for-all for up
## to four with CPUs in the empty seats. After a match everyone comes back here.

const Decks := preload("res://scripts/near/near_decks.gd")
const Near := preload("res://scripts/near/near.gd")
const SEAT := Vector2(330, 330)
const ACCENT := Color("39c6ff")

const HOW := "[b]Same Wi-Fi[/b]\nNothing to set up. The Wi-Fi doesn't need internet.\n\n[b]No Wi-Fi: a phone's hotspot[/b]\nOne person turns on their phone's hotspot and the others connect to it. The match uses no mobile data.\n\n[b]Bluetooth[/b]\nPair the devices first. On one phone, turn on [b]Bluetooth tethering[/b] (Settings, Hotspot & tethering). Then on the others:\n· Android: open the paired phone in Bluetooth settings and turn on [b]Internet access[/b].\n· Windows: use [b]Join a Personal Area Network[/b] in the Bluetooth menu, pick the phone and connect to its access point.\n\n[b]Then[/b]\nOne person presses HOST. The others see the game in the list, or type its code. If Windows asks about the firewall on the host's PC, allow it.\n\nHotspot or Bluetooth: it's simplest when the phone sharing its connection is also the host."

var _body: Control
var _list: VBoxContainer        # the games found
var _code: LineEdit
var _decks: Array = []
var _deck := 0
var _joining := false
var _starting := false
var _count := 0


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "" if Net.near.on() else "fight_mode"
	UI.background(self, "arena_lobby.jpg" if UI.tex("arena_lobby.jpg") else "menu_background.jpg", 0.46)
	Game.play_menu_music()
	UI.title(self, "NEARBY", ACCENT)
	var sub := UI.label("Play the people around you  ·  no internet needed  ·  no rewards", 24, UI.MUTED)
	sub.size = Vector2(1920, 32)
	sub.position = Vector2(0, UI.low(96, 78))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(sub)
	_decks = Decks.all()
	if not _decks.is_empty() and not _decks[0].own:   # (no decks of their own here: any starter, not always the same)
		_deck = randi() % _decks.size()
	for i in _decks.size():
		if _decks[i].name == str(Game.settings.get("near_deck", "")):
			_deck = i
	Net.near.changed.connect(_on_changed)
	Net.near.ended.connect(_on_ended)
	if not Net.near.on():
		Net.near.look(true)
	_build()
	if Net.near.last_why != "":
		var why: String = Net.near.last_why
		Net.near.last_why = ""
		UI.dialog(self, "BACK TO NEARBY", why, [["OK", func(): pass]], UI.RED)


func _exit_tree() -> void:
	Net.near.look(false)


## Net: a match starts. The arena roulette lands on its arena, then the duel opens.
func on_online_start(data) -> void:
	_starting = true
	var arena = data.get("arena") if data is Dictionary else null
	if arena is String and arena != "" and not data.get("resync", false):
		var r := preload("res://scripts/ui/arena_roulette.gd").spin(self, arena, Vector2(1440, UI.low(640, 560)), false, str(data.get("mode")) == "ffa", true)
		await r.landed
		await get_tree().create_timer(0.6).timeout
		if not is_inside_tree():
			return
	Game.go("duel")


func on_online_error(message: String) -> void:
	UI.toast(self, message, UI.RED)


func _on_changed() -> void:
	if _starting:
		return
	if Net.near.on() and Net.near.linked():
		_joining = false
		var n: int = Net.near.party.get("players", []).size()
		if n > _count and _count > 0:
			Sfx.play("phase", 1.0, -4.0)   # (someone joined)
		_count = n
		_build()
	elif Net.near.on():
		_build()   # (lost the host: trying again)
	elif is_instance_valid(_list):
		_show_games()


func _on_ended(why: String) -> void:
	_joining = false
	_count = 0
	Net.near.last_why = ""
	Net.near.look(true)
	_build()
	if why != "":
		UI.dialog(self, "NEARBY", why, [["OK", func(): pass]], UI.RED)


func _build() -> void:
	if _body:
		_body.queue_free()
	_body = Control.new()
	_body.size = UI.frame()
	_body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_body)
	var in_party: bool = Net.near.on() and not Net.near.party.is_empty()
	back_to = "" if Net.near.on() else "fight_mode"
	if in_party:
		_party()
	elif Net.near.on():
		_calling()
	else:
		_door()
	_deck_strip(Vector2(60 if in_party else 690, UI.low(850, 658)))
	var how := UI.button("HOW TO CONNECT", _how, Vector2(300, 60), ACCENT)
	how.position = Vector2(1560, UI.frame().y - 84)
	_body.add_child(how)


func _panel(r: Rect2, col: Color) -> Panel:
	var p := Panel.new()
	p.position = r.position
	p.size = r.size
	p.add_theme_stylebox_override("panel", UI._glow(UI.box(Color(0.03, 0.03, 0.09, 0.93), col, 2, 12), col, 0.4))
	_body.add_child(p)
	return p


func _text(parent: Control, text: String, at: Vector2, px: int, col := Color.WHITE, wide := 0.0, heading := false) -> Label:
	var l := UI.label(text, px, col, heading)
	l.position = at
	parent.add_child(l)
	if wide > 0.0:   # (once it's in: a label shaped before that keeps its one long line)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(wide, 0)
		l.size = Vector2(wide, 0)
	return l


func _put(parent: Control, c: Control, at: Vector2) -> Control:
	c.position = at
	parent.add_child(c)
	return c


# ── In no party: host or join ────────────────────────────────────────────────

func _door() -> void:
	var a := _panel(Rect2(60, UI.low(160, 118), 860, UI.low(650, 530)), UI.GOLD)
	_text(a, "HOST A GAME", Vector2(40, 30), 44, UI.GOLD, 0, true)
	_text(a, "Your device runs the match. You choose one on one or a free-for-all for up to four, and the others join you.", Vector2(40, 100), 24, Color(0.86, 0.88, 1.0), 780)
	if Game.offline:
		_text(a, "YOUR NAME", Vector2(40, 210), 18, UI.MUTED, 0, true)
		var name := LineEdit.new()
		name.placeholder_text = Decks.me().username
		name.text = str(Game.settings.get("near_name", ""))
		name.max_length = 16
		name.custom_minimum_size = Vector2(420, 60)
		name.add_theme_font_size_override("font_size", 26)
		name.text_changed.connect(func(t: String): Game.set_setting("near_name", t.strip_edges()))
		_put(a, name, Vector2(40, 240))
	else:
		_text(a, "You'll play as %s." % Decks.me().username, Vector2(40, 210), 22, UI.MUTED)
	_put(a, UI.button("HOST", _host, Vector2(780, 84), UI.GOLD), Vector2(40, UI.low(530, 420)))
	var b := _panel(Rect2(1000, UI.low(160, 118), 860, UI.low(650, 530)), ACCENT)
	_text(b, "JOIN A GAME", Vector2(40, 30), 44, ACCENT, 0, true)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 12)
	_list.custom_minimum_size = Vector2(780, 0)
	_put(b, _list, Vector2(40, 104))
	_show_games()
	_text(b, "NOT IN THE LIST? TYPE THE HOST'S CODE", Vector2(40, UI.low(490, 384)), 18, UI.MUTED, 0, true)
	_code = LineEdit.new()
	_code.placeholder_text = "CODE"
	_code.max_length = 15
	_code.custom_minimum_size = Vector2(500, 84)
	_code.alignment = HORIZONTAL_ALIGNMENT_CENTER
	_code.add_theme_font_size_override("font_size", 44)
	_code.text_submitted.connect(func(_t): _join_code())
	_put(b, _code, Vector2(40, UI.low(530, 420)))
	_put(b, UI.button("JOIN", _join_code, Vector2(260, 84), ACCENT), Vector2(560, UI.low(530, 420)))
	UI.back_button(_body, func(): Game.go("fight_mode"))


func _show_games() -> void:
	for c in _list.get_children():
		c.queue_free()
	if Net.near.games.is_empty():
		var l := UI.label("Looking for games on this network…\nThey show up here by themselves.", 24, UI.MUTED)
		_list.add_child(l)
		var pulse := l.create_tween().set_loops()
		pulse.tween_property(l, "modulate:a", 0.45, 1.0).set_trans(Tween.TRANS_SINE)
		pulse.tween_property(l, "modulate:a", 1.0, 1.0).set_trans(Tween.TRANS_SINE)
		return
	for address in Net.near.games.keys().slice(0, 4):
		var g: Dictionary = Net.near.games[address]
		var full: bool = g.players >= Near.SEATS
		var b := UI.button("%s'S GAME   ·   %d / %d%s" % [str(g.name).to_upper(), g.players, Near.SEATS,
			"   ·   OTHER VERSION" if not g.same else "   ·   FULL" if full else "   ·   PLAYING" if g.playing else ""], _join.bind(address), Vector2(780, 76), ACCENT)
		b.disabled = not g.same
		_list.add_child(b)


func _setup() -> Dictionary:
	return _decks[_deck] if _deck < _decks.size() else {}


func _host() -> void:
	if _setup().is_empty():
		return
	var why: String = Net.near.host(_setup())
	if why != "":
		Net.near.look(true)
		UI.dialog(self, "CAN'T HOST", why, [["OK", func(): pass]], UI.RED)
		return
	_count = 1
	Sfx.play("phase", 1.0, -4.0)


func _join_code() -> void:
	var address := Near.address_of(_code.text)
	if address == "":
		UI.toast(self, "That isn't a code. It's 4 or 6 letters and numbers, on the host's screen.", UI.RED)
		return
	_join(address)


func _join(address: String) -> void:
	if _setup().is_empty():
		return
	_joining = true
	Net.near.join(address, _setup())
	_build()


func _calling() -> void:
	UI.spinner(_body, Vector2(960, 420), "CONNECTING TO THE HOST…")
	_put(_body, UI.button("CANCEL", _leave, Vector2(260, 70), UI.RED), Vector2(830, 560))


# ── In a party ───────────────────────────────────────────────────────────────

func _party() -> void:
	var near: Node = Net.near
	var party: Dictionary = near.party
	var hosting: bool = near.role == "host"
	var ffa: bool = party.mode == "ffa"
	var seats := 4 if ffa or party.players.size() > 2 else 2
	var left := 960.0 - (seats * (SEAT.x + 30) - 30) / 2.0
	for i in seats:
		_seat(Vector2(left + i * (SEAT.x + 30), UI.low(150, 116)), party.players[i] if i < party.players.size() else {}, hosting, ffa and party.cpus)
	# What's being played: the host's choice
	var y := UI.low(505, 458)
	if hosting:
		var modes := HBoxContainer.new()
		modes.add_theme_constant_override("separation", 16)
		_put(_body, modes, Vector2(60, y))
		for m in [["duel", "1 V 1"], ["ffa", "FREE-FOR-ALL"]]:
			var b := UI.button(m[1], func(): near.set_mode(m[0]), Vector2(250, 64), ACCENT)
			UI.tint_button(b, ACCENT if party.mode == m[0] else UI.STEEL, party.mode == m[0])
			modes.add_child(b)
		if ffa:
			_put(_body, UI.button("CPUS FILL EMPTY SEATS:  %s" % ("ON" if party.cpus else "OFF"), func(): near.set_cpus(not party.cpus), Vector2(516, 56), UI.GREEN if party.cpus else UI.STEEL), Vector2(60, y + 80))
	else:
		_text(_body, "FREE-FOR-ALL" if ffa else "1 V 1", Vector2(60, y), 48, ACCENT, 0, true)
		_text(_body, "Last one standing wins%s." % ("; CPUs take the empty seats" if party.cpus else "") if ffa else "The host chooses the game.", Vector2(60, y + 66), 22, UI.MUTED)
	# The code, for the others to type
	if hosting:
		var codes: Array = []
		for a in Near.addresses():
			codes.append([Near.code_for(a[0]), a[1]])
		var p := _panel(Rect2(660, y, 600, 210), UI.GOLD)
		var title := _text(p, "THE OTHERS JOIN WITH THIS CODE" if not codes.is_empty() else "THIS DEVICE ISN'T ON A NETWORK", Vector2(0, 16), 20, UI.MUTED, 600, true)
		title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var big := _text(p, str(codes[0][0]) if not codes.is_empty() else "Connect to a Wi-Fi, a hotspot or Bluetooth: see HOW TO CONNECT.", Vector2(20 if codes.is_empty() else 0, 44), 96 if not codes.is_empty() else 26, UI.GOLD, 560 if codes.is_empty() else 600, true)
		big.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		if codes.size() > 1:
			var more := _text(p, "Also  " + "   ·   ".join(codes.slice(1, 3).map(func(c): return "%s  (%s)" % [c[0], str(c[1]).left(22)])), Vector2(0, 170), 18, UI.MUTED, 600)
			more.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	# Ready, or start
	var why: String = near.start_problem() if hosting else ""
	var words := why
	if not near.linked():
		words = "Lost the host. Trying again…"
	elif not hosting:
		words = "The last match is still being played" if party.playing else "Ready up: the host starts the match" if not _mine().get("ready", false) else "Waiting for the host to start"
	var status := _text(_body, words, Vector2(0, UI.low(742, 672)), 26, UI.GREEN if words == "" else UI.MUTED, 1920, true)
	status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 24)
	if hosting:
		var go := UI.button("START", func(): near.start_match(), Vector2(360, 84), UI.GREEN)
		go.disabled = why != ""
		row.add_child(go)
	else:
		var set_: bool = _mine().get("ready", false)
		var ready := UI.button("✓  READY" if set_ else "READY", func(): near.set_ready(not set_), Vector2(360, 84), UI.GREEN)
		ready.disabled = not near.linked()
		row.add_child(ready)
	row.add_child(UI.button("CLOSE THE GAME" if hosting else "LEAVE", _leave, Vector2(280, 84), UI.RED))
	_put(_body, row, Vector2(960 - 332, UI.low(800, 714)))


func _mine() -> Dictionary:
	for p in Net.near.party.get("players", []):
		if p.pid == Net.near.my_pid:
			return p
	return {}


func _seat(at: Vector2, p: Dictionary, hosting: bool, cpu: bool) -> void:
	var here := not p.is_empty()
	var ready: bool = p.get("ready", false)
	var col: Color = UI.GREEN if ready else ACCENT if here else Color(1, 1, 1, 0.2)
	var box := _panel(Rect2(at, SEAT), col)
	if not here:
		box.modulate = Color(1, 1, 1, 0.75)
		var l := _text(box, "OPEN SEAT", Vector2(0, 120), 34, Color(1, 1, 1, 0.45), SEAT.x, true)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var s := _text(box, "a CPU takes it if nobody does" if cpu else "waiting for a player", Vector2(0, 168), 18, UI.MUTED, SEAT.x)
		s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		return
	var prof: Dictionary = p.profile
	var pic := UI.texture_rect(UI.avatar(prof.get("avatar_url")), Vector2(140, 140), true)
	_put(box, pic, Vector2((SEAT.x - 140) / 2.0, 24))
	UI.season_border(pic, prof.get("border_tier"), 140.0)
	for line in [[str(prof.username).to_upper(), 180, 30, Color.WHITE, true], [str(p.deck).to_upper(), 222, 18, CardDB.clan(str(p.clan)).get("color", UI.MUTED), false],
			["PLAYING" if Net.near.party.playing and not ready else "LOST THEIR CONNECTION" if not p.here else "HOST" if p.host else "✓ READY" if ready else "NOT READY", 262, 26, UI.GOLD if p.host else col, true]]:
		var l := _text(box, line[0], Vector2(0, line[1]), line[2], line[3], SEAT.x, line[4])
		l.autowrap_mode = TextServer.AUTOWRAP_OFF
		l.clip_text = true
		l.size.x = SEAT.x
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	if p.pid == Net.near.my_pid:
		_text(box, "YOU", Vector2(14, 10), 18, ACCENT, 0, true)
	elif hosting:
		var out := UI.button("✕", func():
			UI.dialog(self, "TAKE %s OUT?" % str(prof.username).to_upper(), "They leave your game. They can join again.", [
				["TAKE THEM OUT", func(): Net.near.kick(p.pid), UI.RED], ["KEEP THEM", func(): pass]], UI.RED), Vector2(48, 48), UI.RED)
		out.tooltip_text = "Take them out of the game"
		_put(box, out, Vector2(SEAT.x - 58, 10))


func _leave() -> void:
	if Net.near.role == "host" and Net.near.party.get("players", []).size() > 1:
		UI.dialog(self, "CLOSE THE GAME?", "You're the host: everyone goes back to the start.", [["CLOSE IT", _left, UI.RED], ["STAY", func(): pass]], UI.RED)
	else:
		_left()


func _left() -> void:
	Net.near.leave()
	_on_ended("")


# ── Your deck ────────────────────────────────────────────────────────────────

func _deck_strip(at: Vector2) -> void:
	var d := _setup()
	if d.is_empty():
		return
	var col: Color = CardDB.clan(d.clan).get("color", UI.GOLD)
	var p := _panel(Rect2(at, Vector2(540, 200)), col)
	var art := UI.texture_rect(CardDB.art(d.leader if d.leader != "" else d.deck[0]), Vector2(116, 164))
	_put(p, art, Vector2(18, 18))
	_text(p, "YOUR DECK" if d.get("own", false) else "STARTER DECK", Vector2(152, 18), 18, UI.MUTED, 0, true)
	var name := _text(p, str(d.name).to_upper(), Vector2(152, 42), 30, Color.WHITE, 370, true)
	name.autowrap_mode = TextServer.AUTOWRAP_OFF
	name.clip_text = true
	_text(p, "%s  ·  %d cards" % [str(CardDB.clan(d.clan).get("name", "")), d.deck.size()], Vector2(152, 84), 18, col)
	var locked: bool = _mine().get("ready", false) and Net.near.role == "guest"
	for b in [["‹", -1, 152], ["›", 1, 264]]:
		var btn := UI.button(b[0], _pick.bind(b[1]), Vector2(100, 56), col)
		btn.disabled = locked or _decks.size() < 2
		_put(p, btn, Vector2(b[2], 126))
	_text(p, "%d / %d" % [_deck + 1, _decks.size()], Vector2(384, 138), 22, UI.MUTED)


func _pick(step: int) -> void:
	_deck = wrapi(_deck + step, 0, _decks.size())
	Game.set_setting("near_deck", _setup().name)
	Sfx.play("click")
	if Net.near.on():
		Net.near.set_deck(_setup())
		if Net.near.role == "host":
			return   # (it told us: built)
	_build()


func _how() -> void:
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.75)
	veil.size = UI.frame()
	add_child(veil)
	var p := UI.panel(ACCENT, Color(0.04, 0.04, 0.12, 0.98))
	veil.add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 18)
	p.add_child(col)
	col.add_child(UI.panel_title("HOW TO CONNECT", 40, ACCENT, 420.0))
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.fit_content = true
	t.scroll_active = false
	t.custom_minimum_size = Vector2(1100, 0)
	t.add_theme_font_size_override("normal_font_size", 22)
	t.add_theme_font_size_override("bold_font_size", 22)
	t.text = UI.touch_words(HOW).replace("[b]", "[color=#%s]" % ACCENT.lightened(0.25).to_html(false)).replace("[/b]", "[/color]")
	col.add_child(t)
	var close := func(): UI.pop_close(veil, p)
	col.add_child(UI.button("GOT IT", close, Vector2(1100, 64), ACCENT))
	veil.set_meta("ui_dialog", true)   # (Esc closes it)
	veil.set_meta("cancel", close)
	p.reset_size()
	p.position = UI.frame() / 2 - p.get_combined_minimum_size() / 2.0
	UI.pop_open(p, veil)
