class_name SettingsPanel
extends Control
## Settings overlay (menu gear, or Esc in a duel): Audio, Display, Gameplay, Accessibility, Controls, Account
## and Server tabs.
## Changes apply and save immediately (Game.set_setting).

const RESOLUTIONS := ["1280x720", "1600x900", "1920x1080", "2560x1440", "3840x2160"]
const WINDOW_MODES := [["windowed", "WINDOWED"], ["fullscreen", "BORDERLESS FULLSCREEN"], ["exclusive", "EXCLUSIVE FULLSCREEN"]]
const FPS_CAPS := [0, 30, 60, 120, 144, 165, 240]
const ANIM_SPEEDS := [1.0, 1.5, 2.0]
## Duel keyboard shortcuts (scripts/duel/duel.gd, _unhandled_input), listed on the Gameplay tab
const SHORTCUTS := [["Space / Enter", "Next phase / end turn"], ["Esc", "Cancel, or open the menu"],
	["Right-click", "Cancel what you're doing"], ["L", "Battle log"], ["E", "Emotes (against players)"],
	["F11", "Fullscreen"]]
## Controller buttons (scripts/pad.gd), listed on the Controls tab
const PAD_BUTTONS := [["Left stick", "Move the pointer"], ["D-pad", "Jump to the next button or card"],
	["A", "Select (hold and move to drag)"], ["X", "Zoom in on a card"], ["B", "Back / cancel"],
	["Y", "Next phase / end turn"], ["Start", "Menu"], ["LB / RB", "Pages, Striver levels"],
	["Right stick", "Scroll"], ["LT", "Emotes"], ["View / Select", "Battle log"]]
## Touch (scripts/touch.gd), listed on the Controls tab instead on phones and tablets
const TOUCH := [["Tap", "Select"], ["Drag", "Move a card, scroll a list"], ["Hold", "Zoom in on a card (in a duel: cancel)"],
	["Pinch", "Zoom the turf map"], ["Back button", "Back / cancel, or the duel's menu"]]

var allow_logout := true
var _tab := "audio"
var _body: VBoxContainer
var _tabs := {}
var _panel: Control


static func open(parent: Node, logout := true) -> SettingsPanel:
	var s := SettingsPanel.new()
	s.allow_logout = logout
	parent.add_child(s)
	return s


func _ready() -> void:
	theme = UI.theme()
	size = UI.frame()
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.72)
	veil.size = size
	add_child(veil)
	var p := UI.panel(UI.BLUE, Color(0.05, 0.05, 0.12, 0.98))
	p.position = Vector2(360, UI.low(84, 8))
	p.custom_minimum_size = Vector2(1200, UI.low(912, 846))
	add_child(p)
	_panel = p
	var pad := MarginContainer.new()   # (the rows keep clear of the panel's edge)
	for side in ["left", "right"]:
		pad.add_theme_constant_override("margin_" + side, 30)
	for side in ["top", "bottom"]:
		pad.add_theme_constant_override("margin_" + side, 8)
	p.add_child(pad)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", int(UI.low(20, 16)))
	pad.add_child(col)
	var h := UI.panel_title("SETTINGS", 48, UI.BLUE)
	col.add_child(h)
	var tabs := HBoxContainer.new()
	tabs.alignment = BoxContainer.ALIGNMENT_CENTER
	tabs.add_theme_constant_override("separation", 10)
	col.add_child(tabs)
	for t in [["audio", "AUDIO"], ["display", "DISPLAY"], ["gameplay", "GAMEPLAY"], ["access", "ACCESSIBILITY"], ["controls", "CONTROLS"], ["account", "ACCOUNT"], ["server", "SERVER"]]:
		if t[0] == "display" and Game.mobile():
			continue   # (a phone's screen is the screen: no window or resolution)
		var b := UI.button(t[1], _show.bind(t[0]), Vector2(196 if t[0] == "access" else 142, 52))
		b.toggle_mode = true
		tabs.add_child(b)
		_tabs[t[0]] = b
	_body = VBoxContainer.new()
	_body.add_theme_constant_override("separation", 22)
	if UI.cut() > 0.0:   # (a phone's lower frame: a tab longer than it scrolls, and CLOSE stays on the screen)
		var scroll := ScrollContainer.new()
		scroll.custom_minimum_size = Vector2(1140, 560)
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		col.add_child(scroll)
		var room := MarginContainer.new()
		room.add_theme_constant_override("margin_left", 20)
		room.add_theme_constant_override("margin_bottom", 12)
		scroll.add_child(room)
		_body.custom_minimum_size = Vector2(1080, 0)
		room.add_child(_body)
	else:
		_body.custom_minimum_size = Vector2(1100, 640)   # (room for the longest tab, DISPLAY, so the panel and CLOSE stay put between tabs)
		col.add_child(_body)
	var bottom := HBoxContainer.new()
	bottom.alignment = BoxContainer.ALIGNMENT_CENTER
	bottom.add_theme_constant_override("separation", 30)
	col.add_child(bottom)
	bottom.add_child(UI.button("CLOSE", close, Vector2(260, 60)))
	if allow_logout and Game.offline:   # (not LOG OUT: a login may still be saved, for when they're online again)
		bottom.add_child(UI.button("GO ONLINE", Game.go_online, Vector2(260, 60), UI.GREEN))
	elif allow_logout and not Game.player.is_empty():
		bottom.add_child(UI.button("LOG OUT", func():
			Game.sign_out()
			Game.go("login"), Vector2(260, 60), UI.RED))
	_show("audio")
	UI.pop_open(p, veil)


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		close()


