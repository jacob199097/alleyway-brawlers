extends Node

const WarmUp := preload("res://scripts/ui/warm_up.gd")
const Holiday := preload("res://scripts/holiday.gd")
const NearDecks := preload("res://scripts/near/near_decks.gd")
## Visits every menu screen against the mock server (tests/mock_server.mjs) and saves a
## screenshot of each. Nothing is written to the player's saved settings or session.
## Run (windowed):  godot --path godot res://tests/screens_tour.tscn -- <out_dir> [server_url] [--ffa-only]
## Other modes: --fps (frames per second on each screen), --perf-library (what the Card Library's
## frame time goes on), --craft-only (the card zoom and craft reveal in quick shots), --clans,
## --auction (the auction house's tabs: against a local backend/server.js with auctions in its database,
## as the mock server has none).
## --obtain: the Card Library's HOW TO GET IT for each kind of card.
## --backdrops: the screens over the filmed street, rooftop and yard. --veteran-frames: veteran cards, in the library and the zoom.
## --newcomer: a new player's first minutes (start the mock server with MOCK_NEW=1): the menu's first steps, every step of the
## tutorial, its results and the menu after it (MOCK_CLAN=<id>: as that clan's player).
## --hitches: no pictures: CPU against CPU, and every slow frame with what was being shown (a cold start: with its own APPDATA).
## --forecast: the attack forecast's tags, in a few turns of real matches.
## --ghosts: nobody in the queue: the ghosts offered, one picked and its match; the menu's news of your own; the decks' records.
## --broken: every menu screen when everything it asks for fails (the mock server with MOCK_BROKEN=1): one that goes on waiting is printed.
## --logins: no server as the game starts, the offline menu, and the login screen once a login has run out.
## --puzzle: the Daily Puzzle: the menus' ways in, a try that fails, the hint, and it solved (the mock server's PUZZLE_DAY, PUZZLE_STREAK).
## --coach: a first match with the coach's tips on, and the crowd's Karat after it.
## --season=winter (with any of them): as it is then, with the packs in builds/holiday (tools/make_holiday.mjs).
## --leaders: choosing who leads a deck, a campaign's leaders on the story map, one joining you, the library's words for them
## (the mock server with STORY_CLEARED=pirates:1-2-3-4-5; --calm: in Photosensitive mode; with --phone --mobile, on a phone).
## --long-names (with any of them): every card goes by the longest name in the game, so the FIT check finds where one doesn't fit.
## --rivals: who the CPU is, for each clan: as the match opens, and saying their line.
## --site: the pictures on the website (tools/site_shots.mjs turns them into website/shots).

var _out := "user://tour"


## A pasted deck code with cards the player hasn't got: what the game says, then crafting them all.
func _pasted_code(db) -> void:
	for c in db.get_children():
		if c.has_meta("ui_dialog"):
			c.queue_free()
	var have := {}
	for i in db._inventory:
		have[str(i.get("art_url", ""))] = int(i.get("quantity", 0))
	for much in [3, 40]:
		var clan := ""
		var parts: Array = []
		var leader := ""
		for id in CardDB.all():
			var c: Dictionary = CardDB.get_card(id)
			if c.get("token", false) or have.get(id, 0) > 0 or (clan != "" and str(c.clan) != clan):
				continue
			if str(c.get("cardType", "")) == "leader":
				if leader == "":
					leader = id
					clan = str(c.clan)
			elif clan != "" and int(c.get("level", 1)) == 1 and int(c.get("rarity", 1)) <= 3 and parts.size() < much:
				parts.append("%s*%d" % [id, 1 if much < 10 else 2])
		var code: String = db.CODE_PREFIX + Marshalls.utf8_to_base64("%s|%s|" % [leader, ",".join(parts)])
		db._load_code(code)
		await _shot("k4_code_%d" % much, 1.2)
		var box: Control = UI.dialog_open(db)
		var craft: Array = box.find_children("*", "Button", true, false).filter(func(b): return b.text.begins_with("CRAFT")) if box else []
		print("DECK CODE %d: leader %s, %d kinds missing, craft button %s" % [much, leader, parts.size(), craft[0].text if not craft.is_empty() else "none"])
		if craft.is_empty():
			if box:
				(box.get_meta("cancel") as Callable).call()
			continue
		craft[0].pressed.emit()
		await _shot("k5_crafted_%d" % much, 2.5)
		print("DECK CODE %d: after crafting, deck %d, leader %s" % [much, db._deck.size(), db._leader.art_url if db._leader else "none"])


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		_out = args[0]
	Game.settings.server_url = args[1] if args.size() > 1 and not args[1].begins_with("--") else "http://127.0.0.1:3999"
	Game.settings.show_fps = false   # (the pictures don't show it)
	for a in args:
		if a.begins_with("--season="):
			Holiday.on = a.trim_prefix("--season=")
			var from := ProjectSettings.globalize_path("res://").path_join("../builds/holiday")
			for f in DirAccess.get_files_at(from):
				if f.begins_with(Holiday.on + "_"):
					ProjectSettings.load_resource_pack(from.path_join(f), false)
	DirAccess.make_dir_recursive_absolute(_out)
	# (no waiting for the screen: out of sight, a window is only shown about ten times a second)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 60
	_run()


## Until something's there (a busy computer takes longer), 20 seconds at most.
func _until(there: Callable) -> void:
	for i in 80:
		if there.call():
			return
		await get_tree().create_timer(0.25).timeout


var _sized := false
var _quick := false


func _shot(name: String, wait := 1.6) -> void:
	if not _sized:
		_sized = true
		# A small screen (or a locked one, which Windows makes 1024 wide): a window bigger than it, so the shots stay full size
		if DisplayServer.screen_get_size().x < 1920 and not "--phone" in OS.get_cmdline_user_args():
			var w := get_window()
			w.mode = Window.MODE_WINDOWED
			w.borderless = true
			w.size = Vector2i(1920, 1080)
			w.position = Vector2i.ZERO
			await get_tree().create_timer(0.5).timeout
	if "--site" in OS.get_cmdline_user_args():   # (the mouse in a corner: no card lifted or shown by hovering it)
		get_viewport().warp_mouse(Vector2(4, 4))
	await get_tree().create_timer(wait).timeout
	var img := get_viewport().get_texture().get_image()
	if img and _quick:   # (a run of many: smaller files, sooner written)
		img.resize(1920, 1920 * img.get_height() / img.get_width(), Image.INTERPOLATE_BILINEAR)
		img.save_jpg("%s/%s.jpg" % [_out, name], 0.9)
	elif img:   # (headless: no picture)
		img.save_png("%s/%s.png" % [_out, name])
	print("shot ", name)
	_fits(name)


## Words out of their box, over each other, cut short: printed, with the picture they're by.
func _fits(name: String) -> void:
	for w in Fit.look(get_tree().root):
		print("FIT %s: %s" % [name, w])


## A wait in a match, its words looked at all the way (what's only so while an attack lands, too).
func _watch(name: String, seconds: float) -> void:
	var until := Time.get_ticks_msec() + seconds * 1000.0
	while Time.get_ticks_msec() < until and _screen().name == "Duel":
		await get_tree().create_timer(0.2).timeout
		_fits(name)


func _ghosted() -> void:
	Game.set_setting("tutorial_offered", true)
	Game.go("main_menu")
	await _shot("g1_news", 3.0)
	for d in _screen().find_children("*", "Button", true, false):   # (the daily reward, patch notes: out of the way)
		if d is Button and d.text.begins_with("CLAIM DAY"):
			d.pressed.emit()
	await _shot("g1_news_b", 4.5)
	Game.start_now = "decks"
	Game.go("profile")
	await _shot("g2_profile", 2.6)
	var decks = _screen()._views.get("decks")
	for b in decks.find_children("*", "Button", true, false):
		if b.text == "RECORD":
			b.pressed.emit()
			break
	await _shot("g3_record", 2.2)
	Game.go("deck_builder")
	await get_tree().create_timer(1.0).timeout
	var db = _screen()
	while not db._record.visible:
		await get_tree().process_frame
	db._record.pressed.emit()
	await _shot("g4_builder", 1.8)
	UI.dialog_open(db).get_meta("cancel").call()
	await _shot("g4_builder_b", 0.8)
	for ranked in [true, false]:
		Game.queue_ranked = ranked
		Game.go("matchmaking")
		await _shot("g5_offer%s" % ("_ranked" if ranked else ""), 3.6)
	var mm = _screen()
	mm._rival_is(mm._tray.get_meta("list")[1])
	await _shot("g6_peek", 0.9)
	mm._rival_is({})
	mm._fight_ghost(mm._tray.get_meta("list")[0], mm._tray.get_meta("plates")[0])
	await _shot("g7_picked", 0.4)
	for i in 40:
		await get_tree().create_timer(0.1).timeout
		if _screen() and _screen().get("_intro_on") == true:
			break
	await _shot("g8_intro", 1.1)
	await _shot("g8_intro_b", 1.2)
	await _shot("g9_match", 6.0)


## The screens that list every clan, with 8 made-up clans added to the real ones.
func _clan_shots() -> void:
	var names := ["Syndicate", "Ronin", "Voodoo", "Chrome", "Lucky Sevens", "Tide", "Ember", "Phantom"]
	var colors := ["#e05252", "#e0a052", "#52e0a0", "#52a0e0", "#f2c14e", "#4fc3ff", "#ff7a3d", "#b8b4cc"]
	for i in names.size():   # (a card each, so the game's own clan list has them)
		var id: String = names[i].to_lower().replace(" ", "_")
		CardDB.all()["fake_%s" % id] = {"id": "fake_%s" % id, "name": names[i] + " Grunt", "clan": id, "clanName": names[i],
			"clanColor": colors[i], "clanTag": id, "cardType": "gang_member", "authority": 1, "attack": 500, "defense": 500, "rarity": 1}
	for s in ["clan_select", "shop", "card_library", "deck_builder"]:
		Game.go(s)
		await _shot("10_" + s, 2.4)
	Game.go("shop")
	await get_tree().create_timer(2.0).timeout
	_screen()._scroll(1)
	_screen()._scroll(1)
	await _shot("10_shop_scrolled", 0.8)
	_screen()._show("starters")
	await _shot("10_shop_starters", 2.0)
	_screen()._buy_starter(_screen()._starter_list[0], "karat")
	await _shot("10_shop_starter_buy", 0.8)


## The website's pictures (tools/site_shots.mjs picks and shrinks them). First, staged matches: two
## different clans in a different arena each, full boards (every kind of card, veteran frames, statuses),
## then one real move, so the game's own animation runs, with a run of shots to pick the best frame from.
## Then the menus, a pack opening, a victory and a rank up, Turf Defense (the partner is tests/online_bot.tscn,
## which site_shots.mjs starts on SITE_BOSS) and a free-for-all against the mock server; with --autoplay (as
## site_shots.mjs runs it) the CPU plays this seat in those two, so it isn't put out for being away.
## A card in a scene is an id, or {id, down, def, set (face down), burn, poison, bleed (amounts),
## stasis, freeze, blind, silence, stun (on), equip (the front slot it's attached to)}. Front slot i faces
## the rival's slot 4 - i. move: attack (from, target, spring: the rival's Ambush slot), summon (hand,
## slot), hustle (hand), awaken (slot), luck (slot).
const SITE_BOSS := "veyr"
const SITE_PACK := "arsonists"
const Fit := preload("res://tests/fit_check.gd")
const SITE_SCENES := [
	{"name": "casino", "arena": "casino", "turn": 9, "detail": "card_wild_013", "frames": 34, "every": 0.07,
		"move": {"kind": "attack", "from": 2, "target": 1},
		"you": {"name": "NEONVIPER", "avatar": "card_wild_013", "leader": "card_wild_001", "morale": 4300, "auth": [4, 9], "mastery": 9,
			"front": [{"id": "card_wild_058", "burn": 300}, "card_wild_046", "card_wild_012", "card_wild_055", "card_wild_013"],
			"back": ["card_wild_017", {"id": "card_wild_016", "set": true}, null, {"id": "card_wild_018", "equip": 4}, null],
			"hand": ["card_wild_015", "card_wild_019", "card_wild_041", "card_wild_036", "card_wild_043"],
			"gutter": ["card_wild_010", "card_wild_042"], "vets": {"card_wild_013": 3, "card_wild_012": 2, "card_wild_046": 3, "card_wild_055": 1}},
		"foe": {"name": "SCORCHMARK", "avatar": "card_arso_033", "level": 41, "leader": "card_arso_001", "morale": 3100, "mastery": 8,
			"front": ["card_arso_034", {"id": "card_arso_025", "bleed": 200}, "card_arso_026", "card_arso_033", "card_arso_004"],
			"back": ["card_arso_039", null, {"id": "card_arso_031", "set": true}, null, {"id": "card_arso_038", "set": true}],
			"hand": ["card_arso_027", "card_arso_028", "card_arso_029", "card_arso_030"], "gutter": ["card_arso_022"],
			"vets": {"card_arso_033": 3, "card_arso_026": 2}}},
	{"name": "deploy", "arena": "base", "turn": 6, "phase": "deployment", "detail": "card_mili_044", "frames": 20, "every": 0.08,
		"move": {"kind": "summon", "hand": 0, "slot": 2},
		"you": {"name": "NEONVIPER", "avatar": "card_mili_040", "leader": "card_mili_011", "morale": 5200, "auth": [8, 8], "mastery": 7,
			"front": ["card_mili_037", "card_mili_046", null, "card_mili_058", "card_mili_009"],
			"back": [{"id": "card_mili_032", "set": true}, {"id": "card_mili_005", "set": true}, null, null, null],
			"hand": ["card_mili_044", "card_mili_052", "card_mili_013", "card_mili_031", "card_mili_040"],
			"gutter": ["card_mili_003"], "vets": {"card_mili_037": 2, "card_mili_044": 3, "card_mili_046": 1}},
		"foe": {"name": "GRAVEWALTZ", "avatar": "card_unde_045", "level": 28, "leader": "card_unde_001", "morale": 4700, "mastery": 6,
			"front": ["card_unde_034", "card_unde_002", "card_unde_045", "card_unde_002", "card_unde_013"],
			"back": ["card_unde_027", {"id": "card_unde_024", "set": true}, null, null, null],
			"hand": ["card_unde_021", "card_unde_022", "card_unde_026"], "gutter": ["card_unde_012", "card_unde_007"],
			"vets": {"card_unde_045": 3}}},
	{"name": "evolve", "arena": "observatory", "turn": 7, "detail": "card_nebu_012", "frames": 60, "every": 0.12,
		"move": {"kind": "attack", "from": 2, "target": 1},
		"you": {"name": "NEONVIPER", "avatar": "card_nebu_053", "leader": "card_nebu_009", "morale": 3900, "auth": [3, 8], "mastery": 9,
			"front": ["card_nebu_045", "card_nebu_025", "card_nebu_012", "card_nebu_042", "card_nebu_053"],
			"back": ["card_nebu_043", {"id": "card_nebu_026", "set": true}, null, null, null],
			"hand": ["card_nebu_027", "card_nebu_008", "card_nebu_054", "card_nebu_041"], "hideout": ["card_nebu_013", "card_nebu_014"],
			"gutter": ["card_nebu_011"], "vets": {"card_nebu_053": 3, "card_nebu_012": 2, "card_nebu_013": 2, "card_nebu_025": 1}},
		"foe": {"name": "SALTWATER", "avatar": "card_pira_036", "level": 33, "leader": "card_pira_001", "morale": 4400, "mastery": 7,
			"front": ["card_pira_024", {"id": "card_pira_020", "down": true}, "card_pira_036", "card_pira_034", "card_pira_026"],
			"back": ["card_pira_031", {"id": "card_pira_032", "set": true}, null, null, null],
			"hand": ["card_pira_027", "card_pira_028", "card_pira_029"], "gutter": ["card_pira_017"]}},
	{"name": "brawl", "arena": "docks", "turn": 8, "detail": "card_pira_038", "frames": 36, "every": 0.08,
		"move": {"kind": "attack", "from": 2, "target": 2},
		"you": {"name": "NEONVIPER", "avatar": "card_pira_038", "leader": "card_pira_040", "morale": 4600, "auth": [2, 9], "mastery": 8,
			"front": ["card_pira_033", "card_pira_035", "card_pira_038", "card_pira_037", "card_pira_013"],
			"back": ["card_pira_041", {"id": "card_pira_032", "set": true}, null, null, null],
			"hand": ["card_pira_030", "card_pira_028", "card_pira_027", "card_pira_026"],
			"gutter": ["card_pira_005", "card_pira_018"], "vets": {"card_pira_038": 3, "card_pira_033": 2, "card_pira_013": 2}},
		"foe": {"name": "IRONSIDE", "avatar": "card_mili_040", "level": 37, "leader": "card_mili_011", "morale": 3800, "mastery": 8,
			"front": ["card_mili_035", "card_mili_001", "card_mili_054", "card_mili_034", "card_mili_058"],
			"back": [{"id": "card_mili_005", "set": true}, {"id": "card_mili_031", "set": true}, null, null, null],
			"hand": ["card_mili_038", "card_mili_043", "card_mili_030"], "gutter": ["card_mili_002"]}},
	{"name": "ko", "arena": "graveyard", "turn": 10, "detail": "card_unde_045", "frames": 36, "every": 0.08,
		"move": {"kind": "attack", "from": 2, "target": 1},
		"you": {"name": "NEONVIPER", "avatar": "card_unde_045", "leader": "card_unde_001", "morale": 2900, "auth": [5, 10], "mastery": 9,
			"front": ["card_unde_002", "card_unde_011", "card_unde_045", "card_unde_036", "card_unde_002"],
			"back": ["card_unde_054", {"id": "card_unde_030", "equip": 1}, {"id": "card_unde_028", "set": true}, null, null],
			"hand": ["card_unde_026", "card_unde_021", "card_unde_029", "card_unde_047"],
			"gutter": ["card_unde_010", "card_unde_033", "card_unde_012"], "vets": {"card_unde_045": 3, "card_unde_011": 2}},
		"foe": {"name": "HIGHROLLER", "avatar": "card_wild_046", "level": 45, "leader": "card_wild_001", "morale": 2400, "mastery": 9,
			"front": ["card_wild_035", {"id": "card_wild_009", "down": true}, "card_wild_007", "card_wild_034", "card_wild_041"],
			"back": ["card_wild_056", {"id": "card_wild_057", "set": true}, null, null, null],
			"hand": ["card_wild_014", "card_wild_044"], "gutter": ["card_wild_005", "card_wild_033"], "vets": {"card_wild_007": 2}}},
	{"name": "ambush", "arena": "caldera", "turn": 8, "detail": "card_arso_037", "frames": 46, "every": 0.12,
		"move": {"kind": "attack", "from": 3, "target": 2, "spring": 7},
		"you": {"name": "NEONVIPER", "avatar": "card_mili_047", "leader": "card_mili_011", "morale": 4100, "auth": [3, 9], "mastery": 8,
			"front": ["card_mili_047", "card_mili_040", "card_mili_026", "card_mili_044", "card_mili_037"],
			"back": [{"id": "card_mili_013", "equip": 0}, null, null, null, null],
			"hand": ["card_mili_038", "card_mili_043", "card_mili_030", "card_mili_005"],
			"gutter": ["card_mili_015"], "vets": {"card_mili_040": 3, "card_mili_047": 2}},
		"foe": {"name": "SCORCHMARK", "avatar": "card_arso_033", "level": 41, "leader": "card_arso_001", "morale": 3500, "mastery": 8,
			"front": ["card_arso_022", "card_arso_013", "card_arso_021", "card_arso_020", "card_arso_016"],
			"back": [null, null, {"id": "card_arso_037", "set": true}, null, {"id": "card_arso_032", "set": true}],
			"hand": ["card_arso_027", "card_arso_028"], "gutter": ["card_arso_017"]}},
	{"name": "inferno", "arena": "junkyard", "turn": 9, "phase": "deployment", "detail": "card_arso_036", "frames": 36, "every": 0.1,
		"move": {"kind": "hustle", "hand": 0},
		"you": {"name": "NEONVIPER", "avatar": "card_arso_033", "leader": "card_arso_001", "awake": 2, "morale": 3300, "auth": [6, 10], "mastery": 9,
			"front": ["card_arso_033", "card_arso_034", null, "card_arso_025", "card_arso_010"],
			"back": ["card_arso_039", {"id": "card_arso_038", "set": true}, null, null, null],
			"hand": ["card_arso_036", "card_arso_028", "card_arso_027", "card_arso_029", "card_arso_026"],
			"gutter": ["card_arso_018", "card_arso_019"], "vets": {"card_arso_033": 3, "card_arso_001": 3, "card_arso_010": 2}},
		"foe": {"name": "STARDUST", "avatar": "card_nebu_048", "level": 36, "leader": "card_nebu_009", "morale": 3700, "mastery": 7,
			"front": ["card_nebu_024", "card_nebu_019", "card_nebu_028", {"id": "card_nebu_036", "poison": 200}, "card_nebu_033"],
			"back": [{"id": "card_nebu_029", "set": true}, null, null, null, null],
			"hand": ["card_nebu_010", "card_nebu_027"], "gutter": ["card_nebu_023"]}},
	{"name": "stasis", "arena": "frozen", "turn": 7, "detail": "card_nebu_029", "frames": 30, "every": 0.12,
		"move": {"kind": "attack", "from": 2, "target": 2, "spring": 5},
		"you": {"name": "NEONVIPER", "avatar": "card_unde_034", "leader": "card_unde_001", "morale": 3600, "auth": [2, 8], "mastery": 9,
			"front": ["card_unde_002", "card_unde_036", "card_unde_034", "card_unde_010", "card_unde_002"],
			"back": ["card_unde_027", null, null, null, null],
			"hand": ["card_unde_022", "card_unde_023", "card_unde_025"], "gutter": ["card_unde_008"], "vets": {"card_unde_034": 3}},
		"foe": {"name": "STARDUST", "avatar": "card_nebu_048", "level": 36, "leader": "card_nebu_009", "morale": 4200, "mastery": 7,
			"front": ["card_nebu_045", "card_nebu_047", "card_nebu_024", "card_nebu_019", "card_nebu_042"],
			"back": [{"id": "card_nebu_029", "set": true}, null, {"id": "card_nebu_026", "set": true}, null, null],
			"hand": ["card_nebu_041", "card_nebu_040"], "gutter": ["card_nebu_030"]}},
	{"name": "awaken", "arena": "clocktower", "turn": 11, "phase": "deployment", "detail": "card_pira_001", "frames": 18, "every": 0.12,
		"move": {"kind": "awaken", "slot": 2},
		"you": {"name": "NEONVIPER", "avatar": "card_pira_001", "leader": "card_pira_001", "morale": 2800, "auth": [7, 10], "mastery": 9,
			"front": ["card_pira_024", "card_pira_035", null, "card_pira_036", "card_pira_020"],
			"back": ["card_pira_031", {"id": "card_pira_032", "set": true}, null, null, null],
			"hand": ["card_pira_029", "card_pira_028", "card_pira_030"], "gutter": ["card_pira_002", "card_pira_022"],
			"vets": {"card_pira_001": 3, "card_pira_036": 2}},
		"foe": {"name": "GRAVEWALTZ", "avatar": "card_unde_045", "level": 28, "leader": "card_unde_001", "morale": 3400, "mastery": 6,
			"front": ["card_unde_033", "card_unde_002", "card_unde_034", "card_unde_002", "card_unde_010"],
			"back": ["card_unde_054", {"id": "card_unde_029", "set": true}, null, null, null],
			"hand": ["card_unde_021", "card_unde_022"], "gutter": ["card_unde_013"]}},
	{"name": "luck", "arena": "pit", "turn": 8, "detail": "card_wild_023", "frames": 16, "every": 0.09,
		"move": {"kind": "luck", "slot": 1},
		"you": {"name": "NEONVIPER", "avatar": "card_wild_046", "leader": "card_wild_001", "morale": 3600, "auth": [4, 9], "mastery": 9,
			"front": ["card_wild_052", "card_wild_023", "card_wild_049", "card_wild_004", "card_wild_029"],
			"back": [{"id": "card_wild_018", "equip": 1}, "card_wild_017", {"id": "card_wild_037", "set": true}, null, null],
			"hand": ["card_wild_015", "card_wild_036", "card_wild_044", "card_wild_019"], "gutter": ["card_wild_002"],
			"vets": {"card_wild_023": 3, "card_wild_049": 2, "card_wild_052": 1}},
		"foe": {"name": "STARDUST", "avatar": "card_nebu_048", "level": 36, "leader": "card_nebu_009", "morale": 4100, "mastery": 7,
			"front": ["card_nebu_048", {"id": "card_nebu_056", "stasis": true}, "card_nebu_045", "card_nebu_050", "card_nebu_032"],
			"back": ["card_nebu_046", null, {"id": "card_nebu_007", "set": true}, null, null],
			"hand": ["card_nebu_027", "card_nebu_008"], "gutter": ["card_nebu_004"], "vets": {"card_nebu_048": 3}}},
]


