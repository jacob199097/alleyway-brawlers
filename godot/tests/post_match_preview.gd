extends Node
## Opens the post-match screen with made-up results, to look at (or record) the Victory and
## Defeat reveals without playing a match. Offline, so nothing reaches the server.
## Run:  godot --path godot res://tests/post_match_preview.tscn -- [win|loss|levelup|ranked|crew]
## (crew: a win for your crew on the turf map; with a second argument, pictures into that folder)
## (forge [card id] [tier] [folder]: a card reaching a veteran rank, its new metal hammered on)
## (levelup: a win that reaches level 5, with its free pack and new profile picture; ranked: game 1 of
## a Ranked best of 3 won, with the series score and its rematch)


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var won := args.is_empty() or args[0] != "loss"
	Game.offline = true
	var mvp_card: Dictionary = CardDB.get_card("card_nebu_009")
	Game.match_result = {
		"result": "win" if won else "loss", "player_morale": 2400 if won else 0, "opponent_morale": 0 if won else 1800,
		"turns": 9, "cards_played": 14, "match_id": "", "snapshot": null, "tutorial": false, "reason": "morale",
		"hype": {"letter": "S", "name": "ALLEY LEGEND", "color": Color("ff3d81")},
		"mvp": {"card": mvp_card, "damage": 4200, "owner": "player"} if not mvp_card.is_empty() else {},
	}
	if args.size() > 0 and args[0] == "levelup":   # rewards as the server sends them with a CPU match
		Game.match_result.online = true
		Game.match_result.mode = "cpu"
		Game.match_result.rewards = {"outcome": "win", "xpEarned": 136, "karatEarned": 34, "newLevel": 5, "newXp": 1710,
			"leveledUp": true, "packsEarned": 1, "avatarsUnlocked": ["level:5"], "rankChanged": false}
	if args.size() > 0 and args[0] == "ranked":
		Game.match_result.online = true
		Game.match_result.mode = "ranked"
		Game.match_result.rewards = {"outcome": "win", "xpEarned": 160, "karatEarned": 40, "newLevel": 8, "newXp": 5200,
			"leveledUp": false, "rankChanged": false, "rankPointDelta": 25}
		Game.match_result.series = {"game": 1, "of": 3, "over": false, "you": 1, "them": 0, "rankPoints": 25}
	if args.size() > 0 and args[0] == "crew":
		Game.match_result.merge({"online": true, "mode": "cpu", "rewards": {"outcome": "win", "xpEarned": 90, "karatEarned": 30, "newLevel": 5, "newXp": 1710, "leveledUp": false, "rankChanged": false},
			"turf": {"district": "docks", "name": "The Docks", "clan": str(mvp_card.get("clan", "")), "points": 3,
				"crew": {"name": "Night Shift", "tag": "NS", "color": "#3f8cff", "shape": 0, "points": 3, "total": 101, "goals": [{"at": 40, "karat": 50}, {"at": 100, "karat": 100}, {"at": 200, "karat": 200}]}},
			"arena": "alley", "play": {"turn": 6, "worth": 3400, "damage": 2600, "kos": 1, "last": false,
				"hits": [{"card": mvp_card, "target": CardDB.get_card("card_mili_001"), "damage": 2600, "ko": true}]}}, true)
	if args.size() > 0 and args[0] == "forge":   # (forge [card id] [tier] [folder]: a card reaching a veteran rank)
		Game.match_result.veterans = [{"id": args[1] if args.size() > 1 else "card_arso_001", "tier": int(args[2]) if args.size() > 2 else 3}]
		Game.match_result.mvp = {}
	Game.go("post_match")
	if args.size() > 3 and args[0] == "forge":
		_forge_shots(args[3])
		return
	if args.size() > 1:   # (Play of the Match first, then the results)
		_shots(args[1])


func _forge_shots(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	reparent.call_deferred(get_tree().root)
	get_tree().set_deferred("current_scene", null)
	await get_tree().create_timer(4.0).timeout
	for i in 28:
		await get_tree().create_timer(0.2).timeout
		get_viewport().get_texture().get_image().save_jpg("%s/f_%02d.jpg" % [dir, i], 0.9)
	get_tree().quit()


func _shots(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	reparent.call_deferred(get_tree().root)   # (kept when the screen changes)
	get_tree().set_deferred("current_scene", null)
	for at in [["play", 5.2], ["results", 9.0]]:
		await get_tree().create_timer(at[1]).timeout
		get_viewport().get_texture().get_image().save_png("%s/pm_%s.png" % [dir, at[0]])
		print("shot ", at[0])
	get_tree().quit()
