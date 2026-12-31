## A card's covers (backend/economy/variants.js): its picture in every printing, big when picked, to put on, take off, buy for
## Contraband or take with a free cover. Opened from the Card Library's big card and the shop's COVERS:
##   CoverPicker.open(self, card, copies)      changed: something was got, put on or taken off (Game.covers says what's worn)
## A Striver's covers are its whole line's: got, worn and sold for every level at once, at one price (line_of).
##   CoverPicker.spend(self, token, done)      a free cover, first: which card it goes on
extends ColorRect

signal changed

const CardSort := preload("res://scripts/ui/card_sort.gd")
const TileFill := preload("res://scripts/ui/tile_fill.gd")

var card := {}
var copies := 1              # how many of it (of a Striver: of any level of its line) they have (0: only a look)
var _pick := ""              # the style looked at ("": the card's own picture)
var _panel: Control
var _art: TextureRect
var _mat: ShaderMaterial
var _tiles := {}             # style → {tile, state, edge}
var _name: Label
var _about: Label
var _how: Label
var _acts: HBoxContainer
var _purse: Label
var _flip: Tween
var _tilt := Vector2.ZERO
var _busy := false


static func open(parent: Control, c: Dictionary, have := 1, style := "") -> Control:
	var v := new()
	v.card = CardDB.get_card(_id_of(c)) if not CardDB.get_card(_id_of(c)).is_empty() else c
	v.copies = have
	v._pick = style if style != "" else str(Game.covers.get(_id_of(c), ""))
	v.z_index = 70
	parent.add_child(v)
	return v


static func _id_of(c: Dictionary) -> String:
	return str(c.get("art_url", c.get("cardId", c.get("id", ""))))


## "both levels", "all 3 levels", "all 4 levels".
static func all_of(levels: int) -> String:
	return "both levels" if levels == 2 else "all %d levels" % levels


## The cards one cover of this one goes on: every level of a Striver's line, or just the card.
static func line_of(c: Dictionary) -> Array:
	var line := CardDB.striver_line(_id_of(c))
	return line if line.size() > 1 else [_id_of(c)]


## How many of a line's cards they have, going by a list of what they own (id → how many): any level will do for a cover.
static func have_of(c: Dictionary, count: Callable) -> int:
	return line_of(c).reduce(func(most, id): return maxi(most, int(count.call(id))), 0)


## The free covers a card may use, of one style ("" any).
static func free_for(c: Dictionary, style := "") -> Array:
	var clan := str(CardDB.get_card(_id_of(c)).get("clan", c.get("clan", "")))
	var out: Array = []
	for t in Game.variants.get("tokens", []):
		if t is Dictionary and (style == "" or str(t.get("style", "")) == style) and (t.get("clan") == null or str(t.clan) == clan) and not owns(_id_of(c), str(t.get("style", ""))):
			out.append(t)
	return out


static func owns(id: String, style: String) -> bool:
	return (Game.variants.get("owned", []) as Array).any(func(o): return o is Dictionary and str(o.get("card", "")) == id and str(o.get("style", "")) == style)


## What a cover of this style costs on this card today: [Contraband, its full price]. (A line goes by its rarest level.)
static func price(c: Dictionary, style: String) -> Array:
	var line := line_of(c)
	for f in Game.variants.get("featured", []):
		if f is Dictionary and str(f.get("card", "")) in line and str(f.get("style", "")) == style:
			return [int(f.price), int(f.full)]
	var rarity: int = line.reduce(func(most, id): return maxi(most, int(CardDB.get_card(id).get("rarity", c.get("rarity", 1)))), 1)
	var p := int(UI.CoverLook.data().get("price", {}).get(str(rarity), 0))
	return [p, p]


