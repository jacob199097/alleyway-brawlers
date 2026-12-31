extends Node
## Shared by every screen: the signed-in player, screen changes (with a fade), settings
## (audio, display, server address), menu music, and loading the player's deck for a duel.

const SETTINGS_PATH := "user://settings.cfg"
const SESSION_PATH := "user://session.cfg"
const SCREENS := {
	"boot": "res://scenes/boot.tscn",
	"login": "res://scenes/login.tscn",
	"clan_select": "res://scenes/clan_select.tscn",
	"main_menu": "res://scenes/main_menu.tscn",
	"fight_mode": "res://scenes/fight_mode.tscn",
	"rps": "res://scenes/rps.tscn",
	"matchmaking": "res://scenes/matchmaking.tscn",
	"ffa_lobby": "res://scenes/ffa_lobby.tscn",
	"nearby": "res://scenes/nearby.tscn",
	"turf_defense": "res://scenes/turf_defense.tscn",
	"story": "res://scenes/story.tscn",
	"duel": "res://scenes/duel.tscn",
	"post_match": "res://scenes/post_match.tscn",
	"shop": "res://scenes/shop.tscn",
	"auction_house": "res://scenes/auction_house.tscn",
	"contraband": "res://scenes/contraband.tscn",
	"deck_builder": "res://scenes/deck_builder.tscn",
	"card_library": "res://scenes/card_library.tscn",
	"profile": "res://scenes/profile.tscn",
	"social": "res://scenes/social.tscn",
	"crew": "res://scenes/crew.tscn",
	"crew_battle": "res://scenes/crew_battle.tscn",
	"mailbox": "res://scenes/mailbox.tscn",
	"achievements": "res://scenes/achievements.tscn",
	"leaderboard": "res://scenes/leaderboard.tscn",
	"territory": "res://scenes/territory.tscn",
}
## The rooms that aren't called bg_<screen>.jpg
const ROOMS := {"main_menu": "menu_background.jpg", "fight_mode": "arena_rooftop.jpg", "matchmaking": "arena_lobby.jpg", "rps": "arena_lobby.jpg",
	"ffa_lobby": "arena_lobby.jpg", "nearby": "arena_lobby.jpg", "territory": "turf_city.jpg"}
const DEFAULT_SETTINGS := {
	"music_volume": 0.5,
	"sfx_volume": 0.8,
	"window_mode": "fullscreen",    # windowed | fullscreen (borderless) | exclusive
	"resolution": "1920x1080",      # the window's size when windowed (fit to the screen: window_size)
	"graphics": "high",             # high | medium | low | custom: a preset for the three below (GRAPHICS)
	"arena_fx": 1.0,                # how much moves in the arenas and on the turf map: 1 full, 0.6 reduced, 0.25 minimal
	"holiday_arenas": true,         # the arenas dressed for the time of the year (scripts/holiday.gd)
	"arena_3d": true,               # matches in live 3D arenas and the turf map a 3D city (computers), else their pictures
	"card_motion": true,            # Epic / Legendary art that moves, and Legendary sparkles (UI.rarity_fx)
	"vsync": true,
	"fps_cap": 0,                   # 0 = unlimited
	"show_fps": false,
	"server_url": "https://play.alleywaybrawlers.com",   # LAN: http://192.168.0.200:3000
	"tutorial_done": false,         # finished or skipped the guided first duel
	"tutorial_offered": false,      # the main menu has suggested it once
	"anim_speed": 1.0,              # duel animation speed (1, 1.5 or 2)
	"turn_alert": true,             # flash the taskbar + sound when it's your move and the game isn't in front
	"rival_emotes": true,           # show the opponent's emotes
	"forecast": true,               # while you aim an attack, what it would do to each target (duel/forecast.gd)
	"coach": true,                  # tips in a new player's first matches (scripts/duel/coach.gd)
	"coach_seen": [],               # the ones this device has told
	"story_comic": true,            # Story Mode: its comic before a fight (off: straight to it; together, both have to want that)
	"play_of_match": true,          # your biggest turn, before the results (ui/play_of_match.gd)
	"library_sort": "rarity",       # the order the Card Library's cards are in, and the deck builder's (ui/card_sort.gd)
	"deck_sort": "rarity",
	"near_name": "",                # nearby play with no account signed in: what the others see (screens/nearby.gd)
	"near_deck": "",                # and the deck last played there
	"haptics": true,                # phones and controllers: a buzz on big hits and KOs (Game.buzz)
	"adaptive_music": true,         # layers come in over the duel's music as it heats up (duel.gd _heat_music)
	"phone_notifications": true,    # Android: invites, the daily reward, results and updates (scripts/push.gd)
	"battery_saver": true,          # phones: 30 fps and solid panels instead of frosted glass (else 60 fps)
	"glow_symbols": false,          # colour-blind help: a shape on every glow, not just its colour
	"cb_colors": false,             # colour-blind colours: keywords by what they do, stat changes blue ▲ / orange ▼ (Keywords.color)
	"text_size": 0,                 # 0 normal, 1 large, 2 larger: reading text and small print (UI.text_size)
	"screen_fx": 1.0,               # screen shake, flashes and impact frames: 1 full, 0.5 reduced, 0 off
	"photosensitive": false,        # Photosensitive mode: no flashes, flickers or quick changes in brightness (photosafe)
	"ambience_volume": 0.8,         # rain, the crowd, the wind (Game.sound)
	"events_seen": [],              # what's on (ui/event_page.gd) opens by itself once for each
	"last_seen_version": "",        # patch notes are shown once per new version (screens/main_menu.gd)
	"display_version": 1,           # settings saved before 1 had the old 1600×900 window: moved to the new default once
}
## The server's address before the game had its own domain (still works, for older builds)
const OLD_SERVER_URL := "https://alleywaybrawlers.duckdns.org"
## Settings that resize or move the window. Changing the window in the middle of a button's click
## left the button stuck (the next clicks on it did nothing), so these apply a moment later.
const DISPLAY_KEYS := ["window_mode", "resolution"]
var _display_pending := false
## Settings → Display → Graphics Quality: what each preset sets
const GRAPHICS := {"high": {"arena_fx": 1.0, "arena_3d": true, "card_motion": true}, "medium": {"arena_fx": 0.6, "arena_3d": true, "card_motion": true},
	"low": {"arena_fx": 0.25, "arena_3d": false, "card_motion": false}}