func _site_shots() -> void:
	Engine.time_scale = 1.0
	# A player with a name of their own (the plates in online matches show it)
	var r := await Api.request("POST", "/api/auth/login", {"email": "neonviper@example.com", "password": "x"})
	if r.ok:
		Api.token = r.data.token
		Game.player = r.data.player
	Game.settings.tutorial_offered = true
	Game.settings.last_seen_version = str(ProjectSettings.get_setting("application/config/version", ""))
	if "--menus-only" in OS.get_cmdline_user_args():   # (just the menus, the pack and the results again)
		await _site_menus()
		return
	if not "--online-only" in OS.get_cmdline_user_args():   # (--online-only: just Turf Defense and the free-for-all again)
		var only := ""   # (--scene=inferno: just that staged move again)
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--scene="):
				only = a.trim_prefix("--scene=")
		for s in SITE_SCENES:
			if only == "" or str(s.name) == only:
				await _site_scene(s)
		if only != "":
			return
		await _site_menus()
	await _site_online()


func _site_scene(s: Dictionary) -> void:
	var you: Dictionary = s.you
	var foe: Dictionary = s.foe
	Game.player.username = str(you.name)
	Game.player.level = 34
	Game.player.avatar_url = "card:" + str(you.avatar)
	Game.duel_setup = {"first": "player", "arena": str(s.arena)}
	Game.go("duel")
	await get_tree().create_timer(4.0).timeout
	var d = _screen()
	while d.get("_intro_on"):   # (the opening face-off plays first: duel.gd _match_intro)
		await get_tree().create_timer(0.2).timeout
	await get_tree().create_timer(1.0).timeout
	var st = d.duel
	d.ai_sides = []
	get_viewport().warp_mouse(Vector2(4, 4))
	if d._menu:   # (the opening hand: keep it, so the events waiting on it play out)
		for b in d._menu.find_children("*", "Button", true, false):
			b.pressed.emit()
			break
	var waited := 0.0
	while d._playing and waited < 15.0:
		await get_tree().create_timer(0.2).timeout
		waited += 0.2
	d._queue.clear()
	d._playing = false
	d._close_menu()   # (a card the warm-up match was still asking about)
	st.turn = int(s.get("turn", 8))
	st.active = "player"
	st.phase = str(s.get("phase", "brawl"))
	st.pending = {}
	st._asks = []
	_site_side(st, st.sides.player, you)
	_site_side(st, st.sides.opponent, foe)
	st._recalc()
	# The rival's plate as a player's (name, picture, level, clan mastery); yours with your mastery
	var opp: Panel = d.get_node("HUD/UI/OppPanel")
	for ch in opp.get_children():
		ch.queue_free()
	if "--tight" in OS.get_cmdline_user_args():   # (the longest of everything, for the check: tests/fit_check.gd)
		foe = foe.duplicate()
		foe.merge({"name": "WWMMWWMMWWMM", "level": 100, "mastery": 10}, true)
		you = you.duplicate()
		you.merge({"name": "WWMMWWMMWWMMWW", "mastery": 10}, true)
	d._build_panel("opponent", opp, str(foe.name), "card:" + str(foe.avatar), ("LV %d  ·  " % int(foe.level)) + ("UNDISPUTED CHAMPION" if "--tight" in OS.get_cmdline_user_args() else "ONLINE"), int(foe.level))
	d._names = {"player": str(you.name), "opponent": str(foe.name)}
	d._clan_line(opp, {"clan": str(CardDB.get_card(str(foe.leader)).clanTag), "clan_level": int(foe.mastery)})
	d._clan_line(d.get_node("HUD/UI/PlayerPanel"), {"clan": str(CardDB.get_card(str(you.leader)).clanTag), "clan_level": int(you.mastery)})
	# The board, from the staged state
	for side in ["player", "opponent"]:
		for v in d.hand[side]:
			v.queue_free()
		d.hand[side] = []
		for slot in d.field[side]:
			if d.field[side][slot] != null:
				d.field[side][slot].queue_free()
		d.field[side] = {}
	for side in d.leaders:
		d.leaders[side].queue_free()
	d.leaders.clear()
	for key in d._pile_backs:   # (the piles' moving backs, made with the first leader's clan: made again)
		d._pile_backs[key].rect.queue_free()
	d._pile_backs.clear()
	d._vets = {"player": you.get("vets", {}), "opponent": foe.get("vets", {})}
	for side in d._vets:   # (and how many each has knocked out: more, the higher its rank)
		d._vet_kos[side] = {}
		for id in d._vets[side]:
			d._vet_kos[side][id] = [0, 7, 33, 118][int(d._vets[side][id])] + absi(hash(id)) % 9
	d._make_leader_views()
	d._build_from_view()
	d.counts = st._counts()
	d._refresh_hud()
	d.queue_redraw()
	d._show_detail(CardDB.get_card(str(s.detail)))
	await _shot("site_%s_still" % s.name, 1.4)
	var mv: Dictionary = s.move
	var ok := true
	Engine.time_scale = 0.35   # (slowed, so the shots catch more of the move)
	match str(mv.kind):
		"attack":
			ok = d._act("player", {"kind": "attack", "from": int(mv.from), "target": int(mv.target)})
		"summon":
			d._phase_flash("DEPLOYMENT PHASE", d.BLUE)
			ok = d._act("player", {"kind": "summon", "uid": int(st.sides.player.hand[int(mv.hand)].uid), "slot": int(mv.slot)})
		"hustle":
			ok = d._act("player", {"kind": "hustle", "uid": int(st.sides.player.hand[int(mv.hand)].uid)})
		"awaken":
			var sd: Dictionary = st.sides.player
			sd.leader_state = "awake"
			sd.leader.deployed_turn = st.turn
			sd.field[int(mv.slot)] = sd.leader
			d._ev_awaken({"side": "player", "slot": int(mv.slot), "card": sd.leader.duplicate(true)})
		"luck":
			d._ev_luck({"side": "player", "slot": int(mv.slot), "kind": "coin", "value": 1, "won": true, "need": 1})
	# The questions the move raises, answered here (their events follow the move's in the queue): the
	# rival springs the Ambush the scene names or none; anything else takes its first option (e.g. ATK
	# for a card that promoted)
	var asked := 0
	while ok and not st.pending.is_empty() and asked < 6:
		asked += 1
		var side := str(st.pending.get("side", ""))
		var ids: Array = st.pending.get("options", []).map(func(o): return str(o.get("id", "")))
		var pick := ""
		if side == "opponent" and mv.has("spring") and ids.has(str(mv.spring)):
			pick = str(mv.spring)
		elif ids.has("no"):
			pick = "no"
		elif not ids.is_empty():
			pick = ids[0]
		if pick == "" or not st.do_action(side, {"kind": "choose", "option": pick}):
			break
		d._queue.append_array(st.take_events())
	print("site scene %s: the move %s (%d answered)" % [s.name, "went through" if ok else "was REFUSED", asked])
	for i in int(s.get("frames", 16)):
		await _shot("site_%s_%02d" % [s.name, i], float(s.get("every", 0.1)))
	Engine.time_scale = 1.0
	await get_tree().create_timer(1.0).timeout


## One side of a staged match: its leader (Dormant, or on the street in slot "awake"), field, hand,
## Gutter, Hideout, a deck, Morale and Authority.
func _site_side(st, sd: Dictionary, p: Dictionary) -> void:
	var leader: Dictionary = st.make_card(str(p.leader))
	leader.influence = int(leader.influence) if leader.get("influence") != null else int(leader.base_defense)
	leader.influence_max = leader.influence
	sd.leader = leader
	sd.leader_state = "dormant"
	var field: Array = []
	field.resize(10)
	var front: Array = p.get("front", [])
	for i in front.size():
		if front[i] != null:
			field[i] = _site_card(st, front[i])
	var back: Array = p.get("back", [])
	for i in back.size():
		if back[i] != null:
			var c := _site_card(st, back[i])
			if back[i] is Dictionary and back[i].has("equip") and field[int(back[i].equip)] != null:
				c.equipped_to = field[int(back[i].equip)].uid
			field[5 + i] = c
	if p.has("awake"):
		sd.leader_state = "awake"
		leader.deployed_turn = 1
		field[int(p.awake)] = leader
	sd.field = field
	sd.hand = p.get("hand", []).map(func(e): return _site_card(st, e))
	sd.gutter = p.get("gutter", []).map(func(e): return _site_card(st, e))
	sd.hideout = p.get("hideout", []).map(func(e): return _site_card(st, e))
	sd.deck = []
	for i in 17:
		sd.deck.append(st.make_card(str(p.hand[0])))
	sd.morale = int(p.morale)
	sd.authority = int(p.auth[0]) if p.has("auth") else 4
	sd.authority_max = int(p.auth[1]) if p.has("auth") else 9


func _site_card(st, e) -> Dictionary:
	var spec: Dictionary = e if e is Dictionary else {"id": e}
	var c: Dictionary = st.make_card(str(spec.id))
	c.deployed_turn = 1
	if spec.get("down", false):
		c.downed = true
	if spec.get("def", false):
		c.position = "def"
	if spec.get("set", false):
		c.face_down = true
	if spec.has("burn"):
		c.burn = {"amt": int(spec.burn), "left": 3}
	if spec.has("poison"):
		c.poison = {"amt": int(spec.poison), "left": 3}
	if spec.has("bleed"):
		c.bleed = int(spec.bleed)
	for k in ["stasis", "freeze", "blind", "silence", "stun"]:
		if spec.get(k, false):
			c[k + "_until"] = st.turn + 1
	return c


## The menus, a pack opening (its Epic or better turning over), a victory and a rank up.
func _site_menus() -> void:
	for s in ["main_menu", "fight_mode", "card_library", "deck_builder", "territory", "shop"]:
		Game.go(s)
		await _shot("site_" + s, 2.8)
	var clan: Dictionary = CardDB.clan(SITE_PACK)
	_screen()._buy({"id": SITE_PACK, "label": str(clan.get("name", SITE_PACK)), "image": "%s_booster.png" % SITE_PACK, "color": clan.get("color", "#ff7a3d")}, "karat")
	await _shot("site_pack_ready", 1.8)
	var opening = _screen()._opening
	opening.tear_now()
	for i in 8:
		await _shot("site_pack_burst_%02d" % i, 0.12)
	await get_tree().create_timer(2.0).timeout
	for k in opening._cards:   # the Epic or better, at full length
		if k.rarity >= 4:
			opening._enqueue(k)
	for i in 26:
		await _shot("site_pack_epic_%02d" % i, 0.22)
	opening.reveal_all()
	await _shot("site_pack_done", 4.0)
	var session := await Api.request("POST", "/api/match/start", {"ranked": true})
	Game.match_result = {"result": "win", "player_morale": 2900, "opponent_morale": 0, "turns": 13, "cards_played": 11,
		"match_id": session.data.matchId if session.ok else "",
		"mvp": {"card": CardDB.get_card("card_unde_045"), "owner": "player", "damage": 4100, "kos": 3},
		"mastery": {"clan": "underworld", "name": "Underworld", "color": "#4f1c5e", "xp": 1250, "gained": 100,
			"levels": [0, 300, 700, 1200, 1800, 2500, 3300, 4200, 5200, 6300]}}
	Game.go("post_match")
	await _shot("site_victory", 2.6)
	_screen()._rank_up("underboss")
	await _shot("site_rank_up", 4.2)


## Turf Defense against SITE_BOSS with tests/online_bot.tscn as the partner (its entrance, then the fight),
## then a free-for-all (the mock server fills the table with CPUs of random clans).
## --table=turf or --table=ffa: only that one.
func _site_online() -> void:
	Net.connect_to_server()
	await get_tree().create_timer(1.5).timeout
	var turf := not "--table=ffa" in OS.get_cmdline_user_args()
	if turf:
		Net.coop_join = {"boss": SITE_BOSS, "level": 1}
		Game.go("turf_defense")
	var waited := 0.0
	while turf and _screen().name != "Duel" and waited < 120.0:
		await get_tree().create_timer(0.25).timeout
		waited += 0.25
	if turf and _screen().name == "Duel":
		for i in 26:   # the boss's entrance
			await _shot("site_turf_intro_%02d" % i, 0.4)
		for i in 14:
			await _watch("site_turf_%02d" % i, 4.8)
			await _shot("site_turf_%02d" % i, 0.2)
	elif turf:
		print("site: no Turf Defense match (is the partner bot running?)")
	if "--table=turf" in OS.get_cmdline_user_args():
		return
	Game.go("ffa_lobby")
	await get_tree().create_timer(2.5).timeout
	_screen()._toggle_ready()
	waited = 0.0
	while _screen().name != "Duel" and waited < 90.0:
		await get_tree().create_timer(0.5).timeout
		waited += 0.5
	if _screen().name == "Duel":
		for i in 28:   # (its boards fill slowly)
			await _watch("site_ffa_%02d" % i, 6.8)
			await _shot("site_ffa_%02d" % i, 0.2)


## Settings → Accessibility: the same screens with everything off ("acc_off_") and with Larger text and
## Colour-Blind Colours ("acc_on_"), to compare. Only the settings in memory change: nothing is saved.
func _access_shots() -> void:
	var version := str(ProjectSettings.get_setting("application/config/version", ""))
	for run in [["off", 0, false], ["on", 2, true]]:
		var tag: String = run[0]
		Game.settings.text_size = run[1]
		Game.settings.cb_colors = run[2]
		UI.reset_theme()
		Game.go("main_menu")
		await get_tree().create_timer(2.0).timeout
		SettingsPanel.open(_screen())
		await get_tree().process_frame
		var panel: SettingsPanel = _screen().get_children().filter(func(c): return c is SettingsPanel)[0]
		panel._show("access")
		await _shot("acc_%s_settings" % tag, 0.6)
		panel.close()
		var htp: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
		htp._show("KEYWORDS")
		await _shot("acc_%s_keywords" % tag, 0.8)
		htp.queue_free()
		_screen()._show_patch_notes("0.6.0", version)
		await _shot("acc_%s_patch_notes" % tag, 1.4)
		var poison := ""   # (a card with a few keywords in its text, zoomed)
		for c in CardDB.all().values():
			if UI.Keywords.found(str(c.get("effectText", ""))).size() >= 3 and c.get("cardType") == "gang_member":
				poison = str(c.id)
				break
		Game.go("card_library")
		await get_tree().create_timer(2.4).timeout
		UI.card_zoom(_screen(), CardDB.get_card(poison), true)
		await _shot("acc_%s_zoom" % tag, 1.0)
		# A CPU match, both sides played by the CPU: the card panel, then the battle log
		Game.duel_setup = await Game.load_duel_deck()
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(4.5).timeout
		var d = _screen()
		if d._menu:   # (the opening hand: keep it)
			for b in d._menu.find_children("*", "Button", true, false):
				b.pressed.emit()
				break
		d.ai_sides = ["player", "opponent"]
		d._after_events()
		for i in 3:
			await _shot("acc_%s_duel_%d" % [tag, i], 9.0)
		d._show_detail(CardDB.get_card(poison), [900, 300], ["poison", "downed"])
		await _shot("acc_%s_duel_detail" % tag, 0.6)
		d._toggle_log()
		await _shot("acc_%s_duel_log" % tag, 0.6)


## The turf map (a district opened, last week's Karat claimed), veteran cards in the library and the
## zoom, a CPU match fought in a district (both sides' marks), and the post-match lines.
func _turf_map_shots() -> void:
	Game.go("main_menu")
	await _shot("t01_main_menu", 2.5)
	Game.go("territory")
	await _shot("t02_turf_map", 2.5)
	var tm = _screen()
	if tm._world and not tm._pins.is_empty():   # (a district hovered: its standings)
		var m: Control = tm._pins[5].get_child(0)
		m.mouse_entered.emit()
		await _shot("t02a_hint", 0.8)
		m.mouse_exited.emit()
	if tm._world:   # (the city: zoomed in on the middle, then back out)
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_WHEEL_UP
		ev.pressed = true
		ev.position = Vector2(960, 560)
		for i in 5:
			tm._gui_input(ev)
		await _shot("t02b_zoomed", 1.5)
		ev.button_index = MOUSE_BUTTON_WHEEL_DOWN
		for i in 10:
			tm._gui_input(ev)
		await get_tree().create_timer(2.5).timeout
	tm._open(tm._data.districts[0])
	await _shot("t03_district", 0.8)
	tm._close()
	tm._claim()
	await _shot("t04_claimed", 5.0)   # (after its "+150 KARAT" has gone)
	Game.go("card_library")
	await get_tree().create_timer(2.5).timeout
	var lib = _screen()
	var best := ""
	for id in Game.veterans:
		if best == "" or Game.veteran_tier(id) > Game.veteran_tier(best):
			best = id
	if best != "":
		lib._show_detail(CardDB.get_card(best))
	await _shot("t05_library", 1.0)
	if best != "":
		UI.card_zoom(lib, CardDB.get_card(best), true)
	await _shot("t06_zoom", 1.0)
	Game.go("territory")
	await get_tree().create_timer(2.5).timeout
	# FIGHT HERE, as a player does it: open the district (its gang's stars), press it
	var map = _screen()
	map._open(map._data.districts[11])
	await _shot("t06a_district_stars", 0.8)
	for b in map.find_children("*", "Button", true, false):
		if "FIGHT HERE" in b.text:
			b.pressed.emit()
			break
	await _shot("t06c_arena", 1.2)
	await get_tree().create_timer(5.0).timeout
	print("fight here: now on ", get_tree().current_scene.scene_file_path, " arena ", Game.duel_setup.get("start", {}).get("arena", "?"), " wanted ", map._data.districts[11].id if is_instance_valid(map) else "(map gone)")
	if _screen() and _screen().get("_menu"):
		_screen()._menu.visible = false
	await _shot("t07_duel", 0.5)
	await _shot("t08_duel_later", 4.0)
	_screen()._countdown_box("WAITING FOR OPPONENT TO RECONNECT", "If they don't come back in time, you win.", 60, UI.GOLD)
	await _shot("t08b_reconnect", 1.5)
	_screen()._close_countdown()
	Game.match_result = {"result": "win", "online": true, "mode": "cpu", "turns": 9, "player_morale": 4200, "opponent_morale": 0,
		"rewards": {"outcome": "win", "karatEarned": 26, "xpEarned": 65, "newXp": int(Game.player.get("xp", 0)) + 65, "newLevel": int(Game.player.get("level", 1))},
		"veterans": [{"id": best, "tier": 3, "name": "Street Legend"}] if best != "" else [],
		"turf": {"district": "docks", "name": "The Docks", "clan": str(CardDB.clans()[0].id), "points": 2}}
	Game.go("post_match")
	await _shot("t09_post_match", 5.0)


## Frames drawn per second on each screen (V-Sync and the FPS cap off), after it has settled.
func _fps_run() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	for s in ["main_menu", "fight_mode", "card_library", "deck_builder", "shop", "profile", "achievements", "leaderboard", "social"]:
		Game.go(s)
		await get_tree().create_timer(2.5).timeout
		await _fps(s)
	var deck := await Game.load_duel_deck()
	Game.duel_setup = deck
	Game.duel_setup.first = "player"
	Game.go("duel")
	await get_tree().create_timer(4.0).timeout
	await _fps("duel")


func _fps(s: String) -> void:
	var f0 := Engine.get_frames_drawn()
	var t0 := Time.get_ticks_msec()
	await get_tree().create_timer(2.0).timeout
	print("fps %-14s %.0f" % [s, (Engine.get_frames_drawn() - f0) * 1000.0 / (Time.get_ticks_msec() - t0)])


## The Card Library's zoom and craft reveal in many quick shots, then the shop, to see each frame change.
func _craft_shots() -> void:
	Game.go("card_library")
	await get_tree().create_timer(2.0).timeout
	var lib = _screen()
	await _shot("c00_library", 0.1)
	Net.show_achievements([{"name": "Untouchable", "reward": {"dust": 300, "title": "Untouchable"}}])
	for i in 4:
		await _shot("c1%d_banner" % i, 0.3)
	for id in CardDB.all():
		var sc: Dictionary = CardDB.get_card(id)
		if CardDB.striver_stage(sc).x == 2:
			UI.card_zoom(lib, sc)
			break
	for i in 6:
		await _shot("c2%d_zoom" % i, 0.3)
	for t in lib._tiles.values():
		if int(t.card.get("rarity", 1)) >= 5:
			lib._reveal(t.card, t)
			break
	for i in 10:
		await _shot("c3%d_reveal" % i, 0.3)
	Game.go("shop")
	for i in 10:
		await _shot("c4%d_shop" % i, 0.5)