func _ready() -> void:
	color = Color(0, 0, 0, 0.82)
	size = UI.frame()
	set_meta("ui_dialog", true)
	set_meta("cancel", _close)
	focus_mode = Control.FOCUS_ALL
	grab_focus.call_deferred()
	var tall := UI.low(960, 836)
	var p := UI.panel(UI.GOLD, Color(0.035, 0.035, 0.08, 0.985))
	p.position = Vector2(200, (size.y - tall) / 2.0)
	p.size = Vector2(1520, tall)
	p.custom_minimum_size = p.size
	add_child(p)
	_panel = p
	var hold := Control.new()   # (placed by hand)
	hold.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(hold)
	# The card, big
	var ch := UI.low(690, 590)
	_art = UI.texture_rect(UI.card_art(card), Vector2(roundf(ch * 340.0 / 482.0), ch))
	_art.position = Vector2(34, UI.low(110, 90))
	_art.pivot_offset = _art.size / 2.0
	_mat = UI.card_material(_art.size, int(card.get("rarity", 1)), Game.anim_card(card), true)
	UI.cover_fx(_mat, _pick, card)
	_art.material = _mat
	hold.add_child(_art)
	_purse = UI.label("", 20, UI.PURPLE, true)
	_purse.position = Vector2(34, tall - 62)
	_purse.size = Vector2(_art.size.x, 30)
	_purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hold.add_child(_purse)
	var x := _art.size.x + 80.0
	var wide := 1486.0 - x - 20.0
	var title := UI.panel_title("VARIANT COVERS", 44, UI.GOLD, 620.0)
	title.position = Vector2(0, 8)
	title.size = Vector2(1492, 60)
	hold.add_child(title)
	var who := UI.label(str(card.get("name", "?")).to_upper(), 30, UI.rarity_color(card.get("rarity")), true)
	who.position = Vector2(x, UI.low(104, 86))
	hold.add_child(who)
	# Every printing, small, in two rows
	var n: int = UI.CoverLook.data().get("styles", {}).size() + 1
	var across := ceili(n / 2.0)
	var step: float = wide / across
	var tw := minf(step - 14.0, UI.low(118, 96))
	var th := roundf(tw * 482.0 / 340.0)
	var ty := UI.low(158, 132)
	var down := th + 60.0
	var i := 0
	for style: String in [""] + UI.CoverLook.data().get("styles", {}).keys():
		_tiles[style] = _tile(hold, style, Rect2(x + (i % across) * step + (step - tw) / 2.0, ty + (i / across) * down, tw, th), step - 6.0)
		i += 1
	var y := ty + 2.0 * down + 2.0
	_name = UI.label("", 44, Color.WHITE, true)
	_name.position = Vector2(x, y)
	hold.add_child(_name)
	_about = UI.label("", 22, Color(0.88, 0.88, 0.95))
	_about.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_about.position = Vector2(x, y + 56)
	_about.size = Vector2(wide, 30)
	hold.add_child(_about)
	_how = UI.label("", 18, UI.MUTED)
	_how.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_how.position = Vector2(x, y + 90)
	_how.custom_minimum_size = Vector2(wide, 0)
	_how.size = Vector2(wide, 120)
	hold.add_child(_how)
	_acts = HBoxContainer.new()
	_acts.add_theme_constant_override("separation", 16)
	_acts.position = Vector2(x, tall - 104)
	hold.add_child(_acts)
	_show(false)
	UI.pop_open(p, self)
	Sfx.play("phase", 0.9, -8.0)