const ErrorReport := preload("res://scripts/error_report.gd")
const ERROR_SEND_SECS := 20.0
const UPDATE_CHECK_SECS := 300.0   # while the game is open: is there a new version?
## Screens where an update prompt would interrupt play (it waits for the next check)
const BUSY_SCREENS := ["boot", "duel", "matchmaking", "ffa_lobby", "nearby", "turf_defense", "story", "rps", "post_match"]

var settings := DEFAULT_SETTINGS.duplicate()
var settings_held := " res://tests/" in " " + " ".join(OS.get_cmdline_args())   # (a test: what it sets stays its own, never the player's file)
var player := {}            # /api/profile/me
var offline := false        # no server: CPU duels (with a starter deck, or yours as this device last saw it) and nearby play, nothing is saved
var last_email := ""
## Developer option: run against another server without saving it (launch with -- --server=<url>)
var server_override := ""
var duel_setup := {}        # fight mode → rock-paper-scissors → duel
var queue_ranked := false   # the matchmaking screen queues for Ranked (true) or Casual
var view_player_id := ""    # social → profile: show this friend's profile instead of yours
var match_result := {}      # duel → post-match
var first_steps: Array = []  # a new player's first steps, as the menu's quests last had them (backend/economy/first_steps.js)
var start_now := ""         # fight mode starts this at once ("cpu": a first step's GO)
var story_at := {}          # Story Mode opens on this campaign: {clan, chapter (0: the next one)}
var xp_seen := -1           # total XP the menu's bar last showed (-1: not yet): it fills on from there
## Veteran cards (GET /api/veterans, load_veterans): card id → {wins, plays, xp, tier}, and the tiers
## [{tier, xp, name}]. A card's frame: UI.veteran_fx; its card XP: UI.veteran_box.
var veterans := {}
var veteran_tiers: Array = []
## Animated cards (GET /api/animated, backend/economy/animated.js): the ones the player owns (card id → true)
## and every card that has an animated version, with its prices: [{id, rarity, dust, contraband, owned}]
var animated := {}
var animated_offers: Array = []
var animated_resets_in := 0   # seconds until the shop's featured animated cards change (midnight UTC)
## Variant covers (GET /api/variants, backend/economy/variants.js): the style each of the player's cards wears (card id → style),
## and all of it: {owned: [{card, style, worn}], tokens: [{source, style, clan, name}], featured: [{card, style, price, full}], resetsIn}
var covers := {}
var variants := {}
var _covers_busy := false