## The leaders: the deck builder's picker for each clan, another put in charge, and those a campaign's endings win.
func _leader_shots() -> void:
	const Cutscene := preload("res://scripts/ui/cutscene.gd")
	const LeaderWon := preload("res://scripts/ui/leader_won.gd")
	if "--calm" in OS.get_cmdline_user_args():
		Game.settings.photosensitive = true
	var only := _arg("--clan=", "")
	Game.go("deck_builder")
	await _until(func(): return _screen() and _screen().get("_grid") and _screen()._grid.get_child_count() > 20)
	var db := _screen()
	await _shot("l0_deck", 2.0)
	db._pick_leader()
	var box: Control = db.get_child(db.get_child_count() - 1)
	for c in CardDB.clans():
		if box._tabs.has(str(c.id)) and only in ["", str(c.id)]:
			box._show(str(c.id))
			await _shot("l1_pick_" + str(c.id), 1.2)
	box._close()
	var own: Array = db._inventory.filter(func(r): return str(r.get("card_type", "")) == "leader")
	for l in own:
		if str(l.get("art_url", "")) != str(db._leader.get("art_url", "")) and db._clan_of(l) == db._clan_of(db._leader):
			db._take_leader(l)
			break
	await _shot("l2_taken", 1.0)
	Game.go("story")
	await _until(func(): return _screen() and _screen().get("_data") and not _screen()._data.is_empty())
	var clan := only if only != "" else "pirates"
	_screen()._select(clan, 5)
	await _shot("l3_story", 2.5)
	var n := 0
	for e in Cutscene.campaign(clan).get("endings", {}):
		n += 1
		if n == 1:   # (chosen: as the last page of the comic does)
			var kept: Dictionary = await Cutscene.choose(clan, 5, str(e))
			print("LEADER WON: ", kept.get("leader"))
			await _screen()._load()
			_screen()._select(clan, 5)
			await _shot("l4_story_one", 1.5)
		LeaderWon.reveal(_screen(), Cutscene.leader_of(clan, str(e)), str(Cutscene.campaign(clan).endings[e]))
		for i in 7:
			await _shot("l5_won%d_%d" % [n, i], [0.35, 0.5, 0.45, 0.25, 0.12, 0.2, 1.2][i])
		var layer: Node = _screen().get_child(_screen().get_child_count() - 1)
		if layer is CanvasLayer:
			layer.get_child(0)._close()
		await get_tree().create_timer(0.5).timeout
	Game.go("card_library")
	await get_tree().create_timer(3.0).timeout
	var id := Cutscene.leader_of(clan, str(Cutscene.campaign(clan).endings.keys()[-1]))
	_screen()._select(CardDB.get_card(id))
	await _shot("l6_library", 1.5)
	_screen()._show_detail(CardDB.get_card(id))
	await _shot("l7_detail", 1.2)


## A phone's lower frame (widescreen.gd): every menu screen's pages, tabs and pop-ups, in four parts.
func _tab_named(from: Node, text: String) -> Button:
	for b in from.find_children("*", "Button", true, false):
		if b.text == text:
			return b
	return null


func _phone_shots() -> void:
	var part := 0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--part="):
			part = int(a.trim_prefix("--part="))
	if part in [0, 1]:   # (cards: the Deck Builder and the Card Library, once they've loaded)
		Game.go("deck_builder")
		await _until(func(): return _screen() and _screen().get("_grid") and _screen()._grid.get_child_count() > 20)
		await _shot("pa_deck", 2.0)
		_screen()._pick_leader()
		await _shot("pa_deck_leader", 1.0)
		Game.go("card_library")
		await get_tree().create_timer(3.0).timeout
		await _shot("pa_library", 1.0)
		_screen()._select(CardDB.get_card("card_pira_034"))
		_screen()._show_detail(CardDB.get_card("card_pira_034"))
		await _shot("pa_library_card", 1.0)
		UI.card_zoom(_screen(), CardDB.get_card("card_pira_034"))
		await _shot("pa_zoom", 1.0)
	if part in [0, 2]:   # (the shop's shelves, a pack opened)
		Game.go("shop")
		await _shot("pa_shop", 3.0)
		for tab in ["starters", "contracts", "animated"]:
			_screen()._show(tab)
			await _shot("pa_shop_" + tab, 2.0)
		_screen()._show("packs")
		await get_tree().create_timer(1.5).timeout
		_screen()._buy(_screen()._pack_list[0], "karat")
		await _shot("pa_pack", 2.6)
		_screen()._opening._auto_tear()
		await _shot("pa_pack_open", 5.0)
	if part in [0, 3]:   # (the big maps: Story Mode, the turf map, Turf Defense)
		Game.go("story")
		await _shot("pa_story", 4.0)
		var clan := str(_screen()._data.campaigns[0].clan)
		_screen()._select(clan, 1)
		await _shot("pa_story_mission", 2.0)
		_screen()._show_queue(Time.get_unix_time_from_system())
		await _shot("pa_story_queue", 1.2)
		Game.go("territory")
		await _shot("pa_turf", 4.0)
		_screen()._open(_screen()._data.districts[2])
		await _shot("pa_turf_district", 1.2)
		Game.go("turf_defense")
		await _shot("pa_boss", 3.5)
		_screen()._show_queue(Time.get_unix_time_from_system())
		await _shot("pa_boss_queue", 1.2)
	if part in [0, 4]:   # (the auction house, a profile's pages, the panels over the main menu)
		Game.go("auction_house")
		await _shot("pa_auction", 3.0)
		for a in _screen()._auctions:
			if a.get("canBuyNow", false) and not a.get("mine", false):
				_screen()._pick(a)
				await _shot("pa_auction_lot", 1.2)
				break
		for a in _screen()._auctions:   # (one with a cover)
			if a.get("cover") is String and not a.get("leading", false):
				_screen()._pick(a)
				await _shot("pa_auction_cover", 1.2)
				break
		for a in _screen()._auctions:   # (a dealer's animated one)
			if a.get("dealer", false) and a.get("anim", false):
				_screen()._pick(a)
				await _shot("pa_auction_dealer", 1.2)
				_screen()._scroll.scroll_vertical = 9999
				await _shot("pa_auction_lots", 0.8)
				break
		_screen()._show("sell")
		await get_tree().create_timer(2.0).timeout
		if not _screen()._owned.is_empty():
			_screen()._pick(CardDB.get_card(str(_screen()._owned[0].get("art_url", ""))))
			await _shot("pa_auction_sell", 1.2)
			for row in _screen()._owned:   # (one with a cover to sell with it: MOCK_COVERS=1)
				if not _screen()._sellable_covers(str(row.get("art_url", ""))).is_empty():
					_screen()._pick(CardDB.get_card(str(row.get("art_url", ""))))
					await _shot("pa_auction_sell_cover", 1.2)
					_screen()._list_card(_screen()._picked, 1000, 0)
					await _shot("pa_auction_sell_ask", 1.2)
					break
		Game.go("profile")
		await get_tree().create_timer(2.5).timeout
		_screen()._tab("mastery")
		await _shot("pa_profile_mastery", 1.5)
		_screen()._tab("stats")
		_screen()._pick_showcase(null)
		await _shot("pa_profile_showcase", 2.0)
		var worn: Array = Game.variants.get("owned", []).filter(func(o): return not CardDB.get_card(str(o.get("card", ""))).is_empty()).map(func(o): return str(o.card))
		var show: Array = (worn.slice(0, 1) + Game.animated.keys().filter(func(id): return not worn.has(id)).slice(0, 1) + CardDB.all().keys().slice(0, 1))   # (one with a cover, one animated, one plain)
		await Api.request("PUT", "/api/profile/showcase", {"cards": show, "looks": {}})
		Game.player.showcase = show
		Game.player.showcase_looks = {}
		Game.go("profile")
		await get_tree().create_timer(2.0).timeout
		_screen()._pick_showcase(_screen().find_child("Showcase", true, false))
		await _shot("pa_profile_showcase_looks", 3.0)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		_screen()._daily_popup({"day": 3, "rewards": [{"karat": 100}, {"dust": 50}, {"karat": 150}, {"dust": 100}, {"karat": 200}, {"dust": 150}, {"karat": 300, "free_packs": 1}]})
		await _shot("pa_daily", 1.0)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		var sp: SettingsPanel = SettingsPanel.open(_screen())
		await get_tree().process_frame
		for tab in ["audio", "gameplay", "access", "account"]:
			sp._show(tab)
			await _shot("pa_settings_" + tab, 0.6)
		sp.close()
		await get_tree().create_timer(0.5).timeout
		var how: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
		await _shot("pa_how", 1.0)
		load("res://scripts/ui/card_school.gd").open(how)
		await _shot("pa_school", 1.5)


func _screen() -> Node:
	return get_tree().current_scene


## --overlaps: every menu screen (the shop's tabs, every Settings tab too) checked for text and buttons that overlap
## each other or run off the frame (a phone's lower one, with --phone --mobile). Prints each one found; runs headless (no pictures).
func _overlap_tour() -> void:
	var found := 0
	for s in ["main_menu", "shop", "card_library", "deck_builder", "profile", "achievements", "auction_house", "territory",
			"turf_defense", "fight_mode", "ffa_lobby", "matchmaking", "mailbox", "social", "leaderboard", "contraband", "clan_select", "nearby", "crew", "story"]:
		Game.go(s)
		await get_tree().create_timer(3.0).timeout
		found += _overlaps(_screen(), s)
		if s == "shop":
			for tab in ["starters", "contracts", "animated"]:
				_screen()._show(tab)
				await get_tree().create_timer(1.5).timeout
				found += _overlaps(_screen(), "shop/" + tab)
	Game.go("main_menu")
	await get_tree().create_timer(2.0).timeout
	SettingsPanel.open(_screen())
	await get_tree().process_frame
	var sp: SettingsPanel = _screen().get_children().filter(func(c): return c is SettingsPanel)[0]
	for tab in sp._tabs.keys():
		sp._show(tab)
		await get_tree().create_timer(0.5).timeout
		found += _overlaps(sp, "settings/" + str(tab))
	# A match under way (its HUD, the hand, the board), a few turns in, then the results screen
	Game.duel_setup = {"first": "player", "arena": "docks"}
	Game.go("duel")
	var until := Time.get_ticks_msec() + 20000
	while Time.get_ticks_msec() < until and (_screen() == null or _screen().name != "Duel"):
		await get_tree().process_frame
	var d := _screen()
	while Time.get_ticks_msec() < until and not (d.get("_menu") != null and is_instance_valid(d._menu)):
		await get_tree().process_frame
	if d.get("_menu") != null and is_instance_valid(d._menu):
		found += _overlaps(d._menu, "duel/opening hand")
		for b in d._menu.find_children("*", "Button", true, false):
			if b.text == "KEEP THIS HAND":
				b.pressed.emit()
	d.ai_sides = ["player", "opponent"]
	await get_tree().create_timer(12.0).timeout
	if is_instance_valid(d) and d.get("_menu") != null and is_instance_valid(d._menu):
		d._close_menu()
		await get_tree().create_timer(0.3).timeout
	if is_instance_valid(d):
		found += _overlaps(d.get_node("HUD/UI"), "duel/hud")
	Game.match_result = {"result": "win", "player_morale": 4200, "opponent_morale": 0, "turns": 9, "cards_played": 11,
		"mvp": {"card": CardDB.get_card("card_nebu_002"), "owner": "player", "damage": 2600, "kos": 2, "brawls": 4, "best": 1600},
		"match_id": "", "snapshot": null, "tutorial": false, "reason": ""}
	Game.go("post_match")
	await get_tree().create_timer(5.0).timeout
	found += _overlaps(_screen(), "post_match")
	print("OVERLAPS: %d found" % found)


## The text and buttons on a screen that overlap (neither inside the other) or leave the frame. A label counts by
## the text it shows, not its box.
func _overlaps(root: Node, where: String) -> int:
	var items: Array = []   # [control, rect, what]
	for c in root.find_children("*", "Control", true, false):
		if not c.is_visible_in_tree() or c.get_global_rect().size.x < 2 or _faded(c):
			continue
		var r := Rect2()
		var what := ""
		if c is Button and not (c is CardTile):
			if (c as Button).text == "" and (c as Button).icon == null:
				continue
			r = c.get_global_rect()
			what = "button \"%s\"" % (c as Button).text
		elif c is Label and (c as Label).text.strip_edges() != "":
			r = _text_rect(c)
			what = "text \"%s\"" % (c as Label).text.left(40).replace("\n", " ")
		elif c is LineEdit or c is OptionButton:
			r = c.get_global_rect()
			what = c.get_class()
		else:
			continue
		r = _clipped(c, r)   # (inside a scrolling list: only what the list shows)
		if r.size.x <= 1 or r.size.y <= 1:
			continue
		items.append([c, r, what])
	var n := 0
	for i in items.size():
		var a: Array = items[i]
		var frame := Rect2(Vector2.ZERO, UI.frame()).grow(2)
		if not frame.encloses(a[1]) and frame.intersects(a[1]):
			print("  [%s] off the frame: %s at %s" % [where, a[2], a[1]])
			n += 1
		for j in range(i + 1, items.size()):
			var b: Array = items[j]
			var ca: Control = a[0]
			var cb: Control = b[0]
			if ca.is_ancestor_of(cb) or cb.is_ancestor_of(ca) or _same_tile(ca, cb):
				continue
			var cut: Rect2 = (a[1] as Rect2).intersection(b[1])
			var smaller: float = minf((a[1] as Rect2).get_area(), (b[1] as Rect2).get_area())
			if cut.size.x > 6.0 and cut.size.y > 6.0 and cut.get_area() > maxf(40.0, smaller * 0.08):   # (more than lines touching)
				print("  [%s] %s at %s overlaps %s at %s" % [where, a[2], a[1], b[2], b[1]])
				n += 1
	return n


## Where a label's words actually are: its text's width, placed by its alignment (wrapped text: its whole box).
func _text_rect(l: Label) -> Rect2:
	var g := l.get_global_rect()
	if l.autowrap_mode != TextServer.AUTOWRAP_OFF or l.text.contains("\n"):
		return Rect2(g.position, Vector2(g.size.x, minf(g.size.y, l.get_minimum_size().y)) * l.get_global_transform().get_scale())
	var ls := l.label_settings
	var f: Font = ls.font if ls and ls.font else l.get_theme_font("font")
	var fs: int = ls.font_size if ls else l.get_theme_font_size("font_size")
	var w: float = f.get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x * l.get_global_transform().get_scale().x
	var h := minf(g.size.y, l.get_minimum_size().y * l.get_global_transform().get_scale().y)
	var x := g.position.x
	match l.horizontal_alignment:
		HORIZONTAL_ALIGNMENT_CENTER:
			x += (g.size.x - w) / 2.0
		HORIZONTAL_ALIGNMENT_RIGHT:
			x += g.size.x - w
	var y := g.position.y
	if l.vertical_alignment == VERTICAL_ALIGNMENT_CENTER:
		y += (g.size.y - h) / 2.0
	elif l.vertical_alignment == VERTICAL_ALIGNMENT_BOTTOM:
		y += g.size.y - h
	return Rect2(x, y, w, h)


## The part of a control's rect its clipping ancestors (scroll lists, panels that clip) let show.
func _clipped(c: Control, r: Rect2) -> Rect2:
	var n := c.get_parent()
	while n is Control:
		if (n as Control).clip_contents:
			r = r.intersection((n as Control).get_global_rect())
			if r.size.x <= 0.0 or r.size.y <= 0.0:
				return Rect2()
		n = n.get_parent()
	return r


## Hidden by its fade (it, or anything holding it, nearly see-through).
func _faded(c: Node) -> bool:
	var n := c
	while n is CanvasItem:
		if (n as CanvasItem).modulate.a < 0.05 or (n as CanvasItem).self_modulate.a < 0.05:
			return true
		n = n.get_parent()
	return false


## Two parts of the same card tile (its name, badges): drawn on the card on purpose.
func _same_tile(a: Control, b: Control) -> bool:
	var n: Node = a
	while n:
		if n is CardTile:
			return n.is_ancestor_of(b)
		n = n.get_parent()
	return false


## The auction house: browse (an auction picked, one with Buy Now), sell (a card picked, Buy Now offered),
## my auctions (my listing picked).
func _auction_shots() -> void:
	Game.go("main_menu")
	await _shot("a00_main_menu", 3.0)
	Game.go("auction_house")
	await _shot("a01_browse", 2.8)
	var ah = _screen()
	if not ah._auctions.is_empty():
		ah._picked = ah._auctions[0]
		ah._render()
		await _shot("a02_browse_picked", 1.2)
		for a in ah._auctions:
			if not a.get("leading", false) and not a.get("mine", false):
				ah._picked = a
				ah._render()
				await _shot("a03_browse_bid", 1.2)
				break
		for a in ah._auctions:
			if a.get("canBuyNow", false) and not a.get("mine", false):
				ah._picked = a
				ah._render()
				await _shot("a03b_buy_now", 1.2)
				break
		for a in ah._auctions:   # (a real bid on the local server: coins, the price punching, the balance ticking)
			if not a.get("leading", false) and not a.get("mine", false) and a.get("minBid") != null:
				ah._pick(a)
				await get_tree().create_timer(0.6).timeout
				ah._bid(a, int(a.minBid))
				await _shot("a03c_bid_coins", 0.45)
				await _shot("a03d_bid_done", 1.4)
				break
	ah._show("sell")
	await _shot("a04_sell", 2.0)
	if not ah._owned.is_empty():
		ah._picked = CardDB.get_card(str(ah._owned[0].get("art_url", "")))
		ah._render()
		await _shot("a05_sell_picked", 1.2)
		for c in ah._side.find_children("*", "CheckButton", true, false):
			(c as CheckButton).button_pressed = true   # (Buy Now offered)
		await _shot("a05b_sell_buy_now", 0.8)
		ah._do_list(ah._picked, 500 if int(ah._picked.get("rarity", 1)) >= 5 else 160, 0)   # (a real listing: the LISTED stamp)
		await _shot("a05c_listed", 0.6)
		await get_tree().create_timer(1.6).timeout
	ah._show("mine")
	await _shot("a06_mine", 2.0)
	for a in ah._auctions:
		if a.get("mine", false) and str(a.get("status", "")) == "active":
			ah._picked = a
			ah._render()
			await _shot("a07_mine_picked", 1.2)
			break


## 0.9.148's touches. In a match, slowed down so each shows: a stat change, BLOCKED, a heal streaming to
## the Morale, a leader hit and healed, a change of position, a card sent back to the hand, a discard,
## several statuses on one card, the card panel with the wordiest card (at the largest Text Size too).
## Then the Deck Builder's warnings with an empty Hideout, and the Shop's packs and starters.
func _polish_shots() -> void:
	var phone := Game.mobile()
	var n := 4 if phone else 7   # (shots per moment)
	Game.duel_setup = await Game.load_duel_deck()
	Game.duel_setup.first = "player"
	Game.duel_setup.arena = "alley"
	Game.go("duel")
	await get_tree().create_timer(4.5).timeout
	var d = _screen()
	if d._menu:
		d._menu.visible = false
	d._cancel_interaction()
	var units: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
	var turn := 4
	CardView.turn_now = turn
	var put := func(side: String, slot: int, k: int, statuses: Array, extra: Dictionary) -> CardView:
		var c: Dictionary = CardDB.get_card(units[k % units.size()]).duplicate()
		c.uid = 900 + slot + (10 if side == "player" else 0)
		c.position = "atk"
		c.merge(extra)
		var old = d.field[side].get(slot)
		if old:
			old.queue_free()
		var v: CardView = d._new_view(c, side, true)
		v.position = d.slot_pos(side, slot)
		v.home = v.position
		v.show_badge = true
		v.set_stats(int(c.attack), int(c.defense), int(c.attack), int(c.defense))
		v.statuses = statuses
		d.field[side][slot] = v
		return v
	for slot in 5:
		put.call("opponent", slot, 3 + slot * 4, [], {})
		put.call("player", slot, 23 + slot * 4, [], {})
	# A stat change: the first report of each card is quiet, the second shows what moved
	var values := func(changes: Dictionary) -> Dictionary:
		var out := {"player": {}, "opponent": {}}
		for side in out:
			for slot in 5:
				var v: CardView = d.field[side][slot]
				var ch: Array = changes.get("%s%d" % [side[0], slot], [0, 0])
				out[side][slot] = [int(v.card.attack) + ch[0], int(v.card.defense) + ch[1], int(v.card.attack), int(v.card.defense)]
		return out
	d._ev_stats({"values": values.call({})})
	await _shot("pol_board", 1.0)
	Engine.time_scale = 0.4
	d._ev_stats({"values": values.call({"p1": [300, 0], "p3": [200, 200], "o2": [-400, 0], "o4": [0, -200]})})
	for i in n + 1:
		await _shot("pol_stats_%02d" % i, 0.06)
	await get_tree().create_timer(0.5).timeout
	# BLOCKED: the rival's card in lane 2 holds
	d._ev_blocked({"side": "opponent", "slot": 2})
	for i in n:
		await _shot("pol_blocked_%02d" % i, 0.05)
	await get_tree().create_timer(0.5).timeout
	# A heal, from my card in lane 2 to my Morale
	var src: CardView = d.field["player"][2]
	d._queue = [{"type": "effect", "side": "player", "slot": 2, "card": src.card, "text": ""}]
	d._ev_heal({"side": "player", "amount": 500, "morale": int(d.duel.sides.player.morale) + 500})
	d._queue = []
	for i in n + 2:
		await _shot("pol_heal_%02d" % i, 0.06)
	await get_tree().create_timer(0.4).timeout
	# The leaders: the rival's hit, mine healed
	if d.leaders.has("opponent"):
		d._ev_leader_hit({"side": "opponent", "amount": 2, "influence": 8})
		for i in n - 2:
			await _shot("pol_leader_hit_%02d" % i, 0.05)
		await get_tree().create_timer(0.4).timeout
	if d.leaders.has("player"):
		d._ev_leader_heal({"side": "player", "amount": 2, "influence": 12})
		for i in n - 2:
			await _shot("pol_leader_heal_%02d" % i, 0.05)
		await get_tree().create_timer(0.4).timeout
	# A change of position, a card sent back to the hand, a discard
	var turned: Dictionary = d.field["player"][0].card.duplicate()
	turned.position = "def"
	d._ev_position({"side": "player", "slot": 0, "card": turned})
	for i in n - 2:
		await _shot("pol_position_%02d" % i, 0.05)
	await get_tree().create_timer(0.4).timeout
	d._ev_bounce({"side": "opponent", "slot": 0, "card": d.field["opponent"][0].card})
	for i in n - 2:
		await _shot("pol_bounce_%02d" % i, 0.05)
	await get_tree().create_timer(0.4).timeout
	if not d.hand.player.is_empty():
		d._ev_discard({"side": "player", "card": d.hand.player[0].card})
		for i in n:
			await _shot("pol_discard_%02d" % i, 0.08)
	Engine.time_scale = 1.0
	await get_tree().create_timer(1.2).timeout
	# Several statuses on one card: one, two, three and five of them side by side
	put.call("player", 1, 27, ["burn"], {"burn": {"amt": 200, "left": 3}})
	put.call("player", 2, 31, ["burn", "poison"], {"burn": {"amt": 200, "left": 3}, "poison": {"amt": 300, "left": 2}})
	put.call("player", 3, 35, ["burn", "poison", "freeze"], {"burn": {"amt": 200, "left": 3}, "poison": {"amt": 300, "left": 2}, "freeze_until": turn + 1})
	put.call("player", 4, 39, ["burn", "poison", "bleed", "freeze", "resting"],
		{"burn": {"amt": 400, "left": 1}, "poison": {"amt": 100, "left": 3}, "bleed": 200, "freeze_until": turn + 1})
	await _shot("pol_statuses", 1.6)
	# The card panel: the wordiest character, then a plain one
	var wordiest: String = units[0]
	for id in units:
		if str(CardDB.get_card(id).get("effectText", "")).length() > str(CardDB.get_card(wordiest).get("effectText", "")).length():
			wordiest = id
	d._show_detail(CardDB.get_card(wordiest))
	await _shot("pol_panel_long", 0.8)
	d._show_detail(d.field["opponent"][1].card)
	await _shot("pol_panel_short", 0.6)
	if not phone:   # (the same card at the largest Text Size: a new match, as its labels are sized when it opens)
		Game.settings.text_size = 2
		UI.reset_theme()
		Game.duel_setup = await Game.load_duel_deck()
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(4.5).timeout
		d = _screen()
		if d._menu:
			d._menu.visible = false
		d._cancel_interaction()
		d._show_detail(CardDB.get_card(wordiest))
		await _shot("pol_panel_long_text2", 0.8)
		Game.settings.text_size = 0
		UI.reset_theme()
	# The Deck Builder with nothing in the Hideout (its Strivers can't promote), then the Shop
	Game.go("deck_builder")
	await _shot("pol_deck", 2.8)
	var db = _screen()
	db._hideout = []
	db._render_deck()
	db._render_stats()
	await _shot("pol_deck_warnings", 0.8)
	Game.go("shop")
	await _shot("pol_shop_packs", 2.8)
	_screen()._show("starters")
	await _shot("pol_shop_starters", 2.0)


