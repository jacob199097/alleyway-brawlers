extends Screen
## Sign in / register against the server, or play offline against the CPU.

var _register := false
var _email: LineEdit
var _password: LineEdit
var _username: LineEdit
var _error: Label
var _submit: Button
var _toggle: Button
var _busy := false
var _agree: Label   # "By registering you agree to …" (shown while registering)
const STEAM_BLUE := Color("66c0f4")


func _low() -> bool:
	return true


func _ready() -> void:
	UI.background(self, "menu_background.jpg", 0.28)
	Game.play_menu_music()
	_card_fan()
	var logo := UI.texture_rect(UI.tex("title_alleyway.png"), Vector2(840, 458))
	var hang := UI.low(300, 214)
	logo.position = Vector2(60, hang)
	logo.pivot_offset = logo.size / 2
	add_child(logo)
	var bob := logo.create_tween().set_loops()   # (it floats)
	bob.tween_property(logo, "position:y", hang - 14.0, 2.4).set_trans(Tween.TRANS_SINE)
	bob.tween_property(logo, "position:y", hang, 2.4).set_trans(Tween.TRANS_SINE)

	var p := UI.glass(UI.panel(UI.BLUE, Color(0.04, 0.04, 0.1, 0.9)), Color(0.03, 0.03, 0.09, 0.62))
	p.position = Vector2(1080, UI.low(150, 40))
	p.custom_minimum_size = Vector2(700, UI.low(780, 0))
	add_child(p)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", int(UI.low(18, 9)))
	p.add_child(col)
	var h := UI.panel_title("WELCOME BACK", 44, UI.BLUE)
	col.add_child(h)
	if Game.steam.active:   # (the Steam build: Steam signs you in; email accounts sign in once to link it)
		col.add_child(UI.button("CONTINUE WITH STEAM  ·  %s" % Game.steam.persona.to_upper().left(16), _steam_continue, Vector2(640, 72), STEAM_BLUE))
		var hint := UI.label("Already play with an email account? Sign in with it below once, and Steam signs you in from then on.", 17, UI.MUTED)
		hint.autowrap_mode = TextServer.AUTOWRAP_WORD
		hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		hint.custom_minimum_size = Vector2(640, 0)
		col.add_child(hint)
	_email = _field("Email")
	_email.text = Game.last_email
	col.add_child(_email)
	var pw_row := HBoxContainer.new()
	_password = _field("Password")
	_password.secret = true
	_password.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pw_row.add_child(_password)
	pw_row.add_child(UI.button("👁", func(): _password.secret = not _password.secret, Vector2(64, 60)))
	col.add_child(pw_row)
	_username = _field("Username")
	_username.visible = false
	col.add_child(_username)
	_error = UI.label("", 20, UI.RED)
	_error.autowrap_mode = TextServer.AUTOWRAP_WORD
	_error.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_error.custom_minimum_size = Vector2(640, 30)
	col.add_child(_error)
	if Game.login_note != "":
		_error.text = Game.login_note
		_error.label_settings.font_color = UI.GOLD
		Game.login_note = ""
	_submit = UI.button("LOGIN", _do_submit, Vector2(640, 66), UI.RED)
	col.add_child(_submit)
	_toggle = UI.button("No account?  REGISTER", _toggle_mode, Vector2(640, 52))
	col.add_child(_toggle)
	col.add_child(UI.button("Forgot password?", _forgot, Vector2(640, 48)))
	var sep := HSeparator.new()
	col.add_child(sep)
	col.add_child(UI.button("PLAY OFFLINE  (CPU, OR FRIENDS NEARBY)", func():
		Game.play_offline()
		Game.go("main_menu"), Vector2(640, 60), UI.PURPLE))
	var server := UI.label("Server: %s" % Api.base_url(), 18, UI.MUTED)
	server.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(server)
	col.add_child(UI.button("SETTINGS", func(): SettingsPanel.open(self, false), Vector2(640, 48)))
	# The privacy policy and terms (backend/routes/legal.js); registering agrees to them
	_agree = UI.label("By registering you agree to the Terms of Service and Privacy Policy.", 18, UI.MUTED)
	_agree.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_agree.visible = false
	col.add_child(_agree)
	var legal := HBoxContainer.new()
	legal.alignment = BoxContainer.ALIGNMENT_CENTER
	legal.add_theme_constant_override("separation", 12)
	col.add_child(legal)
	for l in [["Privacy Policy", "/privacy"], ["Terms of Service", "/terms"]]:
		var b := LinkButton.new()
		b.text = l[0]
		b.add_theme_font_size_override("font_size", 18)
		b.add_theme_color_override("font_color", UI.BLUE)
		b.pressed.connect(func(): OS.shell_open(Api.base_url() + l[1]))
		legal.add_child(b)

	for e in [_email, _password, _username]:
		e.text_submitted.connect(func(_t): _do_submit())
	(_password if _email.text != "" else _email).grab_focus()