## One printing of them: the card in it, its name (in so much room), and where the player stands with it.
func _tile(hold: Control, style: String, at: Rect2, room: float) -> Dictionary:
	var edge := Panel.new()   # (lit when it's the one looked at)
	edge.position = at.position - Vector2(6, 6)
	edge.size = at.size + Vector2(12, 12)
	edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hold.add_child(edge)
	var pic := UI.texture_rect(UI.card_art(card), at.size)
	pic.position = at.position
	pic.pivot_offset = at.size / 2.0
	var m := UI.card_material(at.size, int(card.get("rarity", 1)), {}, false)
	UI.cover_fx(m, style, card)
	pic.material = m
	pic.mouse_filter = Control.MOUSE_FILTER_STOP
	pic.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	pic.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and _pick != style:
			_pick = style
			_show())
	pic.mouse_entered.connect(func():
		Sfx.play("hover", 0.95, -8.0)
		pic.create_tween().tween_property(pic, "scale", Vector2.ONE * 1.05, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
	pic.mouse_exited.connect(func(): pic.create_tween().tween_property(pic, "scale", Vector2.ONE, 0.12))
	hold.add_child(pic)
	var words: Array = []
	for w in [[UI.CoverLook.title(style).to_upper() if style != "" else "ORIGINAL", 18, Color.WHITE, 6.0], ["", 16, UI.MUTED, 28.0]]:
		var l := UI.label(w[0], w[1], w[2], true)
		l.position = Vector2(at.get_center().x - room / 2.0, at.end.y + w[3])
		l.size = Vector2(room, 24)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		hold.add_child(l)
		words.append(l)
	return {"tile": pic, "state": words[1], "edge": edge}


func _worn() -> String:
	return str(Game.covers.get(_id_of(card), ""))


## The picked printing on the big card (turned over to it), what it is and what can be done about it.
func _show(turn := true) -> void:
	var id := _id_of(card)
	var on := _worn()
	for style in _tiles:
		var t: Dictionary = _tiles[style]
		var st := UI.CoverLook.style(style)
		var col := Color(str(st.get("color", "#ffffff"))) if style != "" else Color(0.75, 0.8, 0.95)
		(t.edge as Panel).add_theme_stylebox_override("panel", UI.box(Color(col, 0.16) if style == _pick else Color(0, 0, 0, 0), Color(col, 1.0 if style == _pick else 0.0), 3, 10))
		var says := ""
		var tint := UI.MUTED
		if style == on:
			says = "ON THE CARD"
			tint = UI.GREEN
		elif style == "" or owns(id, style):
			says = "YOURS"
			tint = UI.BLUE
		elif not free_for(card, style).is_empty():
			says = "1 FREE"
			tint = UI.GOLD
		elif st.get("buy", false):
			says = "%d CB" % price(card, style)[0]
			tint = UI.PURPLE
		else:
			says = "EARNED"
		(t.state as Label).text = says
		(t.state as Label).label_settings.font_color = tint
	var look := UI.CoverLook.style(_pick)
	_name.text = UI.CoverLook.title(_pick).to_upper() if _pick != "" else "ORIGINAL"
	_name.label_settings.font_color = Color(str(look.get("color", "#ffffff")))
	_about.text = str(look.get("about", "")) if _pick != "" else "The picture it came with."
	var levels := line_of(card).size()
	_how.text = _ways(_pick) if _pick != "" and not owns(id, _pick) else ("Every copy of the card wears its cover, in your collection and in your matches. Your opponents see it too." if levels == 1 \
		else "%s levels of the line wear it together, every copy of them, in your collection and in your matches. Your opponents see it too." % ("Both" if levels == 2 else "All %d" % levels))
	_purse.text = "YOU HAVE %d CONTRABAND" % int(Game.player.get("contraband", 0))
	for b in _acts.get_children():
		b.queue_free()
	if _pick == on:
		if _pick != "":
			_act("TAKE IT OFF", _wear.bind(""), UI.STEEL)
	elif _pick == "" or owns(id, _pick):
		_act("PUT IT ON" if _pick != "" else "WEAR THE ORIGINAL", _wear.bind(_pick), UI.GREEN)
	else:
		var free := free_for(card, _pick)
		if not free.is_empty():
			_act("🎁 USE A FREE COVER", _claim.bind(free[0]), UI.GOLD, copies > 0)
		if look.get("buy", false):
			var cost := price(card, _pick)
			_act("💼 BUY  ·  %d CB" % cost[0], _buy.bind(cost[0]), UI.PURPLE, copies > 0 and int(Game.player.get("contraband", 0)) >= cost[0])
	_act("CLOSE", _close, UI.BLUE)
	if turn:
		Sfx.play("flip", 1.0, -4.0)
		if _flip:
			_flip.kill()
		_flip = create_tween()
		_flip.tween_method(_turn, 0.0, 90.0, 0.11).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		_flip.tween_callback(func(): UI.cover_fx(_mat, _pick, card))
		_flip.tween_method(_turn, -90.0, 0.0, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _turn(deg: float) -> void:
	_mat.set_shader_parameter("y_rot", deg)


## How this cover is come by, in words.
func _ways(style: String) -> String:
	var out: Array = []
	var levels := line_of(card).size()
	if copies <= 0:
		out.append("Find or craft this card first: a cover is for a card you have." if levels == 1 else "Find or craft one of its levels first: a cover is for a card you have.")
	if levels > 1:
		out.append("One cover does the whole line: %s wear it." % all_of(levels))
	var look := UI.CoverLook.style(style)
	if look.get("buy", false):
		var cost := price(card, style)
		if int(Game.player.get("contraband", 0)) < cost[0]:
			out.append("You need %d more Contraband for it." % (cost[0] - int(Game.player.get("contraband", 0))))
		elif cost[0] < cost[1]:
			out.append("In the shop today: %d Contraband in place of %d." % [cost[0], cost[1]])
	var clan := str(CardDB.get_card(_id_of(card)).get("clan", ""))
	var earn: Array = []
	for lv in UI.CoverLook.data().get("mastery", {}):
		if str(UI.CoverLook.data().mastery[lv]) == style and clan != "neutral":
			earn.append("%s Mastery %s" % [str(CardDB.clan(clan).get("name", clan.capitalize())), lv])
	for w in Game.variants.get("ways", []):
		if w is Dictionary and str(w.get("style", "")) == style and (w.get("clan") == null or str(w.clan) == clan):
			earn.append("“%s”" % str(w.get("name", "")))
	if not earn.is_empty():
		out.append("A free one comes with: %s." % "  ·  ".join(earn))
	return "\n".join(out)


func _act(text: String, what: Callable, col: Color, on := true) -> void:
	var b := UI.button(text, what, Vector2(200 if text == "CLOSE" else 300, 64), col)
	b.disabled = not on
	_acts.add_child(b)


func _send(path: String, body: Dictionary) -> bool:
	if _busy:
		return false
	_busy = true
	var r := await Api.request("POST", "/api/variants/" + path, body)
	_busy = false
	if not is_inside_tree():
		return false
	if not r.ok or not r.data is Dictionary:
		UI.toast(self, r.error if not r.ok else "Something went wrong. Try again.", UI.RED)
		return false
	Game.take_covers(r.data)
	if r.data.has("contraband"):
		Game.player.contraband = int(r.data.contraband)
	changed.emit()
	return true


func _wear(style: String) -> void:
	if await _send("wear", {"card": _id_of(card), "style": style if style != "" else null}):
		_pick = style
		Sfx.play("promote" if style != "" else "flip", 1.25, -5.0)
		_show(style == "")
		_flash(Color(str(UI.CoverLook.style(style).get("color", "#ffffff"))), false)


func _buy(cost: int) -> void:
	UI.dialog(self, "BUY THIS COVER?", "The %s %s for %d Contraband. It goes on %s at once, and it's yours for good." % [
		UI.CoverLook.title(_pick), str(card.get("name", "?")), cost, _onto()], [["BUY IT", func():
			if await _send("buy", {"card": _id_of(card), "style": _pick}):
				_got(), UI.PURPLE],
		["CANCEL", func(): grab_focus()]], UI.PURPLE)


func _onto() -> String:
	var levels := line_of(card).size()
	return "the card" if levels == 1 else "%s of the line" % all_of(levels)


func _claim(token: Dictionary) -> void:
	UI.dialog(self, "USE A FREE COVER?", "The %s %s, with the free cover from %s. It goes on %s at once, and it's yours for good." % [
		UI.CoverLook.title(_pick), str(card.get("name", "?")), str(token.get("name", "?")), _onto()], [["USE IT", func():
			if await _send("claim", {"card": _id_of(card), "token": str(token.get("source", ""))}):
				_got(), UI.GOLD],
		["CANCEL", func(): grab_focus()]], UI.GOLD)


## A new cover: it lands on the card.
func _got() -> void:
	_show(false)
	UI.cover_fx(_mat, _pick, card)
	Sfx.play("new_card", 1.0)
	Sfx.play("reveal_epic", 1.1, -4.0)
	_flash(Color(str(UI.CoverLook.style(_pick).get("color", "#ffffff"))), true)
	grab_focus()


func _flash(col: Color, big: bool) -> void:
	var t := _art.create_tween()
	t.tween_property(_art, "scale", Vector2.ONE * (1.08 if big else 1.03), 0.1).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_property(_art, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var glow := _art.create_tween()
	_art.self_modulate = Color(2.6, 2.6, 2.6) if big else Color(1.5, 1.5, 1.5)
	glow.tween_property(_art, "self_modulate", Color.WHITE, 0.5 if big else 0.25)
	if not big or Game.mobile() and Game.battery_saver():
		return
	var p := CPUParticles2D.new()
	p.position = _art.position + _art.size / 2.0
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = _art.size * 0.46
	p.one_shot = true
	p.explosiveness = 0.92
	p.amount = 90
	p.lifetime = 1.1
	p.direction = Vector2(0, -1)
	p.spread = 180.0
	p.initial_velocity_min = 120.0
	p.initial_velocity_max = 520.0
	p.gravity = Vector2(0, 420)
	p.scale_amount_min = 2.0
	p.scale_amount_max = 6.0
	p.color = col.lightened(0.25)
	_art.get_parent().add_child(p)
	p.emitting = true
	UI.later(p, 1.6, p.queue_free)


func _process(delta: float) -> void:   # (it leans toward the pointer and catches the light)
	if _mat == null or _flip and _flip.is_running():
		return
	var t := Time.get_ticks_msec() / 1000.0
	var target := Vector2(sin(t * 0.7) * 4.0, cos(t * 0.53) * 3.0)
	var m := (Game.pad.pointer(self) - _art.get_global_rect().get_center()) / (_art.size * 0.6)
	if absf(m.x) < 1.0 and absf(m.y) < 1.0:
		target = Vector2(-m.x, m.y) * 12.0
	_tilt = _tilt.lerp(target, 1.0 - exp(-8.0 * delta))
	_mat.set_shader_parameter("y_rot", _tilt.x)
	_mat.set_shader_parameter("x_rot", _tilt.y)
	_mat.set_shader_parameter("glare", clampf(_tilt.length() / 14.0, 0.0, 1.0))


func _gui_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
		accept_event()
		_close()


func _close() -> void:
	UI.pop_close(self, _panel)


## A free cover (one of Game.variants.tokens): the cards of theirs it can go on, each already in it; picking one opens its covers.
static func spend(parent: Control, token: Dictionary, done := Callable()) -> void:
	var r := await Api.request("GET", "/api/profile/inventory")
	if not is_instance_valid(parent) or not parent.is_inside_tree():
		return
	if not r.ok or not (r.data is Array):
		UI.toast(parent, "Your cards couldn't be loaded.", UI.RED)
		return
	var style := str(token.get("style", ""))
	var cards := {}
	for it in r.data:
		var c := CardDB.get_card(str(it.get("art_url", "")))
		if not c.is_empty() and not c.get("token", false) and int(it.get("quantity", 1)) > 0 and (token.get("clan") == null or str(c.get("clan", "")) == str(token.clan)) \
				and not owns(str(c.id), style):
			cards[str(c.id)] = c
	var list: Array = cards.values()
	list = CardSort.sorted(list, "rarity")
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.82)
	veil.size = UI.frame()
	veil.z_index = 60
	parent.add_child(veil)
	var col := Color(str(UI.CoverLook.style(style).get("color", "#ffd060")))
	var p := UI.panel(col, Color(0.035, 0.035, 0.08, 0.985))
	p.position = Vector2(210, UI.low(70, 16))
	p.custom_minimum_size = Vector2(1500, 0)
	veil.add_child(p)
	var close := func(): UI.pop_close(veil, p)
	veil.set_meta("ui_dialog", true)
	veil.set_meta("cancel", close)
	veil.focus_mode = Control.FOCUS_ALL
	veil.gui_input.connect(func(e):
		if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
			veil.accept_event()
			close.call())
	veil.grab_focus.call_deferred()
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	p.add_child(box)
	box.add_child(UI.panel_title("A FREE %s COVER" % UI.CoverLook.title(style).to_upper(), 40, col, 560.0))
	var sub := UI.label("From %s. Pick %s card to wear it." % [str(token.get("name", "?")),
		"a" if token.get("clan") == null else "one %s" % str(CardDB.clan(str(token.clan)).get("name", token.clan))], 20, UI.MUTED)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(sub)
	var search := LineEdit.new()
	search.placeholder_text = "Search your cards"
	search.clear_button_enabled = true
	search.custom_minimum_size = Vector2(500, 46)
	search.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	box.add_child(search)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1440, UI.low(640, 470))
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)
	var grid := GridContainer.new()
	grid.columns = 9
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 14)
	scroll.add_child(UI.headroom(grid))
	var tile := func(c: Dictionary) -> Control:
		var t := CardTile.make((c as Dictionary).merged({"cover": style}, true), Vector2(144, 204))
		t.pressed.connect(func(_t):
			var picker := open(parent, c, 1, style)
			picker.changed.connect(func():
				if is_instance_valid(veil):
					veil.queue_free()
				if done.is_valid():
					done.call()))
		t.zoomed.connect(func(tt): UI.card_zoom(parent, tt.card))
		return t
	if list.is_empty():
		grid.columns = 1
		grid.add_child(UI.label("No card of yours can wear it yet.", 24, UI.MUTED))
		search.visible = false
	search.text_changed.connect(func(q: String):
		scroll.scroll_vertical = 0
		TileFill.into(grid, list.filter(func(c): return CardDB.search_hit(c, q)), tile, Vector2(144, 204), false))
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(row)
	row.add_child(UI.button("CLOSE", close, Vector2(220, 56)))
	UI.pop_open(p, veil)
	if not list.is_empty():
		TileFill.into(grid, list, tile, Vector2(144, 204))