## A new player's first minutes, played as the coach asks (the moves tests/tutorial_smoke.gd makes).
func _newcomer() -> void:
	_quick = true
	Game.settings.anim_speed = 2.0
	Game.settings.tutorial_offered = true
	Game.settings.tutorial_done = false
	Game.go("main_menu")
	await _shot("new_01_menu", 3.0)
	_screen()._first_known = true
	Game.settings.tutorial_offered = false
	_screen()._offer_tutorial()
	await _shot("new_02_offer", 1.6)
	Game.settings.tutorial_offered = true
	Game.start_tutorial()
	await _until(func(): return _screen() and _screen().get("_tutorial") != null)
	var scr := _screen()
	var tut = scr._tutorial
	var shot := -1
	for i in 6000:
		await get_tree().create_timer(0.1).timeout
		if not is_instance_valid(tut) or not tut.active:
			break
		for k in 3:   # (the coach moves on a frame after the match has)
			await get_tree().process_frame
		if scr._playing or not scr._queue.is_empty() or not tut.active:
			continue
		var st: Dictionary = tut.steps[tut.index]
		if shot != tut.index and (st.type != tut.WAIT):
			shot = tut.index
			await _shot("tut_%02d" % (tut.index + 1), 0.45)
			if scr._playing or shot != tut.index:
				continue
		if st.type == tut.INFO:
			tut._next.pressed.emit()
		elif st.type == tut.DO:
			for a in _tutorial_moves(scr.duel):
				if a.kind == "choose" and st.allow.call(a) and d_has(scr.duel, a.option):   # (through the question, so it closes)
					scr._pick(str(a.option))
					break
				if a.kind != "choose" and st.allow.call(a) and scr._act("player", a):
					print("  step %d: %s  (%s, turn %d)" % [tut.index + 1, a, scr.duel.phase, scr.duel.turn])
					break
	await _shot("tut_end", 1.0)
	for i in 900:   # (the rest as the CPU would play it)
		await get_tree().create_timer(0.1).timeout
		if not is_instance_valid(scr) or not scr.is_inside_tree() or scr.duel.winner != "":
			break
		if scr._playing or not scr._queue.is_empty() or not scr.duel.can_act("player"):
			continue
		var move := DuelAI.choose(scr.duel, "player")
		if move.get("kind") == "choose":
			scr._pick(str(move.option))
		else:
			scr._act("player", move if not move.is_empty() else {"kind": "next"})
	await _until(func(): return _screen() and _screen().scene_file_path.ends_with("post_match.tscn"))
	await _shot("new_03_result", 1.2)
	await _shot("new_03_result_b", 3.5)
	for b in _screen().find_children("*", "Button", true, false):
		if b.is_visible_in_tree():
			print("  button: ", b.text)
	Game.go("main_menu")
	await _shot("new_04_menu", 3.0)


func d_has(d, option) -> bool:
	return d.pending.get("options", []).any(func(o): return str(o.id) == str(option))


func _arg(name: String, fallback: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(name):
			return a.trim_prefix(name)
	return fallback


## Two whole matches, CPU against CPU: every frame of 34 ms or more, and what was being shown (duel.gd showing).
func _hitches() -> void:
	Game.settings.play_of_match = false
	var began := Time.get_ticks_msec()   # (as the loading screen does)
	var warm := WarmUp.new()
	add_child(warm)
	await WarmUp.finish(warm)
	print("WARM-UP: %d ms" % (Time.get_ticks_msec() - began))
	for round in 2:
		var start := Time.get_ticks_msec()
		Game.duel_setup = await Game.load_duel_deck()
		Game.duel_setup.merge({"first": "player", "arena": "docks"}, true)
		Game.go("duel")
		await get_tree().create_timer(1.5).timeout
		await _until(func(): return _screen() and _screen().get("duel") != null)
		var scr := _screen()
		scr.ai_sides = ["player", "opponent"]
		Engine.max_fps = 0
		var was := Time.get_ticks_usec()
		var frames := 0
		var slow := 0
		while is_instance_valid(scr) and scr.is_inside_tree() and scr.duel.winner == "" and Time.get_ticks_msec() - start < 80000:
			await get_tree().process_frame
			if not is_instance_valid(scr):
				break
			var now := Time.get_ticks_usec()
			var ms := (now - was) / 1000.0
			was = now
			frames += 1
			if ms >= float(_arg("--slow=", "34")):
				slow += 1
				print("HITCH %d  %4d ms  %5.1f s  turn %d  %s" % [round + 1, ms, (Time.get_ticks_msec() - start) / 1000.0, scr.duel.turn, scr.showing])
		print("MATCH %d: %d frames, %d slow, %.0f s, turn %d" % [round + 1, frames, slow, (Time.get_ticks_msec() - start) / 1000.0, scr.duel.turn if is_instance_valid(scr) else 0])


## What's in memory, back on the main menu: it should settle after a time or two round, not grow.
func _memory(what: String) -> void:
	Game.go("main_menu")
	await get_tree().create_timer(3.0, true, false, true).timeout
	var mb := func(m: int) -> float: return Performance.get_monitor(m) / 1048576.0
	print("MEMORY %-28s  own %5.0f MB  pictures %5.0f MB  shapes %4.0f MB  objects %6d  resources %5d  nodes %5d  orphans %4d" % [what,
		mb.call(Performance.MEMORY_STATIC), mb.call(Performance.RENDER_TEXTURE_MEM_USED), mb.call(Performance.RENDER_BUFFER_MEM_USED),
		int(Performance.get_monitor(Performance.OBJECT_COUNT)), int(Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)),
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))])
	for id in Node.get_orphan_node_ids():   # (made, and neither shown nor let go)
		var o: Node = instance_from_id(id)
		if o.get_parent() == null:
			var parts: Array = o.get_children().slice(0, 5).map(func(c): return c.get_class())
			print("   ORPHAN %s '%s' %s %s %s %s %s" % [o.get_class(), o.name, (o.get_script() as Script).resource_path if o.get_script() else "", parts, str(o.get("text")).left(60) if "text" in o else "",
				str(o.get_rect()) + str(o.custom_minimum_size) if o is Control else "", (o.texture.resource_path if o.texture else "no picture") if o is TextureRect else ""])
	if "--pictures" in OS.get_cmdline_user_args():   # (which the game is holding on to, and the biggest)
		var by := {}
		var all: Array = []
		for holder in [UI._tex, CardDB._art, CardDB._backs]:
			for k in holder:
				var t: Texture2D = holder[k]
				if t == null:
					continue
				var bits: int = {Image.FORMAT_DXT1: 4, Image.FORMAT_DXT5: 8, Image.FORMAT_BPTC_RGBA: 8, Image.FORMAT_RGTC_RG: 8, Image.FORMAT_RGTC_R: 4, Image.FORMAT_RGB8: 24, Image.FORMAT_L8: 8, Image.FORMAT_LA8: 16}.get(RenderingServer.texture_get_format(t.get_rid()), 32)
				var size := t.get_width() * t.get_height() * bits / 8.0 / 1048576.0
				var kind := "cards" if holder == CardDB._art else ("backs" if holder == CardDB._backs else str(k).get_base_dir().trim_prefix("res://assets"))
				by[kind] = by.get(kind, Vector2()) + Vector2(1, size)
				all.append([size, "%6.1f MB (+ a third with smaller copies)  %dx%d  format %d  %s" % [size, t.get_width(), t.get_height(), RenderingServer.texture_get_format(t.get_rid()), k]])
		for k in by:
			print("   %-30s %4d  %6.0f MB" % [k, int(by[k].x), by[k].y])
		all.sort_custom(func(a, b): return a[0] > b[0])
		for t in all.slice(0, 60):
			print("     ", t[1])


## Round and round the menus: each screen in turn, what's in memory after it (--memory; then --soak=<secs> for matches).
func _round_menus(times: int) -> void:
	await _memory("at first")
	for i in times:
		for id in _arg("--only=", "").split(",") if _arg("--only=", "") != "" else ["card_library", "deck_builder", "shop", "auction_house", "profile", "achievements", "leaderboard", "social", "mailbox", "crew", "territory", "story", "fight_mode"]:
			Game.go(id)
			var was := Time.get_ticks_usec()
			var until := was + 3500000
			var worst := 0.0        # (the longest the picture stood still on the way in)
			var held := 0.0         # (... and all of it that was over a 30th of a second)
			var frames := 0
			while was < until:
				await get_tree().process_frame
				var ms := (Time.get_ticks_usec() - was) / 1000.0
				was = Time.get_ticks_usec()
				worst = maxf(worst, ms)
				held += ms if ms > 33.4 else 0.0
				frames += 1
			print("OPENING %d %-14s  longest frame %4.0f ms, slow ones together %4.0f ms, %d frames" % [i + 1, id, worst, held, frames])
			await _memory("%d %s" % [i + 1, id])


## Matches one after another until the time's up; one that stops moving is said so.
func _soak(secs: float, first: int) -> void:
	seed(first * 7919 + 1)
	var starters: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/starters.json"))
	var arenas = JSON.parse_string(FileAccess.get_file_as_string("res://data/arenas.json"))
	var ids: Array = (arenas if arenas is Array else arenas.arenas).map(func(a): return str(a.id))
	Game.settings.play_of_match = false
	Game.settings.anim_speed = 4.0
	var began := Time.get_ticks_msec()
	var n := first
	while Time.get_ticks_msec() - began < secs * 1000.0:
		var clan: String = starters.keys()[n % starters.size()]
		var arena: String = ids[(n * 5 + first) % ids.size()]
		n += 1
		var s: Dictionary = starters[clan]
		var cards := func(rows: Array) -> Array:
			var out: Array = []
			for r in rows:
				for i in int(r[1]):
					out.append({"id": str(r[0])})
			return out
		Game.duel_setup = {"deck": cards.call(s.deck), "hideout": cards.call(s.hideout), "leader": str(s.leader), "name": clan, "arena": arena, "first": "player" if n % 2 else "opponent"}
		Game.go("duel")
		await get_tree().create_timer(1.5, true, false, true).timeout
		await _until(func(): return _screen() and _screen().get("duel") != null)
		var scr := _screen()
		scr.ai_sides = ["player", "opponent"]
		var turn := -1
		var since := Time.get_ticks_msec()
		while is_instance_valid(scr) and scr.is_inside_tree() and scr.duel.winner == "" and Time.get_ticks_msec() - began < secs * 1000.0:
			await get_tree().process_frame
			if not is_instance_valid(scr):
				break
			if scr.duel.turn != turn:
				turn = scr.duel.turn
				since = Time.get_ticks_msec()
			elif Time.get_ticks_msec() - since > 25000:
				print("STUCK: %s in %s, turn %d, showing %s, waiting %s" % [clan, arena, turn, scr.showing, scr.duel.pending if "pending" in scr.duel else "?"])
				break
		print("SOAK: %s in %s, turn %d, winner '%s', %.0f s" % [clan, arena, turn, scr.duel.winner if is_instance_valid(scr) else "?", (Time.get_ticks_msec() - began) / 1000.0])
		await get_tree().create_timer(1.0, true, false, true).timeout
		if "--memory" in OS.get_cmdline_user_args():
			await _memory("%s in %s" % [clan, arena])


## A first match with the coach's tips on (a picture of each), then what goes with them.
func _coached() -> void:
	_quick = true
	Game.settings.coach = true
	Game.settings.coach_seen = []
	Game.player.level = 2
	Game.duel_setup = await Game.load_duel_deck()
	Game.duel_setup.merge({"first": "player", "arena": "docks"}, true)
	Game.go("duel")
	await _until(func(): return _screen() and _screen().get("duel") != null)
	var scr := _screen()
	var told := 0
	for i in 500:
		await get_tree().create_timer(0.1).timeout
		if not is_instance_valid(scr) or not scr.is_inside_tree() or scr.duel.winner != "" or told >= 3:
			break
		if scr._playing or not scr._queue.is_empty():
			continue
		if scr._tip_box != null:
			told += 1
			await _shot("coach_%d" % told, 0.6)
			for b in scr._tip_box.find_children("*", "Button", true, false):
				b.pressed.emit()
			scr._tip_box = null
		var ask: Dictionary = scr.duel.pending
		if (ask.is_empty() and scr.duel.active == "player") or ask.get("side", "") == "player":
			var move := DuelAI.choose(scr.duel, "player")
			if move.get("kind") == "choose":
				scr._pick(str(move.option))
			else:
				scr._act("player", move if not move.is_empty() else {"kind": "next"})
	Game.match_result = {"result": "win", "online": true, "mode": "cpu", "turns": 9, "player_morale": 4200, "opponent_morale": 0,
		"hype": load("res://scripts/duel/hype.gd").rank_of("A").merged({"karat": 10}),
		"rewards": {"outcome": "win", "karatEarned": 26, "xpEarned": 65, "newXp": 65, "newLevel": 2}}
	Game.go("post_match")
	await _shot("coach_result", 5.0)
	Game.go("main_menu")
	await _shot("coach_menu", 2.0)
	SettingsPanel.open(_screen())
	_screen().get_children().filter(func(c): return c is SettingsPanel)[0]._show("gameplay")
	await _shot("coach_settings", 0.8)
	_screen().get_children().filter(func(c): return c is SettingsPanel)[0].close()
	var htp: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
	htp._show("CROWD HYPE")
	await _shot("coach_htp", 1.0)


## The attack forecast: real turns of yours with something to attack, each with nothing under the arrow and then its best target.
func _forecasts() -> void:
	Game.settings.coach = false
	Game.settings.play_of_match = false
	var shots := 0
	for round in 4:
		Game.duel_setup = await Game.load_duel_deck()
		Game.duel_setup.merge({"first": "player", "arena": ["docks", "casino", "rooftop", "koi"][round]}, true)
		Game.go("duel")
		await _until(func(): return _screen() and _screen().get("duel") != null)
		var scr := _screen()
		var here := 0
		for i in 3000:
			await get_tree().create_timer(0.05).timeout
			if not is_instance_valid(scr) or not scr.is_inside_tree() or scr.duel.winner != "" or here >= 2:
				break
			if scr._playing or not scr._queue.is_empty():
				continue
			var ask: Dictionary = scr.duel.pending
			if not ((ask.is_empty() and scr.duel.active == "player") or ask.get("side", "") == "player"):
				continue
			var move := DuelAI.choose(scr.duel, "player")
			if move.get("kind") == "attack" and scr.duel.turn > 4 and scr.duel.attack_targets("player", "", int(move.from)).size() > (1 if here == 0 else 0):
				scr._begin_target(int(move.from))
				shots += 1
				here += 1
				await _shot("fc_%d_a" % shots, 0.7)
				scr.set_process(false)   # (the mouse is nowhere: the arrow is put on its target here)
				var key := "opponent:%d" % int(move.target)
				if scr._forecasts.has(key):
					scr._forecasts[key].near = true
					var at: Vector2 = scr.slot_pos("opponent", int(move.target)) if int(move.target) >= 0 else scr._forecasts[key].position
					scr._arrow.aim(scr.field.player[int(move.from)].home, at, scr.RED, true)
				await _shot("fc_%d_b" % shots, 0.5)
				scr.set_process(true)
				scr._cancel_interaction()
			if move.get("kind") == "choose":
				scr._pick(str(move.option))
			else:
				scr._act("player", move if not move.is_empty() else {"kind": "next"})


## The Daily Puzzle, from the menus to its reward.
func _puzzled() -> void:
	Game.go("main_menu")
	await _shot("pz_menu", 3.0)
	Game.go("fight_mode")
	await _shot("pz_fight", 3.0)
	var s: Dictionary = await load("res://scripts/duel/puzzle.gd").fetch()
	load("res://scripts/duel/puzzle.gd").open(s)
	await _until(func(): return _screen() and _screen().get("_puzzle") != null)
	await _shot("pz_start", 1.0)
	await _shot("pz_board", 2.5)
	var scr := _screen()
	var idle := func(): return not scr._playing and scr._queue.is_empty() and scr.duel.pending.is_empty()
	for k in 3:   # (three turns wasted: the panel each time, the hint after the third)
		while scr.duel.phase != "regroup":
			scr._on_next()
			await _until(idle)
			await get_tree().create_timer(0.3).timeout
		scr._on_next()
		await _shot("pz_missed_%d" % k, 0.9)
		_press_named(scr.overlay, "SHOW A HINT" if k == 2 else "TRY AGAIN")
		await _until(func(): return not scr._puzzle._busy and scr.duel.phase == "deployment")
		await get_tree().create_timer(0.6).timeout
	await _shot("pz_hint", 2.0)
	var r := await Api.request("GET", "/api/puzzle/answer")
	# Its first moves, then START OVER: the board has to be as it was
	var was := JSON.stringify(scr.duel.sides)
	for a in r.data.slice(0, 2):
		scr._act("player", a)
		await _until(func(): return not scr._playing and scr._queue.is_empty())
	await scr._puzzle.start_over()
	print("start over: %s" % ("as it was" if JSON.stringify(scr.duel.sides) == was else "NOT as it was"))
	await _shot("pz_over", 1.0)
	var i := 0
	for a in r.data:
		await _until(func(): return not scr._playing and scr._queue.is_empty() and (scr.duel.pending.is_empty() or scr.duel.pending.side == "player"))
		if a.kind == "choose":
			await _shot("pz_choice_%d" % i, 0.4)
			scr._pick(str(a.option))
		elif not scr._act("player", a):
			print("REFUSED %s" % JSON.stringify(a))
		await _shot("pz_move_%d" % i, 0.9)
		i += 1
	await _until(func(): return UI.dialog_open(scr.overlay) != null)
	await _shot("pz_solved", 1.2)
	_press_named(scr.overlay, "DONE")
	await _shot("pz_after", 3.0)


func _press_named(under: Node, text: String) -> void:
	for b in under.find_children("*", "Button", true, false):
		if b.text == text and b.is_visible_in_tree():
			b.pressed.emit()
			return
	print("NO BUTTON %s" % text)


## A CPU match played out, a picture whenever a leader has a new mark (and one when one's awake); says if Morale lost alone made one.
func _hurt_leaders() -> void:
	Game.settings.coach = false
	Game.settings.play_of_match = false
	Game.duel_setup = await Game.load_duel_deck()
	Game.duel_setup.merge({"first": "player", "arena": "docks"}, true)
	Game.go("duel")
	await _until(func(): return _screen() and _screen().get("duel") != null)
	var scr := _screen()
	var Hurt = load("res://scripts/duel/leader_hurt.gd")
	var was := {"player": 0, "opponent": 0}
	var awake := {}
	for i in 6000:
		await get_tree().create_timer(0.04).timeout
		if not is_instance_valid(scr) or not scr.is_inside_tree() or scr.duel.winner != "":
			break
		for side in was:
			var n: int = Hurt.marks(float(scr._leader_left.get(side, 1.0)))
			print("LEADER ", side, " left ", snappedf(float(scr._leader_left.get(side, 1.0)), 0.01), " marks ", n, " morale ", scr._panels[side].shown) if n != was[side] else null
			if n != was[side]:
				was[side] = n
				await _shot("hurt_%s_%d" % [side, n], 0.25)
			for slot in scr.field[side]:
				var v = scr.field[side][slot]
				if is_instance_valid(v) and str(v.card.get("cardType", "")) == "leader" and not awake.has(side) and was[side] > 0 and not scr._playing:
					awake[side] = true
					await _shot("hurt_awake_%s" % side, 0.9)
		if scr._playing or not scr._queue.is_empty():
			continue
		var ask: Dictionary = scr.duel.pending
		if not ((ask.is_empty() and scr.duel.active == "player") or ask.get("side", "") == "player"):
			continue
		var move := DuelAI.choose(scr.duel, "player")
		if move.get("kind") == "choose":
			scr._pick(str(move.option))
		else:
			scr._act("player", move if not move.is_empty() else {"kind": "next"})


func _hurt_plates(mode: String) -> void:
	Net.connect_to_server()
	await get_tree().create_timer(1.5).timeout
	if mode == "boss":
		Net.coop_join = {"boss": SITE_BOSS, "level": 1}
		Game.go("turf_defense")
	else:
		Game.go("ffa_lobby")
		await get_tree().create_timer(2.5).timeout
		_screen()._toggle_ready()
	var waited := 0.0
	while _screen().name != "Duel" and waited < 90.0:
		await get_tree().create_timer(0.25).timeout
		waited += 0.25
	await get_tree().create_timer(9.0).timeout
	var scr := _screen()
	if scr.name != "Duel":
		print("no match")
		return
	for words in ["SKIP", "KEEP THIS HAND"]:   # (the boss's entrance, then the opening hand)
		for i in 40:
			var there := scr.find_children("*", "Button", true, false).filter(func(b): return b.is_visible_in_tree() and str(b.text).strip_edges().begins_with(words))
			if not there.is_empty():
				there[0].pressed.emit()
				await get_tree().create_timer(1.5).timeout
				break
			if i > 8 and mode != "boss":
				break
			await get_tree().create_timer(0.25).timeout
	for share in [0.8, 0.55, 0.3, 0.05, 0.9]:
		for side in scr._panels:
			scr._leader_wear(side, share)
		await _shot("hurt_%s_%d" % [mode, int(share * 100)], 0.9)