func close() -> void:
	UI.pop_close(self, _panel)


func _show(tab: String) -> void:
	_tab = tab
	for k in _tabs:
		_tabs[k].set_pressed_no_signal(k == tab)
		UI.tint_button(_tabs[k], UI.BLUE, k == tab)   # (the open tab lit)
	for c in _body.get_children():
		c.queue_free()
	_body.add_theme_constant_override("separation", 12 if tab == "display" and UI.cut() <= 0.0 else 22)   # (ten rows of it: closer together, or CLOSE goes off the screen)
	match tab:
		"audio":
			_slider("Music Volume", "music_volume")
			_slider("Sound Effects Volume", "sfx_volume")
			_slider("Ambience Volume", "ambience_volume")
			_cycle("Adaptive Music", [true, false], ["ON", "OFF"], "adaptive_music")
		"display":
			_cycle("Window Mode", WINDOW_MODES.map(func(m): return m[0]), WINDOW_MODES.map(func(m): return m[1]), "window_mode", true)
			_resolution_row()
			var presets := ["high", "medium", "low"]
			var names := ["HIGH", "MEDIUM", "LOW"]
			if Game.settings.get("graphics") == "custom":
				presets.append("custom")
				names.append("CUSTOM")
			_cycle("Graphics Quality", presets, names, "graphics", true)
			_cycle("Arena Effects", [1.0, 0.6, 0.25], ["FULL", "REDUCED", "MINIMAL"], "arena_fx", true)
			if not Game.mobile():   # (a phone's build has only their pictures)
				_cycle("3D Arenas", [true, false], ["ON", "OFF"], "arena_3d", true)
			_cycle("Seasonal Arenas", [true, false], ["ON", "OFF"], "holiday_arenas", true)
			_cycle("Animated Card Art", [true, false], ["ON", "OFF"], "card_motion", true)
			_cycle("V-Sync", [true, false], ["ON", "OFF"], "vsync")
			_cycle("FPS Cap", FPS_CAPS, FPS_CAPS.map(func(f): return "UNLIMITED" if f == 0 else str(f)), "fps_cap")
			_cycle("Show FPS", [true, false], ["ON", "OFF"], "show_fps")
		"gameplay":
			_cycle("Animation Speed", ANIM_SPEEDS, ["NORMAL", "FAST (1.5×)", "FASTER (2×)"], "anim_speed")
			_cycle("Attack Forecast", [true, false], ["ON", "OFF"], "forecast")
			_cycle("Coach's Tips", [true, false], ["ON", "OFF"], "coach")
			_cycle("Play of the Match", [true, false], ["SHOW", "HIDE"], "play_of_match")
			_cycle("Turn Alerts", [true, false], ["ON", "OFF"], "turn_alert")
			_cycle("Rival Emotes", [true, false], ["SHOW", "HIDE"], "rival_emotes")
			if Net.push.available():   # (an Android phone)
				_cycle("Phone Notifications", [true, false], ["ON", "OFF"], "phone_notifications", false, func(on): Net.push.set_enabled(on))
			if OS.has_feature("android") or not Input.get_connected_joypads().is_empty():   # (a phone's or a controller's: Game.buzz)
				_cycle("Vibration", [true, false], ["ON", "OFF"], "haptics", false, func(on):
					Game.set_setting("haptics", on)
					if on:
						Game.buzz(60, 0.8))
			if Game.mobile():   # 30 fps and solid panels (Game.battery_saver), else 60 fps
				_cycle("Battery Saver", [true, false], ["ON (30 FPS)", "OFF (60 FPS)"], "battery_saver")
			var note := UI.label(("Turn alerts sound when it's your move and the game isn't in front." if Game.mobile() else "Turn alerts flash the game in the taskbar, with a sound, when it's your move and the game isn't in front.")
				+ " Colour-blind help, text size and photosensitive mode are on the Accessibility tab.", 20, UI.MUTED)
			note.autowrap_mode = TextServer.AUTOWRAP_WORD
			note.custom_minimum_size = Vector2(1000, 0)
			_body.add_child(note)
			_body.add_child(UI.button("HOW TO PLAY", func(): load("res://scripts/ui/how_to_play.gd").open(self), Vector2(320, 52), UI.GOLD))
		"access":
			_cycle("Text Size", [0, 1, 2], ["NORMAL", "LARGE", "LARGER"], "text_size", true)
			_cycle("Colour-Blind Colours", [false, true], ["OFF", "ON"], "cb_colors")
			_cycle("Colour-Blind Symbols", [false, true], ["OFF", "ON"], "glow_symbols")
			_cycle("Photosensitive Mode", [false, true], ["OFF", "ON"], "photosensitive")
			_cycle("Screen Shake & Flashes", [1.0, 0.5, 0.0], ["FULL", "REDUCED", "OFF"], "screen_fx")
			var note := UI.label("Text size: reading text and small print, from the next screen you open. Colour-blind colours: keywords by what they do (orange: damage, pink: holding back, blue: protection, yellow: card rules); raised and lowered ATK and DEF show blue ▲ and orange ▼. Colour-blind symbols: + can be played, ! can act, a bolt to Activate, arrows to deploy over, X to sacrifice, a crosshair to attack. Photosensitive mode: no flashing or flickering, and gentler animated cards.", 20, UI.MUTED)
			note.autowrap_mode = TextServer.AUTOWRAP_WORD
			note.custom_minimum_size = Vector2(1100, 0)
			_body.add_child(note)
		"controls":
			var cols := HBoxContainer.new()
			cols.add_theme_constant_override("separation", 40)
			_body.add_child(cols)
			if Game.mobile():
				cols.add_child(_key_list("TOUCH", TOUCH))
			else:
				cols.add_child(_key_list("KEYBOARD & MOUSE", SHORTCUTS))
			cols.add_child(_key_list("CONTROLLER", PAD_BUTTONS))
			var pad_note := UI.label("Xbox, PlayStation and Steam Deck controllers work everywhere in the game: the controller moves a pointer, and the D-pad jumps it between buttons and cards. Move the mouse to switch back. On Steam Deck, Steam + X opens the keyboard for typing.", 20, UI.MUTED)
			pad_note.autowrap_mode = TextServer.AUTOWRAP_WORD
			pad_note.custom_minimum_size = Vector2(1000, 0)
			_body.add_child(pad_note)
		"account":
			_account_tab()
		"server":
			_server_tab()