## Music, ambience and stings (scripts/audio/soundscape.gd): Game.sound.music("duel"), .ambience("crowd")
var sound: Node
## Controller support (scripts/pad.gd): Game.pad.pointer(self) is where the mouse, or the controller's pointer, is
var pad: PadScript
const PadScript := preload("res://scripts/pad.gd")
## Touch screens (scripts/touch.gd): taps, drags, hold to zoom, pinch, the back button
var touch: Node
## Phones without black bars (scripts/widescreen.gd): Game.wide.margin is where the 1920×1080 frame sits on the screen
var wide: Node
## Steam (scripts/steam.gd): on only in the Steam build; otherwise steam.active is false and it does nothing
var steam: SteamScript
const SteamScript := preload("res://scripts/steam.gd")
var _errors: ErrorReport   # sends the game's errors to the server (scripts/error_report.gd)
var _fade: ColorRect
var _fps: Label
var _going := false
var _update_shown := false   # the update prompt is up (or the player is sent to download)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	# Pictures drawn smaller than they are smoothed, not picked at pixel by pixel (project.godot says so too, but a patch can't bring that)
	get_tree().root.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for bus in ["Music", "SFX", "Ambience"]:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	sound = load("res://scripts/audio/soundscape.gd").new()
	sound.name = "Soundscape"
	add_child(sound)
	pad = PadScript.new()   # (made here, not an autoload: patches can't add autoloads)
	pad.name = "Pad"
	add_child(pad)
	wide = load("res://scripts/widescreen.gd").new()
	wide.name = "Widescreen"
	add_child(wide)
	touch = load("res://scripts/touch.gd").new()
	touch.name = "Touch"
	add_child(touch)
	steam = SteamScript.new()
	steam.name = "Steam"
	add_child(steam)

	var layer := CanvasLayer.new()
	layer.layer = 100
	add_child(layer)
	_fade = ColorRect.new()
	_fade.size = Vector2(1920, 1080)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var wipe := ShaderMaterial.new()
	wipe.shader = preload("res://shaders/wipe.gdshader")
	_fade.material = wipe
	layer.add_child(_fade)
	_fps = Label.new()
	_fps.position = Vector2(1840, 4)
	_fps.add_theme_color_override("font_color", Color(0.6, 1, 0.6))
	_fps.add_theme_color_override("font_outline_color", Color.BLACK)
	_fps.add_theme_constant_override("outline_size", 4)
	layer.add_child(_fps)

	_errors = ErrorReport.new()
	OS.add_logger(_errors)
	_errors.start_session()
	var send := Timer.new()
	send.wait_time = ERROR_SEND_SECS
	send.autostart = true
	send.timeout.connect(_send_error_reports)
	add_child(send)

	var updates := Timer.new()
	updates.wait_time = UPDATE_CHECK_SECS
	updates.autostart = true
	updates.timeout.connect(_check_for_update)
	add_child(updates)

	_load_settings()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--server="):
			server_override = a.trim_prefix("--server=")
	apply_settings()
	var session := ConfigFile.new()
	if session.load(SESSION_PATH) == OK:
		Api.token = session.get_value("auth", "token", "")
		last_email = session.get_value("auth", "email", "")


func _process(_delta: float) -> void:
	# A phone left alone outside a match (no touch for IDLE_SECS) drops to IDLE_FPS: the menus barely move
	if mobile() and Engine.max_fps != IDLE_FPS and Time.get_ticks_msec() - _touched_msec > IDLE_SECS * 1000 and not _in_match():
		Engine.max_fps = IDLE_FPS
	_fps.visible = settings.show_fps
	if _fps.visible:
		_fps.text = "%d FPS" % Engine.get_frames_per_second()


# ── Screens ──────────────────────────────────────────────────────────────────

func go(screen: String) -> void:
	if _going:
		return
	_going = true
	var room: String = ROOMS.get(screen, "bg_%s.jpg" % screen)   # (its room starts loading while the wipe goes over)
	UI.prefetch_room(load("res://scripts/holiday.gd").picture(room) if screen == "main_menu" else room)
	if screen in ["story", "fight_mode"]:   # (both look out over the city)
		load("res://scripts/ui/city_view.gd").prefetch()
	_touched_msec = Time.get_ticks_msec()   # (a phone idling at IDLE_FPS: a match found while it waited opens smoothly)
	Engine.max_fps = fps_target()
	# A slanted panel sweeps across, the scene changes behind it, and it sweeps on off
	var wipe: ShaderMaterial = _fade.material
	_fade.mouse_filter = Control.MOUSE_FILTER_STOP   # no clicks while switching
	Sfx.play("whoosh", 1.15, -8.0)
	var t := create_tween()
	t.tween_method(func(p: float): wipe.set_shader_parameter("progress", p), 0.0, 1.0, 0.2).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	await UI.ended(t)
	Engine.time_scale = 1.0
	wide.use(false)   # (a menu that can be lower says so itself: Screen._low)
	var err := get_tree().change_scene_to_file(SCREENS[screen])
	await get_tree().process_frame
	_going = false
	if err != OK:
		# The game's files changed underneath it (an update was installed): only a restart helps
		_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wipe.set_shader_parameter("progress", 0.0)
		_restart_prompt("RESTART TO FINISH UPDATING", "The game was updated while it was open. Restart to keep playing.")
		return
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	t = create_tween()
	t.tween_method(func(p: float): wipe.set_shader_parameter("progress", p), 1.0, 2.0, 0.3).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	t.tween_callback(func(): wipe.set_shader_parameter("progress", 0.0))


func _exit_tree() -> void:
	if _errors:
		_errors.end_session()


func _notification(what: int) -> void:
	if _errors == null:
		return
	if what == NOTIFICATION_APPLICATION_PAUSED:
		_errors.end_session()
	elif what == NOTIFICATION_APPLICATION_RESUMED:
		_errors.mark_open()


