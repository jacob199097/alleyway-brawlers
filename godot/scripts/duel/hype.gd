extends Control
## Crowd Hype: how much of a show you're putting on, from D to S, beside the board in a 1v1 match. Combos, KOs,
## big hits, ambushes, promotions and awakenings raise it; repeating yourself is worth less, and it cools at the
## end of your turn. It changes no rule. The best rank reached pays a little Karat when the match ends: the server
## counts it itself, from the same events and numbers (hype_count.gd, backend/economy/hype.js, data/hype.json).
## duel.gd feeds it every event (feed) and reads the match's best (best_rank).
## (No class_name: a patch can't add one. Use preload.)

signal ranked_up(rank: int)
signal called_out(text: String, color: Color)

const Count := preload("res://scripts/duel/hype_count.gd")
## [letter, name, points it takes, colour]
static var RANKS: Array = Count.DATA.ranks.map(func(r): return [str(r.letter), str(r.name), float(r.points), Color(str(r.color))])
static var TOP := float(Count.DATA.top)
const BAR := Rect2(48, 128, 24, 270)
const AREA := Vector2(120, 440)

var _count := Count.new()
var _shown := 0.0
var _rank := 0
var _first_ko := false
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
	_gain.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT   # (beside the bar, where it has got to: _process)
	_gain.position = Vector2(BAR.end.x + 10.0, BAR.end.y - 24.0)
	_gain.size = Vector2(AREA.x - BAR.end.x, 24)
	_gain.modulate.a = 0.0


## What the match's best was, for the result screen: {letter, name, color}, or {} if nobody noticed.
func best_rank() -> Dictionary:
	return {} if _count.best == 0 else rank_of(RANKS[_count.best][0])


static func rank_of(letter: String) -> Dictionary:
	for x in RANKS:
		if x[0] == letter and letter != "":
			return {"letter": x[0], "name": x[1], "color": x[3]}
	return {}


## Every event of the match, as it plays.
func feed(ev: Dictionary) -> void:
	var gained := _count.track(ev)
	var mine := str(ev.get("side", "")) == "player"
	match str(ev.get("type", "")):
		"negated":
			if mine:
				called_out.emit("DENIED!", RANKS[3][3])
		"clash":
			if mine and Count.overkill(ev):
				called_out.emit("OVERKILL!", RANKS[4][3])
		"ko":
			if not mine and _count.kos >= 2:
				called_out.emit(["DOUBLE K.O.!", "TRIPLE K.O.!", "MASSACRE!"][mini(_count.kos - 2, 2)], RANKS[mini(_count.kos + 2, 5)][3])
			elif not mine and not _first_ko:
				called_out.emit("FIRST BLOOD!", RANKS[5][3])
			_first_ko = true
	if gained > 0.0:
		_show_gain(gained)
	_show_rank()


func _show_gain(amount: float) -> void:
	_gain_sum = (_gain_sum if _gain_tw and _gain_tw.is_running() else 0) + roundi(amount)
	_gain.text = "+%d" % _gain_sum
	if _gain_tw:
		_gain_tw.kill()
	_gain_tw = create_tween()
	_gain.modulate.a = 1.0
	_gain_tw.tween_interval(0.8)
	_gain_tw.tween_property(_gain, "modulate:a", 0.0, 0.4)


func _show_rank() -> void:
	var r := Count.rank_at(_count.points)
	if r == _rank:
		return
	var up := r > _rank
	_rank = r
	_letter.text = RANKS[r][0]
	_word.text = RANKS[r][1] if r > 0 else "HYPE"
	for l in [_letter, _word]:
		l.label_settings.font_color = RANKS[r][3].lightened(0.15)
	if up:
		_letter.scale = Vector2.ONE * 2.4
		create_tween().tween_property(_letter, "scale", Vector2.ONE, 0.4).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		ranked_up.emit(r)


func _process(delta: float) -> void:
	if absf(_shown - _count.points) > 0.5:
		_shown = lerpf(_shown, _count.points, minf(1.0, delta * 7.0))
		_gain.position.y = clampf(BAR.end.y - BAR.size.y * _shown / TOP - 12.0, BAR.position.y, BAR.end.y - 24.0)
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
