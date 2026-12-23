extends Control
## Crowd Hype: how much of a show you're putting on, from D to S, beside the board in a 1v1 match. Combos, KOs,
## big hits, ambushes, promotions and awakenings raise it; repeating yourself is worth less, and it cools at the
## end of your turn. Only for show: it changes no rule and pays nothing (the server never hears of it), so it
## needs no copy in the other engine. duel.gd feeds it every event (feed) and reads the match's best (best_rank).
## (No class_name: a patch can't add one. Use preload.)

signal ranked_up(rank: int)
signal called_out(text: String, color: Color)

## [letter, name, points it takes, colour]
const RANKS := [["", "", 0, Color("7d8597")], ["D", "NOTICED", 60, Color("8ecae6")], ["C", "HEATING UP", 150, Color("3ddc84")],
	["B", "ON FIRE", 270, Color("ffd166")], ["A", "UNSTOPPABLE", 420, Color("ff7b3a")], ["S", "ALLEY LEGEND", 600, Color("ff3d81")]]
const TOP := 700.0
const COOL := 0.72          # what's left of it after each of your turns
const BAR := Rect2(48, 128, 24, 270)
const AREA := Vector2(120, 440)

var points := 0.0
var best := 0               # the highest rank this match
var _shown := 0.0
var _rank := 0
var _seen := {}             # event kind -> times this turn (the same trick again is worth less)
var _kos := 0               # this turn
var _first_ko := false
var _low := false           # you were nearly out
var _letter: Label
var _word: Label
var _gain: Label
var _gain_sum := 0
var _gain_tw: Tween


func _init() -> void:
	size = AREA
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func setup(letter: Label, word: Label, gain: Label) -> void:
	_letter = letter
	_word = word
	_gain = gain
	for l in [letter, word, gain]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(l)
	_letter.position = Vector2(0, 14)
	_letter.size = Vector2(AREA.x, 104)
	_letter.pivot_offset = _letter.size / 2.0
	_word.position = Vector2(-20, 404)
	_word.size = Vector2(AREA.x + 40, 26)
	_word.text = "HYPE"
	_gain.position = Vector2(0, 106)
	_gain.size = Vector2(AREA.x, 24)
	_gain.modulate.a = 0.0


static func rank_at(p: float) -> int:
	var r := 0
	for i in RANKS.size():
		if p >= float(RANKS[i][2]):
			r = i
	return r


## What the match's best was, for the result screen: {letter, name, color}, or {} if nobody noticed.
func best_rank() -> Dictionary:
	return {} if best == 0 else {"letter": RANKS[best][0], "name": RANKS[best][1], "color": RANKS[best][3]}


## Every event of the match, as it plays.
func feed(ev: Dictionary) -> void:
	var side := str(ev.get("side", ""))
	var mine := side == "player"
	match str(ev.get("type", "")):
		"turn":
			_seen.clear()
			_kos = 0
			if not mine:   # (your turn is over: the crowd settles)
				_set_points(points * COOL)
		"summon":
			if mine and not (ev.get("card", {}) as Dictionary).get("face_down", false):
				_add("summon", 12 + 10 * maxi(0, int(ev.card.get("rarity", 1)) - 2))
		"hustle":
			if mine:
				_add("hustle", 16)
		"combo":
			if mine:
				_add("combo", 25 + 15 * int(ev.get("n", 2)))
		"ambush":
			if mine:
				_add("ambush", 55)
		"negated":
			if mine:
				_add("negated", 60)
				called_out.emit("DENIED!", RANKS[3][3])
		"promote":
			if mine:
				_add("promote", 60)
		"awaken":
			if mine:
				_add("awaken", 140)
		"heist":
			if mine:
				_add("heist", 35)
		"clash":
			if mine:
				_add("clash", 14)
				if int(ev.get("def", 0)) > 0 and int(ev.get("att", 0)) >= int(ev.def) * 2 and str(ev.get("vs", "")) in ["ATK", "DEF"]:
					_add("overkill", 40)
					called_out.emit("OVERKILL!", RANKS[4][3])
		"ko":
			if side == "opponent":
				_kos += 1
				_add("ko", 45 + 30 * (_kos - 1))
				if _kos >= 2:
					called_out.emit(["DOUBLE K.O.!", "TRIPLE K.O.!", "MASSACRE!"][mini(_kos - 2, 2)], RANKS[mini(_kos + 2, 5)][3])
				elif not _first_ko:
					called_out.emit("FIRST BLOOD!", RANKS[5][3])
				_first_ko = true
			elif mine:
				_first_ko = true
				_set_points(points - 15.0)
		"leader_down":
			if side == "opponent":
				_add("leader_down", 160)
		"damage":
			if side == "opponent":
				_add("damage", clampf(float(ev.get("amount", 0)) / 25.0, 5.0, 90.0))


