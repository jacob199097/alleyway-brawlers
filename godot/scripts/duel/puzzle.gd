extends Node
## THE DAILY PUZZLE on the table: a board in the middle of a match, the same for everyone that day, and this turn to win
## it in. The board comes from the server (backend/economy/puzzle.js, GET /api/puzzle); it's played here, on the game's own
## rules, whatever it asks the rival answered by the hard CPU, and the winning moves are sent in: the server plays them over
## and pays. A turn that ends without the win is a try; the board goes back as it was, as often as they like. After a few
## tries the first step can be had. The match screen (duel.gd) calls make_duel, begin, played, turn_over and over.

const Roulette := preload("res://scripts/ui/arena_roulette.gd")
const FREE := ["next", "choose", "discard"]   # (not counted as moves: shared/puzzles.js replay)

var screen: Node          # duel.gd
var info := {}            # what the server said (economy/puzzle.js status)
var moves: Array = []     # the player's, this try
var _busy := false        # a panel is up, or the board is being laid out again
var _tries: Label
var _hint: Button
var _box: PanelContainer
var _level: Label         # how hard it is, and which try this is
var _told: Label          # the hint, once they've asked for it
var _first := true


## Today's puzzle as it stands for this player; {} when there's none, {"error": why} when the server couldn't say.
static func fetch() -> Dictionary:
	if Game.offline:
		return {}
	var r := await Api.request("GET", "/api/puzzle")
	if not r.ok:
		return {"error": r.error}
	return r.data if r.data is Dictionary and r.data.get("puzzle") is Dictionary else {}


## To the table with it. Each day has its own arena.
static func open(s: Dictionary) -> void:
	var places := Roulette.arenas()
	var n := int(Time.get_unix_time_from_datetime_string(str(s.get("day", "2026-01-01"))) / 86400.0)
	Game.duel_setup = {"mode": "puzzle", "puzzle": s, "difficulty": "hard", "first": "opponent",
		"arena": str(places[n % places.size()].id) if not places.is_empty() else "alley"}
	Game.go("duel")


static func color(level: String) -> Color:
	return {"easy": UI.GREEN, "medium": UI.GOLD, "hard": UI.RED}.get(level, UI.GOLD)


func make_duel(duel_screen: Node) -> DuelState:
	screen = duel_screen
	info = Game.duel_setup.get("puzzle", {})
	return board(info.get("puzzle", {}))


static func board(p: Dictionary) -> DuelState:
	var d := DuelState.new({"player": [], "opponent": []}, {}, {}, "opponent", -1)
	d.load_board(p)
	d.take_events()
	return d


## The board is laid out: it's the player's to solve.
func begin() -> void:
	moves.clear()
	_busy = false
	if _first:
		_build()
		screen._tip_panel("DAILY PUZZLE  ·  %s" % str(info.get("level", "")).to_upper(),
			"Win this turn. Your rival has %d Morale left: take all of it before your turn is over.\n\nEverything you need is in front of you, and there's no clock. If it doesn't come off, try again as often as you like."
			% int(screen.duel.sides.opponent.morale), color(str(info.get("level", ""))))
	_first = false
	screen._sweep_banner("WIN THIS TURN", UI.GOLD)
	screen._after_events()


## A move of the player's went through.
func played(action: Dictionary) -> void:
	moves.append(action.duplicate(true))


func count() -> int:
	return moves.filter(func(a): return not str(a.kind) in FREE).size()