## A new version came out while the game is open: in the menus (never mid-match), tell the
## player and restart into it. A patch installs on the restart (boot screen); a full build
## that's required is downloaded.
func _check_for_update() -> void:
	if offline or _update_shown or OS.has_feature("editor") or DisplayServer.get_name() == "headless" or SteamScript.build():
		return   # (Steam updates the Steam build itself)
	var scene := get_tree().current_scene
	if scene == null or _going or BUSY_SCREENS.any(func(s): return scene.scene_file_path == SCREENS[s]):
		return
	# (loaded here, not preloaded: it needs the other autoloads, which start after this one)
	var sync: GDScript = load("res://scripts/content_sync.gd")
	var v: Dictionary = await sync.fetch_version()
	if v.is_empty() or _update_shown:
		return
	var mine: String = sync.game_version()
	if sync.patch_fits(v.get("patch"), mine):
		_restart_prompt("UPDATE READY", "Version %s is out. The game will restart to update (it only takes a moment)." % v.patch.version)
	elif sync.compare_versions(mine, str(v.get("minimum", "0"))) < 0:
		var url := str(v.get("downloadUrl", ""))
		var leave := func():
			if url != "":
				OS.shell_open(url)
			get_tree().quit()
		_update_shown = true
		UI.dialog(_prompt_root(), "UPDATE REQUIRED",
			"Version %s is out (you have %s). Download it to keep playing online." % [v.get("latest", "?"), mine],
			[["DOWNLOAD" if url != "" else "QUIT", leave, UI.GREEN]], UI.GOLD)


## A prompt whose only way on is restarting the game (the boot screen then installs the update).
func _restart_prompt(heading: String, text: String) -> void:
	_update_shown = true
	UI.dialog(_prompt_root(), heading, text, [["RESTART NOW", Patcher.restart, UI.GREEN]], UI.GOLD)


## A layer above every screen for prompts that must show whatever screen is up (or broken).
func _prompt_root() -> Control:
	var layer := CanvasLayer.new()
	layer.layer = 90
	add_child(layer)
	var root := Control.new()
	root.size = Vector2(1920, 1080)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE   # (the dialog's veil takes the clicks)
	layer.add_child(root)
	return root


## Errors since the last send go to the server (backend/routes/telemetry.js).
func _send_error_reports() -> void:
	var batch := _errors.take()
	if batch.is_empty():
		return
	if offline:
		_errors.give_back(batch)
		return
	if OS.has_feature("editor"):   # (run from the editor or a test: not a player's game, nothing to report)
		return
	_errors.muted = true
	var r: Dictionary = await Api.request("POST", "/api/telemetry/errors", {
		"version": str(ProjectSettings.get_setting("application/config/version", "")),
		"os": "%s %s" % [OS.get_name(), OS.get_version()], "errors": batch})
	_errors.muted = false
	if int(r.get("status", 0)) == 0:
		_errors.give_back(batch)   # server unreachable: try again later


## It's the player's move (or a match or challenge is waiting) while the game window isn't in
## front: flash the taskbar button and play a sound. Settings → Gameplay → Turn Alerts.
func alert(sound := true) -> void:
	if not settings.get("turn_alert", true) or DisplayServer.get_name() == "headless":
		return
	if get_tree().root.has_focus():
		return
	DisplayServer.window_request_attention()
	if sound:
		Sfx.play("ambush", 1.3)


# ── Session ──────────────────────────────────────────────────────────────────

const LOGIN_ENDED := "You've been signed out: it's been a while, or your password was changed. Log in to carry on."
const RENEW_SECS := 86400.0
var login_note := ""        # why the login screen is up, when the player didn't ask for it (it shows it once)
var _renewed_msec := -1     # when this login was last made new

func sign_in(token: String, profile: Dictionary, email: String) -> void:
	Api.token = token
	_renewed_msec = Time.get_ticks_msec()
	player = profile
	offline = false
	last_email = email
	_save_session()
	Net.connect_to_server()


## Signs in with the Steam account (backend/routes/steam.js). create: make a player if there isn't
## one yet. → {ok, created} or {ok: false, code: "no_account" | "", error}
func steam_sign_in(create := false) -> Dictionary:
	var ticket: String = await steam.web_ticket()
	if ticket == "":
		return {"ok": false, "code": "", "error": "Steam didn't give a sign-in ticket. Is Steam running?"}
	var r := await Api.request("POST", "/api/steam/login", {"ticket": ticket, "create": create})
	if not r.ok:
		return {"ok": false, "code": str(r.data.get("code", "")) if r.data is Dictionary else "", "error": r.error}
	sign_in(str(r.data.token), r.data.player, "")
	sync_steam_achievements()
	return {"ok": true, "created": bool(r.data.get("created", false))}


## Links the signed-in player to this Steam account: from then on Steam signs them in. → "" or why not
func link_steam() -> String:
	var ticket: String = await steam.web_ticket()
	if ticket == "":
		return "Steam didn't give a sign-in ticket. Is Steam running?"
	var r := await Api.request("POST", "/api/steam/link", {"ticket": ticket})
	if not r.ok:
		return r.error
	player.steam_linked = true
	sync_steam_achievements()
	return ""


## Steam gets every achievement the player has already unlocked (it ignores ones it has).
func sync_steam_achievements() -> void:
	if not steam.active or offline:
		return
	var r := await Api.request("GET", "/api/achievements")
	if r.ok and r.data is Dictionary:
		for a in r.data.get("achievements", []):
			if a is Dictionary and a.get("unlocked", false):
				steam.unlock(str(a.get("id", "")))