## A heading over two columns: the key or button, and what it does.
func _key_list(heading: String, rows: Array) -> VBoxContainer:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 8)
	box.add_child(UI.label(heading, 24, Color.WHITE, true))
	var keys := GridContainer.new()
	keys.columns = 2
	keys.add_theme_constant_override("h_separation", 24)
	keys.add_theme_constant_override("v_separation", 4)
	box.add_child(keys)
	for k in rows:
		keys.add_child(UI.label(k[0], 20, UI.GOLD, true))
		keys.add_child(UI.label(k[1], 20, Color.WHITE))
	return box


func _row(text: String) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 24)
	var l := UI.label(text, 26, Color.WHITE, true)
	l.custom_minimum_size = Vector2(420, 0)
	row.add_child(l)
	_body.add_child(row)
	row.draw.connect(func():   # (a fine line under each, fading out to the right, and its mark at the front)
		var y := row.size.y + _body.get_theme_constant("separation") / 2.0
		var c := Color(UI.STEEL, 0.34)
		row.draw_polygon(PackedVector2Array([Vector2(0, y - 0.75), Vector2(1100, y - 0.75), Vector2(1100, y + 0.75), Vector2(0, y + 0.75)]), PackedColorArray([c, Color(c, 0.0), Color(c, 0.0), c]))
		row.draw_colored_polygon(PackedVector2Array([Vector2(-18, row.size.y / 2 - 9), Vector2(-9, row.size.y / 2), Vector2(-18, row.size.y / 2 + 9)]), Color(UI.BLUE, 0.75)))
	return row