## The leaders and Legendaries, fanned out behind the logo, swaying slowly.
func _card_fan() -> void:
	var picks: Array = []
	for id in CardDB.all():
		var c: Dictionary = CardDB.get_card(id)
		if not c.get("token", false) and (c.get("cardType") == "leader" or int(c.get("rarity", 1)) >= 5):
			picks.append(id)
	picks.sort()
	picks = picks.slice(0, 5)
	var n := picks.size()
	for i in n:
		var tex := CardDB.art(str(picks[i]))
		if tex == null:
			continue
		var holder := Control.new()
		holder.size = Vector2(230, 325)
		holder.pivot_offset = Vector2(115, 760)   # (a point far below: the cards fan out from it)
		holder.position = Vector2(480 - 115, UI.low(210, 124))
		var k := (i - (n - 1) / 2.0)
		holder.rotation_degrees = k * 11.0
		holder.modulate = Color(0.75, 0.75, 0.85, 0.0)
		holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var art := UI.texture_rect(tex, holder.size)
		art.stretch_mode = TextureRect.STRETCH_SCALE
		holder.add_child(art)
		add_child(holder)
		var t := holder.create_tween()
		t.tween_property(holder, "modulate:a", 0.8, 0.6).set_delay(0.2 + i * 0.08)
		var sway := holder.create_tween().set_loops()
		sway.tween_property(holder, "rotation_degrees", k * 11.0 + 1.5, 3.0 + i * 0.4).set_trans(Tween.TRANS_SINE)
		sway.tween_property(holder, "rotation_degrees", k * 11.0 - 1.5, 3.0 + i * 0.4).set_trans(Tween.TRANS_SINE)


func _field(placeholder: String) -> LineEdit:
	var e := LineEdit.new()
	e.placeholder_text = placeholder
	e.custom_minimum_size = Vector2(640, 60)
	return e


func _toggle_mode() -> void:
	_register = not _register
	_username.visible = _register
	_agree.visible = _register
	_submit.text = "REGISTER" if _register else "LOGIN"
	_toggle.text = "Have an account?  LOGIN" if _register else "No account?  REGISTER"
	_error.text = ""


func _do_submit() -> void:
	if _busy:
		return
	var email := _email.text.strip_edges()
	var password := _password.text
	if email == "" or password == "":
		_error.text = "Email and password required."
		return
	_busy = true
	_error.text = ""
	_error.label_settings.font_color = UI.RED
	_submit.text = "…"
	var body := {"email": email, "password": password}
	if _register:
		body.username = _username.text.strip_edges()
	var r := await Api.request("POST", "/api/auth/register" if _register else "/api/auth/login", body)
	_busy = false
	_submit.text = "REGISTER" if _register else "LOGIN"
	if not r.ok:
		_error.text = r.error
		if r.data is Dictionary and r.data.get("code") == "email_unverified":
			UI.dialog(self, "ACTIVATE YOUR ACCOUNT",
				"Click the link in the email we sent to %s. Can't find it? Check your spam or junk folder, or get a new one." % email,
				[["SEND AGAIN", _resend.bind(email), UI.GREEN], ["CLOSE", func(): pass]], UI.BLUE)
		return
	if _register:
		Game.last_email = email
		_toggle_mode()
		_password.text = ""
		UI.dialog(self, "EMAIL VERIFICATION SENT",
			"Check your inbox to confirm your account (if it isn't there, look in spam or junk). You can log in once your email is verified.",
			[["CLOSE", func(): pass], ["SEND AGAIN", _resend.bind(email)]], UI.BLUE)
		return
	Game.sign_in(str(r.data.token), r.data.player, email)
	if Game.steam.active:   # (signing in with email in the Steam build links Steam to the account)
		var why: String = await Game.link_steam()
		if why != "":
			UI.toast(self, why, UI.RED)
			await get_tree().create_timer(2.0).timeout
	Game.go("main_menu" if r.data.player.get("chosen_clan") else "clan_select")


## The Steam build: sign in with the Steam account, making a new player if it hasn't got one.
func _steam_continue() -> void:
	if _busy:
		return
	_busy = true
	_error.text = ""
	var s: Dictionary = await Game.steam_sign_in(true)
	_busy = false
	if not s.ok:
		_error.text = str(s.error)
		return
	Game.go("main_menu" if Game.player.get("chosen_clan") else "clan_select")


## A new activation link (backend/routes/auth.js, resend-verification).
func _resend(email: String) -> void:
	var r := await Api.request("POST", "/api/auth/resend-verification", {"email": email})
	if r.ok:
		UI.toast(self, "New activation email sent. Check spam too.", UI.GREEN)
	else:
		_error.text = r.error


func _forgot() -> void:
	var email := _email.text.strip_edges()
	if email == "":
		_error.text = "Enter your email first."
		return
	var r := await Api.request("POST", "/api/auth/forgot-password", {"email": email})
	if r.ok:
		UI.dialog(self, "CHECK YOUR EMAIL", "If that account exists, a password reset link is on its way.",
			[["OK", func(): pass]], UI.BLUE)
	else:
		_error.text = r.error