## The server doesn't take this login any more (api.gd, net.gd): to the login screen, which says why. Not in the middle of a
## match that's still connected: that goes on, and the next screen finds out.
func login_ended() -> void:
	while _going:
		await get_tree().process_frame
	var scene := get_tree().current_scene
	if offline or Api.token == "" or (scene and scene.scene_file_path in [SCREENS["boot"], SCREENS["login"]]) or (_in_match() and Net.is_open):
		return
	sign_out()
	login_note = LOGIN_ENDED
	go("login")


## From playing offline: back through the start-up screen (updates, new cards), with the login that's saved, if there is one.
func go_online() -> void:
	offline = false
	player = {}
	go("boot")


func sign_out() -> void:
	Net.push.stop()   # (this phone stops getting the account's notifications)
	Net.disconnect_from_server()
	Api.token = ""
	player = {}
	offline = false
	_save_session()


## A match against the server's CPU (VS CPU, or Ranked). CPU matches run on the server so
## the result, and the rewards, can be trusted. mp:start then opens the duel (net.gd).
## Returns "" once requested, or why it couldn't be.
## district: a turf map fight (arena is the district): the CPU is the gang running it.
func request_cpu_match(ranked: bool, difficulty := "normal", challenge := false, arena := "", district := false, story := {}) -> String:
	Net.connect_to_server()
	var give_up := Time.get_ticks_msec() + 8000   # real time, not game time
	while not Net.is_open and Time.get_ticks_msec() < give_up:
		await get_tree().process_frame
	if not Net.is_open:
		return "Can't reach the game server. CPU matches run on the server so their rewards count; check your connection, or play offline from the login screen."
	var ask := {"ranked": ranked, "difficulty": difficulty, "challenge": challenge, "arena": arena, "district": district}
	if not story.is_empty():   # (a Story Mode chapter: {campaign, chapter, deck})
		ask.story = story
	Net.send("mp:cpu", ask)
	return ""


## Is a free pack waiting at the end of the tutorial (once a player)?
func tutorial_pack() -> bool:
	return first_steps.any(func(q): return q.id == "first_tutorial" and not q.claimed)


## The guided first duel (scripts/duel/tutorial.gd). Works signed in or offline.
func start_tutorial() -> void:
	duel_setup = {"mode": "tutorial"}
	go("duel")


func play_offline() -> void:
	offline = true
	player = {"username": "Guest", "level": 1, "xp": 0, "karat": 0, "contraband": 0,
		"rank": "rookie", "rank_points": 0, "wins": 0, "losses": 0, "avatar_url": ""}


## Refresh the player from the server. → false if that couldn't be done
func refresh_player() -> bool:
	return await check_login() == "ok"


## Is the login still good? "ok" (and the player refreshed), "ended" (they have to log in again), or "away": the server can't
## be reached, or is only just starting. That says nothing about the login, so it's kept.
func check_login() -> String:
	if offline:
		return "ok"
	var was: String = Api.token
	var r := await Api.request("GET", "/api/profile/me")
	if offline or Api.token != was:
		return "ok"   # (gone offline, signed out or in as somebody else meanwhile: this answer is no news about that)
	if r.ok and r.data is Dictionary:
		player = r.data
		Net.connect_to_server()
		_renew_login()
		return "ok"
	return "ended" if r.status == 401 or (r.status == 404 and r.data is Dictionary) else "away"   # (404: an account that's gone)


## A fresh login for the one that's saved, once a day at most: it runs out so long after the player last played, not after they
## last typed their password (backend/utils/sessions.js).
func _renew_login() -> void:
	if _renewed_msec >= 0 and Time.get_ticks_msec() - _renewed_msec < RENEW_SECS * 1000.0:
		return
	_renewed_msec = Time.get_ticks_msec()
	var was: String = Api.token
	var r := await Api.request("POST", "/api/auth/renew")
	if Api.token != was:   # (signed out, or in as somebody else, meanwhile)
		return
	if r.ok and r.data is Dictionary and str(r.data.get("token", "")) != "":
		Api.token = str(r.data.token)
		_save_session()
	else:
		_renewed_msec = -1


func _save_session() -> void:
	if settings_held:
		return   # (a test: the player's own login stays saved)
	var cfg := ConfigFile.new()
	cfg.set_value("auth", "token", Api.token)
	cfg.set_value("auth", "email", last_email)
	cfg.save(SESSION_PATH)


# ── Settings ─────────────────────────────────────────────────────────────────