func _slider(text: String, key: String) -> void:
	var row := _row(text)
	var s := HSlider.new()
	s.custom_minimum_size = Vector2(480, 40)
	s.min_value = 0.0
	s.max_value = 1.0
	s.step = 0.05
	s.value = Game.settings[key]
	row.add_child(s)
	var v := UI.label("%d%%" % roundi(s.value * 100), 24, UI.MUTED)
	row.add_child(v)
	s.value_changed.connect(func(x):
		v.text = "%d%%" % roundi(x * 100)
		Game.set_setting(key, x)
		if key == "sfx_volume":
			Sfx.play("click"))


## A setting picked from a list: ◀ steps back, ▶ (or the value itself; right-click: back) steps on.
## `refresh`: the tab is rebuilt after a change (the graphics preset and its parts change each other).
## A last value "custom" is only shown, never stepped to (it comes from changing the parts).
func _cycle(text: String, values: Array, labels: Array, key: String, refresh := false, on_pick := Callable()) -> void:
	var row := _row(text)
	var idx := maxi(0, values.find(Game.settings[key]))
	var count := values.size() - (1 if values.back() is String and values.back() == "custom" else 0)
	var value := Button.new()
	value.custom_minimum_size = Vector2(360, 52)
	value.text = labels[idx]
	var step := func(by: int):
		idx = posmod(idx + by, count) if idx < count else (0 if by > 0 else count - 1)
		value.text = labels[idx]
		Sfx.play("click")
		if on_pick.is_valid():
			Game.settings[key] = values[idx]
			on_pick.call(values[idx])
		else:
			Game.set_setting(key, values[idx])
		if refresh:
			_show.call_deferred(_tab)
	var back := Button.new()
	back.text = "◀"
	back.custom_minimum_size = Vector2(60, 52)
	back.pressed.connect(step.bind(-1))
	var on := Button.new()
	on.text = "▶"
	on.custom_minimum_size = Vector2(60, 52)
	on.pressed.connect(step.bind(1))
	value.pressed.connect(step.bind(1))
	value.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_RIGHT:
			step.call(-1))
	var box := HBoxContainer.new()
	box.add_theme_constant_override("separation", 0)
	box.add_child(back)
	box.add_child(value)
	box.add_child(on)
	row.add_child(box)