## What stands in the right-hand column, in place of whose move it is: what this is, how it's going, START OVER.
func _build() -> void:
	var col := color(str(info.get("level", "")))
	var box := PanelContainer.new()
	box.add_theme_stylebox_override("panel", screen._box(Color(0.03, 0.03, 0.08, 0.88), Color(col, 0.8), 2, 10))
	box.position = Vector2(1650 + screen._right, 648)
	box.custom_minimum_size = Vector2(246, 0)
	_box = box
	screen.ui.add_child(box)
	screen.ui.move_child(box, screen.overlay.get_index())
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	box.add_child(v)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 10)
	v.add_child(top)
	var pic := UI.icon("puzzle", 58)
	if pic:
		top.add_child(pic)
	var words := VBoxContainer.new()
	words.add_theme_constant_override("separation", -2)
	words.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	top.add_child(words)
	words.add_child(UI.label("DAILY PUZZLE", 22, Color.WHITE, true))
	_level = UI.label("", 20, col, true)
	words.add_child(_level)
	_tries = UI.label("", 17, UI.MUTED)
	v.add_child(_tries)
	_told = UI.label("", 17, Color.WHITE)
	_told.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_told.custom_minimum_size = Vector2(220, 0)
	_told.visible = false
	v.add_child(_told)
	_hint = UI.button("SHOW A HINT", _ask, Vector2(220, 46), UI.GOLD)
	v.add_child(_hint)
	v.add_child(UI.button("START OVER", start_over, Vector2(220, 46), UI.BLUE))
	_refresh()


func _refresh() -> void:
	var n := int(info.get("tries", 0))
	var solved: bool = info.get("solved", false)
	_level.text = str(info.get("level", "")).to_upper() + ("" if solved else " · TRY %d" % (n + 1))   # (in the heading: a long hint needs the room)
	_tries.text = "Solved today: for fun now" if solved else ""
	_tries.visible = solved
	_hint.visible = not _told.visible and (info.get("solved", false) or n >= int(info.get("hint_after", 3)))


## START OVER, from the button: a try, if they'd begun.
func start_over() -> void:
	if _busy or screen.duel.winner != "":
		return
	if moves.is_empty():
		return
	_busy = true
	if count() > 0:
		_count_try()
	await _again()


## The turn is over and the rival still stands.
func turn_over() -> void:
	if _busy:
		return
	_busy = true
	screen._cancel_interaction()
	await _count_try()
	if not is_inside_tree():
		return
	_missed("Your rival is still standing, with %d Morale left." % int(screen.duel.sides.opponent.morale))


## The match ended, one way or the other (duel.gd, after the finisher).
func over(won: bool) -> void:
	_busy = true
	if won:
		await _solved()
		return
	await _count_try()
	if is_inside_tree():
		_missed("You went down before your rival did.")


func _count_try() -> void:
	if info.get("solved", false):
		return
	info.tries = int(info.get("tries", 0)) + 1
	_refresh()
	var r := await Api.request("POST", "/api/puzzle/try", {"day": info.get("day", "")})
	if r.ok and r.data is Dictionary:
		info.tries = maxi(int(info.tries), int(r.data.get("tries", 0)))
		if is_inside_tree():
			_refresh()


func _missed(why: String) -> void:
	Sfx.play("down", 0.8, -4.0)
	var left := int(info.get("hint_after", 3)) - int(info.get("tries", 0))
	var solved: bool = info.get("solved", false)
	var buttons := [["TRY AGAIN", _again, UI.GREEN], ["LEAVE", leave, UI.BLUE]]
	if not _told.visible and (solved or left <= 0):
		buttons.insert(1, ["SHOW A HINT", func():
			await _ask()
			await _again(), UI.GOLD])
	elif not _told.visible:
		why += "\n\n%s and you can have a hint." % ("One more try" if left == 1 else "%d more tries" % left)
	UI.dialog(screen.overlay, "NOT THIS TIME", why, buttons, UI.RED)


## The board as it was.
func _again() -> void:
	_busy = true
	screen._queue.clear()
	await screen._when_idle()
	if not is_inside_tree():
		return
	Sfx.play("shuffle", 1.1, -6.0)
	screen._mode = "idle"
	screen._relay(func(): screen.duel = board(info.puzzle))
	begin()
	_refresh()


func leave() -> void:
	Game.go("fight_mode")