func set_setting(key: String, value) -> void:
	settings[key] = value
	if key in DISPLAY_KEYS:   # (the window changes a moment later, not in the middle of the click that asked)
		_save_settings()
		if not _display_pending:
			_display_pending = true
			await get_tree().create_timer(0.05).timeout
			_display_pending = false
			apply_settings()
		return
	if key == "graphics" and GRAPHICS.has(value):   # a preset sets its parts
		for k in GRAPHICS[value]:
			settings[k] = GRAPHICS[value][k]
	elif key == "text_size":   # (screens opened from now on get the new sizes)
		UI.reset_theme()
	elif key in ["arena_fx", "arena_3d", "card_motion"]:   # a part changed by hand: the preset it matches, or custom
		settings.graphics = "custom"
		for g in GRAPHICS:
			if GRAPHICS[g].keys().all(func(k): return settings[k] == GRAPHICS[g][k]):
				settings.graphics = g
	if key in ["holiday_arenas", "arena_3d", "graphics"]:
		load("res://scripts/holiday.gd").again(self)   # (which of the season's arenas it needs now)
	apply_settings()
	_save_settings()


## Settings → Gameplay → Photosensitive Mode: no flashing anywhere. Screen flashes, impact frames,
## colour splits and shake are off, a Striver's promotion changes form once slowly instead of
## flickering between its forms, cards don't flash white when hit, glints and twinkles are off,
## arena lightning and blinking lights stop, flickering faces and neon signs hold still. Animated cards still move, slower:
## what would flash in them (lightning, gunshots, explosions) glows softly (card_core.gdshaderinc `calm`, tests/calm_test.gd).
func photosafe() -> bool:
	return bool(settings.get("photosensitive", false))


## How strong screen flashes, shake and post effects are: Screen Shake & Flashes, and none at all in
## Photosensitive mode.
func flash_level() -> float:
	return 0.0 if photosafe() else clampf(float(settings.get("screen_fx", 1.0)), 0.0, 1.0)


## How much moves in an arena (ArenaLife's level): Settings → Arena Effects, thinned further by
## Screen Shake & Flashes, and held at medium by a phone's Battery Saver.
func arena_level() -> float:
	var level := clampf(float(settings.get("arena_fx", 1.0)), 0.0, 1.0) * clampf(float(settings.get("screen_fx", 1.0)), 0.0, 1.0)
	return minf(level, GRAPHICS.medium.arena_fx) if battery_saver() else level


## The windowed size: the setting, or the biggest of SettingsPanel.RESOLUTIONS that fits the screen
## (with room for the title bar and taskbar) when it doesn't.
func window_size() -> Vector2i:
	var parts: PackedStringArray = str(settings.resolution).split("x")
	var want := Vector2i(int(parts[0]), int(parts[1])) if parts.size() == 2 else Vector2i(1920, 1080)
	var room := DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen()).size - Vector2i(0, 40)
	if want.x <= room.x and want.y <= room.y:
		return want
	var best := Vector2i(1280, 720)
	for r in SettingsPanel.RESOLUTIONS:
		var p: PackedStringArray = str(r).split("x")
		var s := Vector2i(int(p[0]), int(p[1]))
		if s.x <= room.x and s.y <= room.y and s.x > best.x:
			best = s
	return best


## A phone or tablet (the Android build; "--mobile" tries it on a PC): touch, no windows, no keyboard.
## Haptics: a short buzz (ms long, strength 0..1) on a big hit or a KO: a phone's (Android; the APK has the vibrate
## permission from 0.9.172), and the controller's while it's in use. Settings → Vibration turns it off. Buzzes
## closer together than 90 ms merge, unless the new one is harder.
var _buzz_at := 0
var _buzz_was := 0.0


func buzz(ms: int, strength := 1.0) -> void:
	if not settings.get("haptics", true) or not (pad.active or OS.has_feature("android")):
		return
	var now := Time.get_ticks_msec()
	if now - _buzz_at < 90 and (strength <= _buzz_was or not pad.active):
		return
	_buzz_at = now
	_buzz_was = strength
	if pad.active:   # (its light motor hums for anything; the heavy one thumps on what's hard)
		Input.start_joy_vibration(pad.device(), clampf(strength * 0.8, 0.08, 1.0), clampf((strength - 0.25) * 1.3, 0.0, 1.0), ms * 2.2 / 1000.0)
	else:
		Input.vibrate_handheld(ms, clampf(strength, 0.1, 1.0))


## Two beats (lub-dub), for when it's nearly over.
func buzz_heart() -> void:
	buzz(45, 0.45)
	get_tree().create_timer(0.2).timeout.connect(func(): buzz(60, 0.6))


func mobile() -> bool:
	if _mobile == -1:
		_mobile = 1 if OS.has_feature("mobile") or "--mobile" in OS.get_cmdline_user_args() else 0
	return _mobile == 1

var _mobile := -1


## Phones: Battery Saver (on unless turned off in Settings → Gameplay).
## How many pixels a live 3D picture this big (in the 1920x1080 frame's units) is drawn with: what the screen really
## shows it with, times k (above 1: drawn finer, then smoothed down, so no edge is a staircase), 2160 high at most.
func sharp_size(frame: Vector2, k := 1.0) -> Vector2i:
	var window := Vector2(DisplayServer.window_get_size())
	var real := maxf(0.5, minf(window.x / 1920.0, window.y / 1080.0))
	return Vector2i(frame * minf(real * k, maxf(real * minf(k, 1.0), 2160.0 / frame.y)))


