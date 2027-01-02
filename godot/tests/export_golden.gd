extends SceneTree
## Records CPU-vs-CPU games on the Godot rules (decks, every action, every event) so the
## server's JavaScript rules can replay them and prove they match (shared/duel/engine.test.mjs).
## Run:  godot --headless --path godot --script res://tests/export_golden.gd -- <out.json> [games]
## Games 4, 10, 16, ... are 4-player free-for-alls and 5, 11, 17, ... 3-player ones (seats p1..p4).

const MAX_ACTIONS := 1500
const HypeCount := preload("res://scripts/duel/hype_count.gd")
# Odd-numbered games give every character one of these data effects (Card Forge building
# blocks) instead of its hand-written one, so both engines are checked on every block.
## The weekly challenges' rules (shared/challenges.js TWISTS)
const TWIST_RULES := [{"start_authority": 3}, {"start_morale": 3000}, {"opening_hand": 7}, {"pierce": true}]

const FX_SAMPLES := [
	# RESCUE: a friend attacked and still standing, or stood back up; what's done for it, by the attacker, for each this game
	[{"when": "ally_attacked", "do": "buff", "target": "attacker", "atk": -700}, {"when": "rescue", "do": "buff", "target": "rescued", "atk": 300, "until": "next_turn"}],
	[{"when": "ally_downed", "do": "stand", "target": "ally", "once": true}, {"when": "rescue", "do": "shock", "target": "attacker", "amount": 600}, {"when": "rescue", "do": "draw", "amount": 1, "times": 2}],
	[{"when": "passive", "do": "reckless", "amount": 400}, {"when": "self_downed", "do": "stand", "target": "self", "once": true}, {"when": "rescue", "do": "shield", "target": "rescued", "once": true}],
	[{"when": "turn_start", "do": "stand", "target": "allies"}, {"when": "passive", "do": "buff", "target": "self", "atk": 100, "per": "rescues", "per_max": 6}, {"when": "turn_end", "do": "heal", "amount": 100, "if": "rescued_ge", "n": 3}],
	# Only ones with a status / in DEF; REWIND, JAM, BARRICADE; chains that remove what they aim at
	[{"when": "attack", "do": "ko", "target": "enemy", "only": "statused"}, {"when": "deploy", "do": "poison", "target": "enemy", "amount": 100}],
	[{"when": "deploy", "do": "bounce", "target": "enemies", "only": "def"}, {"when": "turn_start", "do": "force_def", "target": "enemy"}],
	[{"when": "turn_start", "do": "rewind", "target": "enemies"}, {"when": "deploy", "do": "buff", "target": "allies", "atk": 400, "until": "forever"}],
	[{"when": "deploy", "do": "buff", "target": "allies", "atk": 500, "until": "forever"}, {"when": "attack", "do": "rewind", "target": "enemy"}],
	[{"when": "turn_start", "do": "buff", "target": "self", "atk": 200, "def": 200, "until": "forever"}, {"when": "defend", "do": "rewind", "target": "attacker"}],
	[{"when": "deploy", "do": "jam"}, {"when": "turn_end", "do": "barricade", "amount": 600}],
	[{"when": "foe_ko", "do": "ko", "target": "enemies", "once": true}, {"when": "attack", "do": "bounce", "target": "enemies"}],
	# Cleanse (allies at the start of the turn; itself when attacked)
	[{"when": "turn_start", "do": "cleanse", "target": "allies"}, {"when": "deploy", "do": "stasis", "target": "enemy"}],
	[{"when": "defend", "do": "cleanse", "target": "self"}, {"when": "deploy", "do": "poison", "target": "enemies", "amount": 200}],
	# Top of the deck, loot, exile, swapped ATK / DEF, lifesteal, bounties
	[{"when": "deploy", "do": "topdeck", "target": "enemy"}, {"when": "ko", "do": "loot", "amount": 1}],
	[{"when": "deploy", "do": "loot", "amount": 2, "discard_n": 1}, {"when": "turn_end", "do": "loot", "amount": 1, "discard_n": 0}],
	[{"when": "deploy", "do": "exile", "target": "enemy", "if": "foe_downed"}, {"when": "passive", "do": "lifesteal"}],
	[{"when": "attack", "do": "swap", "target": "enemies", "until": "turn"}],
	[{"when": "deploy", "do": "bounty", "target": "enemies", "amount": 1}, {"when": "passive", "do": "lifesteal"}],
	[{"when": "turn_start", "do": "swap", "target": "self", "until": "turn", "luck": "coin"}],
	# Luck: a coin flip (and what happens on tails), a die per pip, a die needing 4+
	[{"when": "deploy", "do": "down", "target": "enemy", "luck": "coin"}, {"when": "deploy", "do": "draw", "amount": 1, "if_luck": "lost"}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 150, "per": "roll"}],
	[{"when": "turn_start", "do": "damage", "amount": 400, "luck": "die", "luck_on": 4}],
	[{"when": "defend", "do": "buff", "target": "self", "def": 600, "luck": "coin"}],
	[{"when": "ko", "do": "heal", "amount": 100, "luck": "die", "per": "roll"}],
	# Destroying face-up Continuous / Equip cards (shatter), and face-down ones (break_ambush)
	[{"when": "deploy", "do": "shatter", "amount": 2}, {"when": "ko", "do": "break_ambush", "amount": 1}],
	[{"when": "deploy", "do": "wreck", "amount": 1}],
	# CHARM (take control for the turn), UNDEAD (rises once), PROMOTE one of your Strivers, a Heavy's
	# tribute damage, "that character" (the one just deployed)
	[{"when": "deploy", "do": "charm", "target": "enemy"}],
	[{"when": "passive", "do": "undead"}, {"when": "attack", "do": "buff", "target": "self", "atk": 200}],
	[{"when": "activate", "do": "promote_ally", "target": "ally"}],
	[{"when": "deploy", "do": "tribute_damage"}, {"when": "passive", "do": "undead"}],
	[{"when": "foe_deployed", "do": "swap", "target": "deployed", "until": "turn"}],
	[{"when": "ally_deployed", "do": "charm", "target": "enemy", "once": true}],
	# Underworld: give UNDEAD, raise from the enemy's Gutter, exile Gutter cards (effect and Activate cost),
	# the enemy's Gutter as a condition / "for each"
	[{"when": "deploy", "do": "give_undead", "target": "ally"}],
	[{"when": "passive", "do": "no_battle_damage"}],
	# Tribute (absorb), "when it attacks a leader", SILENCE for good
	[{"when": "ally_deployed", "do": "absorb", "target": "deployed"}],
	[{"when": "activate", "do": "absorb", "target": "ally"}],
	[{"when": "attack_leader", "do": "buff", "target": "self", "atk": 600}, {"when": "attack_leader", "do": "draw", "amount": 1}],
	[{"when": "deploy", "do": "silence", "target": "enemy", "until": "forever"}],
	[{"when": "deploy", "do": "revive", "from": "foe"}],
	[{"when": "turn_end", "do": "exile_gutter", "amount": 2}],
	[{"when": "activate", "do": "damage", "amount": 400, "cost": "exile_gutter", "cost_n": 2}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 100, "per": "foe_gutter"}],
	[{"when": "turn_start", "do": "drain", "amount": 300, "if": "foe_gutter_ge", "n": 3}],
	[{"when": "passive", "do": "buff", "target": "self", "atk": 400, "def": 250, "per": "gutter", "per_kind": "gang_member"}, {"when": "attack", "do": "damage", "amount": 100, "per": "foe_gutter", "per_kind": "hustle"}],
	[{"when": "deploy", "do": "mill_self", "amount": 2}, {"when": "turn_end", "do": "entomb", "kind": "gang_member", "choose": true}],
	[{"when": "activate", "do": "entomb", "amount": 2, "cost": "authority", "cost_n": 1}, {"when": "ko", "do": "mill_self", "amount": 1, "per": "allies"}],
	[{"when": "ko", "do": "revive", "position": "def"}, {"when": "turn_end", "do": "call", "position": "def", "max_auth": 4}],
	[{"when": "ko", "do": "damage", "amount": 400, "to": "self", "luck": "coin"}, {"when": "deploy", "do": "damage", "amount": 200, "to": "self"}],
	[{"when": "ally_attacked", "do": "shield", "target": "attacked", "once": true}, {"when": "ally_attacked", "do": "buff", "target": "attacked", "def": 400, "until": "turn"}],
	# Set stats: ATK / DEF become a number (this turn, or for good)
	[{"when": "deploy", "do": "set_stats", "target": "enemy", "atk": 100, "def": 100, "until": "turn"}],
	[{"when": "defend", "do": "set_stats", "target": "attacker", "atk": 100, "until": "forever"}],
	# Wildcard: DOUBLE OR NOTHING, and LOADED DICE (a lost flip or roll tried again, once a turn)
	[{"when": "deploy", "do": "damage", "amount": 300, "luck": "double"}, {"when": "deploy", "do": "draw", "amount": 1, "if_luck": "lost"}],
	[{"when": "passive", "do": "loaded"}, {"when": "turn_start", "do": "buff", "target": "self", "atk": 300, "until": "turn", "luck": "die", "luck_on": 5}],
	[{"when": "deploy", "do": "buff", "target": "ally", "atk": 500}],
	[{"when": "deploy", "do": "down", "target": "enemy"}],
	[{"when": "deploy", "do": "buff", "target": "enemies", "atk": -300, "until": "next_turn"}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 400}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 600, "if": "vs_def"}],
	[{"when": "ko", "do": "draw", "amount": 1}],
	[{"when": "down", "do": "discard", "amount": 1}],
	[{"when": "ko", "do": "attack_again", "if": "vs_downed"}],
	[{"when": "turn_start", "do": "heal", "amount": 300}],
	[{"when": "deploy", "do": "damage", "amount": 200}],
	[{"when": "passive", "do": "buff", "target": "self", "atk": 300, "if": "allies", "n": 1}],
	[{"when": "passive", "do": "buff", "target": "allies", "def": 200, "clan": "nebula"}],
	[{"when": "passive", "do": "buff", "target": "self", "atk": 400, "if": "adjacent"}],
	[{"when": "passive", "do": "pierce"}, {"when": "passive", "do": "double_attack"}],
	[{"when": "passive", "do": "guard"}, {"when": "passive", "do": "no_down"}],
	[{"when": "passive", "do": "untargetable"}, {"when": "passive", "do": "immune"}],
	[{"when": "passive", "do": "cost_down", "amount": 1}],
	[{"when": "passive", "do": "cost_down", "amount": 2, "clan": "nebula", "if": "allies", "n": 1}],
	[{"when": "passive", "do": "buff", "target": "enemies", "atk": -300}],
	[{"when": "passive", "do": "guard", "if": "foe_downed"}, {"when": "deploy", "do": "poison", "target": "enemies", "amount": 200}],
	[{"when": "down", "do": "promote"}],
	[{"when": "down", "do": "promote", "times": 2}],
	[{"when": "ko", "do": "draw", "amount": 1, "times": 2}],
	[{"when": "deploy", "do": "down", "target": "enemies", "if": "foe_downed"}],
	[{"when": "attack", "do": "draw", "amount": 1}, {"when": "deploy", "do": "buff", "target": "self", "def": 300}],
	[{"when": "defend", "do": "buff", "target": "self", "atk": 300, "def": 500}],
	[{"when": "defend", "do": "stun", "target": "attacker"}],
	[{"when": "defend", "do": "bounce", "target": "attacker", "if": "vs_atk"}],
	[{"when": "direct", "do": "draw", "amount": 1}, {"when": "direct", "do": "mill", "amount": 2}],
	[{"when": "self_downed", "do": "damage", "amount": 300}],
	[{"when": "self_ko", "do": "buff", "target": "allies", "atk": 300, "until": "next_turn"}],
	[{"when": "self_ko", "do": "recover", "kind": "gang_member"}],
	[{"when": "ally_deployed", "do": "heal", "amount": 200, "once": true}],
	[{"when": "ally_deployed", "do": "buff", "target": "self", "atk": 200, "clan": "nebula"}],
	[{"when": "turn_end", "do": "shield", "target": "self", "once": true}],
	[{"when": "turn_end", "do": "stand", "target": "allies"}],
	[{"when": "deploy", "do": "ko", "target": "enemy", "if": "enemies_ge", "n": 2}],
	[{"when": "deploy", "do": "force_def", "target": "enemies"}],
	[{"when": "deploy", "do": "search", "kind": "gang_member"}, {"when": "turn_start", "do": "authority", "amount": 1, "if": "hand_le", "n": 3}],
	[{"when": "attack", "do": "pierce"}, {"when": "ko", "do": "drain", "amount": 200}],
	[{"when": "turn_start", "do": "heal", "amount": 400, "if": "morale_le", "n": 3000}, {"when": "deploy", "do": "damage", "amount": 300, "if": "foe_morale_le", "n": 4000}],
	[{"when": "passive", "do": "buff", "target": "self", "atk": 500, "if": "alone"}, {"when": "turn_start", "do": "draw", "if": "gutter_ge", "n": 4, "once": true}],
	[{"when": "passive", "do": "buff", "target": "self", "def": 400, "if": "leader_dormant"}, {"when": "deploy", "do": "stun", "target": "enemies"}],
	[{"when": "deploy", "do": "shield", "target": "ally"}, {"when": "deploy", "do": "bounce", "target": "enemy", "if": "foe_downed"}],
	[{"when": "deploy", "do": "poison", "target": "enemy", "amount": 300}],
	[{"when": "deploy", "do": "burn", "target": "enemies", "amount": 200}],
	[{"when": "deploy", "do": "burn", "target": "enemies", "amount": 200}, {"when": "attack", "do": "stoke", "target": "enemy", "amount": 200}],
	[{"when": "deploy", "do": "stoke", "target": "enemy", "amount": 200, "count": 2}, {"when": "turn_end", "do": "buff", "target": "ally", "atk": 200, "count": 2}],
	[{"when": "deploy", "do": "down", "target": "enemy", "count": 3}],
	[{"when": "deploy", "do": "poison", "target": "enemies", "amount": 100}, {"when": "attack", "do": "down", "target": "enemy", "only": "st_poison"}],
	[{"when": "deploy", "do": "stun", "target": "enemies"}, {"when": "attack", "do": "buff", "target": "self", "atk": 300, "per": "st_stun"}, {"when": "turn_end", "do": "damage", "amount": 200, "per": "st_poison"}],
	[{"when": "deploy", "do": "burn", "target": "enemies", "amount": 100}, {"when": "defend", "do": "ko", "target": "attacker", "only": "burning", "negate": true}],
	[{"when": "deploy", "do": "burn", "target": "enemy", "amount": 200}, {"when": "attack", "do": "buff", "target": "self", "atk": 400, "if": "vs_burning"}, {"when": "attack", "do": "promote", "target": "self", "if": "foe_burning"}],
	[{"when": "turn_start", "do": "stoke", "target": "enemies", "amount": 100}, {"when": "attack", "do": "buff", "target": "self", "atk": 200, "per": "burning"}],
	[{"when": "deploy", "do": "damage", "amount": 300, "per": "burning", "per_max": 3}, {"when": "attack", "do": "down", "target": "enemy", "only": "burning"}],
	[{"when": "defend", "do": "bleed", "target": "attacker", "amount": 200}, {"when": "attack", "do": "poison", "target": "enemies", "amount": 100}],
	[{"when": "deploy", "do": "shock", "target": "enemy", "amount": 900}],
	[{"when": "attack", "do": "shock", "target": "enemies", "amount": 400}, {"when": "self_ko", "do": "burn", "target": "enemies", "amount": 300}],
	[{"when": "deploy", "do": "freeze", "target": "enemy"}],
	[{"when": "defend", "do": "freeze", "target": "attacker"}, {"when": "deploy", "do": "bleed", "target": "enemies", "amount": 100}],
	[{"when": "deploy", "do": "stasis", "target": "enemy"}],
	[{"when": "turn_end", "do": "stasis", "target": "self", "once": true, "if": "morale_le", "n": 3000}, {"when": "passive", "do": "buff", "target": "self", "atk": 300}],
	[{"when": "defend", "do": "down", "target": "attacker", "if": "vs_def"}, {"when": "defend", "do": "ko", "target": "attacker", "once": true, "if": "vs_downed"}],
	[{"when": "deploy", "do": "search", "max_auth": 3, "choose": true}],
	[{"when": "deploy", "do": "search", "kind": "gang_member", "role": "striver", "level": 1, "amount": 2}],
	[{"when": "deploy", "do": "search", "name": "pride"}, {"when": "attack", "do": "buff", "target": "self", "atk": 300, "if": "leader_awake"}],
	[{"when": "self_ko", "do": "revive", "max_auth": 4}],
	[{"when": "deploy", "do": "revive", "choose": true, "if": "gutter_ge", "n": 2}],
	[{"when": "deploy", "do": "break_ambush", "amount": 1}],
	[{"when": "foe_deployed", "do": "buff", "target": "self", "atk": 200, "until": "turn"}],
	[{"when": "hustle_played", "do": "heal", "amount": 200}, {"when": "turn_start", "do": "damage", "amount": 100, "if": "hand_ge", "n": 3}],
	[{"when": "deploy", "do": "recover", "role": "brawler", "amount": 2, "choose": true}],
	[{"when": "passive", "do": "immune"}, {"when": "attack", "do": "pierce", "if": "leader_dormant"}],
	[{"when": "deploy", "do": "down", "target": "enemy", "clan": "nebula", "if": "adjacent", "if_clan": ""}],
	[{"when": "direct", "do": "attack_again"}, {"when": "attack", "do": "attack_again"}],
	[{"when": "attack", "do": "promote", "times": 2, "if": "vs_downed"}, {"when": "defend", "do": "draw", "amount": 1, "times": 2}],
	[{"when": "attack", "do": "draw", "amount": 1, "times": 3}],
	[{"when": "passive", "do": "immune", "statuses": ["poison", "stun"]}, {"when": "deploy", "do": "burn", "target": "enemies", "amount": 100}],
	[{"when": "deploy", "do": "silence", "target": "enemy"}, {"when": "turn_start", "do": "ramp", "amount": 1, "if": "authority_ge", "n": 3, "once": true}],
	[{"when": "passive", "do": "elusive"}, {"when": "deploy", "do": "break_ambush", "if": "foe_ambush"}],
	[{"when": "turn_start", "do": "influence", "amount": 500}, {"when": "deploy", "do": "discard", "amount": 1, "if": "foe_hand_le", "n": 3}, {"when": "attack", "do": "discard", "amount": 1, "if": "foe_hand_ge", "n": 4}],
	[{"when": "deploy", "do": "down", "target": "enemy"}, {"when": "deploy", "do": "buff", "target": "collateral", "atk": -300, "until": "forever", "if_done": true}],
	[{"when": "turn_end", "do": "stand", "target": "allies", "if": "ally_downed"}, {"when": "defend", "do": "silence", "target": "attacker", "until": "next_turn"}],
	[{"when": "ally_deployed", "do": "buff", "target": "allies", "atk": 200, "clan": "", "when_clan": "nebula"}, {"when": "passive", "do": "buff", "target": "self", "atk": 300, "if": "allies", "n": 2, "if_clan": "nebula", "clan": ""}],
	[{"when": "ko", "do": "buff", "target": "self", "atk": 300, "until": "forever"}, {"when": "ally_ko", "do": "buff", "target": "self", "atk": 400, "def": 200, "until": "forever"}],
	[{"when": "activate", "do": "stand", "target": "ally"}, {"when": "activate", "do": "buff", "target": "self", "atk": 500, "cost": "authority", "cost_n": 1}],
	[{"when": "activate", "do": "draw", "amount": 1, "cost": "discard", "cost_n": 1}, {"when": "activate", "do": "damage", "amount": 300, "cost": "morale", "cost_n": 200}],
	[{"when": "activate", "do": "ready", "target": "ally"}, {"when": "ally_ko", "do": "draw", "amount": 1, "once": true}],
	[{"when": "activate", "do": "buff", "target": "allies", "atk": 300, "cost": "exhaust"}, {"when": "passive", "do": "guard"}],
	[{"when": "deploy", "do": "suppress", "target": "enemy", "amount": 400}, {"when": "defend", "do": "suppress", "target": "attacker", "amount": 300}],
	[{"when": "attack", "do": "suppress", "target": "enemies", "amount": 200, "if": "self_atk"}, {"when": "foe_ko", "do": "heal", "amount": 200}],
	[{"when": "deploy", "do": "force_atk", "target": "enemies"}, {"when": "foe_turn_end", "do": "buff", "target": "self", "def": 300, "until": "next_turn", "if": "self_def"}],
	[{"when": "turn_start", "do": "draw", "amount": 1, "if": "turn_ge", "n": 6}, {"when": "deploy", "do": "damage", "amount": 300, "if": "enemies_le", "n": 1}],
	[{"when": "turn_start", "do": "heal", "amount": 300, "if": "deck_le", "n": 20}, {"when": "foe_ko", "do": "buff", "target": "self", "atk": 200, "until": "forever"}],
	[{"when": "passive", "do": "buff", "target": "allies", "atk": 200, "clan": "nebula", "if": "allies", "n": 2, "if_clan": "nebula"}, {"when": "turn_start", "do": "draw", "amount": 1, "if": "allies_le", "n": 1, "if_clan": "nebula"}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 300, "if": "hand_ge", "n": 2, "if_clan": "nebula"}, {"when": "turn_end", "do": "heal", "amount": 200, "if": "gutter_ge", "n": 3, "if_clan": "nebula"}],
	[{"when": "turn_start", "do": "stand", "target": "ally", "if": "ally_downed", "if_clan": "nebula"}],
	[{"when": "passive", "do": "buff", "target": "self", "atk": 100, "per": "allies", "per_clan": "nebula"}, {"when": "deploy", "do": "damage", "amount": 100, "per": "enemies", "per_max": 3}],
	[{"when": "ally_attacked", "do": "suppress", "target": "attacker", "amount": 300, "once": true}, {"when": "attack", "do": "buff", "target": "self", "atk": 200, "per": "foe_downed"}],
	[{"when": "deploy", "do": "draw", "amount": 1, "or": true, "label": "Draw 1 card"}, {"when": "deploy", "do": "suppress", "target": "enemy", "amount": 300, "label": "SUPPRESS one enemy for 300"}],
	[{"when": "deploy", "do": "call", "amount": 1, "max_auth": 3}, {"when": "defend", "do": "buff", "target": "self", "def": 100, "per": "hand", "per_max": 5}],
	[{"when": "turn_start", "do": "token", "token": "card_nebu_036", "amount": 2, "once": true}, {"when": "ally_attacked", "do": "buff", "target": "ally", "def": 300}],
	[{"when": "ko", "do": "buff", "target": "allies", "atk": 100, "until": "turn", "per": "gutter"}, {"when": "deploy", "do": "down", "target": "enemy", "or": true, "label": "Down an enemy"}, {"when": "deploy", "do": "heal", "amount": 500, "label": "Heal 500"}],
	# "If you do": only if the effect before did something (after its target is chosen)
	[{"when": "activate", "cost": "authority", "cost_n": 1, "do": "break_ambush", "amount": 1}, {"when": "activate", "do": "promote", "target": "self", "if_done": true}],
	[{"when": "deploy", "do": "ko", "target": "enemy"}, {"when": "deploy", "do": "draw", "amount": 1, "if_done": true}, {"when": "deploy", "do": "heal", "amount": 300, "if_done": true}],
	[{"when": "attack", "do": "down", "target": "enemy"}, {"when": "attack", "do": "buff", "target": "self", "atk": 300, "if_done": true}],
	[{"when": "deploy", "do": "search", "kind": "gang_member", "choose": true}, {"when": "deploy", "do": "suppress", "target": "enemy", "amount": 200, "if_done": true}],
	# Every character on the field, both sides (not this card)
	[{"when": "deploy", "do": "down", "target": "all"}],
	[{"when": "activate", "do": "down", "target": "all", "cost": "authority", "cost_n": 1}, {"when": "ko", "do": "buff", "target": "all", "atk": -200, "until": "next_turn"}],
	# New triggers, targets, conditions, counts and actions: TAX, cost_up, reshuffle, neighbors / opposite,
	# foe_hustle, ally_promoted, ally_downed, heal_gained, self_gutter
	[{"when": "foe_hustle", "do": "buff", "target": "self", "atk": 300, "until": "forever"}, {"when": "deploy", "do": "tax", "amount": 2}],
	[{"when": "ally_promoted", "do": "draw", "amount": 1}, {"when": "passive", "do": "cost_up", "amount": 1}],
	[{"when": "ally_downed", "do": "buff", "target": "neighbors", "atk": 400, "until": "next_turn"}, {"when": "attack", "do": "ko", "target": "opposite", "if": "vs_def"}],
	[{"when": "heal_gained", "do": "damage", "amount": 200}, {"when": "turn_end", "do": "heal", "amount": 300}],
	[{"when": "self_gutter", "do": "draw", "amount": 1}, {"when": "deploy", "do": "mill_self", "amount": 2}],
	[{"when": "turn_start", "do": "buff", "target": "self", "atk": 100, "per": "lost_1000", "until": "turn"}, {"when": "deploy", "do": "damage", "amount": 100, "per": "statused"}],
	[{"when": "attack", "do": "buff", "target": "self", "atk": 500, "if": "morale_behind"}, {"when": "turn_end", "do": "reshuffle", "amount": 2, "if": "morale_ahead"}],
	[{"when": "hustle_played", "do": "damage", "amount": 200, "per": "hustles_turn"}, {"when": "turn_end", "do": "draw", "amount": 1, "if": "hustles_ge", "n": 2}],
	[{"when": "deploy", "do": "poison", "target": "opposite", "amount": 100}, {"when": "turn_start", "do": "stun", "target": "enemy", "if": "foe_statused"}],
	# BRITTLE: KO'd instead of going Down; an effect's Down sets off "when it's Downed"
	[{"when": "passive", "do": "brittle"}, {"when": "deploy", "do": "down", "target": "enemy"}],
	[{"when": "self_downed", "do": "draw", "amount": 1}, {"when": "deploy", "do": "shock", "target": "enemies", "amount": 800}],
	# REMAINS: Skeleton tokens (BRITTLE, REMAINS) go to the Gutter when KO'd; recover never takes a token
	[{"when": "deploy", "do": "token", "token": "card_unde_002", "amount": 2}, {"when": "turn_start", "do": "recover", "amount": 1}],
	# PLUNDER (an opponent's card becomes yours: from their hand at random or chosen, deck, Gutter or field)
	[{"when": "deploy", "do": "plunder", "from": "hand"}, {"when": "attack", "do": "plunder", "from": "gutter", "choose": true}],
	[{"when": "deploy", "do": "plunder", "from": "deck", "amount": 2}, {"when": "ko", "do": "plunder", "from": "hand", "choose": true}],
	[{"when": "activate", "do": "plunder", "from": "field", "target": "enemy", "cost": "authority", "cost_n": 3}, {"when": "turn_end", "do": "plunder", "from": "gutter", "kind": "gang_member", "once": true}],
	# INFILTRATE: attacks directly past standing characters and Guards
	[{"when": "passive", "do": "infiltrate"}, {"when": "direct", "do": "draw", "amount": 1}],
	[{"when": "passive", "do": "infiltrate"}, {"when": "passive", "do": "guard"}],
	# Gutter abilities (used from your Gutter on your turn, once a turn; exile_self: the card leaves the game)
	[{"when": "gutter", "do": "damage", "amount": 300, "cost": "exile_self"}, {"when": "deploy", "do": "mill_self", "amount": 2}],
	[{"when": "gutter", "do": "draw", "amount": 1, "cost": "authority", "cost_n": 2}, {"when": "attack", "do": "buff", "target": "self", "atk": 300}],
	[{"when": "gutter", "do": "revive", "cost": "exile_gutter", "cost_n": 2}, {"when": "gutter", "do": "buff", "target": "allies", "atk": 200, "until": "turn", "cost": "discard", "cost_n": 1}],
	# BLIND (its attacks are a coin flip); "opposite_wide" (the lane across and the lanes beside it); COLLATERAL;
	# BURN damage taken ("foe_burned": every time, or once a total has been taken)
	[{"when": "deploy", "do": "blind", "target": "enemies"}, {"when": "attack", "do": "blind", "target": "enemy"}],
	[{"when": "activate", "do": "stoke", "target": "opposite_wide", "amount": 200, "once": true}, {"when": "foe_burned", "do": "buff", "target": "self", "atk": 300, "until": "forever", "total": 400}],
	[{"when": "deploy", "do": "burn", "target": "enemies", "amount": 200}, {"when": "foe_burned", "do": "heal", "amount": 100}],
	[{"when": "ko", "do": "stoke", "target": "collateral", "amount": 200}, {"when": "down", "do": "blind", "target": "collateral"}],
	# BRACE, RECKLESS, RALLY, TAUNT, HEIST, ECHO, SHROUD, CORRODE, DEBT and CONFUSE (2026-11-15)
	[{"when": "passive", "do": "brace", "amount": 400}, {"when": "deploy", "do": "corrode", "target": "enemies", "amount": 200}],
	[{"when": "passive", "do": "reckless", "amount": 600}, {"when": "deploy", "do": "rally", "amount": 300}],
	[{"when": "passive", "do": "taunt"}, {"when": "deploy", "do": "debt", "amount": 1}],
	[{"when": "passive", "do": "heist", "amount": 1}, {"when": "deploy", "do": "confuse", "target": "enemy"}],
	[{"when": "passive", "do": "shroud"}, {"when": "deploy", "do": "draw", "amount": 1, "echo": true}],
	[{"when": "deploy", "do": "confuse", "target": "enemies"}, {"when": "deploy", "do": "buff", "target": "allies", "atk": 200, "echo": true}],
	[{"when": "passive", "do": "shroud"}, {"when": "passive", "do": "taunt"}],
	# FLYING (only another FLYING character attacks it), with TAUNT and Guard; "after N of your turns" (turn_start / turn_end times)
	[{"when": "passive", "do": "flying"}, {"when": "turn_start", "do": "draw", "amount": 1, "times": 2}],
	[{"when": "passive", "do": "flying"}, {"when": "passive", "do": "taunt"}],
	[{"when": "passive", "do": "flying"}, {"when": "turn_end", "do": "buff", "target": "self", "atk": 300, "until": "forever", "times": 3}],
	[{"when": "passive", "do": "guard"}, {"when": "turn_start", "do": "heal", "amount": 200, "times": 2}],
	# New conditions (0.9.181): turns on the field, played this turn, attacked this turn, this game's KOs / promotions / PLUNDERs / luck
	[{"when": "turn_start", "do": "buff", "target": "self", "atk": 400, "until": "forever", "if": "field_turns_ge", "n": 2}, {"when": "deploy", "do": "draw", "amount": 1, "if": "played_ge", "n": 2}],
	[{"when": "turn_end", "do": "heal", "amount": 300, "if": "self_attacked"}, {"when": "attack", "do": "damage", "amount": 200, "if": "kos_ge", "n": 1}],
	[{"when": "turn_start", "do": "draw", "amount": 1, "if": "promoted_ge", "n": 1}, {"when": "deploy", "do": "burn", "target": "enemy", "amount": 200, "if": "luck_ge", "n": 1}],
	[{"when": "turn_end", "do": "promote", "if": "field_turns_ge", "n": 1}, {"when": "combo", "do": "promote", "if": "foe_hand_le", "n": 5}],
	# A second condition (if2) and Ask first (ask: "You may ...", the CPU says yes)
	[{"when": "turn_start", "do": "draw", "amount": 1, "if": "field_turns_ge", "n": 1, "if2": "hand_le", "n2": 5}, {"when": "attack", "do": "damage", "amount": 200, "if": "enemies_ge", "n": 1, "if2": "morale_le", "n2": 9000}],
	[{"when": "turn_end", "do": "promote", "ask": true, "label": "PROMOTE this card"}, {"when": "deploy", "do": "burn", "target": "enemy", "amount": 200, "ask": true}],
	[{"when": "ko", "do": "heal", "amount": 300, "ask": true, "if": "foe_burning", "if2": "self_attacked"}, {"when": "turn_start", "do": "draw", "amount": 1, "ask": true, "times": 2}],
	# "When it's KO'd / Downed": the character that beat it in the brawl ("attacker")
	[{"when": "self_ko", "do": "ko", "target": "attacker"}, {"when": "self_downed", "do": "poison", "target": "attacker", "amount": 200}],
	# "immune" that also ignores BRACE / TAUNT / SHROUD; "Only if an enemy is SUPPRESSED" (foe_st_<status>)
	[{"when": "passive", "do": "immune", "statuses": ["stun", "taunt", "shroud", "brace"]}, {"when": "turn_end", "do": "draw", "amount": 1, "if": "foe_st_suppress"}],
	[{"when": "deploy", "do": "suppress", "target": "enemies", "amount": 200}, {"when": "attack", "do": "buff", "target": "self", "atk": 300, "if": "foe_st_corrode"}],
	# COMBO: played right after another card of its clan this turn (combo_n 3: the third in a row)
	[{"when": "combo", "do": "draw", "amount": 1}, {"when": "combo", "do": "damage", "amount": 300, "combo_n": 3}],
	[{"when": "combo", "do": "buff", "target": "allies", "atk": 200}, {"when": "passive", "do": "buff", "target": "self", "atk": 100}],
	# NEGATE: once a turn, an enemy card's effect may be stopped (its player is asked; the CPU negates)
	[{"when": "passive", "do": "negate_fx"}, {"when": "deploy", "do": "damage", "amount": 200, "then": {"do": "draw", "amount": 1}}],
	[{"when": "passive", "do": "negate_fx", "negates": "any"}, {"when": "turn_start", "do": "buff", "target": "self", "atk": 200, "until": "turn", "luck": "coin"}],
]