## The first step of an answer, in words, in the box.
func _ask() -> void:
	_hint.disabled = true
	var r := await Api.request("POST", "/api/puzzle/hint", {"day": info.get("day", "")})
	if not is_inside_tree():
		return
	_hint.disabled = false
	if not r.ok or not r.data.get("hint") is Dictionary:
		UI.toast(screen.overlay, r.error if not r.ok else "No hint for this one.", UI.RED)
		return
	_told.text = "HINT: start by " + say(board(info.puzzle), r.data.hint)
	_told.label_settings.font_color = UI.GOLD
	_told.visible = true
	_refresh()
	var room: float = screen.ui.get_node("TurnBox").position.y - _box.position.y - 6.0
	# (a hint with two long names in it is written smaller, clear of the turn's plate below)
	_told.modulate.a = 0.0
	await get_tree().process_frame   # (how tall it is, is known once its words are laid out)
	while is_inside_tree() and _told.label_settings.font_size > 15 and _box.get_combined_minimum_size().y > room:
		_told.label_settings.font_size -= 1
		await get_tree().process_frame
	if is_inside_tree():
		_told.modulate.a = 1.0
		_box.reset_size()


## A move in words ("deploying Ajax"), on the board it's made on.
static func say(d: DuelState, a: Dictionary) -> String:
	var held := func(uid) -> String:
		for c in d.sides.player.hand + d.sides.player.gutter:
			if int(c.uid) == int(uid):
				return str(c.name)
		return "a card"
	var at := func(side: String, slot) -> String:
		var c = d.card_at(side, int(slot)) if int(slot) >= 0 and int(slot) < 10 else null
		return str(c.name) if c != null else "a card"
	match str(a.get("kind", "")):
		"summon":
			var given: Array = a.tributes if a.get("tributes") is Array else []
			return "deploying %s%s." % [held.call(a.uid), "" if given.is_empty() else ", giving up " + " and ".join(given.map(func(s): return at.call("player", s)))]
		"set":
			return "setting %s." % held.call(a.uid)
		"hustle":
			return "playing %s." % held.call(a.uid)
		"attack":
			return "attacking %s with %s." % ["your rival" if int(a.target) == DuelState.DIRECT else "their leader" if int(a.target) == DuelState.LEADER else at.call("opponent", a.target), at.call("player", a.from)]
		"position":
			return "changing %s position." % _whose(at.call("player", a.slot))
		"promote":
			return "promoting %s." % at.call("player", a.slot)
		"ability", "activate":
			return "using %s ability." % _whose(at.call("player", a.slot))
		"flip":
			return "flipping %s." % at.call("player", a.slot)
		"gutter":
			return "using %s Gutter ability." % _whose(held.call(a.uid))
	return "looking at what's on the board."


static func _whose(who: String) -> String:
	return who + ("'" if who.ends_with("s") else "'s")


## Won: the server plays the moves over, and pays.
func _solved() -> void:
	var r := {}
	while true:
		r = await Api.request("POST", "/api/puzzle/solve", {"day": info.get("day", ""), "moves": moves})
		if not is_inside_tree():
			return
		if r.ok or r.get("status", 0) in [409, 422]:
			break
		var choice := [""]
		var dlg := UI.dialog(screen.overlay, "SOLVED, BUT NOT SENT", "The server couldn't be reached. Your answer is kept here: send it again.",
			[["SEND IT AGAIN", func(): choice[0] = "again", UI.GREEN], ["LEAVE", func(): choice[0] = "leave", UI.BLUE]], UI.RED)
		await dlg.tree_exited
		if choice[0] != "again":
			leave()
			return
	if not r.ok:
		UI.dialog(screen.overlay, "TOO LATE", str(r.error), [["LEAVE", leave, UI.BLUE]], UI.RED)
		return
	var got: Dictionary = r.data
	info.solved = true
	info.streak = int(got.get("streak", 0))
	Game.sound.sting("victory")
	_paid(got)