func battery_saver() -> bool:
	return mobile() and bool(settings.get("battery_saver", true))


## The frame rate cap: the player's on a computer; on a phone 30 with Battery Saver, else 60 (never the
## screen's 90-120: a card game doesn't need it, and it's most of the battery)
func fps_target() -> int:
	if mobile():
		return 30 if battery_saver() else 60
	return int(settings.fps_cap)


const IDLE_SECS := 30
const IDLE_FPS := 10
var _touched_msec := 0


func _input(event: InputEvent) -> void:
	if mobile() and (event is InputEventScreenTouch or event is InputEventScreenDrag or event is InputEventMouseButton or event is InputEventKey):
		_touched_msec = Time.get_ticks_msec()
		if Engine.max_fps == IDLE_FPS:
			Engine.max_fps = fps_target()


func _in_match() -> bool:
	var s := get_tree().current_scene
	return s != null and s.scene_file_path == SCREENS["duel"]


func apply_settings() -> void:
	_set_bus("Music", settings.music_volume)
	_set_bus("SFX", settings.sfx_volume)
	_set_bus("Ambience", float(settings.get("ambience_volume", 0.8)))
	Engine.max_fps = fps_target()
	_touched_msec = Time.get_ticks_msec()
	if DisplayServer.get_name() == "headless" or mobile():
		return   # (a phone's game is always full screen, at the phone's own refresh rate)
	DisplayServer.window_set_vsync_mode(
		DisplayServer.VSYNC_ENABLED if settings.vsync else DisplayServer.VSYNC_DISABLED)
	match settings.window_mode:
		"fullscreen":
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		"exclusive":
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN)
		_:
			if DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_WINDOWED:
				DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			var size := window_size()
			if DisplayServer.window_get_size() != size:
				DisplayServer.window_set_size(size)
				var screen := DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen())
				DisplayServer.window_set_position(screen.position + (screen.size - size) / 2)


func _set_bus(bus: String, volume: float) -> void:
	var idx := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_mute(idx, volume <= 0.0)
	AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(volume, 0.0001)))


func _load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) != OK:
		return
	for key in DEFAULT_SETTINGS:
		settings[key] = cfg.get_value("settings", key, DEFAULT_SETTINGS[key])
	if not cfg.has_section_key("settings", "arena_3d") and float(settings.arena_fx) < 0.5:   # (saved before there were 3D arenas, on low graphics)
		settings.arena_3d = false
	if int(cfg.get_value("settings", "display_version", 0)) < 1:   # (the old default window: to the new default display)
		settings.window_mode = DEFAULT_SETTINGS.window_mode
		settings.resolution = DEFAULT_SETTINGS.resolution
		settings.display_version = DEFAULT_SETTINGS.display_version
		_save_settings()
	if str(settings.server_url).strip_edges().trim_suffix("/") == OLD_SERVER_URL:   # (the old default: to the new address)
		settings.server_url = DEFAULT_SETTINGS.server_url
		_save_settings()


func _save_settings() -> void:
	if settings_held:
		return
	var cfg := ConfigFile.new()
	for key in DEFAULT_SETTINGS:   # (not the settings panel's working values)
		cfg.set_value("settings", key, settings[key])
	cfg.save(SETTINGS_PATH)


# ── Music ────────────────────────────────────────────────────────────────────

## The menu track across menu screens (it keeps playing from screen to screen), no ambience.
func play_menu_music() -> void:
	sound.music("menu")
	sound.ambience("")


func stop_music() -> void:
	sound.music("", 0.6)


# ── Veteran cards ─────────────────────────────────────────────────────────────

## Fetches the player's veteran cards (on the menu, and after each match).
func load_veterans() -> void:
	if offline or Api.token == "":
		return
	var r := await Api.request("GET", "/api/veterans")
	if r.ok and r.data is Dictionary:
		veterans = r.data.get("cards", {}) if r.data.get("cards") is Dictionary else {}
		veteran_tiers = r.data.get("tiers", []) if r.data.get("tiers") is Array else []


## Cards you've got but not looked at yet (an inventory row's "fresh") are marked NEW! in the deck builder and the Card Library, until
## you hover over them: the server keeps which, so it's the same on all your devices.
var _looked := {}           # those looked at since the game started
var _tell_looked: Array = []


func is_fresh(row: Dictionary) -> bool:
	return row.get("fresh", false) == true and not _looked.has(str(row.get("art_url", "")))


func looked_at(id: String) -> void:
	if id == "" or _looked.has(id):
		return
	_looked[id] = true
	_tell_looked.append(id)
	if _tell_looked.size() > 1:   # (one already on its way takes them all)
		return
	await get_tree().create_timer(1.2).timeout
	var some := _tell_looked
	_tell_looked = []
	Api.request("POST", "/api/profile/inventory/seen", {"cards": some})


## The cards the player is after (backend/economy/wanted.js): marked in the Card Library, pointed out in the auction house and in packs.
func wants(id: String) -> bool:
	return id != "" and player.get("wanted") is Array and player.wanted.has(id)