## Variant covers: the Card Library in them, a card's covers (looked at, a free one used, one bought), the shop's.
func _covered() -> void:
	Game.go("card_library")
	await get_tree().create_timer(3.0).timeout
	var scr := _screen()
	var worn: Array = Game.covers.keys()
	scr._show_detail(CardDB.get_card(str(worn[0])).merged({"quantity": 2}))
	await _shot("covers_library", 1.4)
	var id := str(worn[3])
	var c: Dictionary = CardDB.get_card(id).merged({"quantity": 2})
	scr._show_detail(c)
	scr._covers(c)
	await _shot("covers_picker", 1.2)
	var picker: Control = scr.get_child(scr.get_child_count() - 1)
	for style in ["comic", "glass", "prism", ""]:
		picker._pick = style
		picker._show()
		await _shot("covers_pick_%s" % (style if style != "" else "original"), 0.9)
	picker._pick = "noir" if not picker.owns(id, "noir") else "foil"
	picker._show()
	await get_tree().create_timer(0.6).timeout
	picker._claim(picker.free_for(c, picker._pick)[0])
	await _shot("covers_claim", 0.6)
	_press_named(picker, "USE IT")
	await _shot("covers_claimed", 0.35)
	await _shot("covers_claimed2", 1.4)
	picker._close()
	await _shot("covers_library2", 0.8)
	Game.go("shop")
	await get_tree().create_timer(1.5).timeout
	_screen()._show("covers")
	await _shot("covers_shop", 1.6)
	_screen()._pick_free()
	await _shot("covers_free", 0.8)
	var b: Button = null
	for x in _screen().find_children("*", "Button", true, false):
		if str(x.text).begins_with("NEWSPRINT") and x.is_visible_in_tree():
			b = x
	b.pressed.emit()
	await _shot("covers_spend", 2.0)
	print("done")


## Every move a tutorial step could be asking for.
func _tutorial_moves(d) -> Array:
	var out: Array = [{"kind": "next"}, {"kind": "choose", "option": "keep"}]
	for o in d.pending.get("options", []):
		out.append({"kind": "choose", "option": str(o.id)})
	for c in d.sides.player.hand:
		out.append({"kind": "hustle", "uid": c.uid})
		for slot in [2, 1, 3, 0, 4, 7, 6, 8, 5, 9]:
			out.append({"kind": "summon", "uid": c.uid, "slot": slot, "position": "atk"})
			out.append({"kind": "set", "uid": c.uid, "slot": slot})
	for slot in 5:
		for t in range(5) + [DuelState.DIRECT, DuelState.LEADER]:
			out.append({"kind": "attack", "from": slot, "target": t})
	return out


## A controller button pressed and let go (scripts/pad.gd).
func _pad(button: int) -> void:
	for down in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = button
		e.pressed = down
		Input.parse_input_event(e)
		await get_tree().process_frame
		await get_tree().process_frame
	await get_tree().create_timer(0.3).timeout