func _add(kind: String, amount: float) -> void:
	var n := int(_seen.get(kind, 0))
	_seen[kind] = n + 1
	if kind != "ko":
		amount *= pow(0.6, n)
	if amount < 1.0:
		return
	_gain_sum = (_gain_sum if _gain_tw and _gain_tw.is_running() else 0) + roundi(amount)
	_gain.text = "+%d" % _gain_sum
	if _gain_tw:
		_gain_tw.kill()
	_gain_tw = create_tween()
	_gain.modulate.a = 1.0
	_gain_tw.tween_interval(0.8)
	_gain_tw.tween_property(_gain, "modulate:a", 0.0, 0.4)
	_set_points(points + amount)


func _set_points(p: float) -> void:
	points = clampf(p, 0.0, TOP)
	var r := rank_at(points)
	if r == _rank:
		return
	var up := r > _rank
	_rank = r
	_letter.text = RANKS[r][0]
	_word.text = RANKS[r][1] if r > 0 else "HYPE"
	for l in [_letter, _word]:
		l.label_settings.font_color = RANKS[r][3].lightened(0.15)
	if up:
		best = maxi(best, r)
		_letter.scale = Vector2.ONE * 2.4
		create_tween().tween_property(_letter, "scale", Vector2.ONE, 0.4).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		ranked_up.emit(r)


func _process(delta: float) -> void:
	if absf(_shown - points) > 0.5:
		_shown = lerpf(_shown, points, minf(1.0, delta * 7.0))
	queue_redraw()


func _draw() -> void:
	var col: Color = RANKS[_rank][3]
	var t := Time.get_ticks_msec() / 1000.0
	var live: float = Game.flash_level()
	draw_rect(BAR.grow(5), Color(0.02, 0.02, 0.06, 0.72))
	draw_rect(BAR.grow(5), Color(col, 0.35 + 0.1 * _rank), false, 2.0)
	var h := BAR.size.y * clampf(_shown / TOP, 0.0, 1.0)
	if h > 1.0:
		var top := BAR.end.y - h
		var hot := col.lightened(0.35)
		draw_polygon(PackedVector2Array([Vector2(BAR.position.x, top), Vector2(BAR.end.x, top), BAR.end, Vector2(BAR.position.x, BAR.end.y)]),
			PackedColorArray([hot, hot, col.darkened(0.55), col.darkened(0.55)]))
		if _rank >= 3 and live > 0.0:   # (from B up it burns)
			var tongues := PackedVector2Array([Vector2(BAR.position.x, top)])
			for i in 7:
				var x := BAR.position.x + BAR.size.x * (i + 0.5) / 7.0
				tongues.append(Vector2(x, top - (5.0 + 5.0 * (_rank - 2)) * (0.55 + 0.45 * sin(t * (7.0 + i) + i * 2.1)) if i % 2 == 0 else top - 1.0))
			tongues.append(Vector2(BAR.end.x, top))
			tongues.append(Vector2(BAR.end.x, top + 1.0))
			tongues.append(Vector2(BAR.position.x, top + 1.0))
			draw_colored_polygon(tongues, hot)
	for i in range(1, RANKS.size()):   # a notch for each rank
		var y: float = BAR.end.y - BAR.size.y * float(RANKS[i][2]) / TOP
		draw_line(Vector2(BAR.position.x - 5, y), Vector2(BAR.end.x + 5, y), Color(RANKS[i][3], 0.95 if _rank >= i else 0.4), 2.0)
