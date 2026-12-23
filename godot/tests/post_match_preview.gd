extends Node
## Opens the post-match screen with made-up results, to look at (or record) the Victory and
## Defeat reveals without playing a match. Offline, so nothing reaches the server.
## Run:  godot --path godot res://tests/post_match_preview.tscn -- [win|loss|levelup|ranked]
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
	Game.go("post_match")