## SOLVED: how, what it paid, the days in a row, and how everyone else is doing.
func _paid(got: Dictionary) -> void:
	var n := int(got.get("moves", count()))
	var par := int(info.puzzle.get("moves", n))   # (its answer's, the shortest its maker found)
	var how := "In %d move%s" % [n, "" if n == 1 else "s"]
	if got.get("tries") != null:
		how += ", on try %d" % (int(got.tries) + 1)
	how += ".  Par is %d%s" % [par, "." if n > par else ": right on it!" if n == par else ": under par!"]
	var played := int(got.get("played", 0))
	if played > 1:
		how += "\n%d of the %d players who tried it today have solved it." % [int(got.get("solvers", 0)), played]
	var buttons := [["DONE", leave, UI.GREEN], ["COPY RESULT", func():
		DisplayServer.clipboard_set(result_text(got))
		UI.toast(screen.overlay, "Copied: paste it to a friend.", UI.GREEN)
		_paid.bind(got).call_deferred(), UI.BLUE]]
	if n > par:
		buttons.append(["PLAY IT AGAIN", _again, UI.GOLD])
	var dlg := UI.dialog(screen.overlay, "🧩 SOLVED!", how, buttons, UI.GOLD)
	var col: VBoxContainer = dlg.get_child(0).get_child(0)
	var reward: Dictionary = got.get("reward", {})
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 40)
	for x in [["karats", "%d KARAT", int(reward.get("karat", 0)), UI.GOLD], ["pack", "%d FREE PACK", int(reward.get("free_packs", 0)), UI.GREEN]]:
		if x[2] > 0:
			var prize := HBoxContainer.new()
			prize.add_theme_constant_override("separation", 12)
			prize.add_child(UI.icon(x[0], 76))
			var words := UI.label(x[1] % x[2], 34, x[3], true)
			prize.add_child(words)
			row.add_child(prize)
	if row.get_child_count() > 0:
		col.add_child(row)
		col.move_child(row, col.get_child_count() - 2)   # (over the buttons)
	var days := _week(int(got.get("streak", 1)))
	col.add_child(days)
	col.move_child(days, col.get_child_count() - 2)
	var p: Control = dlg.get_child(0)
	p.reset_size()
	p.position = (UI.frame() - p.get_combined_minimum_size()) / 2
	if int(reward.get("karat", 0)) > 0 and not info.has("paid"):
		info.paid = true
		Game.player.karat = int(got.get("karat", Game.player.get("karat", 0)))
		Game.player.free_packs = int(got.get("free_packs", Game.player.get("free_packs", 0)))
		Sfx.play("karat", 1.0, -2.0)


## Seven pips, one a day in a row: the seventh is a free pack.
func _week(streak: int) -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	var every := maxi(1, int(info.get("streak_days", 7)))
	var at := (streak - 1) % every + 1 if streak > 0 else 0
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 10)
	v.add_child(row)
	for i in every:
		var last := i == every - 1
		var pip := UI.icon("pack" if last else "puzzle", 48 if last else 38)
		pip.modulate = Color.WHITE if i < at else Color(0.35, 0.35, 0.45, 0.7)
		row.add_child(pip)
		if i == at - 1:
			pip.pivot_offset = Vector2.ONE * (24.0 if last else 19.0)
			var t := pip.create_tween()
			t.tween_property(pip, "scale", Vector2.ONE * 1.5, 0.12).set_delay(0.35)
			t.tween_property(pip, "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	var words := UI.label("%d day%s in a row" % [streak, "" if streak == 1 else "s"]
		+ ("  ·  the free pack is yours, and a new week begins" if at == every else "  ·  day %d brings a free pack" % every), 19, UI.MUTED)
	words.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(words)
	return v


## What COPY RESULT puts on the clipboard: how it went, not how it's done.
func result_text(got: Dictionary) -> String:
	var tries := int(info.get("tries", 0)) + 1
	return "AlleyWay Brawlers  ·  Daily Puzzle %s (%s)\nSolved in %d moves, try %d  ·  %d in a row\nhttps://alleywaybrawlers.com" % [
		str(info.get("day", "")), str(info.get("level", "")), int(got.get("moves", 0)), tries, int(got.get("streak", 1))]