## Effects for Hustles (happen when played) and Ambushes (happen when sprung) in odd games.
const FX_CARD_SAMPLES := [
	[{"do": "draw", "amount": 2}],
	[{"do": "damage", "amount": 400}, {"do": "heal", "amount": 200}],
	[{"do": "buff", "target": "allies", "atk": 300}],
	[{"do": "down", "target": "enemy"}],
	[{"do": "poison", "target": "enemies", "amount": 200}],
	[{"do": "stasis", "target": "ally"}, {"do": "search", "kind": "gang_member"}],
	[{"do": "buff", "target": "attacker", "atk": -1200}],
	# An Ambush that negates the attack (on a Hustle it does nothing); one whose choice comes before the brawl;
	# a coin on the attacker's ATK, and on tails the attack is negated instead
	[{"do": "negate"}, {"do": "draw", "amount": 1}],
	[{"do": "buff", "target": "enemy", "atk": -1500, "until": "turn"}],
	[{"do": "freeze", "target": "enemy", "negate": true}],
	[{"do": "charm", "target": "enemy"}, {"do": "draw", "amount": 1}],
	[{"do": "promote_ally", "target": "ally"}],
	[{"do": "give_undead", "target": "allies"}],
	[{"do": "revive", "from": "foe"}, {"do": "exile_gutter", "amount": 1}],
	[{"do": "buff", "target": "attacker", "atk": -800, "luck": "coin"}, {"do": "negate", "if_luck": "lost"}],
	[{"do": "down", "target": "attacker"}],
	[{"do": "bounce", "target": "attacker", "if": "vs_atk"}, {"do": "draw", "amount": 1}],
	[{"do": "freeze", "target": "attacker"}, {"do": "shock", "target": "enemy", "amount": 700}],
	[{"do": "stand", "target": "allies"}, {"do": "shield", "target": "ally"}],
	[{"do": "revive", "choose": true}],
	[{"do": "down", "target": "all"}],
	[{"do": "break_ambush", "amount": 2}],
	[{"do": "search", "kind": "gang_member", "max_auth": 2, "amount": 2}],
	[{"do": "draw", "amount": 1, "or": true, "label": "Draw 1"}, {"do": "token", "token": "card_nebu_036", "amount": 1, "label": "A token"}],
	[{"do": "damage", "amount": 100, "per": "foe_downed"}, {"do": "call", "choose": true}],
	[{"do": "tax", "amount": 1}, {"do": "reshuffle", "amount": 3}],
	[{"do": "reshuffle", "amount": 2, "choose": true}],
	[{"do": "draw", "amount": 1, "per": "hustles_turn"}],
	[{"do": "plunder", "from": "hand", "amount": 2}, {"when": "gutter", "do": "damage", "amount": 200, "cost": "exile_self"}],
	[{"do": "plunder", "from": "field", "target": "enemy"}],
	# BLINDS the attacker: that attack is a coin flip already
	[{"do": "blind", "target": "attacker"}],
	[{"do": "confuse", "target": "attacker"}, {"do": "corrode", "target": "enemy", "amount": 300}],
	[{"do": "damage", "amount": 200, "echo": true}, {"do": "debt", "amount": 2}],
	[{"do": "rally", "amount": 400}],
	[{"do": "damage", "amount": 200}, {"when": "combo", "do": "draw", "amount": 2}],
]