## Resolution: the screen's own (NATIVE: fullscreen, always drawn at full sharpness) or a window size
## that fits the screen. Picking one sets the window mode to match (NATIVE keeps exclusive fullscreen
## if that's the mode), and the Window Mode row follows.
func _resolution_row() -> void:
	var screen := DisplayServer.screen_get_size(DisplayServer.window_get_current_screen())
	var fits := _fitting_resolutions()
	fits.reverse()
	var values: Array = ["native"] + fits
	var labels: Array = ["%d × %d (NATIVE)" % [screen.x, screen.y]] + fits.map(func(r): return r.replace("x", " × "))
	var now := "native" if Game.settings.window_mode != "windowed" else str(Game.settings.resolution)
	Game.settings.display_pick = now if values.has(now) else ("native" if now == "native" else fits[0])
	_cycle("Resolution", values, labels, "display_pick", true, func(v):
		if v == "native":
			if Game.settings.window_mode == "windowed":
				Game.set_setting("window_mode", "fullscreen")
		else:
			Game.settings.resolution = v
			Game.set_setting("window_mode", "windowed")
			Game.set_setting("resolution", v))


## The windowed sizes that fit this screen (with room for the title bar and taskbar), always at least one.
func _fitting_resolutions() -> Array:
	var room := DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen()).size - Vector2i(0, 40)
	var out := RESOLUTIONS.filter(func(r): return int(r.split("x")[0]) <= room.x and int(r.split("x")[1]) <= room.y)
	return out if not out.is_empty() else [RESOLUTIONS[0]]


## Who's signed in, the privacy policy and terms (pages on the server, backend/routes/legal.js), and
## deleting the account (backend/routes/account.js).
func _account_tab() -> void:
	var signed_in := not Game.player.is_empty() and not Game.offline
	var mail = Game.player.get("email")
	var how: String = str(mail) if mail is String and mail != "" else "Steam"
	var who := UI.label("Signed in as %s  ·  %s" % [Game.player.get("username", ""), how] if signed_in
		else ("Playing offline: nothing is saved on the server." if Game.offline else "Not signed in."), 24, Color.WHITE)
	_body.add_child(who)
	if signed_in and Game.steam.active:   # Steam: link this account so Steam signs you in (and can buy)
		var srow := _row("Steam")
		if Game.player.get("steam_linked", false):
			srow.add_child(UI.label("Linked to %s ✓" % Game.steam.persona, 22, UI.GREEN))
		else:
			var sstatus := UI.label("", 20, UI.RED)
			srow.add_child(UI.button("LINK STEAM ACCOUNT", func():
				sstatus.text = "Linking…"
				var why: String = await Game.link_steam()
				if why == "":
					_show("account")
				else:
					sstatus.text = why, Vector2(320, 52)))
			srow.add_child(sstatus)
	var links := HBoxContainer.new()
	links.add_theme_constant_override("separation", 20)
	_body.add_child(links)
	links.add_child(UI.button("PRIVACY POLICY", func(): OS.shell_open(Api.base_url() + "/privacy"), Vector2(300, 52)))
	links.add_child(UI.button("TERMS OF SERVICE", func(): OS.shell_open(Api.base_url() + "/terms"), Vector2(300, 52)))
	if not signed_in:
		return
	if mail is String and mail != "":   # news emails (a new season, new cards): kept on the server (backend/utils/news.js), off unless turned on
		var nrow := _row("News Emails")
		var nbtn := Button.new()
		nbtn.custom_minimum_size = Vector2(360, 52)
		nbtn.text = "…"
		nbtn.disabled = true
		nrow.add_child(nbtn)
		var nnote := UI.label("New seasons and new cards, to %s. Every email has an unsubscribe link." % mail, 20, UI.MUTED)
		nnote.autowrap_mode = TextServer.AUTOWRAP_WORD
		nnote.custom_minimum_size = Vector2(1000, 0)
		_body.add_child(nnote)
		var shown := func(r: Dictionary) -> void:
			if not is_instance_valid(nbtn):
				return
			var ok: bool = r.ok and r.data is Dictionary
			nbtn.disabled = not ok
			nbtn.set_meta("on", ok and r.data.get("on", false))
			nbtn.text = ("ON" if nbtn.get_meta("on") else "OFF") if ok else "CAN'T REACH THE SERVER"
		nbtn.pressed.connect(func():
			Sfx.play("click")
			nbtn.disabled = true
			shown.call(await Api.request("POST", "/api/news", {"on": not nbtn.get_meta("on", false)})))
		(func(): shown.call(await Api.request("GET", "/api/news"))).call()   # (the rest of the tab doesn't wait for it)
	var head := UI.label("DELETE ACCOUNT", 26, UI.RED, true)
	_body.add_child(head)
	var warn := UI.label("Deletes your account for good: your cards and packs, decks, Karat, Contraband and Dust, progress, achievements, friends, messages, mail and match recordings. Contraband you bought is lost and isn't refunded. This can't be undone.", 20, UI.MUTED)
	warn.autowrap_mode = TextServer.AUTOWRAP_WORD
	warn.custom_minimum_size = Vector2(1000, 0)
	_body.add_child(warn)
	# (a Steam player has no password: typing DELETE confirms it)
	var no_password: bool = Game.player.get("has_password", true) == false
	var row := _row("Type DELETE" if no_password else "Your password")
	var pw := LineEdit.new()
	pw.secret = not no_password
	pw.placeholder_text = "DELETE" if no_password else "Password"
	pw.custom_minimum_size = Vector2(320, 52)   # (the row fits the panel's width)
	row.add_child(pw)
	var status := UI.label("", 22, UI.RED)
	var go := func():
		if pw.text == "" or (no_password and pw.text.strip_edges().to_upper() != "DELETE"):
			status.text = "Type DELETE first." if no_password else "Enter your password first."
			return
		UI.dialog(self, "DELETE YOUR ACCOUNT?", "%s and everything in it will be gone for good." % Game.player.get("username", "Your account"),
			[["KEEP IT", func(): pass], ["DELETE FOREVER", func():
				status.text = "Deleting…"
				status.label_settings.font_color = UI.MUTED
				var r := await Api.request("POST", "/api/account/delete", {"confirm": "DELETE"} if no_password else {"password": pw.text})
				if not r.ok:
					status.text = r.error
					status.label_settings.font_color = UI.RED
					return
				Game.sign_out()
				Game.go("login"), UI.RED]], UI.RED)
	row.add_child(UI.button("DELETE ACCOUNT", go, Vector2(300, 52), UI.RED))
	_body.add_child(status)