## Put a card on the wanted list, or take it off. → the server's answer
func want(id: String, on: bool) -> Dictionary:
	var r := await Api.request("PUT", "/api/profile/wanted", {"card": id, "on": on})
	if r.ok and r.data is Dictionary and r.data.get("wanted") is Array:
		player.wanted = r.data.wanted
	return r


func load_animated() -> void:
	if offline or Api.token == "":
		return
	var r := await Api.request("GET", "/api/animated")
	if r.ok and r.data is Dictionary and r.data.get("cards") is Array:
		animated_offers = r.data.cards
		animated_resets_in = int(r.data.get("resetsIn", 0))
		animated = {}
		for o in animated_offers:
			if o is Dictionary and o.get("owned", false):
				animated[str(o.get("id", ""))] = true


## The player's variant covers.
func load_covers() -> void:
	if offline or Api.token == "" or _covers_busy:
		return
	_covers_busy = true
	var r := await Api.request("GET", "/api/variants")
	_covers_busy = false
	if r.ok and r.data is Dictionary:
		take_covers(r.data)


## The server's word on them, as it stands now (its answer to every change says it all again).
func take_covers(d: Dictionary) -> void:
	variants = d
	covers = {}
	for o in d.get("owned", []):
		if o is Dictionary and o.get("worn", false):
			covers[str(o.get("card", ""))] = str(o.get("style", ""))


## How the player's cards look, both at once: which are animated, and the covers they wear.
func load_looks() -> void:
	load_covers()
	await load_animated()
	while _covers_busy:
		await get_tree().process_frame


## The variant cover a card shows ("": its own picture). A card dict may say so itself ("cover": a duel's card, its owner's;
## a preview); otherwise what the player's own copy wears.
func cover_of(c: Dictionary) -> String:
	if c.has("cover"):
		return str(c.cover)
	return str(covers.get(str(c.get("art_url", c.get("id", ""))), "")) if not c.get("token", false) else ""


## The card to animate (UI.card_material / rarity_fx's card): c if its art plays, else {}. A card dict may
## say so itself ("anim": a duel's card, its owner's); otherwise the player's own animated cards decide.
func anim_card(c: Dictionary) -> Dictionary:
	if c.has("anim"):
		return c if c.anim else {}
	return c if animated.has(str(c.get("art_url", c.get("id", "")))) else {}


## A card's veteran tier for this player (0: none).
func veteran_tier(id: String) -> int:
	var v = veterans.get(id)
	return int(v.get("tier", 0)) if v is Dictionary else 0


## How many a card has knocked out in this player's hands.
func veteran_kos(id: String) -> int:
	var v = veterans.get(id)
	return int(v.get("kos", 0)) if v is Dictionary else 0


# ── Duel decks ───────────────────────────────────────────────────────────────

## The player's active deck, ready for DuelState:
##   {deck: [card specs], hideout: [ids], leader: id, name}  or  {error, gate: bool}
## Stats come from the server's card rows; rules data from data/cards.json (matched by art key).
func load_duel_deck() -> Dictionary:
	var r := await Api.request("GET", "/api/deck")
	if not r.ok:
		return {"error": r.error}
	var decks: Array = r.data if r.data is Array else []
	var active = null
	for d in decks:
		if d.get("is_active", false):
			active = d
	if active == null and not decks.is_empty():
		active = decks[0]
	if active == null or int(active.get("card_count", 0)) < 40:
		var msg := "No active deck. Open the Deck Editor and build a deck of 40 to 60 cards first."
		if active != null:
			msg = "Active deck \"%s\" has %d cards (it needs 40 to 60). Edit your deck before starting." % [active.name, int(active.card_count)]
		return {"error": msg, "gate": true}

	var dr := await Api.request("GET", "/api/deck/%s" % active.id)
	if not dr.ok:
		return {"error": dr.error}
	var deck: Array = []
	for row in dr.data.get("cards", []):
		var id := str(row.get("art_url", ""))
		if CardDB.get_card(id).is_empty():
			continue   # not playable by the rules yet
		for i in int(row.get("copies", 1)):
			deck.append(_card_spec(id, row))
	var hideout: Array = []   # (the higher levels the player put in the deck's Hideout)
	for row in dr.data.get("hideout", []):
		var id := str(row.get("art_url", ""))
		if CardDB.get_card(id).is_empty():
			continue
		for i in int(row.get("copies", 1)):
			hideout.append(_card_spec(id, row))
	var leader := ""
	var lrow = dr.data.get("leader")
	if lrow is Dictionary and not CardDB.get_card(str(lrow.get("art_url", ""))).is_empty():
		leader = str(lrow.art_url)
	return {"deck": deck, "hideout": hideout, "leader": leader, "name": str(active.name)}


static func _card_spec(id: String, row: Dictionary) -> Dictionary:
	var spec := {"id": id}
	for key in ["name", "authority", "attack", "defense", "rarity"]:
		if row.get(key) != null:
			spec[key] = row[key]
	return spec