## Continuous / Equip Hustles and Ambushes (merged over the card) for a third of them in odd games.
const HUSTLE_LASTING := [
	{"subtype": "continuous", "effects": [{"when": "passive", "do": "buff", "target": "allies", "atk": 200},
		{"when": "turn_start", "do": "heal", "amount": 200}, {"when": "deploy", "do": "draw", "amount": 1}]},
	{"subtype": "equip", "effects": [{"when": "passive", "do": "buff", "target": "self", "atk": 500}, {"when": "passive", "do": "pierce"}]},
	{"subtype": "equip", "equip_to": "enemy", "effects": [{"when": "passive", "do": "buff", "target": "self", "atk": -400}]},
	{"subtype": "continuous", "effects": [{"when": "ally_deployed", "do": "buff", "target": "allies", "atk": 100, "until": "turn"},
		{"when": "foe_ko", "do": "draw", "amount": 1}, {"when": "passive", "do": "untargetable"}, {"when": "passive", "do": "cost_down", "amount": 1}]},
]
const AMBUSH_LASTING := [
	{"subtype": "continuous", "effects": [{"when": "defend", "do": "suppress", "target": "attacker", "amount": 300},
		{"when": "passive", "do": "buff", "target": "enemies", "atk": -200}, {"when": "turn_end", "do": "damage", "amount": 100}]},
	{"subtype": "continuous", "effects": [{"when": "defend", "do": "set_stats", "target": "attacker", "atk": 100, "def": 100, "until": "forever"},
		{"when": "turn_end", "do": "set_stats", "target": "enemy", "def": 0, "until": "next_turn"}]},
]