func _run() -> void:
	# Screen changes free the current scene, so hand that role to a placeholder and keep going
	await get_tree().process_frame
	var holder := Node.new()
	get_tree().root.add_child(holder)
	get_tree().current_scene = holder
	Game.go("login")
	await _shot("01_login")
	var r := await Api.request("POST", "/api/auth/login", {"email": "test@example.com", "password": "x"})
	if not r.ok:
		push_error("mock server not reachable: " + r.error)
		get_tree().quit(1)
		return
	Api.token = r.data.token
	Game.player = r.data.player
	Game.settings_held = true   # (nothing here is saved: that would keep the mock server's address)
	Game.settings.tutorial_offered = true
	Game.settings.last_seen_version = str(ProjectSettings.get_setting("application/config/version", ""))
	Game.settings.coach = false
	if "--long-names" in OS.get_cmdline_user_args():   # (with any of them: every card by the longest name there is, for the FIT check)
		var longest := ""
		for id in CardDB.all():
			if str(CardDB.all()[id].name).length() > longest.length():
				longest = str(CardDB.all()[id].name)
		for id in CardDB.all():
			CardDB.all()[id].name = longest
	if "--hitches" in OS.get_cmdline_user_args():   # (no pictures: CPU against CPU, and every frame that took too long, with what was going on)
		await _hitches()
		get_tree().quit()
		return
	if "--round-menus" in OS.get_cmdline_user_args():   # (what's in memory after each screen, three times round)
		await _round_menus(int(_arg("--rounds=", "3")))
		get_tree().quit()
		return
	if "--forecast" in OS.get_cmdline_user_args():   # (what an attack would do, on its targets)
		await _forecasts()
		get_tree().quit()
		return
	if "--ghosts" in OS.get_cmdline_user_args():   # (GHOST_SECS=1 for the mock server)
		await _ghosted()
		get_tree().quit()
		return
	if "--library" in OS.get_cmdline_user_args():   # (the Card Library's filters: owned / not / all, of the cards, the animated versions and the covers)
		Game.go("card_library")
		await get_tree().create_timer(3.0).timeout
		for look in ["", "anim", "cover"]:
			for show in ["owned", "missing", "all"]:
				_screen()._look = look
				_screen()._show = show
				_screen()._show_anim = look == "anim"
				_screen()._sync_chips()
				_screen()._render()
				await get_tree().create_timer(0.4).timeout
				for id in _screen()._tiles:
					_screen()._show_detail(_screen()._tiles[id].card)
					break
				await _shot("lib_%s_%s" % [look if look != "" else "cards", show], 1.0)
		_screen()._look = ""
		_screen()._show = "all"
		_screen()._render()
		await _shot("lib_scroll_0", 0.5)
		var bar: ScrollContainer = _screen()._grid.get_parent().get_parent()
		for i in 12:   # (scrolled as a wheel does, and what it looks like on the way)
			bar.scroll_vertical += 240
			await get_tree().create_timer(0.05).timeout
			if i == 5:
				await _shot("lib_scroll_1", 0.0)
		await _shot("lib_scroll_2", 0.0)
		bar.scroll_vertical = 7000   # (the bar dragged a long way: at once, and a moment after)
		await _shot("lib_scroll_3", 0.02)
		await _shot("lib_scroll_4", 0.25)
		Game.animated = {}
		_screen()._look = "anim"
		_screen()._show = "owned"
		_screen()._sync_chips()
		_screen()._render()
		await _shot("lib_none", 1.0)
		get_tree().quit()
		return
	if "--covers" in OS.get_cmdline_user_args():   # (variant covers: the library, a card's covers, the shop's; MOCK_COVERS=1 for the mock server)
		await _covered()
		get_tree().quit()
		return
	if "--hurt" in OS.get_cmdline_user_args():   # (leaders marked by what they've been through, down and back up; awake too)
		await _hurt_leaders()
		get_tree().quit()
		return
	for how in ["--hurt=ffa", "--hurt=boss"]:   # (on a free-for-all's and a Turf Defense match's plates; the boss's needs a partner: online_bot)
		if how in OS.get_cmdline_user_args():
			await _hurt_plates(how.trim_prefix("--hurt="))
			get_tree().quit()
			return
	if "--puzzle" in OS.get_cmdline_user_args():
		await _puzzled()
		get_tree().quit()
		return
	if "--coach" in OS.get_cmdline_user_args():   # (a first match's coach's tips, the settings, How to Play's CROWD HYPE, the crowd's Karat)
		await _coached()
		get_tree().quit()
		return
	if "--newcomer" in OS.get_cmdline_user_args():
		await _newcomer()
		get_tree().quit()
		return
	if "--clans" in OS.get_cmdline_user_args():   # (the screens with 10 clans: start the mock server with EXTRA_CLANS=8)
		await _clan_shots()
		get_tree().quit()
		return
	if "--overlaps" in OS.get_cmdline_user_args():   # (no pictures: every screen's text and buttons checked for overlaps)
		await _overlap_tour()
		get_tree().quit()
		return
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--screens="):   # (only these: --screens=profile,shop)
			for id in a.trim_prefix("--screens=").split(","):
				Game.go(id)
				await _shot("s_" + id, 3.2)
			get_tree().quit()
			return
	if "--nearby" in OS.get_cmdline_user_args():   # (nearby play's way in and its screen; with --phone --mobile, the same on a phone)
		for s in ["login", "main_menu", "fight_mode", "nearby"]:
			Game.go(s)
			await _shot("nb_" + s, 2.8)
		_screen()._how()
		await _shot("nb_how", 0.8)
		get_tree().quit()
		return
	if "--polish" in OS.get_cmdline_user_args():   # (0.9.148's touches; with --phone --mobile, the same on a phone)
		await _polish_shots()
		get_tree().quit()
		return
	if "--rankup" in OS.get_cmdline_user_args():   # (a new rank after a match, a picture every so often)
		Game.match_result = {"result": "win", "player_morale": 3400, "opponent_morale": 0, "turns": 14, "cards_played": 9}
		Game.go("post_match")
		await get_tree().create_timer(2.0).timeout
		for rank in ["underboss", "legend"]:
			_screen()._rank_up(rank)
			for i in 14:
				await _shot("rankup_%s_%02d" % [rank, i], 1.4 if i == 0 else 0.2)
			await get_tree().create_timer(5.0).timeout
		get_tree().quit()
		return
	if "--rest" in OS.get_cmdline_user_args():   # (Achievements, every Settings tab, the Auction House, the turf map, Turf Defense, the lobbies)
		for s in ["achievements", "auction_house", "territory", "turf_defense", "fight_mode", "ffa_lobby", "matchmaking"]:
			Game.go(s)
			await _shot("r_" + s, 2.8)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		SettingsPanel.open(_screen())
		await get_tree().process_frame
		var sp: SettingsPanel = _screen().get_children().filter(func(c): return c is SettingsPanel)[0]
		for tab in sp._tabs.keys():
			sp._show(tab)
			await _shot("r_settings_" + str(tab), 0.5)
		get_tree().quit()
		return
	if "--site" in OS.get_cmdline_user_args():   # (the website's pictures)
		await _site_shots()
		get_tree().quit()
		return
	if "--wanted" in OS.get_cmdline_user_args():   # (the wanted list: asked for in the library, up in the auction house, out of a pack; MOCK_LACKS=1)
		Game.go("card_library")
		await get_tree().create_timer(3.0).timeout
		var shelf = _screen()
		shelf._show = "missing"
		shelf._sync_chips()
		shelf._render()
		await get_tree().create_timer(0.8).timeout
		for id in shelf._tiles.keys().slice(0, 4):
			if not shelf._can_want(shelf._tiles[id].card):
				continue
			shelf._select(shelf._tiles[id].card)
			await get_tree().create_timer(0.3).timeout
			for b in shelf._detail.find_children("*", "Button", true, false):
				if b.text == "I WANT IT":
					b.pressed.emit()
			await get_tree().create_timer(0.4).timeout
		print("WANTED: ", Game.player.get("wanted"))
		await _shot("w1_library", 1.0)
		shelf._sub = "wanted"
		shelf._refilter()
		await _shot("w2_filter", 1.0)
		var lots := await Api.request("GET", "/api/auction/browse")
		for l in lots.data.auctions.slice(3, 5):   # (two that are up)
			await Game.want(str(l.card), true)
		Game.go("auction_house")
		await _shot("w3_auction", 4.0)
		Game.go("shop")
		await get_tree().create_timer(1.2).timeout
		var first: Dictionary = CardDB.clans()[0]
		_screen()._buy({"id": first.id, "label": first.name, "image": "%s_booster.png" % first.id, "color": first.color}, "karat")
		await get_tree().create_timer(1.8).timeout
		var table = _screen()._opening
		Game.player.wanted = [str(table._cards[1].c.get("cardId", "")), str(table._cards[2].c.get("cardId", ""))] if table._cards.size() > 2 else []
		table.tear_now()
		await get_tree().create_timer(3.4).timeout
		if (Game.player.wanted as Array).is_empty():
			Game.player.wanted = [str(table._cards[1].c.get("cardId", ""))]
		table.reveal_all()
		await _shot("w4_pack", 4.5)
		get_tree().quit()
		return
	if "--auction" in OS.get_cmdline_user_args():
		await _auction_shots()
		get_tree().quit()
		return
	if "--seasons" in OS.get_cmdline_user_args():   # (the season's rewards; with SEASON_DONE=1 on the mock server, a reward to claim)
		Game.go("main_menu")
		await _shot("season_menu", 4.0)
		var waiting: Array = _screen().get_children().filter(func(c): return c.has_meta("ui_dialog"))
		if not waiting.is_empty():
			await _shot("season_claim", 0.6)
			for b in waiting[0].find_children("*", "Button", true, false):
				b.pressed.emit()
				break
			await _shot("season_claimed", 1.5)
		Game.go("fight_mode")
		await _shot("season_fight", 3.0)
		var s: Dictionary = await load("res://scripts/ui/seasons.gd").fetch()
		load("res://scripts/ui/seasons.gd").rewards(_screen(), s)
		await _shot("season_rewards", 1.0)
		get_tree().quit()
		return
	if "--obtain" in OS.get_cmdline_user_args():   # (the Card Library's HOW TO GET IT: a clan card, a Neutral one, a
		# ranked season's prize, a boss's prize, a Story Mode campaign's, a Striver's LV2, and the wordiest card at the largest Text Size)
		Game.go("card_library")
		await get_tree().create_timer(3.0).timeout
		var neutral := ""
		var lv2 := ""
		var wordiest := ""
		for id in CardDB.all():
			var oc: Dictionary = CardDB.get_card(id)
			if neutral == "" and str(oc.get("clan", "")) == "neutral" and oc.get("cardType") == "gang_member":
				neutral = id
			if lv2 == "" and CardDB.striver_stage(oc).x == 2:
				lv2 = id
			if not oc.get("token", false) and (wordiest == "" or str(oc.get("effectText", "")).length() > str(CardDB.get_card(wordiest).get("effectText", "")).length()):
				wordiest = id
		for id in ["card_pira_034", neutral, "card_pira_038", "card_pira_033", "card_wild_101", lv2, wordiest]:
			_screen()._show_detail(CardDB.get_card(id))
			await _shot("obtain_%s" % id, 0.8)
		Game.settings.text_size = 2
		UI.reset_theme()
		_screen()._detail_id = "-"
		_screen()._show_detail(CardDB.get_card(wordiest))
		await _shot("obtain_wordiest_text2", 0.8)
		Game.settings.text_size = 0
		UI.reset_theme()
		get_tree().quit()
		return
	if "--zooms" in OS.get_cmdline_user_args():   # (the card zoom: a Striver's levels and how each promotes, the
		# wordiest one at the largest Text Size too; an opponent's card with its card XP)
		Game.go("card_library")
		await get_tree().create_timer(2.5).timeout
		var wordiest := ""
		for id in CardDB.all():
			var sc: Dictionary = CardDB.get_card(id)
			if CardDB.striver_stage(sc).x == 2 and (wordiest == "" or str(sc.get("effectText", "")).length() > str(CardDB.get_card(wordiest).get("effectText", "")).length()):
				wordiest = id
		for size in [0, 2]:
			Game.settings.text_size = size
			UI.reset_theme()
			var before := _screen().get_children()
			UI.card_zoom(_screen(), CardDB.get_card(wordiest), true)
			await _shot("zoom_striver_text%d" % size, 0.8)
			for v in _screen().get_children().filter(func(c): return not c in before):   # (the zoom: closed)
				v.queue_free()
			await get_tree().process_frame
		Game.settings.text_size = 0
		UI.reset_theme()
		var theirs: Dictionary = CardDB.get_card(wordiest).duplicate()
		theirs.veteran = 1
		theirs.vet_xp = 31
		theirs.vet_kos = 24
		theirs.mine = false
		UI.card_zoom(_screen(), theirs, true)
		await _shot("zoom_theirs", 0.8)
		get_tree().quit()
		return
	if "--access" in OS.get_cmdline_user_args():   # (Settings → Accessibility, off and on)
		await _access_shots()
		get_tree().quit()
		return
	if "--school" in OS.get_cmdline_user_args():   # (every Street School page)
		Game.go("main_menu")
		await get_tree().create_timer(2.5).timeout
		var school = load("res://scripts/ui/card_school.gd").open(_screen())
		await get_tree().process_frame
		for i in school._pages.size():
			school._go(i)
			await _shot("s%02d" % i, 1.6)
		get_tree().quit()
		return
	if "--display-click" in OS.get_cmdline_user_args():   # (clicks the Resolution row's arrows like a player, in each window mode)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		var panel := SettingsPanel.open(_screen())
		await get_tree().process_frame
		panel._show("display")
		await get_tree().create_timer(0.3).timeout
		var arrow := func(row_label: String, which: String) -> Button:
			for row in panel._body.get_children():
				if row is HBoxContainer and row.get_child_count() > 1 and row.get_child(0) is Label and row.get_child(0).text == row_label:
					for b in row.get_child(1).get_children():
						if b is Button and b.text == which:
							return b
			return null
		var click := func(b: Button):
			var at: Vector2 = get_viewport().get_screen_transform() * b.get_global_rect().get_center()
			var mv := InputEventMouseMotion.new(); mv.position = at; mv.global_position = at
			Input.parse_input_event(mv)
			await get_tree().process_frame
			var hov := get_viewport().gui_get_hovered_control()
			print("  click at ", at, " for ", b.get_global_rect(), " screen xf ", get_viewport().get_screen_transform(), " hovered ", hov.get_class() + ":" + (hov.text if hov is Button else "") if hov else "none")
			for pressed in [true, false]:
				var e := InputEventMouseButton.new()
				e.button_index = MOUSE_BUTTON_LEFT; e.pressed = pressed; e.position = at; e.global_position = at
				Input.parse_input_event(e)
				await get_tree().process_frame
			await get_tree().create_timer(0.8).timeout
		var report := func(what: String):
			var rb: Button = arrow.call("Resolution", "▶")
			var lbl := ""
			if rb: lbl = rb.get_parent().get_child(1).text
			print("CLICK %s -> mode %s res %s label '%s' window %s drawn %s" % [what, Game.settings.window_mode, Game.settings.resolution,
				lbl, DisplayServer.window_get_size(), get_viewport().get_texture().get_image().get_size()])
		await report.call("start")
		for i in 6:
			await click.call(arrow.call("Resolution", "▶" if i < 4 else "◀"))
			await report.call("res " + ("▶" if i < 4 else "◀"))
		await click.call(arrow.call("Window Mode", "◀"))   # fullscreen -> windowed
		await get_tree().create_timer(0.5).timeout
		await report.call("mode ◀")
		for i in 6:
			await click.call(arrow.call("Resolution", "▶" if i < 4 else "◀"))
			await report.call("res " + ("▶" if i < 4 else "◀"))
		get_tree().quit()
		return
	if "--display-steps" in OS.get_cmdline_user_args():   # (window mode / resolution changes: the real window after each)
		var show := func(what: String):
			await get_tree().create_timer(0.8).timeout
			print("DISPLAY %s -> mode %d size %s pos %s screen %s usable %s" % [what, DisplayServer.window_get_mode(),
				DisplayServer.window_get_size(), DisplayServer.window_get_position(),
				DisplayServer.screen_get_size(DisplayServer.window_get_current_screen()),
				DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen()).size])
		await show.call("start (%s %s)" % [Game.settings.window_mode, Game.settings.resolution])
		Game.go("main_menu")
		for step in [["window_mode", "fullscreen"], ["window_mode", "windowed"],
				["resolution", "1600x900"], ["resolution", "1280x720"], ["window_mode", "exclusive"],
				["window_mode", "windowed"], ["window_mode", "fullscreen"]]:
			Game.set_setting(step[0], step[1])
			await show.call("%s=%s" % step)
			print("  drawn at ", get_viewport().get_texture().get_size(), " visible ", get_viewport().get_visible_rect().size)
			if step[1] == "1280x720":
				await _shot("ds_fullscreen_720", 0.5)
		get_tree().quit()
		return
	if "--display" in OS.get_cmdline_user_args():   # (Settings → Display: window, resolution, graphics quality)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		var panel := SettingsPanel.open(_screen())
		await get_tree().process_frame
		panel._show("display")
		await _shot("d01_display", 1.0)
		get_tree().quit()
		return
	if "--veteran-frames" in OS.get_cmdline_user_args():   # (a character of each clan at each veteran tier: plain, bronze, chrome, gold)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		var veil := ColorRect.new()
		veil.color = Color(0.05, 0.05, 0.08)
		veil.size = Vector2(1920, 1080)
		_screen().add_child(veil)
		var picks := {}
		for id in CardDB.all():
			var c: Dictionary = CardDB.all()[id]
			if c.get("cardType") == "gang_member" and not c.get("token", false) and not picks.has(c.get("clan")):
				picks[c.get("clan")] = c
		var row := 0
		for clan in picks:
			for i in 4:
				var tile := CardTile.make(picks[clan], Vector2(176, 249))
				tile.veteran = i
				tile.kos = [0, 8, 47, 1250][i]
				tile.position = Vector2(30 + (row % 2) * 950 + i * 228, 20 + (row / 2) * 262)
				veil.add_child(tile)
			row += 1
		await _shot("v01_frames", 1.5)
		Game.go("card_library")      # (some of them veterans; then one tried on in gold, and zoomed in on)
		await get_tree().create_timer(2.5).timeout
		var lib = _screen()
		var some: Array = lib.find_children("*", "Control", true, false).filter(func(n): return n is CardTile)
		for i in some.size():
			var id := str(some[i].card.get("id", ""))
			Game.veterans[id] = {"tier": i % 4, "kos": [3, 9, 36, 128][i % 4] + i % 7, "wins": 4 + i % 19, "plays": 9 + (i * 5) % 31}
		lib._detail_id = ""
		lib._render()
		await _shot("v02_library", 1.5)
		var one: Dictionary = CardDB.get_card("card_arso_001")
		lib._show_detail(one)
		await get_tree().create_timer(0.5).timeout
		for b in lib.find_children("*", "Button", true, false):
			if b.text == "GOLD":
				b.pressed.emit()
				break
		await _shot("v03_try_gold", 0.45)
		await _shot("v04_tried_gold", 1.0)
		var z: Dictionary = CardDB.get_card("card_pira_013").duplicate()
		z.veteran = 2
		z.mine = true
		z.vet_kos = 58
		Game.veterans["card_pira_013"] = {"tier": 2, "kos": 58, "wins": 27, "plays": 44, "effects": 12}
		UI.card_zoom(lib, z, true)
		await _shot("v05_zoom", 1.2)
		get_tree().quit()
		return
	if "--backdrops" in OS.get_cmdline_user_args():   # (the screens over the filmed street, rooftop and yard)
		for s in ["main_menu", "fight_mode", "matchmaking", "rps", "ffa_lobby", "nearby"]:
			Game.go(s)
			await _shot("bd_" + s, 2.2)
		get_tree().quit()
		return
	if "--leaders" in OS.get_cmdline_user_args():
		await _leader_shots()
		get_tree().quit()
		return
	if "--turf-map" in OS.get_cmdline_user_args():   # (the turf map, veteran cards, a CPU match in a district)
		await _turf_map_shots()
		get_tree().quit()
		return
	if "--fps" in OS.get_cmdline_user_args():   # (frames per second on each screen, no shots)
		await _fps_run()
		get_tree().quit()
		return
	if "--perf-library" in OS.get_cmdline_user_args():   # (what the Card Library's frame time goes on)
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		Engine.max_fps = 0
		Game.go("card_library")
		await get_tree().create_timer(3.0).timeout
		await _fps("library")
		var tiles: Array = _screen()._tiles.values()
		for t in tiles:
			if t._sweep:
				t._sweep.visible = false
		await _fps("no sweeps")
		for t in tiles:
			t._art.material = null
		await _fps("+ no shader")
		for n in _screen().find_children("*", "Node2D", true, false):
			if n.material is ShaderMaterial:
				n.visible = false
		await _fps("+ no glass")
		for t in tiles:
			t.visible = false
		await _fps("+ no tiles")
		get_tree().quit()
		return
	if "--arenas" in OS.get_cmdline_user_args():   # (every 1v1 arena in a duel: its board and its life)
		var only: Array = []   # (--arena-ids=a,b: just those)
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--arena-ids="):
				only = a.trim_prefix("--arena-ids=").split(",")
		for arena in load("res://scripts/ui/arena_roulette.gd").arenas():
			if not only.is_empty() and not str(arena.id) in only:
				continue
			var deck := await Game.load_duel_deck()
			Game.duel_setup = deck
			Game.duel_setup.first = "player"
			Game.duel_setup.arena = str(arena.id)
			Game.go("duel")
			await get_tree().create_timer(3.5).timeout
			if _screen()._menu:
				_screen()._menu.visible = false
			for a in OS.get_cmdline_user_args():   # (--gutter=<card id>: that card on top of both Gutters)
				if a.begins_with("--gutter="):
					for side in ["player", "opponent"]:
						_screen().counts[side]["gutter"] = 5
						_screen().counts[side]["gutter_top"] = a.trim_prefix("--gutter=")
					_screen().queue_redraw()
			if "--marked" in OS.get_cmdline_user_args():   # (MARKED: the rival's hand shows its faces to you)
				_screen().duel.sides.player.field[5] = {"uid": 99999, "id": "marked", "name": "Marked Cards", "cardType": "hustle",
					"effects": [{"when": "passive", "do": "reveal"}], "face_down": false}
			await _shot("ar_%s" % arena.id, 1.5)
			await _shot("ar_%s_b" % arena.id, 0.9)
		get_tree().quit()
		return
	if "--phone-all" in OS.get_cmdline_user_args():   # (with --mobile, in a phone-shaped window: what the menus open, too; --part=1..4: some of it)
		await _phone_shots()
		get_tree().quit()
		return
	if "--phone" in OS.get_cmdline_user_args():   # (with --mobile, in a phone-shaped window, e.g. --resolution 1200x540)
		for s in ["main_menu", "fight_mode", "deck_builder", "card_library", "shop", "territory", "profile"]:
			Game.go(s)
			await _shot("ph_" + s, 2.8)
		UI.dialog(_screen(), "A DIALOG", "Its dimmer reaches the edges of the screen.", [["OK", func(): pass]])
		await _shot("ph_dialog", 0.8)
		var deck8 := await Game.load_duel_deck()
		Game.duel_setup = deck8
		Game.duel_setup.first = "player"
		Game.go("duel")
		await _shot("ph_duel_open", 5.0)
		var pd = _screen()
		if pd._menu:   # (the opening hand: keep it)
			for bt in pd._menu.find_children("*", "Button", true, false):
				bt.pressed.emit()
				break
		await _shot("ph_duel", 3.0)
		if not pd.hand.player.is_empty():   # (a card in the card panel, as when a finger is on it)
			pd._show_detail(pd.hand.player[0].card)
			await _shot("ph_duel_card", 0.6)
		get_tree().quit()
		return
	if "--wild-attack" in OS.get_cmdline_user_args():   # (Wildcard's card-throwing attack, a shot every 0.08 s)
		var deck := await Game.load_duel_deck()
		Game.duel_setup = deck
		Game.duel_setup.first = "player"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var d = _screen()
		if d._menu:
			d._menu.visible = false
		var ids: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		var ac: Dictionary = CardDB.get_card(ids[0]).duplicate()
		ac.clanTag = "wildcard"
		var a = d._new_view(ac, "player", true)
		a.position = d.slot_pos("player", 2)
		a.home = a.position
		var dv = d._new_view(CardDB.get_card(ids[1]).duplicate(), "opponent", true)
		dv.position = d.slot_pos("opponent", 2)
		dv.home = dv.position
		var tpos: Vector2 = dv.home
		d._card_strike(a, dv, tpos, (tpos - a.home).normalized(), true, false)
		for i in 28:
			await _shot("w%02d" % i, 0.05)
		get_tree().quit()
		return
	if "--account" in OS.get_cmdline_user_args():   # (Settings → Account, and the login screen's register mode with its links)
		Game.go("main_menu")
		await get_tree().create_timer(2.5).timeout
		SettingsPanel.open(_screen())._show("account")
		await _shot("acc_settings", 0.8)
		Game.go("login")
		await get_tree().create_timer(2.0).timeout
		_screen()._toggle_mode()
		await _shot("acc_register", 0.6)
		get_tree().quit()
		return
	if "--pad" in OS.get_cmdline_user_args():   # (the controller's pointer and outline on each screen, after D-pad presses)
		for s in [["main_menu", [JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_RIGHT]], ["deck_builder", [JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_DOWN]],
				["shop", [JOY_BUTTON_DPAD_DOWN]], ["card_library", [JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_RIGHT]]]:
			Game.go(s[0])
			await get_tree().create_timer(2.5).timeout
			for b in s[1]:
				await _pad(b)
			await _shot("pad_" + s[0], 0.4)
		SettingsPanel.open(_screen())._show("controls")
		await _shot("pad_settings_controls", 0.8)
		var deck7 := await Game.load_duel_deck()
		Game.duel_setup = deck7
		Game.duel_setup.first = "player"
		Game.go("duel")
		await get_tree().create_timer(5.0).timeout
		var pd = _screen()
		if pd._menu:   # (the opening hand: keep it)
			for bt in pd._menu.find_children("*", "Button", true, false):
				bt.pressed.emit()
				break
		await get_tree().create_timer(2.5).timeout
		await _pad(JOY_BUTTON_DPAD_DOWN)
		await _pad(JOY_BUTTON_DPAD_DOWN)
		await _shot("pad_duel_hand", 0.6)
		await _pad(JOY_BUTTON_A)
		await _shot("pad_duel_menu", 0.6)
		get_tree().quit()
		return
	if "--luck-fx" in OS.get_cmdline_user_args():   # (coin flips and die rolls, frame by frame; the menu bar; victory and defeat)
		Game.go("main_menu")
		await _shot("lk_menu", 2.5)
		var deck6 := await Game.load_duel_deck()
		Game.duel_setup = deck6
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "casino"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var y = _screen()
		if y._menu:
			y._menu.visible = false
		for roll in [["coin", 1, true], ["die", 5, true], ["coin", 0, false], ["die", 1, false]]:
			y._ev_luck({"side": "player", "slot": -1, "kind": roll[0], "value": roll[1], "won": roll[2], "need": 4 if roll[0] == "die" else 1})
			for i in 14:
				await _shot("lk_%s%d_%02d" % [roll[0], roll[1], i], 0.09)
			await get_tree().create_timer(1.2).timeout
		for res in ["win", "loss"]:
			Game.match_result = {"result": res, "player_morale": 3400 if res == "win" else 0, "opponent_morale": 0 if res == "win" else 2100, "turns": 12}
			Game.go("post_match")
			await _shot("lk_post_%s" % res, 3.0)
		get_tree().quit()
		return
	if "--duel-fx" in OS.get_cmdline_user_args():   # (the words over the table: turn, phase, an ability going off, a Hustle; shots every 0.1 s)
		var deck6 := await Game.load_duel_deck()
		Game.duel_setup = deck6
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(4.5).timeout
		var d = _screen()
		if d._menu:
			d._menu.visible = false
		var all_ids: Array = CardDB.all().keys()
		var of := func(kind: String, n: int) -> Dictionary:
			var ids: Array = all_ids.filter(func(i): return CardDB.get_card(i).get("cardType") == kind)
			return CardDB.get_card(ids[n % ids.size()]).duplicate()
		var mine: Dictionary = of.call("gang_member", 3)
		var theirs: Dictionary = of.call("gang_member", 11)
		var pv = d._new_view(mine, "player", true)
		pv.position = d.slot_pos("player", 1)
		pv.home = pv.position
		d.field["player"][1] = pv
		var ov = d._new_view(theirs, "opponent", true)
		ov.position = d.slot_pos("opponent", 3)
		ov.home = ov.position
		d.field["opponent"][3] = ov
		d._sweep_banner("YOUR TURN", d.BLUE)
		for i in 12:
			await _shot("dfx_turn_%02d" % i, 0.1)
		d._sweep_banner("THE OPPONENT'S TURN", d.RED)
		for i in 6:
			await _shot("dfx_turn2_%02d" % i, 0.1)
		await get_tree().create_timer(0.8).timeout
		d._phase_flash("BRAWL PHASE", d.BLUE)
		for i in 7:
			await _shot("dfx_phase_%02d" % i, 0.1)
		d._ev_effect({"side": "player", "slot": 1, "card": mine, "text": "%s gives %s -500 ATK and DOWNS it" % [mine.name, theirs.name]})
		for i in 16:
			await _shot("dfx_ability_%02d" % i, 0.1)
		await get_tree().create_timer(0.4).timeout
		d._ev_effect({"side": "opponent", "slot": 3, "card": theirs, "text": "%s: DRAW 2 cards, then DISCARD 1. Each character the opponent controls loses 300 DEF until the end of the turn, and %s gains ARMOR 1" % [theirs.name, theirs.name]})
		for i in 8:
			await _shot("dfx_ability2_%02d" % i, 0.1)
		await get_tree().create_timer(1.0).timeout
		var boss: Dictionary = of.call("leader", 0)
		d._ev_effect({"side": "player", "slot": -1, "card": boss, "text": "%s AWAKENS: every character you control gains 500 ATK" % boss.name})
		for i in 6:
			await _shot("dfx_leader_%02d" % i, 0.1)
		await get_tree().create_timer(1.2).timeout
		d._ev_effect({"side": "player", "slot": -1, "card": {}, "text": "The turn timer ran out"})
		await _shot("dfx_nocard", 0.4)
		await get_tree().create_timer(1.4).timeout
		var h: Dictionary = of.call("hustle", 2)
		d._action_tag(Vector2(1080, 424 + 250), "HUSTLE", d.BLUE, str(h.name))
		for i in 8:
			await _shot("dfx_hustle_%02d" % i, 0.1)
		d._action_tag(pv.home + Vector2(0, -128), "EQUIPPED", d.GOLD)
		d._action_tag(Vector2(1080, 424 + 250), "CONTINUOUS", d.GOLD, "A very long card name to fit, the Third")
		for i in 4:
			await _shot("dfx_equip_%02d" % i, 0.1)
		await get_tree().create_timer(0.8).timeout
		d._stamp(ov.position, "K.O.", Color(1, 0.35, 0.2))
		d._stamp(pv.position, "DOWNED", d.RED)
		d._float_text(Vector2(1080, 424), "BRAWL!", d.GOLD, 34)
		d._float_text(Vector2(1080, 300), "AMBUSH!", d.RED, 64)
		d._float_text(Vector2(700, 520), "-500", d.RED, 30)
		for i in 5:
			await _shot("dfx_stamp_%02d" % i, 0.1)
		await get_tree().create_timer(0.8).timeout
		d._splash_name(str(mine.name), d.GOLD, 424 + 265.0)
		await _shot("dfx_splash", 0.4)
		await get_tree().create_timer(1.0).timeout
		d._show_choice({"prompt": "Use %s's ability?" % mine.name, "card": mine, "key": "yn", "options": [{"id": "yes", "label": "YES"}, {"id": "skip", "label": "NO"}]})
		await _shot("dfx_choice", 0.5)
		d._cancel_interaction()
		if d._menu:
			d._menu.queue_free()
		d._toggle_log()
		await _shot("dfx_log", 0.5)
		get_tree().quit()
		return
	if "--looks" in OS.get_cmdline_user_args():   # (0.9.201's: the profile's pages, a friend's, What's New, the panels; with --phone --mobile, a phone's)
		Game.go("profile")
		await _shot("lk_profile_empty", 2.6)
		await Api.request("PUT", "/api/profile/showcase", {"cards": CardDB.all().keys().filter(func(id): return int(CardDB.get_card(id).get("rarity", 1)) >= 5).slice(0, 3)})
		Game.go("profile")
		await _shot("lk_profile", 2.8)
		_screen()._tab("mastery")
		await _shot("lk_mastery", 1.4)
		_screen()._tab("decks")
		await _shot("lk_decks", 1.4)
		Game.view_player_id = "00000000-0000-0000-0000-000000000001"
		Game.go("profile")
		await _shot("lk_friend", 2.8)
		get_tree().quit()
		return
	if _arg("--soak=", "") != "":   # (--soak=<seconds>: CPU against CPU at four times the speed, a clan's starter against every card there is, arena
		await _soak(float(_arg("--soak=", "60")), int(_arg("--seed=", "0")))   # after arena: what's in the log afterwards is a bug)
		get_tree().quit()
		return
	if "--packs" in OS.get_cmdline_user_args():   # (the shop's shelves, then a pack, sealed to done, for each of the first two clans; --clan=<id>: that one's)
		Game.go("shop")
		await _shot("pk_shelf", 3.0)
		_screen()._show("starters")
		await _shot("pk_boxes", 2.0)
		var whose := CardDB.clans().filter(func(k): return "--clan=%s" % k.id in OS.get_cmdline_user_args())
		if whose.is_empty():
			whose = CardDB.clans().slice(0, 2)
		for i in whose.size():
			Game.go("shop")
			await get_tree().create_timer(1.2).timeout
			var c: Dictionary = whose[i]
			_screen()._buy({"id": c.id, "label": c.name, "image": "%s_booster.png" % c.id, "color": c.color}, "karat")
			await _shot("pk_sealed_%d" % i, 1.8)
			_screen()._opening.tear_now()
			await get_tree().create_timer(3.4).timeout
			_screen()._opening.reveal_all()
			await _shot("pk_done_%d" % i, 9.0)
		get_tree().quit()
		return
	if "--hands" in OS.get_cmdline_user_args():   # (a pack opened by hand: put down, picked up, pulled open bit by bit, a card's edge lifted, and another one after it)
		Game.go("shop")
		await get_tree().create_timer(1.6).timeout
		var c: Dictionary = CardDB.clans()[0]
		_screen()._buy({"id": c.id, "label": c.name, "image": "%s_booster.png" % c.id, "color": c.color}, "karat")
		for i in 7:
			await _shot("ph_0_in_%d" % i, 0.14)
		var o = _screen()._opening
		o.hand = Vector2(1500, 300)
		await _shot("ph_1_lying", 1.3)
		var touch := func(at: Vector2, down: bool):
			var e := InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.pressed = down
			e.position = o._stand.get_transform() * at
			o.hand = at
			o._gui_input(e)
		var drag := func(from: Vector2, to: Vector2, steps: int):
			for s in steps:
				var e := InputEventMouseMotion.new()
				o.hand = from.lerp(to, (s + 1.0) / steps)
				e.position = o._stand.get_transform() * o.hand
				e.relative = (to - from) / steps
				o._gui_input(e)
				await get_tree().process_frame
		touch.call(o.TABLE, true)
		await drag.call(o.TABLE, Vector2(1100, 420), 14)
		await _shot("ph_2_picked_up", 0.25)
		await drag.call(Vector2(1100, 420), Vector2(1060, 250), 6)
		await drag.call(Vector2(1060, 250), Vector2(1060, 520), 6)
		await drag.call(Vector2(1060, 520), Vector2(960, 300), 6)
		await _shot("ph_3_shaken", 0.02)
		touch.call(Vector2(960, 300), false)
		await _shot("ph_4_held", 0.6)
		touch.call(Vector2(830, 260), true)
		await drag.call(Vector2(830, 260), Vector2(985, 268), 16)
		await _shot("ph_5_half_torn", 0.2)
		touch.call(Vector2(985, 268), false)
		await _shot("ph_6_let_go", 0.5)
		touch.call(Vector2(900, 260), true)
		await drag.call(Vector2(900, 260), Vector2(1010, 262), 12)
		touch.call(Vector2(1010, 262), false)
		for i in 10:
			await _shot("ph_7_burst_%d" % i, 0.16)
		await _shot("ph_8_cards", 1.6)
		var k: Dictionary = o._cards[1]
		o._peek = k
		o._peek_from = k.flat
		o.hand = k.flat - Vector2(0, 110)
		o._peeked(k)
		await _shot("ph_9_peek", 0.4)
		o._peek = {}
		o._enqueue(k)
		for i in 5:
			await _shot("ph_a_turned_%d" % i, 0.1)
		o.hand = Vector2(1700, 200)
		await get_tree().create_timer(0.8).timeout
		for x in o._cards:
			if not x.revealed and o._cards.filter(func(y): return not y.revealed).size() > 1:
				o._enqueue(x)
				await get_tree().create_timer(1.2).timeout
		await _shot("ph_b_one_left", 5.0)
		o.reveal_all()
		await _shot("ph_c_done", 6.0)
		o._again()
		await get_tree().create_timer(0.3).timeout
		for i in 6:
			await _shot("ph_d_next_%d" % i, 0.16)
		await _shot("ph_e_next_lying", 1.4)
		get_tree().quit()
		return
	if "--mail" in OS.get_cmdline_user_args():   # (the mailbox: a letter, and a longer one)
		Game.go("mailbox")
		await _shot("ma_mail", 2.5)
		_screen()._open({"id": "x", "sender": "Auction House", "subject": "Sold: The Butcher of Hollow Street, for 1450 Karat", "created_at": "2026-11-03T09:12:00Z", "read_at": "x",
			"body": "Your lot went to AlleyCat after 9 bids.\n\n1450 Karat, less the house's 10%, is in your purse.\n\nThe street remembers a good seller."})
		await _shot("ma_mail_long", 1.0)
		get_tree().quit()
		return
	if "--lessons" in OS.get_cmdline_user_args():   # (picking a clan, every page of How to Play and Street School, the shop's shelves)
		Game.go("clan_select")
		await _shot("le_clans", 2.5)
		_screen()._select(_screen()._tiles.keys()[1])
		await _shot("le_clan_picked", 1.0)
		Game.go("main_menu")
		await get_tree().create_timer(1.5).timeout
		var book: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
		for tab in book._tabs:
			book._show(tab)
			await _shot("le_how_%s" % str(tab).to_lower().replace(" ", "_").replace("&", "and"), 0.8)
		book._open_page(book._pages("KEYWORDS")[0])
		await _shot("le_how_keyword_page", 0.8)
		var school: Control = load("res://scripts/ui/card_school.gd").open(book)
		for i in school._pages.size():
			if i > 0:
				school._go(i)
			await _shot("le_school_%02d" % (i + 1), 2.2)
		Game.go("shop")
		await get_tree().create_timer(2.0).timeout
		for tab in ["animated", "covers", "contracts"]:
			_screen()._show(tab)
			await _shot("le_shop_" + tab, 2.0)
		get_tree().quit()
		return
	if "--events" in OS.get_cmdline_user_args():   # (what's on, MOCK_EVENTS=1 or a holiday's id: opened by itself, a present, the prize, the season's track, all of it taken)
		Game.set_setting("events_seen", [])
		Game.set_setting("last_seen_version", str(ProjectSettings.get_setting("application/config/version", "")))
		Game.go("main_menu")
		await _shot("ev_first", 4.0)
		var page: Control = UI.dialog_open(_screen())
		page._open_gift()
		await _shot("ev_present", 1.5)
		await get_tree().create_timer(3.0).timeout
		await _shot("ev_after", 0.6)
		page._show(1)
		await _shot("ev_track", 1.6)
		page._take("track")
		await _shot("ev_all", 1.6)
		await get_tree().create_timer(4.5).timeout
		page.close()
		await _shot("ev_menu", 1.0)
		get_tree().quit()
		return
	if "--guide" in OS.get_cmdline_user_args():   # (How to Play's THE CLANS, each clan's page top to bottom, and CHANGE LEADER)
		Game.go("main_menu")
		await get_tree().create_timer(1.6).timeout
		var how: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
		how._show("THE CLANS")
		for c in CardDB.clans().filter(func(k): return k.id != CardDB.NEUTRAL):
			how._show_clan(str(c.id))
			await _shot("gd_%s" % c.id, 1.2)
			how._scroll.scroll_vertical = 560
			await _shot("gd_%s_2" % c.id, 0.8)
			how._scroll.scroll_vertical = 5000
			await _shot("gd_%s_3" % c.id, 0.8)
		how._keyword_page("STASIS")
		await _shot("gd_keyword", 1.0)
		how.queue_free()
		for c in CardDB.clans():
			var pick: Control = load("res://scripts/ui/leader_picker.gd").open(_screen(), [], "", str(c.id), func(_r): pass)
			await _shot("gd_lead_%s" % c.id, 1.2)
			pick.queue_free()
		Game.go("clan_select")
		await get_tree().create_timer(2.0).timeout
		_screen()._select("pirates")
		await _shot("gd_select", 1.2)
		load("res://scripts/ui/how_to_play.gd").open(_screen(), "THE CLANS", "pirates")
		await _shot("gd_select_how", 1.2)
		get_tree().quit()
		return
	if "--panels" in OS.get_cmdline_user_args():   # (What's New, Settings, How to Play and the screens made of big panels)
		Game.go("main_menu")
		await get_tree().create_timer(1.6).timeout
		_screen()._show_patch_notes("0.9.196", str(ProjectSettings.get_setting("application/config/version", "")))
		await _shot("lk_whats_new", 2.6)
		UI.pop_close(UI.dialog_open(_screen()))
		load("res://scripts/screens/settings_panel.gd").open(_screen())
		await _shot("lk_settings", 1.4)
		_screen().get_child(-1)._show("gameplay")
		await _shot("lk_settings_gameplay", 0.8)
		_screen().get_child(-1).close()
		load("res://scripts/ui/how_to_play.gd").open(_screen())
		await _shot("lk_how_to", 1.4)
		for s in ["achievements", "mailbox", "social", "deck_builder"]:
			Game.go(s)
			await _shot("lk_" + s, 2.6)
		get_tree().quit()
		return
	if "--new-cards" in OS.get_cmdline_user_args():   # (NEW! on cards not looked at yet, MOCK_NEW=1: the deck builder, one hovered, the library)
		Game.go("deck_builder")
		await _shot("nw_builder", 3.5)
		var tiles: Array = _screen()._grid.get_children().filter(func(t): return t.fresh)
		print("NEW ", tiles.size())
		tiles[0].mouse_entered.emit()
		await get_tree().create_timer(0.5).timeout
		tiles[1]._looked_at()
		await _shot("nw_builder_looked", 1.0)
		_screen()._kind = "new"
		_screen()._render_collection()
		await _shot("nw_builder_new", 1.5)
		await get_tree().create_timer(1.5).timeout
		Game.go("card_library")
		await _shot("nw_library", 3.5)
		get_tree().quit()
		return
	if "--plates" in OS.get_cmdline_user_args():   # (a player's background: choosing it, the profile, and on both sides' panels in a match)
		var Picker := load("res://scripts/ui/plate_picker.gd")
		var worn := ["", "none", "arena:docks", "card:card_pira_014", "card:card_nebu_074", "card:card_mili_044", "card:card_unde_034", "card:card_wild_020"]
		Game.go("profile")
		await get_tree().create_timer(2.0).timeout
		Picker.open(_screen(), func(): pass)
		await _shot("pl_pick", 3.0)
		_tab_named(_screen(), "ICON").pressed.emit()
		await _shot("pl_pick_icon", 1.2)
		for i in worn.size():
			await Api.request("POST", "/api/achievements/equip", {"banner": worn[i] if worn[i] != "" else null})
			Game.player.banner = worn[i] if worn[i] != "" else null
			if i in [1, 2, 3]:
				Game.go("profile")
				await _shot("pl_profile%d" % i, 2.6)
			Game.duel_setup = await Game.load_duel_deck()
			Game.duel_setup.first = "player"
			Game.duel_setup.arena = "alley"
			Game.go("duel")
			await get_tree().create_timer(2.5).timeout
			var pd = _screen()
			if pd._menu:   # (the opening hand: keep it)
				for b in pd._menu.find_children("*", "Button", true, false):
					if b.text == "KEEP THIS HAND":
						b.pressed.emit()
			await get_tree().create_timer(3.5).timeout
			for x in pd.get_node("HUD/UI/OppPanel").get_children():
				x.free()
			pd._build_panel("opponent", pd.get_node("HUD/UI/OppPanel"), "ALLEYCATS_99", "level:%d" % (5 + 5 * (i % 4)), "LV 24  ·  SHOT CALLER", 24, 0,
				{"avatar_url": "level:%d" % (5 + 5 * (i % 4)), "banner": worn[(i + 3) % worn.size()] if worn[(i + 3) % worn.size()] != "" else null, "chosen_clan": CardDB.clans()[i % CardDB.clans().size()].id})
			var small := Panel.new()
			small.position = Vector2(900, 400)
			small.size = Vector2(300, 118)
			small.z_index = 900
			pd.cards_layer.add_child(small)
			pd._build_plate("test", small, {"username": "BRICKHOUSE", "level": 12, "avatar_url": "level:5", "banner": worn[i] if worn[i] != "" else null, "chosen_clan": Game.player.get("chosen_clan")}, UI.PURPLE)
			await _shot("pl_match%d" % i, 0.6)
		get_tree().quit()
		return
	if "--menus" in OS.get_cmdline_user_args():   # (the menu screens only: profile, leaderboard, mailbox, social club, card library)
		for s in ["profile", "leaderboard", "mailbox", "social", "card_library"]:
			Game.go(s)
			await _shot("02_" + s, 2.6)
		get_tree().quit()
		return
	if "--rivals" in OS.get_cmdline_user_args():   # (who the CPU is: a rival of each clan, as they square off and as they say their line)
		var deck := await Game.load_duel_deck()
		var decks: Array = NearDecks.rivals()
		for c in CardDB.clans():
			var theirs: Array = decks.filter(func(r): return r.clan == c.id)
			if theirs.is_empty():
				continue
			Game.duel_setup = deck.duplicate()
			Game.duel_setup.merge({"mode": "cpu", "difficulty": "normal", "first": "player", "rival": theirs[(7 * int(_arg("--seed=", "1"))) % theirs.size()]}, true)
			Game.go("duel")
			await _shot("rv_%s_1" % c.id, 3.0)
			var d = _screen()
			d.ai_sides = ["player", "opponent"]
			d._intro_skip = true
			await _until(func(): return d._rival_talk != null and d._rival_talk._now != null)
			await _shot("rv_%s_2" % c.id, 1.6)
		var wordy: Array = CardDB.all().values()   # (the longest name there is, in the card panel)
		wordy.sort_custom(func(x, y): return str(x.name).length() > str(y.name).length())
		_screen()._show_detail(wordy[0])
		await _shot("rv_longest_name", 0.3)
		# (and one the server runs: who they are comes from there)
		await Game.request_cpu_match(false)
		await _until(func(): return _screen().scene_file_path.ends_with("duel.tscn") and _screen()._online)
		await _shot("rv_served_1", 3.0)
		_screen()._intro_skip = true
		await _until(func(): return not _screen().duel.pending.is_empty())
		_screen()._pick(str(_screen().duel.pending.options[0].id))
		await _until(func(): return _screen()._rival_talk != null and _screen()._rival_talk._now != null)
		await _shot("rv_served_2", 1.2)
		print("SERVED: %s" % [_screen()._profiles.opponent])
		get_tree().quit()
		return
	if "--hud" in OS.get_cmdline_user_args():   # (the match HUD: the opening hand, the phase track and End Turn, the battle log)
		Game.duel_setup = await Game.load_duel_deck()
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(4.5).timeout
		var d = _screen()
		await _until(func(): return d._menu != null)
		await _shot("hud_mulligan", 0.8)
		if d._menu:
			for k in [1, 3]:   # (two of the cards marked to go back)
				d._menu.find_children("*", "TextureButton", true, false)[k].pressed.emit()
			await _shot("hud_mulligan_marked", 0.5)
			for b in d._menu.find_children("*", "Button", true, false):
				b.pressed.emit()
				break
			for k in 5:
				await _shot("hud_redraw_%d" % k, 0.15)
		await _shot("hud_my_turn", 4.0)
		d.ai_sides = ["player", "opponent"]   # (the CPU plays both hands: phases, turns and log lines go by)
		d._after_events()
		for i in 10:
			await _shot("hud_play_%02d" % i, 4.0)
		d._toggle_log()
		await _shot("hud_log", 0.8)
		await _shot("hud_log_later", 8.0)
		get_tree().quit()
		return
	if "--status-fx" in OS.get_cmdline_user_args():   # (statuses on cards in play: steady, landing and ticking; shots every 0.1 s)
		if "--safe" in OS.get_cmdline_user_args():   # (with Photosensitive mode and the colour-blind colours on)
			Game.settings.photosensitive = true
			Game.settings.cb_colors = true
		var deck7 := await Game.load_duel_deck()
		Game.duel_setup = deck7
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(4.5).timeout
		var d = _screen()
		if d._menu:
			d._menu.visible = false
		d._cancel_interaction()
		var units: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		var turn := 4
		CardView.turn_now = turn
		var put := func(side: String, slot: int, n: int, statuses: Array, extra: Dictionary, def: bool) -> CardView:
			var c: Dictionary = CardDB.get_card(units[n % units.size()]).duplicate()
			c.uid = 900 + slot + (10 if side == "player" else 0)
			c.merge(extra)
			var old = d.field[side].get(slot)
			if old:
				old.queue_free()
			var v: CardView = d._new_view(c, side, true)
			v.position = d.slot_pos(side, slot)
			v.home = v.position
			if def:
				v.rotation = PI / 2
				v.home_rot = PI / 2
			v.show_badge = true
			v.set_stats(int(c.attack), int(c.defense), int(c.attack), int(c.defense))
			v.statuses = statuses
			d.field[side][slot] = v
			return v
		# Every status, steady: the top row one each, the bottom row the rest and a card with several
		put.call("opponent", 0, 3, ["burn"], {"burn": {"amt": 200, "left": 3}}, false)
		put.call("opponent", 1, 7, ["freeze"], {"freeze_until": turn + 1}, true)
		put.call("opponent", 2, 11, ["poison"], {"poison": {"amt": 300, "left": 2}}, false)
		put.call("opponent", 3, 15, ["bleed"], {"bleed": 100}, false)
		put.call("opponent", 4, 19, ["blind"], {"blind_until": turn}, false)
		var shielded: CardView = put.call("player", 0, 23, ["shield"], {}, false)
		put.call("player", 1, 27, ["stun", "suppress"], {"stun_until": turn, "suppress_until": turn + 1}, false)
		put.call("player", 2, 31, ["stasis"], {"stasis_until": turn + 2}, false)
		put.call("player", 3, 35, ["silence", "equipped"], {"silence_until": turn + 1}, true)
		var many: CardView = put.call("player", 4, 39, ["burn", "poison", "bleed", "freeze", "resting"],
			{"burn": {"amt": 400, "left": 1}, "poison": {"amt": 100, "left": 3}, "bleed": 200, "freeze_until": turn + 1}, false)
		await _shot("st_steady", 1.6)
		await _shot("st_steady2", 0.7)
		many.hovered = true
		shielded.hovered = true
		d.field["opponent"][1].hovered = true
		d.field["opponent"][0].hovered = true
		await _shot("st_hover", 0.5)
		d._show_detail(many.card, many.stats(), d._live_statuses(many))
		await _shot("st_panel", 0.3)
		for side in ["player", "opponent"]:
			for slot in 5:
				d.field[side][slot].hovered = false
		# Each one landing, from the player's card in lane 2 (shots every 0.1 s)
		var src: CardView = put.call("player", 2, 31, [], {}, false)
		var lanes := {"burn": 0, "freeze": 1, "poison": 2, "bleed": 3, "blind": 4, "shock": 2, "stun": 3, "stasis": 0, "suppress": 4, "silence": 1}
		var cards := {"burn": {"burn": {"amt": 200, "left": 3}}, "poison": {"poison": {"amt": 300, "left": 3}}, "bleed": {"bleed": 100},
			"freeze": {"freeze_until": turn + 1}, "blind": {"blind_until": turn + 1}, "stun": {"stun_until": turn + 1},
			"stasis": {"stasis_until": turn + 1}, "suppress": {"suppress_until": turn + 1}, "silence": {"silence_until": turn + 1}}
		for slot in 5:
			put.call("opponent", slot, 3 + slot * 4, [], {}, false)
		await get_tree().create_timer(0.6).timeout
		for kind in lanes:
			var tv: CardView = d.field["opponent"][lanes[kind]]
			var c2: Dictionary = tv.card.duplicate()
			c2.merge(cards.get(kind, {}), true)
			d._queue = [{"type": "effect", "side": "player", "slot": 2, "card": src.card, "text": ""}]
			d._ev_status({"side": "opponent", "slot": lanes[kind], "kind": kind, "card": c2})
			d._queue = []
			for i in (8 if kind in ["burn", "freeze", "shock", "blind"] else 5):
				await _shot("st_land_%s_%02d" % [kind, i], 0.1)
			await get_tree().create_timer(0.3).timeout
		await _shot("st_landed", 0.8)
		# One effect on the whole row, from the leader
		for slot in 5:
			put.call("opponent", slot, 3 + slot * 4, [], {}, false)
		var boss: Dictionary = CardDB.get_card(CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "leader")[0]).duplicate()
		var row: Array = []
		for slot in 5:
			var c3: Dictionary = d.field["opponent"][slot].card.duplicate()
			c3.burn = {"amt": 200, "left": 3}
			row.append({"type": "status", "side": "opponent", "slot": slot, "kind": "burn", "card": c3})
		row.append({"type": "effect", "side": "player", "slot": -1, "card": boss, "text": "%s burns 5 enemies" % boss.name})
		var play_row := func():
			while not row.is_empty():
				var ev: Dictionary = row.pop_front()
				d._queue = row.duplicate()
				if ev.type == "status":
					await d._ev_status(ev)
				else:
					d._queue = []
					await d._ev_effect(ev)
		play_row.call()
		for i in 12:
			await _shot("st_row_%02d" % i, 0.1)
		await get_tree().create_timer(1.2).timeout
		# The ticks: BURN (its cost flies to the Morale bar), POISON, BLEED
		var bv: CardView = d.field["opponent"][1]
		var bc: Dictionary = bv.card.duplicate()
		bc.burn = {"amt": 200, "left": 2}
		var tick := func():
			await d._ev_status_tick({"side": "opponent", "slot": 1, "kind": "burn", "amount": 200, "card": bc})
			await d._ev_damage({"side": "opponent", "amount": 200, "morale": 7800})
		tick.call()
		for i in 10:
			await _shot("st_tick_burn_%02d" % i, 0.1)
		var pv2: CardView = put.call("opponent", 3, 15, ["poison", "bleed"], {"poison": {"amt": 300, "left": 2}, "bleed": 100}, false)
		await get_tree().create_timer(1.0).timeout
		var pc: Dictionary = pv2.card.duplicate()
		pc.poison = {"amt": 300, "left": 1}
		d._ev_status_tick({"side": "opponent", "slot": 3, "kind": "poison", "amount": 300, "card": pc})
		for i in 5:
			await _shot("st_tick_poison_%02d" % i, 0.1)
		d._ev_status_tick({"side": "opponent", "slot": 3, "kind": "bleed", "amount": 100, "card": pc})
		for i in 4:
			await _shot("st_tick_bleed_%02d" % i, 0.1)
		get_tree().quit()
		return
	if "--clan-fx" in OS.get_cmdline_user_args():   # (each clan's summon then attack: shots every 0.1 s / 0.08 s)
		var deck5 := await Game.load_duel_deck()
		Game.duel_setup = deck5
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var x = _screen()
		if x._menu:
			x._menu.visible = false
		var units: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		for clan in ["nebula", "militia", "wildcard", "underworld"]:
			var c: Dictionary = CardDB.get_card(units[0]).duplicate()
			c.clanTag = clan
			var v = x._new_view(c, "player", true)
			v.z_index = 420
			var at: Vector2 = x.slot_pos("player", 1)
			v.position = at
			v.home = at
			var col := Color(0.7, 0.35, 1.0)
			match clan:
				"nebula": x._warp_in(v, at, col, false)
				"militia": x._airdrop(v, at, Color(0.6, 1.0, 0.3), false)
				"wildcard": x._deal_in(v, at, false)
				"underworld": x._grave_rise(v, at, false)
			for i in 10:
				await _shot("fx_%s_s%02d" % [clan, i], 0.1)
			await get_tree().create_timer(0.8).timeout
			v.home = at
			var dv = x._new_view(CardDB.get_card(units[1]).duplicate(), "opponent", true)
			dv.position = x.slot_pos("opponent", 2)
			dv.home = dv.position
			var tpos: Vector2 = dv.home
			var dir: Vector2 = (tpos - at).normalized()
			match clan:
				"nebula": x._laser_strike(v, dv, tpos, dir, true, false)
				"militia": x._gun_strike(v, dv, tpos, dir, true, false)
				"wildcard": x._card_strike(v, dv, tpos, dir, true, false)
				"underworld": x._skull_strike(v, dv, tpos, dir, true, false)
			for i in 16:
				await _shot("fx_%s_a%02d" % [clan, i], 0.08)
			await get_tree().create_timer(1.2).timeout
			v.queue_free()
			dv.queue_free()
		get_tree().quit()
		return
	if "--underworld-only" in OS.get_cmdline_user_args():   # (Underworld's grave summon, skull attack and back; Wildcard's deal-in)
		var deck4 := await Game.load_duel_deck()
		Game.duel_setup = deck4
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "crypt"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var u = _screen()
		if u._menu:
			u._menu.visible = false
		var ids: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		var uc: Dictionary = CardDB.get_card(ids[0]).duplicate()
		uc.clanTag = "underworld"
		var back = u._new_view(uc, "player", false)
		back.set_back(CardDB.back("underworld"), CardDB.back_style("underworld"))
		back.position = Vector2(1650, 700)
		back.scale = Vector2.ONE * 1.6
		var g = u._new_view(uc, "player", true)
		g.position = u.slot_pos("player", 1)
		g.z_index = 420   # (as in a real summon)
		u._grave_rise(g, u.slot_pos("player", 1), true)
		for i in 12:
			await _shot("u%02d_grave" % i, 0.12)
		var wc: Dictionary = CardDB.get_card(ids[1]).duplicate()
		wc.clanTag = "wildcard"
		var w = u._new_view(wc, "player", true)
		u._deal_in(w, u.slot_pos("player", 3), false)
		for i in 4:
			await _shot("u%02d_deal" % i, 0.1)
		await get_tree().create_timer(1.0).timeout
		var dv = u._new_view(CardDB.get_card(ids[2]).duplicate(), "opponent", true)
		dv.position = u.slot_pos("opponent", 2)
		dv.home = dv.position
		g.home = u.slot_pos("player", 1)
		var tpos: Vector2 = dv.home
		u._skull_strike(g, dv, tpos, (tpos - g.home).normalized(), true, false)
		for i in 20:
			await _shot("u%02d_skull" % i, 0.08)
		await _shot("u_back", 0.5)
		get_tree().quit()
		return
	if "--ko-only" in OS.get_cmdline_user_args():   # (each clan's KO, one after another: shots every 0.1 s)
		var deck7 := await Game.load_duel_deck()
		Game.duel_setup = deck7
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var ko = _screen()
		if ko._menu:
			ko._menu.visible = false
		var kids: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		var styles := {"nebula": "stardust", "militia": "blast", "wildcard": "fold", "underworld": "rift", "arsonists": "ash"}
		var slot := 1
		for clan in styles:
			var kc: Dictionary = CardDB.get_card(kids[slot]).duplicate()
			kc.clanTag = clan
			var kv = ko._new_view(kc, "opponent", true)
			kv.position = ko.slot_pos("opponent", slot)
			kv.z_index = 440
			ko.KoFx.play(ko, styles[clan], kv, Color(0.7, 0.35, 1.0))
			for i in 9:
				await _shot("k_%s_%02d" % [clan, i], 0.1)
			await get_tree().create_timer(0.6).timeout
			slot += 1
		get_tree().quit()
		return
	for arg in OS.get_cmdline_user_args():   # (--replay=<file>: play a replay, shots as Morale changes)
		if not str(arg).begins_with("--replay="):
			continue
		var data = JSON.parse_string(FileAccess.get_file_as_string(str(arg).trim_prefix("--replay=")))
		Game.duel_setup = {"online": true, "start": data.start, "replay": data}
		Game.go("duel")
		await get_tree().create_timer(3.0).timeout
		var rp = _screen()
		rp._base_speed = 4.0
		Engine.time_scale = 4.0
		var seen := {}
		var shots := 0
		var t0 := Time.get_ticks_msec()
		while shots < 9 and Time.get_ticks_msec() - t0 < 120000:
			await get_tree().process_frame
			for side in rp._panels:
				var txt: String = rp._panels[side].morale.text
				if seen.get(side, txt) != txt and shots < 9:
					Engine.time_scale = 1.0
					for k in 3:
						await _shot("rp_%02d_%s" % [shots, side], 0.15)
						shots += 1
					Engine.time_scale = 4.0
				seen[side] = rp._panels[side].morale.text
		get_tree().quit()
		return
	if "--chat" in OS.get_cmdline_user_args():   # (the friends chat: tab, missed-messages pop-up, list, a chat, a message mid-duel)
		Game.go("main_menu")
		await get_tree().create_timer(4.0).timeout
		await _shot("ch_menu", 0.2)
		Net.chat.open_list()
		await _shot("ch_list", 1.2)
		var fr: Array = (await Api.request("GET", "/api/social/friends")).data
		Net.chat.open_with(str(fr[0].friend_id), str(fr[0].friend_username), fr[0].get("friend_avatar"))
		await _shot("ch_chat", 1.2)
		Net.chat.close()
		var deck8 := await Game.load_duel_deck()
		Game.duel_setup = deck8
		Game.duel_setup.first = "player"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		if _screen()._menu:
			_screen()._menu.visible = false
		Net.event.emit("chat:message", {"fromPlayerId": str(fr[1].friend_id), "fromUsername": str(fr[1].friend_username), "fromAvatar": null, "body": "Nice play! Want to team up for Turf Defense after?"})
		await _shot("ch_duel_toast", 0.8)
		get_tree().quit()
		return
	if "--emotes-back" in OS.get_cmdline_user_args():   # (the empty card panel's back, the emote menu and bubbles, the Molotov flame)
		var deck7 := await Game.load_duel_deck()
		Game.duel_setup = deck7
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "caldera"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var eb = _screen()
		if eb._menu:
			eb._menu.visible = false
		await _shot("eb_panel", 0.3)
		eb._toggle_emote_menu()
		await _shot("eb_menu", 0.4)
		eb._toggle_emote_menu()
		eb._show_emote("player", "wp")
		eb._show_emote("opponent", "gotcha")
		await _shot("eb_bubbles", 0.8)
		var rc7: Dictionary = CardDB.get_card(CardDB.all().keys()[0]).duplicate()
		var mb = eb._new_view(rc7, "player", false)
		mb.set_back(CardDB.back("arsonists"), CardDB.back_style("arsonists"))
		mb.position = Vector2(960, 540)
		mb.scale = Vector2.ONE * 3.2
		mb.z_index = 900
		for i in 6:
			await _shot("eb_flame%d" % i, 0.12)
		get_tree().quit()
		return
	if "--arsonists-only" in OS.get_cmdline_user_args():   # (Arsonists' firewall summon, Molotov attack (big), ash KO and back)
		var deck6 := await Game.load_duel_deck()
		Game.duel_setup = deck6
		Game.duel_setup.first = "player"
		Game.duel_setup.arena = "alley"
		Game.go("duel")
		await get_tree().create_timer(3.5).timeout
		var ars = _screen()
		if ars._menu:
			ars._menu.visible = false
		var rids: Array = CardDB.all().keys().filter(func(i): return CardDB.get_card(i).get("cardType") == "gang_member")
		var rc: Dictionary = CardDB.get_card(rids[0]).duplicate()
		rc.clanTag = "arsonists"
		var rback = ars._new_view(rc, "player", false)
		rback.set_back(CardDB.back("arsonists"), CardDB.back_style("arsonists"))
		rback.position = Vector2(1650, 700)
		rback.scale = Vector2.ONE * 1.6
		var at: Vector2 = ars.slot_pos("player", 1)
		var f = ars._new_view(rc, "player", true)
		f.position = at
		f.z_index = 420   # (as in a real summon)
		ars._firewall_in(f, at, true)
		for i in 14:
			await _shot("r%02d_firewall" % i, 0.1)
		await get_tree().create_timer(1.0).timeout
		f.home = at
		var rd = ars._new_view(CardDB.get_card(rids[2]).duplicate(), "opponent", true)
		rd.position = ars.slot_pos("opponent", 2)
		rd.home = rd.position
		var rt: Vector2 = rd.home
		ars._molotov_strike(f, rd, rt, (rt - f.home).normalized(), true, false)
		for i in 22:
			await _shot("r%02d_molotov" % i, 0.08)
		await get_tree().create_timer(1.2).timeout
		var kc: Dictionary = CardDB.get_card(rids[1]).duplicate()
		kc.clanTag = "arsonists"
		var kv = ars._new_view(kc, "opponent", true)
		kv.position = ars.slot_pos("opponent", 3)
		kv.z_index = 440
		ars.KoFx.play(ars, "ash", kv, Color("ff6a2a"))
		for i in 14:
			await _shot("r%02d_ash" % i, 0.1)
		await _shot("r_back", 0.6)
		get_tree().quit()
		return
	if "--deck-only" in OS.get_cmdline_user_args():   # (the deck editor's Hideout list, a Striver's zoom, the active deck while matchmaking)
		Game.go("deck_builder")
		await get_tree().create_timer(2.0).timeout
		var db = _screen()
		db._deck.clear()
		db._hideout.clear()
		db._auto_fill()
		db._hideout = db._hideout.slice(0, 5)   # (some levels left out: "+ ... not in the Hideout")
		db._render_all()
		await get_tree().process_frame
		db._list.get_parent().scroll_vertical = 100000   # (down to the Hideout)
		await _shot("k1_deck", 1.0)
		db._list.get_parent().scroll_vertical = 0
		db._fill_hideout(false)
		for o in db.get_children():   # (as if picked from the list)
			if o is OptionButton:
				o.select(o.item_count - 1)
		Game.settings.deck_sort = "suits"
		db._refilter()
		await _shot("k1b_suits", 1.2)
		db.TryHand.open(db, db._deck)
		await _shot("k1c_hand", 1.2)
		var hand_: Control = UI.dialog_open(db)
		for i in 5:
			for b in hand_.find_children("*", "Button", true, false):
				if b.text == "NEXT TURN":
					b.pressed.emit()
			await get_tree().create_timer(0.1).timeout
		await _shot("k1d_hand_late", 1.0)
		UI.pop_close(hand_)
		Game.settings.deck_sort = "rarity"
		db._refilter()
		await _pasted_code(db)
		for item in db._inventory:
			if str(item.get("card_type", "")) == "gang_member" and CardDB.striver_line(str(item.get("art_url", ""))).size() > 1 and int(item.get("level", 1)) == 1:
				UI.card_zoom(db, item)
				break
		await _shot("k2_zoom", 1.0)
		Game.go("matchmaking")
		await _shot("k3_matchmaking", 3.0)
		get_tree().quit()
		return
	if "--second-only" in OS.get_cmdline_user_args():   # (going second: your Authority on your first turn)
		var deck3 := await Game.load_duel_deck()
		Game.duel_setup = deck3
		Game.duel_setup.first = "opponent"
		Game.go("duel")
		for i in 12:
			await get_tree().create_timer(1.5).timeout
			var d3 = _screen()
			if d3 and d3.duel and not d3.duel.pending.is_empty() and d3.duel.pending.side == "player":
				d3._act("player", {"kind": "choose", "option": "keep"})
			await _shot("s%02d" % i, 0.1)
			if d3 and d3.duel:
				print("TURN ", d3.duel.turn, " active ", d3.duel.active, " auth ", d3.duel.sides.player.authority, "/", d3.duel.sides.player.authority_max, " hud ", d3._panels.player.auth.text)
		get_tree().quit()
		return
	if "--discard-only" in OS.get_cmdline_user_args():   # (the CPU discards 2 cards to an effect of yours: a shot every 0.4 s)
		var deck2 := await Game.load_duel_deck()
		Game.duel_setup = deck2
		Game.duel_setup.first = "player"
		Game.go("duel")
		await get_tree().create_timer(4.0).timeout
		var d2 = _screen()
		if d2._menu:
			d2._menu.visible = false
		while not d2.duel.pending.is_empty() and d2.duel.pending.side == "player":   # (keep the opening hand)
			d2._act("player", {"kind": "choose", "option": "keep"})
			await get_tree().create_timer(1.5).timeout
		await get_tree().create_timer(2.5).timeout
		await _shot("d00_before", 0.2)
		d2.duel._do_fx("player", -1, {"name": "Test", "uid": -77}, {"do": "discard", "amount": 2})
		d2.duel._flush_asks()
		d2._queue.append_array(d2.duel.take_events())
		d2._pump()
		for i in 14:
			await _shot("d%02d" % (i + 1), 0.4)
		get_tree().quit()
		return
	if "--arena-only" in OS.get_cmdline_user_args():   # (the arena roulette on Scissors Paper Rock: spinning, then landed)
		Game.duel_setup = {"mode": "cpu", "difficulty": "normal"}
		Game.go("rps")
		await _shot("a1_spinning", 1.2)
		await _shot("a2_landed", 3.6)
		get_tree().quit()
		return
	if "--broken" in OS.get_cmdline_user_args():   # (every menu screen when what it asks for fails: the mock server with MOCK_BROKEN=1)
		Game.settings.tutorial_offered = true
		Game.settings.last_seen_version = str(ProjectSettings.get_setting("application/config/version", ""))
		for s in Game.SCREENS:
			if s in ["boot", "login", "duel", "rps", "matchmaking", "post_match"]:
				continue
			Game.go(s)
			await _shot("b_" + s, 5.0)
			if UI.dialog_open(_screen()) == null and not s in ["main_menu", "fight_mode", "contraband", "ffa_lobby", "nearby", "profile"]:
				print("SAYS NOTHING ", s)
			for l in _screen().find_children("*", "Label", true, false):
				if l.is_visible_in_tree() and ("LOADING" in l.text.to_upper() or l.text.strip_edges() == "…"):
					print("WAITING ", s, ": ", l.text)
		get_tree().quit()
		return
	if "--logins" in OS.get_cmdline_user_args():   # (no server as the game starts, playing offline meanwhile, and a login that has run out)
		var there: String = Game.settings.server_url
		Game.settings.server_url = "http://127.0.0.1:9"
		Game.settings.tutorial_offered = true
		Game.settings.last_seen_version = str(ProjectSettings.get_setting("application/config/version", ""))
		Api.token = "mock-token:test@example.com"
		Game.go("boot")
		await _until(func(): return UI.dialog_open(_screen()) != null)
		await _shot("l1_no_server", 0.8)
		Game.play_offline()
		Game.go("main_menu")
		await _shot("l2_offline_menu", 3.0)
		var set_ := SettingsPanel.open(_screen())
		await _shot("l3_offline_settings", 0.8)
		set_.queue_free()
		Game.settings.server_url = there
		Game.go_online()
		await _until(func(): return _screen().scene_file_path.ends_with("main_menu.tscn") and not Game.offline)
		await _shot("l4_online_again", 3.0)
		Game.settings.server_url = "http://127.0.0.1:9"
		Game.go("main_menu")
		await _shot("l5_menu_no_server", 2.2)
		await _shot("l5b_menu_no_server", 5.0)
		Api.token = "x"
		Game.login_ended()
		await _shot("l6_run_out", 2.0)
		get_tree().quit()
		return
	if "--offline-only" in OS.get_cmdline_user_args():   # (no server: a CPU match with a deck picked from those on this device)
		Game.play_offline()
		Game.go("fight_mode")
		await _shot("o1_modes", 1.2)
		var fight = _screen()
		fight._start("cpu")
		await _shot("o2_level", 0.6)
		for b in fight.find_children("*", "Button", true, false):
			if b.text == "NORMAL":
				b.pressed.emit()
		await _shot("o3_decks", 0.8)
		var picks := fight.find_children("*", "GridContainer", true, false)
		(picks[picks.size() - 1].get_child(1) as Button).pressed.emit()
		await _shot("o4_throw", 1.5)
		print("offline: %d cards for you, %d for the CPU" % [Game.duel_setup.deck.size(), Game.duel_setup.rival.deck.size()])
		_screen()._launch("player")
		await _shot("o5_match", 9.0)
		get_tree().quit()
		return
	if "--throw-only" in OS.get_cmdline_user_args():   # (Scissors Paper Rock: the gloves, a throw, the fist opening, who won)
		Game.duel_setup = {"mode": "cpu", "difficulty": "normal"}
		Game.go("rps")
		await _shot("t1_choose", 1.6)
		_screen()._throw("paper")
		await _shot("t2_fist", 0.35)
		await _shot("t3_open", 0.55)
		await _shot("t4_won", 1.1)
		get_tree().quit()
		return
	if "--evolve-only" in OS.get_cmdline_user_args():   # (a Striver evolving, a shot every 0.25 s)
		var deck := await Game.load_duel_deck()
		Game.duel_setup = deck
		Game.duel_setup.first = "player"
		Game.go("duel")
		await get_tree().create_timer(4.0).timeout
		var ds = _screen()
		if ds._menu:
			ds._menu.visible = false   # (the opening-hand prompt: out of the way of the shots)
		for id in CardDB.all():
			var lv1: Dictionary = CardDB.get_card(id)
			if CardDB.striver_stage(lv1).x == 1 and CardDB.next_form(id) != "":
				var lv2: Dictionary = CardDB.get_card(CardDB.next_form(id)).duplicate()
				lv2.position = "atk"
				ds._ev_promote({"side": "player", "slot": 4, "card": lv2, "from": lv1})
				break
		for i in 22:
			await _shot("e%02d" % i, 0.25)
		get_tree().quit()
		return
	if "--craft-only" in OS.get_cmdline_user_args():   # (the card zoom and craft reveal, a shot every 0.3 s)
		await _craft_shots()
		get_tree().quit()
		return
	if "--crewbattle" in OS.get_cmdline_user_args():   # (the week's crew battle: in no crew, the battle, asking, paid, and after an attack)
		Game.go("crew_battle")
		await _shot("10_battle_none", 2.4)
		await Api.request("POST", "/api/crews/crew-0/join")
		Game.go("crew")
		await _shot("10_battle_crew", 3.4)
		Game.go("crew_battle")
		await _shot("10_battle", 3.4)
		var them: Array = _screen()._data.battle.them.members
		_screen()._ask(them[1], _screen()._data.battle, null)
		await _shot("10_battle_ask", 1.0)
		UI.dialog_open(_screen()).queue_free()
		_screen()._claim()
		await _shot("10_battle_paid", 1.6)
		_screen()._tab = "fights"
		_screen()._build(true)
		await _shot("10_battle_fights", 1.2)
		var both: Dictionary = _screen()._data.battle
		for won in [3, 0]:
			Game.match_result = {"result": "win" if won else "loss", "online": true, "mode": "cpu_crew", "turns": 9, "player_morale": 4200 if won else 0, "opponent_morale": 0 if won else 2600,
				"cards_played": 11, "crew_battle": {"kind": "raid", "stars": won, "target": "Mister Midnight", "us": both.us, "them": both.them, "left": 1 if won else 0},
				"turf": {"points": 3, "clan": "NEBULA", "name": "The Docks"}, "rewards": {"xp": 60, "karat": 25}}
			Game.go("post_match")
			await _shot("10_battle_after_%d" % won, 5.5)
		get_tree().quit()
		return
	if "--crews" in OS.get_cmdline_user_args():   # (crews: none yet, then the boss of one, and where else they show)
		Game.go("crew")
		await _shot("09_crew_none", 2.4)
		await Api.request("POST", "/api/crews/crew-0/join")
		Game.go("social")
		await _shot("09_crew_social", 2.2)
		Game.go("crew")
		await _shot("09_crew_yours", 3.2)
		_screen()._tab = "crews"
		_screen()._build()
		await _shot("09_crew_all", 1.8)
		_screen()._edit(_screen()._data.crew)
		await _shot("09_crew_badge", 1.0)
		Game.go("territory")
		await _shot("09_crew_turf", 12.0)
		_screen()._open(_screen()._data.districts[0])
		await _shot("09_crew_district", 2.0)
		get_tree().quit()
		return
	if "--ffa-only" in OS.get_cmdline_user_args():   # (just the free-for-all screens)
		await _ffa_shots()
		get_tree().quit()
		return
	for s in ["main_menu", "fight_mode", "card_library", "deck_builder", "shop", "contraband", "profile", "social", "mailbox", "clan_select", "achievements"]:
		Game.go(s)
		await _shot("02_" + s, 2.2)
	# The profile's clan mastery and deck records
	Game.go("profile")
	await get_tree().create_timer(2.0).timeout
	_screen()._tab("mastery")
	await _shot("02_profile_mastery", 1.2)
	_screen()._tab("decks")
	await _shot("02_profile_decks", 1.0)
	Net.show_achievements([{"heading": "WEEKLY CHALLENGE", "name": "War Chest", "reward": {"karat": 300, "free_packs": 1}}])
	await _shot("02_challenge_banner", 1.0)
	# A friend comes online: the pop-up in the bottom-right corner
	Net._friend_online({"username": "AlleyCat", "avatar": null, "level": 9})
	await _shot("02_friend_online", 1.0)
	# A friend's profile (from the friends list)
	Game.view_player_id = "00000000-0000-0000-0000-000000000001"
	Game.go("profile")
	await _shot("02_friend_profile", 2.2)
	Game.go("leaderboard")
	await get_tree().create_timer(1.0).timeout
	await _until(func() -> bool: return not _screen().find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text.begins_with("LOADING")))
	await _shot("02_leaderboard", 1.8)
	# The daily reward on the main menu (day 3: two days ticked off, today glowing)
	Game.go("main_menu")
	await get_tree().create_timer(1.6).timeout
	_screen()._daily_popup({"day": 3, "claimed": false, "streak": 2, "rewards": [{"karat": 100}, {"dust": 50}, {"karat": 150},
		{"dust": 100}, {"karat": 200}, {"dust": 150}, {"karat": 300, "free_packs": 1}]})
	await _shot("02_daily", 1.2)
	# Crafting: pick a card in the library, then an achievement unlocking
	Game.go("card_library")
	await get_tree().create_timer(2.0).timeout
	var lib = _screen()
	await _until(func() -> bool: return not lib._tiles.is_empty())
	var first: Dictionary = lib._tiles.values()[0].card
	lib._select(first)
	await _shot("02_card_library_craft", 0.8)
	Net.show_achievements([{"name": "Untouchable", "reward": {"dust": 300, "title": "Untouchable"}}])
	await _shot("02_achievement_banner", 1.0)
	# The zoomed card: a Striver (its whole line) with keywords (and what they mean)
	for id in CardDB.all():
		var sc: Dictionary = CardDB.get_card(id)
		if CardDB.striver_stage(sc).x == 2:
			UI.card_zoom(lib, sc)
			break
	await _shot("02_card_zoom", 0.9)
	# Crafting a Legendary: the reveal
	for t in lib._tiles.values():
		if int(t.card.get("rarity", 1)) >= 5:
			lib._reveal(t.card, t)
			break
	await _shot("02_craft_reveal", 1.1)
	await get_tree().create_timer(1.6).timeout
	# Pack opening
	Game.go("shop")
	await get_tree().create_timer(1.2).timeout
	var clan: Dictionary = CardDB.clans()[0]   # (the shop lists the server's packs: the first clan's)
	_screen()._buy({"id": clan.id, "label": clan.name, "image": "%s_booster.png" % clan.id, "color": clan.color}, "karat")
	await _shot("03_pack_ready", 1.8)
	var opening = _screen()._opening
	opening.tear_now()
	await _shot("03_pack_cards", 3.4)
	for k in opening._cards:   # the Epic first, at full length
		if k.rarity >= 4:
			opening._enqueue(k)
	await _shot("03_pack_epic", 3.3)
	opening.reveal_all()
	await _shot("03_pack_done", 4.5)
	# Settings and a dialog
	Game.go("main_menu")
	await get_tree().create_timer(1.5).timeout
	SettingsPanel.open(_screen())
	await _shot("04_settings", 0.6)
	var panel: SettingsPanel = _screen().get_children().filter(func(c): return c is SettingsPanel)[0]
	panel._show("gameplay")
	await _shot("04_settings_gameplay", 0.4)
	panel.close()
	var htp: Control = load("res://scripts/ui/how_to_play.gd").open(_screen())
	await _shot("04_how_to_play", 0.8)
	htp._show("BRAWLS")
	await _shot("04_how_to_play_brawls", 0.8)
	htp._show("CHARACTERS")
	await _shot("04_how_to_play_chars", 0.8)
	htp.queue_free()
	_screen()._show_patch_notes("0.6.0", str(ProjectSettings.get_setting("application/config/version", "")))
	await _shot("04_patch_notes", 1.4)
	# Deck builder tools: empty the deck, auto-fill it, filter by a keyword
	Game.go("deck_builder")
	await get_tree().create_timer(2.0).timeout
	_screen()._deck.clear()
	_screen()._auto_fill()
	var code: String = _screen()._deck_code()
	print("deck code ", code.left(40), "… (", code.length(), " chars)")
	_screen()._deck.clear()
	_screen()._load_code(code)
	print("deck from code: ", _screen()._deck.size(), " cards")
	_screen()._kind = "striver"
	_screen()._render_collection()
	await _shot("04_deck_tools", 1.0)
	# Fight → deck loads → RPS
	Game.go("fight_mode")
	await get_tree().create_timer(1.0).timeout
	_screen()._start("casual")
	await _shot("05_rps", 2.5)
	# Post-match for a match session, so the server's rewards come back
	var session := await Api.request("POST", "/api/match/start", {"ranked": false})
	Game.match_result = {"result": "win", "player_morale": 3400, "opponent_morale": 0, "turns": 14,
		"cards_played": 9, "match_id": session.data.matchId,
		"mvp": {"card": CardDB.get_card("card_nebu_025"), "owner": "player", "damage": 2300, "kos": 2},
		"mastery": {"clan": "nebula", "name": "Nebula", "color": "#9b7bff", "xp": 1250, "gained": 100,
			"levels": [0, 300, 700, 1200, 1800, 2500, 3300, 4200, 5200, 6300]}}
	Game.go("post_match")
	await _shot("06_post_match_early", 1.6)
	await _shot("06_post_match", 2.6)
	_screen()._rank_up("underboss")
	await _shot("06_rank_up", 4.2)
	# After a match against a player: the rematch offer
	Game.match_result = {"result": "loss", "player_morale": 0, "opponent_morale": 2100, "turns": 11,
		"online": true, "mode": "casual", "reason": "afk", "rewards": {"xpEarned": 20, "karatEarned": 10},
		"mvp": {"card": CardDB.get_card("card_mili_037"), "owner": "opponent", "damage": 2300},
		"mastery": {"clan": "militia", "name": "Militia", "color": "#9bd84a", "xp": 340, "gained": 40,
			"levels": [0, 300, 700, 1200, 1800, 2500, 3300, 4200, 5200, 6300]}}
	Game.go("post_match")
	await get_tree().create_timer(1.0).timeout
	Net.rematch_inbox.append(["mp:rematch_offer", {"fromUsername": "Rival"}])
	await _shot("06_post_match_rematch", 1.0)
	_screen()._rematch_done = true   # don't tell the (absent) server we left
	# Duel with the player's saved deck
	var deck := await Game.load_duel_deck()
	Game.duel_setup = deck
	Game.duel_setup.first = "player"
	Game.duel_setup.rooftop = true   # (the rooftop arena first, then the back alley for the rest)
	Game.go("duel")
	await _shot("07_duel_rooftop", 4.0)
	Game.duel_setup = await Game.load_duel_deck()
	Game.duel_setup.first = "player"
	Game.duel_setup.rooftop = false
	Game.go("duel")
	await _shot("07_duel", 4.0)
	# Luck: a die rolled for a 4+ effect, then a coin flip; then a Legendary's entrance
	var duel_screen = _screen()
	duel_screen._ev_luck({"side": "player", "slot": -1, "kind": "die", "value": 5, "need": 4, "won": true})
	await _shot("07_luck_die", 0.75)
	await get_tree().create_timer(0.6).timeout
	duel_screen._ev_luck({"side": "player", "slot": -1, "kind": "coin", "value": 0, "need": 1, "won": false})
	await _shot("07_luck_coin", 0.75)
	await get_tree().create_timer(0.6).timeout
	duel_screen._ev_luck({"side": "player", "slot": -1, "kind": "coin", "value": 1, "need": 1, "won": true, "double": true})
	await _shot("07_luck_double", 0.75)
	await get_tree().create_timer(0.6).timeout
	duel_screen._ev_luck({"side": "player", "slot": -1, "kind": "die", "value": 5, "need": 4, "won": true, "again": true})
	await _shot("07_luck_loaded", 0.75)
	await get_tree().create_timer(0.6).timeout
	var legend = duel_screen._new_view(CardDB.get_card("card_mili_040"), "player", true)
	legend.position = Vector2(1080, 900)
	duel_screen._legendary_entrance(legend, legend.card)
	await _shot("07_legendary", 1.6)
	await get_tree().create_timer(1.5).timeout
	legend.queue_free()
	# A Striver evolving (LV1 into LV2, in an empty lane), shot at each stage of it
	for id in CardDB.all():
		var lv1: Dictionary = CardDB.get_card(id)
		if CardDB.striver_stage(lv1).x == 1 and CardDB.next_form(id) != "":
			var lv2: Dictionary = CardDB.get_card(CardDB.next_form(id)).duplicate()
			lv2.position = "atk"
			duel_screen._ev_promote({"side": "player", "slot": 4, "card": lv2, "from": lv1})
			break
	for at in [["charge", 0.8], ["cocoon", 1.0], ["burst", 1.25], ["reveal", 1.0]]:
		await _shot("07_evolve_" + at[0], at[1])
	await get_tree().create_timer(2.0).timeout
	# Let the CPU play both sides for a while, then open the battle log
	_screen().ai_sides = ["player", "opponent"]
	_screen()._after_events()
	await get_tree().create_timer(14.0).timeout
	_screen()._toggle_log()
	await _shot("07_duel_log", 0.5)
	await _ffa_shots()
	get_tree().quit()