func _server_tab() -> void:
	var row := _row("Server Address")
	var edit := LineEdit.new()
	edit.custom_minimum_size = Vector2(560, 52)
	edit.text = Game.settings.server_url
	edit.placeholder_text = "http://192.168.0.200:3000"
	row.add_child(edit)
	var status := UI.label("", 22, UI.MUTED)
	status.autowrap_mode = TextServer.AUTOWRAP_WORD
	status.custom_minimum_size = Vector2(1000, 0)
	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 20)
	_body.add_child(buttons)
	_body.add_child(status)
	var save := func():
		Game.set_setting("server_url", edit.text.strip_edges())
		status.text = "Saved."
		status.label_settings.font_color = UI.GREEN
	edit.text_submitted.connect(func(_t): save.call())
	buttons.add_child(UI.button("SAVE", save, Vector2(200, 52)))
	buttons.add_child(UI.button("TEST CONNECTION", func():
		save.call()
		status.text = "Connecting…"
		status.label_settings.font_color = UI.MUTED
		var r := await Api.request("GET", "/health")
		if r.status == 0:
			status.text = r.error
			status.label_settings.font_color = UI.RED
		else:
			status.text = "Server reachable (%s)." % Api.base_url()
			status.label_settings.font_color = UI.GREEN, Vector2(300, 52)))
	var hint := UI.label("For friends playing over a VPN such as Tailscale, use the server PC's VPN address, e.g. http://100.x.y.z:3000.", 20, UI.MUTED)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD
	hint.custom_minimum_size = Vector2(1000, 0)
	_body.add_child(hint)
