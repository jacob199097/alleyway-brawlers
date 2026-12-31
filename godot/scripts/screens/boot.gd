extends Screen
## First screen: checks the game version and downloads any new cards from the server
## (scripts/content_sync.gd), then resumes a saved session or goes to login.

const ContentSync := preload("res://scripts/content_sync.gd")
const Holiday := preload("res://scripts/holiday.gd")
const WarmUp := preload("res://scripts/ui/warm_up.gd")
const STALL_MS := 60000   # a patch download that gets nothing for this long gives up
## Shown on the download panel while new cards or an update come down, a new one every few seconds.
const TIPS := [
	["DOWNED", "A Downed character is knocked into DEF and its effects stop. It stands back up after a full round, unless it's attacked again first: then it's KO'd."],
	["CAN'T ATTACK YET", "ZZZ: a character that just promoted or Awakened can't attack until your next turn."],
	["FRONT ROW FULL", "Drag a character from your hand onto one of yours to deploy over it. The one it replaces goes to the Gutter."],
	["HEAVIES", "A Heavy is played onto your own characters: it sacrifices as many as its card says (SACRIFICE 1-3) and takes one of their lanes."],
	["ACTIVATE", "A teal glow means a character has an ACTIVATE ability ready. Click it to use it: once per turn, paying any cost shown."],
	["AMBUSHES", "Set an Ambush face-down in your back row. When an enemy attacks one of your characters, you can spring it."],
	["GUTTER & HIDEOUT", "In a duel, click your Gutter, your opponent's Gutter or your Hideout to look through every card in it."],
	["STRIVER STARS", "The stars on a Striver show its level: one gold star of three is level 1, with two promotions still to earn. Some stop at two; a few go up to four."],
	["ATTACKING DEF", "Attack a character in DEF and fall short, and you lose the difference in Morale. Check its DEF before you swing."],
	["LUCK", "Some cards flip a coin or roll a die. The result is shown on the board, and \"if tails\" effects follow the same flip."],
	["CRAFTING", "Scrap spare cards in the Card Library for Dust, then craft the ones you're missing."],
	["LEADERBOARD", "Ranked wins earn Rank Points. See where you stand on the Leaderboard, from Select Battle Mode."],
]

const LOOK_AGAIN_SECS := 4.0   # no server: how often it's looked for

var _answered := false         # the server said something when it was asked for the version
var _status: Label
var _panel: PanelContainer
var _bar_fill: ColorRect
var _bar_label: Label
var _preview: TextureRect
var _preview_name: Label
var _tip: Label
var _tip_order: Array = []
## The panel's card shows the game's cards in turn (a random one every CYCLE seconds) while it waits,
## and each new card as it lands while cards download
const CYCLE := 2.6
var _shown_at := 0
var _flipping: Tween


func _ready() -> void:
	Holiday.wake()
	UI.background(self, "menu_background.jpg", 0.4)
	var logo := UI.texture_rect(UI.tex("title_alleyway.png"), Vector2(1000, 545))
	logo.position = Vector2(460, 120)
	add_child(logo)
	_status = UI.spinner(self, Vector2(960, 760), "CONNECTING…")
	var ver := UI.label("v%s" % ContentSync.game_version(), 16, UI.MUTED)
	ver.position = Vector2(20, 1050)
	add_child(ver)
	Game.play_menu_music()
	Patcher.boot_ok()   # the game (and any patch) started fine
	await get_tree().process_frame
	var warm := WarmUp.new()   # (the shaders, built now rather than in the middle of a match)
	add_child(warm)
	if "--autoplay" in OS.get_cmdline_user_args():
		Game.play_offline()
		Game.duel_setup = {}
		Game.go("duel")
		return
	if not await _check_content():
		return
	if is_instance_valid(warm) and not warm.done:
		_status.text = "GETTING THE CARDS READY…"
		await WarmUp.finish(warm)
	# Steam: its account signs the player in (if it already has one; the login screen offers the rest)
	if Api.token == "" and Game.steam.active:
		_status.text = "SIGNING IN WITH STEAM…"
		var s: Dictionary = await Game.steam_sign_in(false)
		if s.ok:
			Game.go("main_menu" if Game.player.get("chosen_clan") else "clan_select")
			return
	if Api.token == "":
		Game.go("login")
		return
	match await Game.check_login() if _answered else "away":
		"ok":
			Game.sync_steam_achievements()
			Game.go("main_menu" if Game.player.get("chosen_clan") else "clan_select")
		"ended":
			Game.sign_out()
			Game.login_note = Game.LOGIN_ENDED
			Game.go("login")
		_:
			_cant_reach()