## Free-for-all: the lobby, ready, then a match against CPUs (start the mock server with
## FFA_LOBBY_SECS=5 FFA_TURN_SECS=4 FFA_AWAY_SECS=2 (CPUs fill the table): a full table, and this player,
## who doesn't play, is put out after a while, so the end and the results show too)
func _evolve_shots(id: String) -> void:
	var d := _screen()
	for c in d.overlay.get_children():   # (the opening hand's question: out of the way)
		c.visible = false
	for side in d.field.keys():
		var line := CardDB.striver_line(id)
		var v: CardView = d._new_view(CardDB.get_card(line[0]).duplicate(true), side, true)
		v.position = d.slot_pos(side, 1)
		v.home = v.position
		v.scale = Vector2.ONE * v.board_scale
		d.field[side][1] = v
		var c := CardDB.get_card(line[1]).duplicate(true)
		c.merge({"position": "atk", "id": line[1]}, true)
		d._ev_promote({"side": side, "slot": 1, "card": c, "from": CardDB.get_card(line[0]).duplicate(true)})
		for i in 6:
			await _shot("evolve_%s_%d" % [side, i], 0.36)
		await get_tree().create_timer(1.6).timeout


func _ffa_shots() -> void:
	Engine.time_scale = 1.0
	Game.go("ffa_lobby")
	await _shot("08_ffa_lobby", 2.5)
	_screen()._toggle_ready()
	await _shot("08_ffa_lobby_ready", 1.0)
	var waited := 0.0
	while _screen().name != "Duel" and waited < 60.0:
		await get_tree().create_timer(0.5).timeout
		waited += 0.5
	if _screen().name == "Duel":
		await _shot("08_ffa_duel", 5.0)
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--evolve="):   # (--ffa-only --evolve=card_...: only a Striver going up a level here, on each board, and no more)
				await _evolve_shots(a.trim_prefix("--evolve="))
				return
		await _shot("08_ffa_duel_later", 12.0)
		await _shot("08_ffa_duel_out", 14.0)
		waited = 0.0
		while _screen().name == "Duel" and waited < 240.0:
			await get_tree().create_timer(1.0).timeout
			waited += 1.0
			if int(waited) % 40 == 0:
				await _shot("08_ffa_duel_%d" % int(waited), 0.0)
		await _shot("08_ffa_results", 3.0)