## Card Forge leaders for every fourth game (merged over the leader card).
const LEADER_SAMPLES := [
	{"effectKey": "", "awakenCondition": {"rescues": 3}, "effects": [
		{"when": "dormant_turn_end", "do": "shield", "target": "ally"}, {"when": "dormant_ally_downed", "do": "stand", "target": "fallen", "once": true},
		{"when": "dormant_rescue", "do": "shock", "target": "enemy", "amount": 400},
		{"when": "awaken", "do": "damage", "amount": 100, "per": "rescues"}, {"when": "rescue", "do": "heal", "amount": 200}]},
	{"effectKey": "", "awakenCondition": {"chars": 3, "influence": 1500, "ready": true}, "effects": [
		{"when": "dormant", "do": "buff", "target": "allies", "atk": 200}, {"when": "dormant", "do": "pierce"},
		{"when": "dormant_turn_start", "do": "heal", "amount": 200}, {"when": "dormant_hit", "do": "draw", "amount": 1},
		{"when": "dormant_down", "do": "plunder", "from": "deck", "amount": 1, "once": true},
		{"when": "awaken", "do": "down", "target": "enemy"}]},
	{"effectKey": "", "awakenCondition": {"authority": 6, "gutter": 4}, "effects": [
		{"when": "dormant", "do": "cost_down", "amount": 1}, {"when": "dormant", "do": "immune"},
		{"when": "dormant_ally_deployed", "do": "damage", "amount": 100, "once": true},
		{"when": "dormant_foe_deployed", "do": "buff", "target": "enemies", "atk": -200},
		{"when": "dormant_hustle", "do": "draw", "amount": 1}, {"when": "awaken", "do": "search", "max_auth": 4, "choose": true},
		{"when": "passive", "do": "buff", "target": "allies", "atk": 300}]},
	{"effectKey": "", "awakenCondition": {"morale": 4000, "foe_morale": 2500}, "effects": [
		{"when": "dormant", "do": "untargetable"}, {"when": "dormant", "do": "buff", "target": "enemies", "def": -300},
		{"when": "dormant_turn_end", "do": "stand", "target": "allies"}, {"when": "awaken", "do": "revive"},
		{"when": "attack", "do": "buff", "target": "self", "atk": 500}]},
	# Underworld: your characters have UNDEAD (and LIFESTEAL) while it's Dormant
	{"effectKey": "", "awakenCondition": {"gutter": 5}, "effects": [
		{"when": "dormant", "do": "undead"}, {"when": "dormant", "do": "lifesteal"},
		{"when": "awaken", "do": "revive", "from": "foe"}]},
	# Wildcard: Awakens after 3 won flips / rolls; flips a coin every turn while it waits
	{"effectKey": "", "awakenCondition": {"luck": 3}, "effects": [
		{"when": "dormant_turn_start", "do": "draw", "amount": 1, "luck": "coin"},
		{"when": "dormant_turn_start", "do": "heal", "amount": 200, "if_luck": "lost"},
		{"when": "awaken", "do": "damage", "amount": 300, "luck": "double"}]},
]