## No server, but a login is saved: it's kept, not asked for again. The server is looked for every few seconds, and once it's
## there the game starts over from here (updates and new cards first).
func _cant_reach() -> void:
	_status.visible = false
	var choice := [""]
	UI.dialog(self, "CAN'T REACH THE SERVER", "Check your internet connection. Your login is saved, and the game goes on by itself as soon as the server answers.\n\nMeanwhile you can play offline: against the CPU, or with friends nearby.",
		[["TRY AGAIN", func(): choice[0] = "again", UI.GREEN], ["PLAY OFFLINE", func(): choice[0] = "offline", UI.PURPLE], ["LOGIN SCREEN", func(): choice[0] = "login"]], UI.GOLD)
	_look_again(choice)
	while choice[0] == "":
		await get_tree().process_frame
		if not is_inside_tree():
			return
	match choice[0]:
		"again":
			Game.go("boot")
		"offline":
			Game.play_offline()
			Game.go("main_menu")
		"login":
			Game.go("login")


func _look_again(choice: Array) -> void:
	while choice[0] == "":
		await get_tree().create_timer(LOOK_AGAIN_SECS).timeout
		if not is_inside_tree() or choice[0] != "":
			return
		var now: String = await Game.check_login()
		if now != "away" and choice[0] == "":
			choice[0] = "again"


## Version check, then new cards. Returns false when the player chose to quit or update.
func _check_content() -> bool:
	_status.text = "CHECKING FOR UPDATES…"
	var sync := ContentSync.new()
	var probe: Dictionary = await sync.run(false)
	_answered = probe.status != 0
	if probe.reachable:
		var v: Dictionary = probe.version
		var mine := ContentSync.game_version()
		# A small in-place update when the server has one for this build (scripts/patcher.gd)
		var p = v.get("patch")
		var steam_build: bool = Game.SteamScript.build()   # (Steam updates it: no patches or download offers)
		if not steam_build and ContentSync.patch_fits(p, mine) and await _apply_patch(p):
			return false   # restarting into the new version
		if ContentSync.compare_versions(mine, str(v.get("minimum", "0"))) < 0:
			if steam_build:
				return await _steam_update_required(v, mine)
			return await _update_required(v, mine)
		if not steam_build and ContentSync.compare_versions(mine, str(v.get("latest", "0"))) < 0:
			await _update_available(v, mine)
		sync.started.connect(_on_started)
		sync.progress.connect(_on_progress)
		var r: Dictionary = await sync.run()
		Holiday.told(probe.get("holiday"), Game)
		if r.downloaded > 0:
			_bar_label.text = "CARDS UP TO DATE"
			Sfx.play("promote", 1.2, -6.0)
			await get_tree().create_timer(0.8).timeout
		elif r.failed > 0:
			UI.toast(self, "Some new cards couldn't be downloaded. They'll be tried again next time.", UI.RED)
	_status.text = "CONNECTING…"
	return true


## The Steam build is too old for the server: Steam has the new one (it downloads it when the game
## isn't running), so quit and let it, or play offline.
func _steam_update_required(v: Dictionary, mine: String) -> bool:
	_status.visible = false
	var choice := [""]
	UI.dialog(self, "UPDATE REQUIRED", "Version %s is out (you have %s). Close the game and Steam will update it; if it doesn't straight away, restart Steam." % [v.get("latest", "?"), mine],
		[["QUIT", func(): choice[0] = "quit", UI.GREEN], ["PLAY OFFLINE", func(): choice[0] = "offline"]], UI.GOLD)
	while choice[0] == "":
		await get_tree().process_frame
	if choice[0] == "quit":
		get_tree().quit()
		return false
	Game.play_offline()
	Game.go("main_menu")
	return false


## This build is too old for the server: download the new one, or play offline.
func _update_required(v: Dictionary, mine: String) -> bool:
	_status.visible = false
	var url := str(v.get("downloadUrl", ""))
	var choice := [""]
	var buttons: Array = []
	if url != "":
		buttons.append(["DOWNLOAD", func(): choice[0] = "download", UI.GREEN])
	buttons.append(["PLAY OFFLINE", func(): choice[0] = "offline"])
	buttons.append(["QUIT", func(): choice[0] = "quit", UI.RED])
	UI.dialog(self, "UPDATE REQUIRED",
		"Version %s of Alleyway Brawlers is out (you have %s). Download the new version to keep playing online.%s"
			% [v.get("latest", "?"), mine, "" if url != "" else "\nAsk the person who runs the server for the new version."],
		buttons, UI.GOLD)
	while choice[0] == "":
		await get_tree().process_frame
	match choice[0]:
		"download":
			OS.shell_open(url)
			get_tree().quit()
		"quit":
			get_tree().quit()
		"offline":
			Game.go("login")
	return false


