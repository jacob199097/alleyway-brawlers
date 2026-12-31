extends RefCounted
## TRY A HAND, in the deck builder: the deck shuffled and an opening hand drawn from it, then a turn's card at a time, with what could be
## played lit up; and how often the deck opens with a character to put down. Only cards on a table: no match is played.

const MOST := 10   # (cards in a row, as wide as the screen has room for)
const CARD := Vector2(150, 212)


## deck: the deck builder's entries ({cardId, name, rarity, art_url}), one a copy.
static func open(screen: Control, deck: Array) -> void:
	var state := {"pile": [], "hand": [], "turn": 1}
	var dlg := UI.dialog(screen, "TRY A HAND", "", [["CLOSE", func(): pass]], UI.GOLD)
	var panel: Control = dlg.get_child(0)
	var col: VBoxContainer = panel.get_child(0)
	var buttons: HBoxContainer = col.get_child(col.get_child_count() - 1)
	var told := UI.label("", 24, Color.WHITE, true)
	told.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(told)
	col.move_child(told, buttons.get_index())
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 10)
	row.custom_minimum_size = Vector2(0, CARD.y + 12)
	col.add_child(row)
	col.move_child(row, buttons.get_index())
	var odds := chances(deck)
	var often := UI.label("A character to put down: %d%% of hands on the first turn, %d%% by the second" % [odds.x, odds.y], 18, UI.MUTED)
	often.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(often)
	col.move_child(often, buttons.get_index())
	var next := UI.button("NEXT TURN", func(): pass, Vector2(220, 56), UI.GREEN)
	var again := UI.button("NEW HAND", func(): pass, Vector2(220, 56), UI.GOLD)
	buttons.add_child(next)
	buttons.move_child(next, 0)
	buttons.add_child(again)
	buttons.move_child(again, 1)

	var lay := func(fresh: int) -> void:   # (the last `fresh` cards of the hand are dealt in)
		for c in row.get_children():
			row.remove_child(c)
			c.queue_free()
		var dealt: Array = []
		var can := 0
		for i in state.hand.size():
			var card: Dictionary = CardDB.get_card(str(state.hand[i].art_url))
			var tile := CardTile.make(card, CARD)
			var plays := playable(card, state.turn)
			tile.dimmed = not plays
			tile.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			can += 1 if plays else 0
			tile.pressed.connect(func(t): UI.card_zoom(screen, t.card))
			tile.zoomed.connect(func(t): UI.card_zoom(screen, t.card))
			row.add_child(tile)
			if i >= state.hand.size() - fresh:
				dealt.append(tile)
		CardTile.cascade(dealt, 0.05)
		told.text = "TURN %d  ·  %d AUTHORITY  ·  %s" % [state.turn, state.turn,
			"NOTHING TO PLAY YET" if can == 0 else "%s WITHIN REACH" % UI.many(can, "CARD", "CARDS")]
		next.disabled = state.hand.size() >= MOST or state.pile.is_empty()
		panel.reset_size()
		panel.position = ((UI.frame() - panel.size) / 2.0).round()
		panel.pivot_offset = panel.size / 2.0
	var deal := func() -> void:
		state.pile = deck.duplicate()
		state.pile.shuffle()
		state.hand = []
		state.turn = 1
		for i in mini(DuelState.OPENING_HAND, state.pile.size()):
			state.hand.append(state.pile.pop_back())
		Sfx.play("draw", 1.0)
		lay.call(state.hand.size())
	next.pressed.connect(func():
		if state.pile.is_empty() or state.hand.size() >= MOST:
			return
		state.turn += 1
		state.hand.append(state.pile.pop_back())
		Sfx.play("draw", 1.15)
		lay.call(1))
	again.pressed.connect(deal)
	deal.call()


## Whether it could be played with that much Authority, on an empty street: a Heavy needs someone to sacrifice first.
static func playable(card: Dictionary, authority: int) -> bool:
	return int(card.get("authority", 1)) <= authority and not DuelState.needs_tribute(card)


## Out of a hundred hands, how many have a character to put down on the first turn (x), and by the second (y): one card more and
## one Authority more. (Counted, not played out: the chance of drawing none of them.)
static func chances(deck: Array) -> Vector2i:
	var early := [0, 0]
	for e in deck:
		var c := CardDB.get_card(str(e.get("art_url", "")))
		if str(c.get("cardType", "")) != "gang_member":
			continue
		for t in 2:
			if playable(c, t + 1):
				early[t] += 1
	var out := [0, 0]
	for t in 2:
		var none := 1.0
		for i in mini(DuelState.OPENING_HAND + t, deck.size()):
			none *= maxf(0.0, float(deck.size() - early[t] - i) / (deck.size() - i))
		out[t] = roundi(100.0 * (1.0 - none))
	return Vector2i(out[0], out[1])