## Turf Defense (both players, then the boss; see shared/duel/turf.test.mjs)
## Arena bonuses (data/arenas.json "bonus"), for the games played with one
const ARENA_BONUSES := [   # (data/arenas.json's kinds of effect, for both sides)
	{"title": "LAVA HEAT", "boost": ["burn", "stoke"], "amount": 100},
	{"title": "T", "atk": 100, "def": 50},
	{"title": "HIGH STAKES", "boost": ["damage", "drain", "heal"], "amount": 100},
	{"title": "OPEN GROUND", "direct": 300, "authority": 1},
	{"title": "SPLIT REFLECTIONS", "draw": 1, "morale": -200},
	{"title": "STILL WATERS", "morale": 150, "boost": ["plunder", "suppress", "shock"], "amount": 1},
]
const WEATHER_FRONTS := [   # (rules.weather: fronts over turn ranges, each with an arena-effect-shaped bonus or none)
	[{"from": 2, "until": 6, "kind": "storm", "bonus": {"title": "STORM", "boost": ["shock", "burn", "damage"], "amount": 100, "atk": 100, "def": -50}},
		{"from": 9, "until": 13, "kind": "fog", "bonus": {"title": "FOG", "atk": -100, "direct": -200}}],
	[{"from": 1, "until": 4, "kind": "snow", "bonus": {"title": "SNOWFALL", "def": 200}},
		{"from": 5, "until": 8, "kind": "wind"},
		{"from": 8, "until": 30, "kind": "sandstorm", "bonus": {"title": "SANDSTORM", "direct": 300, "boost": ["heal", "drain"], "amount": 150}}],
]
# Story Mode missions' twists (rules.twist): what happens at the start of turns, by the foe, a player or whoever's turn it is
const STORY_TWISTS := [
	{"label": "LIVE WIRES", "events": [{"first": 2, "every": 2, "fx": [{"do": "shock", "target": "enemies", "amount": 200}]}, {"first": 2, "every": 2, "as": "you", "fx": [{"do": "shock", "target": "enemies", "amount": 200}]},
		{"first": 1, "fx": [{"do": "call", "amount": 1, "max_auth": 3}]}]},
	{"label": "THE TOLL", "events": [{"turn_of": "you", "first": 1, "every": 1, "fx": [{"do": "damage", "amount": 100}]}, {"first": 3, "every": 3, "label": "COURT", "fx": [{"do": "discard", "amount": 1, "each_foe": true}, {"do": "draw", "amount": 1}]}]},
	{"label": "SPIN THE REELS", "events": [{"turn_of": "each", "as": "active", "first": 1, "every": 1, "fx": [{"do": "damage", "per": "roll", "amount": 50}]}, {"first": 2, "every": 3, "fx": [{"do": "silence", "target": "enemy", "until": "next_turn"}]}]},
	{"label": "THIN ICE", "events": [{"turn_of": "each", "as": "active", "first": 3, "every": 3, "fx": [{"do": "down", "target": "enemy"}]}, {"turn_of": "each", "as": "active", "first": 2, "every": 2, "fx": [{"do": "mill_self", "amount": 1}]}]},
]
const TURF_RULES := {"order": ["p1", "p2", "boss"], "teams": {"p1": "crew", "p2": "crew", "boss": "boss"}, "morale": {"boss": 10000}, "leader_influence": {"boss": 2.0},
	"boss": {"seat": "boss", "name": "Test Boss", "draw": 2, "authority": 1, "phases": [
		{"below": 6600, "label": "ENRAGED", "fx": [{"do": "buff", "target": "allies", "atk": 400, "until": "forever"}, {"do": "heal", "amount": 500}]},
		{"below": 3300, "label": "LAST STAND", "fx": [{"do": "damage", "amount": 600, "each_foe": true}, {"do": "draw", "amount": 2}]}]}}


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var out_path: String = args[0] if args.size() > 0 else "user://golden.json"
	var games := int(args[1]) if args.size() > 1 else 25
	var from := int(args[2]) if args.size() > 2 else 0   # (the first game's number: more games, a share per run)
	var rng := RandomNumberGenerator.new()
	var records: Array = []
	for g in range(from, from + games):
		rng.seed = 1000 + g
		var seats: Array = ["player", "opponent"]
		if g % 6 == 4:
			seats = ["p1", "p2", "p3", "p4"]
		elif g % 12 == 11:   # Turf Defense: two players against a boss (teams, its Morale, extra draws, phases)
			seats = ["p1", "p2", "boss"]
		elif g % 6 == 5:
			seats = ["p1", "p2", "p3"]
		var base := DuelAI.test_setup()
		var setup := {"decks": {}, "hideouts": {}, "leaders": {}}
		for side in seats:
			setup.decks[side] = base.decks.player.duplicate(true)
			setup.hideouts[side] = base.hideouts.player.duplicate(true)
			setup.leaders[side] = base.leaders.player
			_shuffle(setup.decks[side], rng)
		if g % 2 == 1:
			for side in seats:
				var deck: Array = setup.decks[side]
				for i in deck.size():
					var kind: String = CardDB.get_card(deck[i]).get("cardType", "")
					if kind == "gang_member":
						var heavy: bool = CardDB.get_card(deck[i]).get("subtype", "") == "heavy"
						deck[i] = {"id": deck[i], "effectKey": "", "effects": FX_SAMPLES[rng.randi_range(0, FX_SAMPLES.size() - 1)]}
						if heavy:
							deck[i].tributeCost = 1 + i % 3   # Heavies that sacrifice 1, 2 or 3
					elif kind in ["hustle", "ambush"] and rng.randi_range(0, 2) == 0:
						var pool: Array = HUSTLE_LASTING if kind == "hustle" else AMBUSH_LASTING
						var spec: Dictionary = pool[rng.randi_range(0, pool.size() - 1)].duplicate(true)
						spec.id = deck[i]
						spec.effectKey = ""
						deck[i] = spec
					elif kind in ["hustle", "ambush"]:
						deck[i] = {"id": deck[i], "effectKey": "", "effects": FX_CARD_SAMPLES[rng.randi_range(0, FX_CARD_SAMPLES.size() - 1)]}
				if g % 8 == 3:   # one clan's cards all through (COMBO chains: played one after another)
					for i in deck.size():
						if deck[i] is String:
							deck[i] = {"id": deck[i]}
						deck[i].clanTag = "pirates"
						if CardDB.next_form(deck[i].id) != "":   # (its Strivers PROMOTE, at the end of their turn or when they're attacked)
							deck[i].effectKey = ""
							deck[i].effects = [{"when": "turn_end" if i % 2 == 0 else "defend", "do": "promote"}]
					var forms: Array = setup.hideouts[side]   # (what they PROMOTE to carries the chain on, on either player's turn)
					for i in forms.size():
						forms[i] = {"id": forms[i], "clanTag": "pirates"}
						if i % 2 == 0:
							forms[i].effectKey = ""
							forms[i].effects = [{"when": "combo", "do": "damage", "amount": 200}, {"when": "combo", "do": "draw", "amount": 1, "combo_n": 3}]
		var first: String = seats[g % seats.size()] if seats.size() > 2 else ("player" if g % 2 == 0 else "opponent")
		var levels := {}
		for i in seats.size():
			levels[seats[i]] = DuelAI.LEVELS[(g + i) % 3]
		# Every fifth game is played with a weekly-challenge twist (shared/challenges.js)
		var rules: Dictionary = TWIST_RULES[(g / 5) % TWIST_RULES.size()] if g % 5 == 2 else {}
		if seats.has("boss"):
			rules = TURF_RULES.duplicate(true)
		if seats.has("boss") or seats.size() == 2 and g % 10 == 3:   # a Story Mode mission's twist, alone or together
			rules = rules.duplicate(true)
			rules.twist = STORY_TWISTS[(g / 5) % STORY_TWISTS.size()].duplicate(true)
			rules.twist.seat = "boss" if seats.has("boss") else "opponent"
		if g % 7 == 4:   # an arena's edge for a clan (data/arenas.json "bonus": every mode but Ranked)
			rules = rules.duplicate(true)
			rules.arena_bonus = ARENA_BONUSES[(g / 7) % ARENA_BONUSES.size()]
		if g % 9 == 6:   # weather fronts with effects (backend/utils/weather.js): a turn range each, one only scenery
			rules = rules.duplicate(true)
			rules.weather = WEATHER_FRONTS[(g / 9) % WEATHER_FRONTS.size()]
		var d := DuelState.new(setup.decks, setup.hideouts, setup.leaders, first, -1, rules)
		# Every fourth game the leaders are Card Forge leaders (Dormant / Awaken effects)
		var leader_fx := {}
		if g % 4 == 3:
			for i in seats.size():
				var side: String = seats[i]
				if d.sides[side].leader != null:
					leader_fx[side] = LEADER_SAMPLES[(g / 4 + i) % LEADER_SAMPLES.size()]
					d.sides[side].leader.merge(leader_fx[side].duplicate(true), true)
		d.start()
		var steps: Array = [{"action": null, "side": "", "events": d.take_events()}]
		var crowd := {}   # 1v1: each side's Crowd Hype, counted as it goes (scripts/duel/hype_count.gd, backend/economy/hype.js)
		if seats.size() == 2:
			for side in seats:
				crowd[side] = HypeCount.new()
				for ev in steps[0].events:
					crowd[side].track(ev, side)
		var n := 0
		while d.winner == "" and n < MAX_ACTIONS * (2 if seats.size() > 2 else 1):
			var side: String = d.pending.side if not d.pending.is_empty() else d.active
			var a := DuelAI.choose(d, side, levels[side])
			if a.is_empty() or not d.do_action(side, a):
				push_error("refused action in game %d" % g)
				break
			steps.append({"action": a, "side": side, "events": d.take_events()})
			for me in crowd:
				for ev in steps[-1].events:
					crowd[me].track(ev, me)
			n += 1
		records.append({"decks": setup.decks, "hideouts": setup.hideouts, "leaders": setup.leaders, "leader_fx": leader_fx, "rules": rules,
			"first": first, "levels": levels, "steps": steps, "winner": d.winner,
			"hype": crowd.keys().map(func(k): return [k, crowd[k].points, crowd[k].best])})
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify(records))
	f.close()
	print("wrote %d games to %s" % [games, out_path])
	quit()


func _shuffle(a: Array, rng: RandomNumberGenerator) -> void:
	for i in range(a.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var t = a[i]
		a[i] = a[j]
		a[j] = t