## A newer build exists but this one still works: offer the download, then carry on.
func _update_available(v: Dictionary, mine: String) -> void:
	var url := str(v.get("downloadUrl", ""))
	if url == "":
		UI.toast(self, "Version %s is available (you have %s)." % [v.get("latest", "?"), mine], UI.GOLD)
		return
	var choice := [""]
	UI.dialog(self, "NEW VERSION AVAILABLE",
		"Version %s is out (you have %s). You can keep playing, but it's worth updating." % [v.get("latest", "?"), mine],
		[["DOWNLOAD", func(): choice[0] = "download", UI.GREEN], ["LATER", func(): choice[0] = "later"]], UI.GOLD)
	while choice[0] == "":
		await get_tree().process_frame
	if choice[0] == "download":
		OS.shell_open(url)


# ── In-place update (patch) ──────────────────────────────────────────────────

## Download the patch, check it, install it and restart. False if it couldn't be done
## (the normal "download the new version" offer follows).
func _apply_patch(p: Dictionary) -> bool:
	var version := str(p.version)
	var size := int(p.get("size", 0))
	_status.visible = false
	_build_panel("UPDATING TO v%s" % version, "Downloading a small update. The game restarts when it's done.", "0%")
	var http := HTTPRequest.new()
	http.timeout = 0.0   # (a patch can take minutes on a slow line: it only gives up when it stalls, below)
	http.download_chunk_size = 1 << 20   # (it reads one piece a frame: the usual 64 KB held every download to 4 MB/s)
	add_child(http)
	var err := http.request(Api.base_url() + str(p.path))
	var result: Array = []
	http.request_completed.connect(func(r, code, _h, body): result.assign([r, code, body]))
	var last_got := -1
	var moved_at := Time.get_ticks_msec()
	while err == OK and result.is_empty():
		var got := http.get_downloaded_bytes()
		if got != last_got:
			last_got = got
			moved_at = Time.get_ticks_msec()
		elif Time.get_ticks_msec() - moved_at > STALL_MS:   # nothing arrived for a minute: give up
			http.cancel_request()
			break
		var total := maxi(1, size if size > 0 else http.get_body_size())
		_bar_fill.size.x = 520.0 * clampf(float(got) / total, 0.0, 1.0)
		_bar_label.text = "%d%%  ·  %.1f / %.1f MB" % [int(100.0 * got / total), got / 1048576.0, total / 1048576.0]
		await get_tree().process_frame
	http.queue_free()
	var ok: bool = err == OK and not result.is_empty() and result[0] == HTTPRequest.RESULT_SUCCESS and result[1] == 200
	if ok:
		var bytes: PackedByteArray = result[2]
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(bytes)
		ok = hash.finish().hex_encode() == str(p.get("sha256", "")) and ContentSync.install_patch(version, str(p.base), bytes)
	if not ok:
		_panel.queue_free()
		_panel = null
		_status.visible = true
		UI.toast(self, "The update couldn't be downloaded. Try again later.", UI.RED)
		return false
	_bar_fill.size.x = 520.0
	_bar_label.text = "RESTARTING…"
	Sfx.play("promote", 1.2, -6.0)
	await get_tree().create_timer(0.8).timeout
	Patcher.restart()
	return true


# ── Download screen ──────────────────────────────────────────────────────────

func _on_started(total: int) -> void:
	if total <= 0:
		return
	_status.visible = false
	_build_panel("NEW CARDS ARRIVING", "Getting the latest cards from the server…", "0 / %d" % total)


## The download panel: a card that flips as cards land, a heading, a line of text and a bar.
func _build_panel(heading: String, text: String, bar_text: String) -> void:
	_panel = UI.panel(UI.STEEL, Color(0.03, 0.03, 0.09, 0.95))
	_panel.custom_minimum_size = Vector2(760, 0)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 26)
	_panel.add_child(row)
	var holder := Control.new()
	holder.custom_minimum_size = Vector2(170, 240)
	row.add_child(holder)
	var first := _random_card_art()
	_preview = UI.texture_rect(first if first else CardDB.back(), Vector2(170, 240))
	_preview.pivot_offset = _preview.size / 2
	holder.add_child(_preview)
	_shown_at = Time.get_ticks_msec()
	# It floats gently, rocking a little, between flips
	var bob := _preview.create_tween().set_loops()
	bob.tween_property(_preview, "position:y", -6.0, 1.6).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	bob.tween_property(_preview, "position:y", 4.0, 1.6).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	var rock := _preview.create_tween().set_loops()
	rock.tween_property(_preview, "rotation_degrees", 1.6, 2.3).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	rock.tween_property(_preview, "rotation_degrees", -1.6, 2.3).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	var cycle := Timer.new()
	cycle.wait_time = 0.25
	cycle.autostart = true
	cycle.timeout.connect(func():
		if Time.get_ticks_msec() - _shown_at >= CYCLE * 1000.0:
			var tex := _random_card_art()
			if tex:
				_flip_to(tex))
	holder.add_child(cycle)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(col)
	col.add_child(UI.label(heading, 34, UI.GOLD, true))
	_preview_name = UI.label(text, 20, UI.MUTED)
	col.add_child(_preview_name)
	var track := ColorRect.new()
	track.color = Color(1, 1, 1, 0.1)
	track.custom_minimum_size = Vector2(520, 18)
	col.add_child(track)
	_bar_fill = ColorRect.new()
	_bar_fill.color = UI.GOLD
	_bar_fill.size = Vector2(0, 18)
	track.add_child(_bar_fill)
	_bar_label = UI.label(bar_text, 22, Color.WHITE, true)
	col.add_child(_bar_label)
	_tip = UI.label("", 18, Color("9fe7ff"))
	_tip.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_tip.custom_minimum_size = Vector2(520, 76)
	col.add_child(_tip)
	_next_tip()
	var timer := Timer.new()
	timer.wait_time = 7.0
	timer.autostart = true
	timer.timeout.connect(func():
		var t := create_tween()
		t.tween_property(_tip, "modulate:a", 0.0, 0.3)
		t.tween_callback(_next_tip)
		t.tween_property(_tip, "modulate:a", 1.0, 0.3))
	_panel.add_child(timer)
	add_child(_panel)
	_panel.reset_size()
	_panel.position = Vector2(960 - _panel.size.x / 2, 700)
	_panel.modulate.a = 0.0
	create_tween().tween_property(_panel, "modulate:a", 1.0, 0.25)


## The next tip, in a shuffled order (all of them before any repeats).
func _next_tip() -> void:
	if _tip_order.is_empty():
		_tip_order = range(TIPS.size())
		_tip_order.shuffle()
	var tip: Array = TIPS[_tip_order.pop_back()]
	_tip.text = "TIP  ·  %s\n%s" % [tip[0], UI.touch_words(tip[1])]


func _on_progress(done: int, total: int, id: String, tex: Texture2D) -> void:
	if _panel == null:
		return
	create_tween().tween_property(_bar_fill, "size:x", 520.0 * done / maxi(1, total), 0.2)
	_bar_label.text = "%d / %d" % [done, total]
	if tex == null:
		return
	# Each new card flips in as it lands
	var c := CardDB.get_card(id)
	_preview_name.text = str(c.get("name", id)) if not c.is_empty() else id.replace("_", " ").capitalize()
	_flip_to(tex, 0.6)


## A random card from the game that has its picture here; when none has, a random clan's card back
## (so the card still turns over); null when there are neither.
func _random_card_art() -> Texture2D:
	var ids: Array = CardDB.all().keys()
	for i in mini(40, ids.size()):
		var id := str(ids.pick_random())
		var c: Dictionary = CardDB.get_card(id)
		if c.get("token", false) or (_preview and _preview.texture == CardDB.art(id)):
			continue
		var tex := CardDB.art(id)
		if tex:
			return tex
	var backs: Array = []
	for clan in CardDB.BACK_STYLES:
		var b := CardDB.back(clan)
		if b and not backs.has(b) and not (_preview and _preview.texture == b):
			backs.append(b)
	return backs.pick_random() if not backs.is_empty() else null


## Turn the card over to show another: it narrows to its edge, swaps, and opens out again, catching
## the light as it turns (speed: 1 = the waiting flip; quicker as cards pour in).
func _flip_to(tex: Texture2D, speed := 1.0) -> void:
	if _preview == null:
		return
	if _flipping and _flipping.is_running():
		_flipping.kill()
	_shown_at = Time.get_ticks_msec()
	_flipping = _preview.create_tween()
	_flipping.tween_property(_preview, "scale", Vector2(0.0, 1.04), 0.2 * speed).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_flipping.parallel().tween_property(_preview, "modulate", Color(1.5, 1.4, 1.2), 0.2 * speed)
	_flipping.tween_callback(func(): _preview.texture = tex)
	_flipping.tween_property(_preview, "scale", Vector2.ONE, 0.32 * speed).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_flipping.parallel().tween_property(_preview, "modulate", Color.WHITE, 0.32 * speed)
	if speed < 1.0:   # (a card landing; the waiting flips are quiet)
		Sfx.play("flip", 1.1, -8.0)
