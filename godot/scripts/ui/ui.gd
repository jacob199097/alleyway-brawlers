class_name UI
extends RefCounted
## Shared look and building blocks for the menu screens: theme, labels, buttons, panels,
## backgrounds, toasts, dialogs and the card zoom.

const BLUE := Color("4cc9f0")
const RED := Color("e63946")
const GOLD := Color("ffc857")
const GREEN := Color("4caf50")
const PURPLE := Color("e040fb")
const INK := Color(0.03, 0.03, 0.08, 0.92)
const MUTED := Color(0.62, 0.66, 0.82)
## The look (scripts/ui/plate.gd draws it): panels are dark machined plates with cut corners, lit from above;
## buttons are the same plate with a bar of their colour along the bottom; headings are white, their colour
## kept for a rule or a chip beside them. STEEL is the plates' own cool edge.
const STEEL := Color(0.56, 0.66, 1.0, 0.26)
const PLATE := Color(0.045, 0.05, 0.105, 0.94)
const TEXT := Color(0.93, 0.95, 1.0)
const HOVER := Color(0.8, 0.9, 1.0, 0.95)   # (the edge of whatever the pointer is over)

## Same names and colours as the Card Forge (RARITY there)
const RARITY_COLOR := {1: Color("a3a3a3"), 2: Color("62b86c"), 3: Color("4f93e3"), 4: Color("a56be3"), 5: Color("eab33a")}
const RARITY_LABEL := {1: "Common", 2: "Uncommon", 3: "Rare", 4: "Epic", 5: "Legendary"}
const TITLES := [[1, "Street Prospect"], [5, "Alley Runner"], [10, "Corner Hustler"], [15, "Turf Brawler"],
	[20, "Made Enforcer"], [25, "Shot Caller"], [30, "District Fixer"], [35, "Crew Chief"],
	[40, "Underboss"], [45, "Syndicate Kingpin"], [50, "King of the Streets"]]
const TYPE_NAMES := {"gang_member": "CHARACTER", "hustle": "HUSTLE", "ambush": "AMBUSH", "leader": "LEADER"}

const LivingBackground := preload("res://scripts/ui/living_bg.gd")
const Keywords := preload("res://scripts/keywords.gd")
const Holiday := preload("res://scripts/holiday.gd")   # (the time of the year: its own menu backdrop)
const Plate := preload("res://scripts/ui/plate.gd")   # (the panel and button look)

static var _font: Font
static var _fonts := {}
static var _theme: Theme
static var _tex := {}
static var _big := {}   # a room's or an arena's picture (its path) -> how much memory it takes, in MB; the one used last at the end (tex)
const KEEP_MB := 230.0
const KEEP_MB_PHONE := 60.0
## The big backdrops (arenas, turf map) are .jpg upscales, drawn in their pictures' original pixels
## (1536 wide): arena fx, slots and turf markers are placed in those
const BACKDROP_W := 1536


## The game's own fonts (res://fonts, Open Font Licence): the same on Windows, Mac and Android. Two faces:
## one display font, Barlow Condensed, and one body font, Barlow. Signs a font lacks (★, ▶) come from the system's.
##   heading: the display font, bold, a touch of space between the letters (buttons, headings, numbers;
##            "label" is the same)
##   title:   the display font's extra-bold italic cut (screen titles, banners, call-outs)
##   body:    the body font, for reading ("strong" is the same)
static func font_of(kind: String) -> Font:
	if _fonts.has(kind):
		return _fonts[kind]
	var files := {"heading": "BarlowCondensed-Bold", "title": "BarlowCondensed-ExtraBoldItalic", "label": "BarlowCondensed-Bold",
		"body": "Barlow-Medium", "strong": "Barlow-Medium"}
	var path := "res://fonts/%s.ttf" % files.get(kind, "Barlow-Medium")
	var f: Font = null
	if ResourceLoader.exists(path):
		var file: Font = load(path)
		if kind in ["heading", "title", "label"]:
			var v := FontVariation.new()
			v.base_font = file
			v.spacing_glyph = 1
			f = v
		else:
			f = file
	if f == null:   # (not imported yet: the system's, as before)
		var sys := SystemFont.new()
		sys.font_names = PackedStringArray(["Impact", "Arial Black", "Arial"] if kind in ["heading", "title", "label"] else ["Segoe UI", "Helvetica Neue", "Arial"])
		f = sys
	_fonts[kind] = f
	return f


static func font() -> Font:
	if _font == null:
		_font = font_of("heading")
	return _font


static func theme() -> Theme:
	if _theme:
		return _theme
	var th := Theme.new()
	th.default_font = font_of("body")
	th.default_font_size = 20
	th.set_stylebox("panel", "Panel", _shadowed(box(PLATE, STEEL, 2, 10)))
	th.set_stylebox("panel", "PanelContainer", _shadowed(box(PLATE, STEEL, 2, 10)))
	for state in ["normal", "hover", "pressed", "disabled"]:
		th.set_stylebox(state, "Button", button_box(BLUE, state))
	th.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	th.set_color("font_color", "Button", TEXT)
	th.set_color("font_hover_color", "Button", Color.WHITE)
	th.set_color("font_pressed_color", "Button", Color(0.8, 0.93, 1.0))
	th.set_color("font_focus_color", "Button", Color.WHITE)
	th.set_color("font_disabled_color", "Button", Color(1, 1, 1, 0.3))
	th.set_color("font_outline_color", "Button", Color(0, 0, 0, 0.5))
	th.set_constant("outline_size", "Button", 2)
	th.set_font("font", "Button", font())
	th.set_font_size("font_size", "Button", 22)
	var field := box(Color(0.02, 0.025, 0.06, 0.96), Color(STEEL, 0.4), 2, 6)
	field.depth = -0.6   # (a field is sunk: darker at the top)
	field.trim = false
	th.set_stylebox("normal", "LineEdit", field)
	var field_on: Plate = field.duplicate()
	field_on.border_color = BLUE
	th.set_stylebox("focus", "LineEdit", _glow(field_on, BLUE, 0.5))
	th.set_font_size("font_size", "LineEdit", 22)
	th.set_color("font_placeholder_color", "LineEdit", Color(1, 1, 1, 0.35))
	th.set_color("default_color", "RichTextLabel", Color(0.9, 0.9, 1.0))
	th.set_font_size("normal_font_size", "RichTextLabel", text_size(20 if Game.mobile() else 18))
	var track := box(Color(0.5, 0.58, 0.9, 0.16), Color(0, 0, 0, 0), 0, 6)
	track.content_margin_top = 6
	track.content_margin_bottom = 6
	th.set_stylebox("slider", "HSlider", track)
	var filled := box(BLUE, Color(0, 0, 0, 0), 0, 6)
	filled.content_margin_top = 6
	filled.content_margin_bottom = 6
	th.set_stylebox("grabber_area", "HSlider", filled)
	th.set_stylebox("grabber_area_highlight", "HSlider", filled)
	var grab := box(Color(BLUE, 0.5), Color(0, 0, 0, 0), 0, 4)
	th.set_stylebox("grabber", "VScrollBar", grab)
	th.set_stylebox("grabber_highlight", "VScrollBar", box(BLUE, Color(0, 0, 0, 0), 0, 4))
	th.set_stylebox("scroll", "VScrollBar", box(Color(1, 1, 1, 0.05), Color(0, 0, 0, 0), 0, 4))
	# Tooltips: a dark slip with a cool edge, not the engine's grey box
	var tip := box(Color(0.035, 0.04, 0.09, 0.97), Color(STEEL, 0.5), 1, 6)
	tip.trim = false
	tip.shadow_color = Color(0, 0, 0, 0.5)
	tip.shadow_size = 8
	tip.shadow_offset = Vector2(0, 3)
	th.set_stylebox("panel", "TooltipPanel", tip)
	th.set_color("font_color", "TooltipLabel", Color(0.92, 0.92, 1.0))
	th.set_font_size("font_size", "TooltipLabel", text_size(18))
	# Dropdown menus in the same look
	th.set_stylebox("panel", "PopupMenu", _shadowed(box(Color(0.04, 0.045, 0.1, 0.98), Color(STEEL, 0.45), 2, 8)))
	th.set_stylebox("hover", "PopupMenu", box(Color(BLUE, 0.22), Color(0, 0, 0, 0), 0, 3))
	th.set_color("font_hover_color", "PopupMenu", Color.WHITE)
	_theme = th
	return th


## A soft drop shadow under a box.
static func _shadowed(sb: Plate) -> Plate:
	sb.shadow_color = Color(0, 0, 0, 0.5)
	sb.shadow_size = 12
	sb.shadow_offset = Vector2(0, 5)
	return sb


## A neon glow around a box, in its accent colour.
static func _glow(sb: Plate, color: Color, strength := 1.0) -> Plate:
	sb.shadow_color = Color(color, 0.3 * strength)
	sb.shadow_size = int(18 * strength)
	sb.shadow_offset = Vector2.ZERO
	return sb


## A button's plate in one of its states ("normal", "hover", "pressed", "disabled"), in its colour: dark
## steel with a hint of the colour, the colour itself kept for the edge and the bar along the bottom.
## on: a chosen tab or option (lit, as if held down).
static func button_box(accent: Color, state := "normal", on := false) -> Plate:
	var base := Color(0.075, 0.09, 0.17)
	var sb: Plate
	match state:
		"hover":
			sb = _glow(box(base.lerp(accent, 0.3), Color(accent.lightened(0.35), 1.0), 2, 8), accent, 0.75)
			sb.bar = 4.0
		"pressed":
			sb = _glow(box(base.lerp(accent, 0.12).darkened(0.25), accent, 2, 8), accent, 0.4)
			sb.bar = 2.0
		"disabled":
			sb = box(Color(0.05, 0.055, 0.1, 0.9), Color(1, 1, 1, 0.09), 2, 8)
			sb.trim = false
			sb.depth = 0.4
		_:
			sb = _shadowed(box(base.lerp(accent, 0.13), Color(accent, 0.62), 2, 8))
			sb.shadow_size = 8
			sb.shadow_offset = Vector2(0, 3)
			sb.bar = 3.0
	if on and state != "disabled":
		sb.bg_color = base.lerp(accent, 0.36)
		sb.border_color = Color(accent.lightened(0.2), 1.0)
		sb.bar = 4.0
		_glow(sb, accent, 0.55)
	return sb


## Gives a button its colour (every state), or marks it as the chosen one of a row (on).
static func tint_button(b: Button, accent: Color, on := false) -> void:
	for state in ["normal", "hover", "pressed", "disabled"]:
		b.add_theme_stylebox_override(state, button_box(accent, state, on))
	b.add_theme_color_override("font_color", Color.WHITE if on else TEXT)


## Makes a button one of a row where one is open: it stays lit while it's the one (its pressed state).
static func tab(b: Button, accent := BLUE) -> Button:
	b.toggle_mode = true
	b.add_theme_stylebox_override("pressed", button_box(accent, "normal", true))
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	return b


## Hover and press feel for any button: it grows a touch and ticks on hover, squashes on
## press, and springs back on release.
static func juice(b: BaseButton) -> void:
	b.resized.connect(func(): b.pivot_offset = b.size / 2)
	b.pivot_offset = b.size / 2
	var to := func(s: float, secs: float):
		var t := b.create_tween()
		t.tween_property(b, "scale", Vector2.ONE * s, secs).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	b.mouse_entered.connect(func():
		if not b.disabled:
			Sfx.play("hover", randf_range(0.96, 1.04), -6.0)
			to.call(1.04, 0.12))
	b.mouse_exited.connect(func(): to.call(1.0, 0.14))
	b.button_down.connect(func(): to.call(0.95, 0.06))
	b.button_up.connect(func(): to.call(1.04 if b.is_hovered() else 1.0, 0.18))


static func box(bg: Color, border: Color, width := 2, radius := 10) -> Plate:
	var sb := Plate.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.border_width = minf(width, 1.5) if width > 0 else 0.0   # (a fine edge: the plate's light does the rest)
	sb.radius = radius
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	return sb


## A hint written for the mouse, in a phone's words (scripts/touch.gd: a held finger is the right-click).
static func touch_words(text: String) -> String:
	if not Game.mobile():
		return text
	for w in [["Right-click", "Hold"], ["right-click", "hold"], ["Hover", "Tap"], ["hover", "tap"],
			["Scroll to zoom", "Pinch to zoom"], ["Click", "Tap"], ["click", "tap"]]:
		text = text.replace(w[0], w[1])
	return text


## Settings → Accessibility → Text Size: how much reading text and small print grow (Normal, Large, Larger)
const TEXT_SCALES := [1.0, 1.15, 1.3]
## Text this size and up (headings, big numbers) stays as it is, so the layouts hold
const TEXT_SCALE_BELOW := 28


## A text size with Text Size (and a phone's small screen) applied: small print and reading text grow,
## headings don't. Every label goes through it; set sizes of reading text (card text, the battle log,
## mail, How to Play) call it too.
## `phone`: false where the size already has a phone's own (21 if phone else 16).
## The type scale: text sizes up to 54 snap down onto these steps (UI.label, the duel's labels, the theme), so
## every screen shares the same handful of sizes; bigger display numbers keep their own. Text Size and a phone's
## bigger small print apply after it (text_size).
const TYPE_SCALE := [12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 34, 40, 44, 48, 54]


static func type_size(px: int) -> int:
	if px < TYPE_SCALE[0] or px > TYPE_SCALE[-1]:
		return px
	var best: int = TYPE_SCALE[0]
	for step in TYPE_SCALE:
		if step <= px:
			best = step
	return best


static func text_size(px: int, phone := true) -> int:
	if phone and px < 20 and Game.mobile():   # (small print a little bigger on a phone's small screen)
		px = mini(px + 3, 20)
	var step := clampi(int(Game.settings.get("text_size", 0)), 0, TEXT_SCALES.size() - 1)
	if px < TEXT_SCALE_BELOW and step > 0:
		px = mini(roundi(px * TEXT_SCALES[step]), TEXT_SCALE_BELOW - 1)
	return px


## Text Size changed: the next screens are built with the new theme (the one open keeps its own).
static func reset_theme() -> void:
	_theme = null


static func label(text: String, font_size := 20, color := Color.WHITE, heading := false) -> Label:
	var l := Label.new()
	l.text = text
	var ls := LabelSettings.new()
	if heading:
		ls.font = font()
	font_size = text_size(type_size(font_size))
	ls.font_size = font_size
	ls.font_color = color
	# A fine dark edge and a shadow under it: readable over the art without the text looking stencilled
	ls.outline_size = clampi(font_size / 9, 2, 6)
	ls.outline_color = Color(0.0, 0.0, 0.03, 0.62)
	ls.shadow_size = 0
	ls.shadow_color = Color(0, 0, 0, 0.55)
	ls.shadow_offset = Vector2(0, maxf(1.5, font_size / 16.0))
	l.label_settings = ls
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


static func button(text: String, on_press: Callable, size := Vector2(240, 56), accent := BLUE) -> Button:
	var b := Button.new()
	b.custom_minimum_size = size
	say(b, text)
	if accent != BLUE:
		tint_button(b, accent)
	juice(b)
	b.pressed.connect(func():
		Sfx.play("click")
		on_press.call())
	return b


## The game's pictures of things: a coin, a lock, a trophy ... (made in Blender: tools/blender/render_icons.py -> assets/icons).
## Words that begin with one of these signs get its picture instead of it: on buttons, in dialogs' headings, in a sign_line.
const SIGNS := {"⚔": "clash", "🏆": "cup_gold", "🎁": "pack", "👑": "crown", "👤": "person", "💬": "chat", "👥": "crew", "🔒": "lock",
	"🗺": "turf", "📖": "story", "📜": "contract", "🛡": "shield", "⚡": "bolt", "★": "star", "🪙": "karat", "💼": "contraband", "💎": "dust", "🧩": "puzzle", "👻": "ghost", "🎄": "gift", "🎃": "pumpkin"}


## What some words are about (the first of these that's in them): the picture for a note, a message, an achievement.
const ABOUT := [["halloween", "pumpkin"], ["pumpkin", "pumpkin"], ["winter event", "gift"], ["a present", "gift"], ["ghost", "ghost"], ["puzzle", "puzzle"], ["story", "story"], ["campaign", "story"], ["mission", "story"], ["turf", "turf"], ["crew", "crew"],
	["friend", "person"], ["profile", "person"], ["chat", "chat"], ["message", "chat"], ["contract", "contract"], ["quest", "contract"], ["season", "crown"],
	["leader", "crown"], ["legendary", "crown"], ["achievement", "cup_gold"], ["ranked", "cup_gold"], ["win ", "cup_gold"], ["won ", "cup_gold"], ["pack", "pack"],
	["dust", "dust"], ["craft", "dust"], ["scrap", "dust"], ["contraband", "contraband"], ["karat", "karats"], ["auction", "karats"], ["sold", "karats"],
	["veteran", "star"], ["animated", "star"], ["level", "star"], ["shield", "shield"], ["fix", "shield"], ["deck", "clash"], ["attack", "clash"],
	["match", "clash"], ["arena", "clash"], ["ko", "clash"], ["card", "pack"]]


static func about(text: String, otherwise := "bolt") -> String:
	var low := " %s " % text.to_lower()
	for a in ABOUT:
		if low.contains(a[0]):
			return a[1]
	return otherwise


## A picture of one of them, this big (null if there's none).
static func icon(what: String, px: float) -> TextureRect:
	var t := tex("icons/%s.png" % what)
	if t == null:
		return null
	var r := texture_rect(t, Vector2(px, px))
	r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	r.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	r.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	r.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	return r


## The sign some words begin with, as the name of its picture ("" if they don't), and the words without it.
static func signed(text: String) -> Array:
	var s := text.strip_edges()
	if s != "" and SIGNS.has(s[0]) and tex("icons/%s.png" % SIGNS[s[0]]):
		return [SIGNS[s[0]], s.substr(1).strip_edges()]
	return ["", text]


## What a button says, a sign in front as its picture.
static func say(b: Button, text: String) -> void:
	var s := signed(text)
	b.text = s[1]
	b.icon = tex("icons/%s.png" % s[0]) if s[0] != "" else null
	if b.icon:
		b.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		b.add_theme_constant_override("icon_max_width", int(clampf(b.custom_minimum_size.y * 0.66, 26.0, 60.0)))


## Words with the picture of their sign in front, in the middle of their row (wide: they wrap at this, picture and all).
static func sign_line(text: String, font_size := 20, color := Color.WHITE, heading := true, wide := 0.0) -> HBoxContainer:
	var s := signed(text)
	var words: String = s[1]
	var twice: bool = s[0] == "star" and words.ends_with("★")   # (★  like this  ★)
	if twice:
		words = words.trim_suffix("★").strip_edges()
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_theme_constant_override("separation", 10)
	var px := roundf(text_size(type_size(font_size)) * 1.55)
	if s[0] != "":
		row.add_child(icon(s[0], px))
	var l := label(words, font_size, color, heading)
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	if wide > 0.0:
		var room := wide - (px + 10.0) * (2 if twice else 1 if s[0] != "" else 0)
		var full := l.label_settings.font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, l.label_settings.font_size).x if l.label_settings.font else room
		if full > room:
			l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			l.custom_minimum_size.x = room
	row.add_child(l)
	if twice:
		row.add_child(icon(s[0], px))
	return row


## What the player has to spend, across the screen at this height: Karat, Contraband and any free packs. Fill it with purse_show.
static func purse(y: float) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_theme_constant_override("separation", 44)
	row.position = Vector2(0, y)
	row.size = Vector2(1920, 40)
	return row


static func purse_show(row: HBoxContainer, free: int) -> void:
	for c in row.get_children():
		c.free()
	for x in [["🪙", int(Game.player.get("karat", 0)), "KARAT", GOLD], ["💼", int(Game.player.get("contraband", 0)), "CONTRABAND", PURPLE], ["🎁", free, "FREE PACK%s" % ("" if free == 1 else "S"), GREEN]]:
		if x[2].begins_with("FREE") and free <= 0:
			continue
		row.add_child(sign_line("%s %d %s" % [x[0], x[1], x[2]], 24, (x[3] as Color).lightened(0.15)))


## A button that can't be used for now: switched off, with a line struck through its words (why shows
## on hover).
static func strike(b: Button, why := "") -> void:
	b.disabled = true
	b.tooltip_text = why
	b.focus_mode = Control.FOCUS_NONE
	var font := b.get_theme_font("font")
	var words := font.get_string_size(b.text, HORIZONTAL_ALIGNMENT_LEFT, -1, b.get_theme_font_size("font_size")).x
	var w := minf(words + 20.0, maxf(b.custom_minimum_size.x - 24.0, 40.0))
	var line := ColorRect.new()
	line.color = Color(1, 1, 1, 0.75)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(line)
	line.set_anchors_preset(Control.PRESET_CENTER)
	line.offset_left = -w / 2.0
	line.offset_right = w / 2.0
	line.offset_top = -1.0
	line.offset_bottom = 2.0


## Rows of a list arriving one after another: each fades up and grows from slightly small (from its
## left edge, so they read as sliding in). Works inside containers (it doesn't move them).
static func stagger(nodes: Array, delay := 0.05, step := 0.045) -> void:
	var i := 0
	for n in nodes:
		if not n is Control or not is_instance_valid(n):
			continue
		var c: Control = n
		c.modulate.a = 0.0
		c.scale = Vector2(0.96, 0.96)
		var at := delay + minf(i * step, 0.6)
		var t := c.create_tween().set_parallel()
		t.tween_callback(func(): c.pivot_offset = Vector2(0, c.size.y / 2)).set_delay(at)
		t.tween_property(c, "modulate:a", 1.0, 0.22).set_delay(at)
		t.tween_property(c, "scale", Vector2.ONE, 0.3).set_delay(at).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		i += 1


## A bar's fill (a Control sized in code) growing from empty to the width it was given.
static func grow_bar(fill: Control, delay := 0.25, secs := 0.75) -> void:
	var w := fill.size.x
	fill.size.x = 0.0
	fill.create_tween().tween_property(fill, "size:x", w, secs).set_delay(delay).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


## Counts a label up (or down) to a number, ticking as it goes: currencies arriving.
## "1 card", "2 cards": a number and what there are that many of.
static func many(n: int, what: String, more := "") -> String:
	return "%d %s" % [n, what if n == 1 else (more if more != "" else what + "s")]


static func count_up(l: Label, from: int, to: int, secs := 0.7, fmt := "%d", tick := "") -> void:
	if not is_instance_valid(l):
		return
	l.text = fmt % from
	if from == to:
		return
	var last := [from]
	l.create_tween().tween_method(func(x: float):
		var v := int(round(x))
		if v != last[0]:
			last[0] = v
			l.text = fmt % v
			if tick != "" and v % maxi(1, abs(to - from) / 8) == 0:
				Sfx.play(tick, randf_range(1.2, 1.4), -16.0), float(from), float(to), secs).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


## A button made of artwork (menu tiles): its neon blooms (a blurred glow that breathes), and it
## brightens, grows and flares on hover.
static func image_button(path: String, size: Vector2, on_press: Callable, fallback := "") -> TextureButton:
	var b := TextureButton.new()
	b.texture_normal = tex(path)
	b.ignore_texture_size = true
	b.stretch_mode = TextureButton.STRETCH_KEEP_ASPECT_CENTERED
	b.custom_minimum_size = size
	b.size = size
	b.pivot_offset = size / 2
	if b.texture_normal == null and fallback != "":
		var l := label(fallback, 40, GOLD, true)
		l.size = size
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		b.add_child(l)
	var glow: TextureRect = null
	if b.texture_normal:
		glow = TextureRect.new()
		glow.texture = b.texture_normal
		glow.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		glow.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		glow.size = size
		glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var gm := ShaderMaterial.new()
		gm.shader = preload("res://shaders/neon_glow.gdshader")
		gm.set_shader_parameter("seed", randf())
		gm.set_shader_parameter("boost", 0.0)   # (set, so hover tweens have a value to start from)
		glow.material = gm
		b.add_child(glow)
	b.mouse_entered.connect(func():
		Sfx.play("hover", 1.0, -8.0)
		var t := b.create_tween().set_parallel()
		t.tween_property(b, "scale", Vector2.ONE * 1.04, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(b, "modulate", Color(1.2, 1.2, 1.2), 0.12)
		if glow:
			t.tween_property(glow.material, "shader_parameter/boost", 1.0, 0.15))
	b.mouse_exited.connect(func():
		var t := b.create_tween().set_parallel()
		t.tween_property(b, "scale", Vector2.ONE, 0.14)
		t.tween_property(b, "modulate", Color.WHITE, 0.14)
		if glow:
			t.tween_property(glow.material, "shader_parameter/boost", 0.0, 0.25))
	b.pressed.connect(func():
		Sfx.play("click")
		on_press.call())
	# Neon signs flicker now and then, each on its own rhythm (the glow dips with them, and now and
	# then the tube buzzes)
	if Game.photosafe():   # (Photosensitive mode: the signs stay lit)
		return b
	var flicker := b.create_tween().set_loops()
	flicker.tween_interval(randf_range(4.0, 11.0))
	flicker.tween_callback(func():
		if randf() < 0.35 and b.is_visible_in_tree():
			Sfx.play("neon_buzz", randf_range(0.95, 1.08), -20.0))
	for a in [0.55, 1.0, 0.7, 1.0, 0.85, 1.0]:
		var d := randf_range(0.03, 0.07)
		flicker.tween_property(b, "self_modulate:a", a, d)
		if glow:
			flicker.parallel().tween_property(glow, "modulate:a", a * a, d)
	return b


static func panel(accent := Color(1, 1, 1, 0.12), bg := INK) -> PanelContainer:
	var p := PanelContainer.new()
	if accent == Color(1, 1, 1, 0.12):   # (the default: the plates' own steel edge)
		accent = STEEL
	if bg == INK:
		bg = PLATE
	var sb := box(bg, Color(accent, minf(accent.a, 0.85)), 2, 12)
	if accent.a > 0.5:
		_glow(sb, accent, 0.5)
	else:
		_shadowed(sb)
	p.add_theme_stylebox_override("panel", sb)
	return p


## A texture from res://assets, or null if it isn't synced yet. A .jpg backdrop is drawn with all its
## detail (4K, with its mipmaps), and placed by its picture pixels: tex_size.
## The big ones (a room or an arena, and what's filmed with it: about 75 MB together on a PC) aren't all kept: the
## ones used last are, and the main menu's, which everybody goes back to.
static func tex(path: String) -> Texture2D:
	if not path.begins_with("res://"):
		path = "res://assets/%s" % path
	if _tex.has(path):
		if _big.has(path):   # (to the end: the most recently used)
			var mb: float = _big[path]
			_big.erase(path)
			_big[path] = mb
		return _tex[path]
	var t: Texture2D = fetch(path) if ResourceLoader.exists(path) else null
	_tex[path] = t
	if t and t.get_width() * t.get_height() > 640000 and not path.get_file().begins_with("menu_background") \
			and (path.ends_with(".jpg") or path.begins_with("res://assets/film/")):
		_big[path] = t.get_width() * t.get_height() * 4.0 * 1.33 / 1048576.0
		var all := 0.0
		for k in _big:
			all += _big[k]
		for k in _big.keys():
			if all <= (KEEP_MB_PHONE if Game.mobile() else KEEP_MB):
				break
			all -= _big[k]
			_big.erase(k)
			_tex.erase(k)
	return t


## load(), for something that may have been prefetched: ready then, or nearly. (load() alone would leave the prefetched one
## with the loader, in memory for good.)
static func fetch(path: String) -> Resource:
	var r: Resource = null
	if ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		r = ResourceLoader.load_threaded_get(path)
	return r if r else load(path)


## Starts loading a picture in the background (ResourceLoader's threads) that a screen is about to need:
## decoding a 4K backdrop takes a tenth of a second or more, so tex() then finds it ready. Only one not
## loaded yet.
static func prefetch(path: String) -> void:
	if not path.begins_with("res://"):
		path = "res://assets/%s" % path
	if _tex.has(path) or ResourceLoader.has_cached(path) or not ResourceLoader.exists(path) \
			or ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		return
	ResourceLoader.load_threaded_request(path)


## The same for a room and what's filmed with it (living_bg.gd): its depth, what's behind its thin things, which way
## it all faces, what sways.
static func prefetch_room(picture: String) -> void:
	prefetch(picture)
	if Game.battery_saver():
		return
	for part in ["_z.png", "_u.webp", "_n.webp", "_s.png"]:
		prefetch("film/" + picture.get_file().get_basename() + part)


## A texture's size for placing things on it. A .jpg backdrop's is in its picture pixels, BACKDROP_W wide
## whatever its real size (an arena's fx, slots and neon, the turf map's districts are given in those);
## anything else, its own size.
static func tex_size(t: Texture2D) -> Vector2:
	if t == null:
		return Vector2.ZERO
	var s := t.get_size()
	if t.resource_path.ends_with(".jpg") and s.x > 0.0:
		return Vector2(BACKDROP_W, roundf(BACKDROP_W * s.y / s.x))
	return s


## The 3D card shader (shaders/card.gdshader) set up for a TextureRect of this size.
## Tilt it with set_shader_parameter("y_rot" / "x_rot"); rarity 4+ gets holographic foil.
## The Wildcard back's roulette wheel as its own layer (shaders/card.gdshader roulette)
const ROULETTE_TEX := preload("res://shaders/wildcard_roulette.png")
const KoTag := preload("res://scripts/ui/ko_tag.gd")   # (their knockouts, on a tag)
const CoverLook := preload("res://scripts/ui/cover_look.gd")   # (variant covers: a picture printed another way)
const VeteranLook := preload("res://scripts/ui/veteran_look.gd")   # (veteran cards: their metal borders)
const LiveArt := preload("res://scripts/ui/live_art.gd")   # (animated cards whose pictures are alive)


## Bottom-left while you wait for a match: the deck you'll play (its leader, name and record).
static func active_deck_plate(parent: Control, at: Vector2) -> void:
	var r := await Api.request("GET", "/api/deck")
	if not r.ok or not (r.data is Array) or r.data.is_empty() or not is_instance_valid(parent):
		return
	var d: Dictionary = r.data[0]
	for x in r.data:
		if x.get("is_active", false):
			d = x
	var leader_id := ""
	var dr := await Api.request("GET", "/api/deck/%s" % d.id)
	if dr.ok and dr.data is Dictionary and dr.data.get("leader") is Dictionary:
		leader_id = str(dr.data.leader.get("art_url", ""))
	if dr.ok and dr.data is Dictionary and dr.data.get("cards") is Array:
		CardDB.bring(dr.data.cards)   # (while you wait: ready for the match)
	if not is_instance_valid(parent):
		return
	var p := glass(panel(GOLD, Color(0.04, 0.04, 0.1, 0.92)), Color(0.02, 0.03, 0.1, 0.6))
	p.position = at
	p.custom_minimum_size = Vector2(430, 140)
	parent.add_child(p)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	p.add_child(row)
	if leader_id != "":
		var art := TextureRect.new()
		art.texture = CardDB.art(leader_id)
		art.custom_minimum_size = Vector2(80, 112)
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		row.add_child(art)
	var col := VBoxContainer.new()
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(col)
	col.add_child(label("ACTIVE DECK", 16, GOLD, true))
	col.add_child(label(str(d.get("name", "Deck")).left(22), 28, Color.WHITE, true))
	var rec := load("res://scripts/ui/deck_record.gd")
	col.add_child(label(("%d cards" % int(d.get("card_count", 0))) + ("   ·   %d%% won" % rec.percent(d) if int(d.get("games", 0)) > 0 else ""), 18, MUTED))
	if str(d.get("recent", "")) != "":
		col.add_child(rec.pips(d, 18.0))


## card: the card shown (its own animated art, art_anim_fx); {} for a back or a card without one.
## face: a card's face (its art sits behind the frame's window and shifts as it tilts: card.gdshader parallax); a back
## or a pack: none.
static func card_material(size: Vector2, rarity := 1, card := {}, face := false) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/card.gdshader")
	m.set_shader_parameter("quad_size", size)
	m.set_shader_parameter("parallax", 1.0 if face else 0.0)
	m.set_shader_parameter("roulette_tex", ROULETTE_TEX)   # (the Wildcard back's turning wheel)
	rarity_fx(m, rarity, randf(), card)
	return m


## How a card comes alive by rarity (shaders/card.gdshader): Common and Uncommon stay still; Rare
## glints now and then; Epic's art moves (its glowing parts throb, with a breathing halo) over the
## holographic foil; Legendary's art moves more (shifting colours, drifting scene, rising sparks) and
## twinkles. seed (0..1) keeps cards out of step with each other.
## Settings → Animated Card Art off (Low graphics) keeps the art still and drops the sparkles.
## card: the card (its artFx, set in the Forge: its own animated art, art_anim_fx); {} or a card without one: none.
static func rarity_fx(m: ShaderMaterial, rarity: int, seed := 0.0, card := {}) -> void:
	var alive: bool = Game.settings.get("card_motion", true)
	var motion: bool = alive and not Game.photosafe()
	m.set_shader_parameter("calm", 1.0 if Game.photosafe() else 0.0)   # (no glints or twinkles; an animated card moves, gently and with no flashes)
	m.set_shader_parameter("foil", 1.0 if rarity >= 4 else 0.0)
	m.set_shader_parameter("shine", 0.7 if rarity == 3 else 0.0)
	m.set_shader_parameter("art_fx", 0.0 if rarity < 4 or not motion else 1.0 if rarity == 4 else 2.0)
	m.set_shader_parameter("sparkle", 1.0 if rarity >= 5 and motion else 0.0)
	m.set_shader_parameter("shine_seed", seed)
	if LiveArt.apply(m, card if alive else {}):   # (an animated card whose picture is alive: it needs none of the rest)
		m.set_shader_parameter("art_fx", 0.0)
		m.set_shader_parameter("art_anim", 0.0)
		return
	art_anim_fx(m, card if alive else {})


const ART_ANIM_KINDS := {"water": 1.0, "heat": 2.0, "sway": 3.0, "drift": 4.0, "fire": 5.0, "neon": 6.0, "energy": 7.0,
	"storm": 8.0, "fog": 9.0, "stars": 10.0, "wisps": 11.0, "glitch": 12.0}
const ART_ANIM_PARTS := {"embers": 1.0, "ash": 2.0, "snow": 3.0, "rain": 4.0, "bubbles": 5.0, "motes": 6.0}
const ART_ANIM_MASKS := {"all": 0.0, "glow": 1.0, "colour": 2.0}


## A card's own animated art (card.artFx from the Forge: {kind, amp, speed, mask, key, tol, sparks, spark, tint,
## parts, partsAmt, partsColor}):
## the shader's art_anim uniforms. A card dict with no artFx (a collection row, a deck entry) is looked up
## in CardDB by its id. {} turns it off.
static func art_anim_fx(m: ShaderMaterial, card: Dictionary) -> void:
	var fx = card.get("artFx")
	if not (fx is Dictionary) and not card.is_empty():
		for k in ["art_url", "cardId", "id"]:
			if card.has(k):
				fx = CardDB.get_card(str(card[k])).get("artFx")
				if fx is Dictionary:
					break
	if not (fx is Dictionary) or not ART_ANIM_KINDS.has(str(fx.get("kind", ""))):
		m.set_shader_parameter("art_anim", 0.0)
		return
	var amp := clampf(float(fx.get("amp", 1.0)), 0.1, 3.0)
	if Game.battery_saver():
		amp *= 0.6
	m.set_shader_parameter("art_anim", ART_ANIM_KINDS[str(fx.kind)])
	m.set_shader_parameter("art_amp", amp)
	m.set_shader_parameter("art_speed", clampf(float(fx.get("speed", 1.0)), 0.1, 3.0))
	m.set_shader_parameter("art_mask", ART_ANIM_MASKS.get(str(fx.get("mask", "all")), 0.0))
	m.set_shader_parameter("art_key", Color.html(str(fx.get("key", "#000000"))) if Color.html_is_valid(str(fx.get("key", ""))) else Color.BLACK)
	m.set_shader_parameter("art_tol", clampf(float(fx.get("tol", 0.25)), 0.02, 1.0))
	m.set_shader_parameter("art_sparks", clampf(float(fx.get("sparks", 0.0)), 0.0, 1.0))
	m.set_shader_parameter("art_spark", Color.html(str(fx.get("spark", "#fff2cc"))) if Color.html_is_valid(str(fx.get("spark", ""))) else Color(1, 0.95, 0.8))
	m.set_shader_parameter("art_tint", Color.html(str(fx.get("tint", ""))) if Color.html_is_valid(str(fx.get("tint", ""))) else Color(1, 0.8, 0.5))
	var parts: float = ART_ANIM_PARTS.get(str(fx.get("parts", "")), 0.0)
	m.set_shader_parameter("art_parts", parts)
	m.set_shader_parameter("art_parts_amt", clampf(float(fx.get("partsAmt", 0.5)), 0.0, 1.0) * (0.6 if Game.battery_saver() else 1.0) if parts > 0.0 else 0.0)
	m.set_shader_parameter("art_parts_col", Color.html(str(fx.get("partsColor", ""))) if Color.html_is_valid(str(fx.get("partsColor", ""))) else Color(1, 0.7, 0.35))


static func texture_rect(t: Texture2D, size: Vector2, cover := false) -> TextureRect:
	var r := TextureRect.new()
	r.texture = t
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED if cover else TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	r.custom_minimum_size = size
	r.size = size
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r


## Full-screen background art with a dark veil, brought to life (see living_bg.gd). Rain only
## outdoors: not over a screen's own room (bg_<screen>: the shop, the auction house, ...).
static func background(parent: Control, path := "menu_background.jpg", dim := 0.55) -> void:
	# A screen's own background once it has one (assets/bg_<screen>.jpg or .png, e.g. bg_shop.jpg), else the alley
	var own: Texture2D = null
	if path == "menu_background.jpg" and parent.scene_file_path != "":
		var screen := parent.scene_file_path.get_file().get_basename()
		own = tex("bg_%s.jpg" % screen)
		if own == null:
			own = tex("bg_%s.png" % screen)
	if own:   # (its own scene stays in view: the panels over it are glass, see glass())
		dim = minf(dim, 0.3)
	var indoors: bool = own != null or path.begins_with("bg_")
	parent.add_child(LivingBackground.new().setup(own if own else tex(Holiday.picture(path)), dim, not indoors))


## Turns a panel into frosted glass: the art behind it shows through, blurred and tinted
## (shaders/glass.gdshader), so a screen's background scene stays part of the screen. Its border and
## corners stay; its own fill and drop shadow go (the glass is the fill).
static func glass(p: Control, tint := Color(0.03, 0.03, 0.08, 0.58), blur := 9.0) -> Control:
	if Game.battery_saver():   # (a phone saving battery: no blur, which reads the whole screen every frame; the glass's tint, nearly solid, as the fill)
		var own := p.get_theme_stylebox("panel")
		if own is Plate:
			var solid: Plate = own.duplicate()
			solid.bg_color = Color(tint.r, tint.g, tint.b, maxf(tint.a, 0.88))
			p.add_theme_stylebox_override("panel", solid)
		return p
	var radius := 12.0
	var edge := STEEL
	var sb := p.get_theme_stylebox("panel")
	if sb is Plate:
		edge = Color((sb as Plate).border_color, 1.0)
		var g: Plate = sb.duplicate()
		g.draw_center = false   # (the glass is the fill; a glow then draws only round the edge)
		if g.shadow_color.v < 0.2:   # (a plain drop shadow isn't wanted under glass)
			g.shadow_size = 0
		radius = g.radius
		p.add_theme_stylebox_override("panel", g)
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/glass.gdshader")
	m.set_shader_parameter("tint", tint)
	m.set_shader_parameter("blur", blur)
	m.set_shader_parameter("radius", radius)
	var frost := Node2D.new()
	frost.show_behind_parent = true
	frost.material = m
	frost.draw.connect(func(): frost.draw_rect(Rect2(Vector2.ZERO, p.size), Color.WHITE))
	var fit := func():
		m.set_shader_parameter("rect_size", p.size)
		m.set_shader_parameter("cut", Plate.cut_for(radius, p.size))   # (the plate's cut corners)
		m.set_shader_parameter("ink", Color(edge.lightened(0.15), 0.085 if p.size.x >= Plate.DOTS_FROM.x and p.size.y >= Plate.DOTS_FROM.y else 0.0))
		frost.queue_redraw()
	p.resized.connect(fit)
	p.tree_entered.connect(fit)   # (a size given before it joined the screen says nothing by itself)
	p.add_child(frost)
	fit.call()
	return p


## A clan's emblem (assets/emblems/<clan>.png), or its rarest character's picture until it has one.
static func clan_emblem(clan: String) -> Texture2D:
	var t := tex("emblems/%s.png" % clan)
	return t if t else avatar("clan:%s" % clan)


## An achievement's icon: assets/achievement_trophy.png / achievement_locked.png, else 🏆 / 🔒.
static func achievement_icon(unlocked: bool, size: float, color: Color) -> Control:
	var t := tex("achievement_trophy.png" if unlocked else "achievement_locked.png")
	if t:
		var r := texture_rect(t, Vector2(size, size))
		r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		return r
	return label("🏆" if unlocked else "🔒", int(size * 0.75), color)


## Screen title centred at the top.
## The words are white, in the title font; the colour is the rule under them.
static func title(parent: Control, text: String, color := GOLD) -> Label:
	var l := label(text, 50, TEXT, true)
	l.label_settings.font = font_of("title")
	l.size = Vector2(1920, 70)
	l.position = Vector2(0, low(22, 0))
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(l)
	l.add_child(rule(color, 520.0, func(): return Vector2(l.size.x / 2.0, l.size.y + 1.0)))
	return l


## A panel's title: white words in the title font, centred, over a rule in the panel's colour.
static func panel_title(text: String, font_size: int, color: Color, rule_width := 460.0) -> Label:
	var l := label(text, font_size, TEXT, true)
	l.label_settings.font = font_of("title")
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	l.custom_minimum_size.y = font_of("title").get_height(font_size) + 14.0   # (room for its rule)
	l.add_child(rule(color, rule_width, func(): return Vector2(l.size.x / 2.0, l.size.y - 6.0)))
	return l


## A heading's rule: a line in its colour that fades out either side of a small diamond. at: where its
## middle goes, in its parent (asked again when the parent changes size).
static func rule(color: Color, width: float, at: Callable) -> Control:
	var r := Control.new()
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.draw.connect(func():
		var c: Vector2 = at.call()
		var clear := Color(color, 0.0)
		for dir in [-1.0, 1.0]:
			var a: Vector2 = c + Vector2(dir * 14.0, 0)
			var b: Vector2 = c + Vector2(dir * width / 2.0, 0)
			r.draw_polygon(PackedVector2Array([a + Vector2(0, -1), b + Vector2(0, -1), b + Vector2(0, 1), a + Vector2(0, 1)]),
				PackedColorArray([color, clear, clear, color]))
		r.draw_colored_polygon(PackedVector2Array([c + Vector2(-7, 0), c + Vector2(0, -7), c + Vector2(7, 0), c + Vector2(0, 7)]), Color(color.lightened(0.3), 1.0))
		r.draw_colored_polygon(PackedVector2Array([c + Vector2(-3, 0), c + Vector2(0, -3), c + Vector2(3, 0), c + Vector2(0, 3)]), Color(0.03, 0.03, 0.08)))
	r.ready.connect(func():
		var par := r.get_parent()
		if par is Control:
			(par as Control).resized.connect(r.queue_redraw))
	return r


## A grid of card tiles inside a scroll, with a little room above its top row: a Striver's stars sit on its
## tile's top edge, and the scroll would cut them off.
static func headroom(grid: Control, top := 14) -> MarginContainer:
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_top", top)
	m.add_theme_constant_override("margin_left", 0)
	m.add_theme_constant_override("margin_right", 0)
	m.add_theme_constant_override("margin_bottom", 14)   # (the last row's tags: CardTile's _foot_tag)
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.add_child(grid)
	return m


## The frame a screen is laid out on: 1920×1080, or lower on a phone (widescreen.gd). What stands at a screen's bottom goes by it.
static func frame() -> Vector2:
	return Game.wide.frame if Game.wide else Vector2(1920, 1080)


## How much lower than 1080 that is (0 on a PC).
static func cut() -> float:
	return 1080.0 - frame().y


## A place, size or scale on the full frame, and what it is on the lowest one (864): in between, in between.
static func low(full: float, lowest: float) -> float:
	return lerpf(full, lowest, cut() / 216.0)


## Something full-screen laid out on 1920×1080 (Street School): smaller, in the middle of a phone's lower frame; its dimmer
## still covers all of it.
static func shrink(whole: Control, veil: Control) -> void:
	var k := frame().y / 1080.0
	if k >= 1.0:
		return
	whole.scale = Vector2.ONE * k
	whole.position.x = 960.0 * (1.0 - k)
	veil.position.x = -960.0 / k
	veil.size.x = 3840.0 / k


## A panel as tall as what's in it: smaller if it's taller than `room` (a phone's lower frame), its top where it is.
static func fit(p: Control, room: float) -> void:
	if cut() <= 0.0 or not p.is_inside_tree():
		return
	await p.get_tree().process_frame
	if is_instance_valid(p):
		p.pivot_offset = Vector2(p.size.x / 2.0, 0.0)
		p.scale = Vector2.ONE * minf(1.0, room / maxf(1.0, p.get_combined_minimum_size().y))


static func back_button(parent: Control, on_press: Callable, text := "←  BACK") -> Button:
	var b := button(text, on_press, Vector2(200, 56))
	b.position = Vector2(32, frame().y - 56 - 28)
	parent.add_child(b)
	return b


static func toast(parent: Control, msg: String, color := BLUE) -> void:
	var l := label(msg, 24, Color(color.lightened(0.55), 1.0), true)
	var p := panel(color)
	p.add_child(l)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.z_index = 120   # (over popups and veils)
	# Toasts already up stack: this one goes above them
	var up := 0
	for c in parent.get_children():
		if c.has_meta("toast") and is_instance_valid(c) and not c.is_queued_for_deletion():
			up += 1
	p.set_meta("toast", true)
	parent.add_child(p)
	var sz := p.get_combined_minimum_size()
	p.position = Vector2(960 - sz.x / 2, frame().y - 150 - up * 74)
	p.modulate.a = 0.0
	var t := p.create_tween()
	t.set_parallel()
	t.tween_property(p, "modulate:a", 1.0, 0.18)
	t.tween_property(p, "position:y", p.position.y, 0.28).from(p.position.y + 40).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.set_parallel(false)
	t.tween_interval(2.2)
	t.tween_property(p, "modulate:a", 0.0, 0.4)
	t.tween_callback(p.queue_free)


## A modal dialog. buttons: [[label, callable, accent?], ...]; each closes the dialog first.
## The buttons Esc presses in a dialog (it takes the choice back, never anything else)
const DIALOG_CANCELS := ["CANCEL", "CLOSE", "BACK", "NO", "NOT NOW", "LATER", "STAY", "KEEP PLAYING"]


## Whether a dialog (UI.dialog) is open over parent; Esc then answers it, not the screen.
static func dialog_open(parent: Node) -> Control:
	for i in range(parent.get_child_count() - 1, -1, -1):
		var c := parent.get_child(i)
		if c.has_meta("ui_dialog") and not c.is_queued_for_deletion() and not c.has_meta("closing"):
			return c
	return null


static func dialog(parent: Control, heading: String, text: String, buttons: Array, accent := BLUE) -> Control:
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.7)
	veil.size = frame()
	parent.add_child(veil)
	var p := panel(accent, Color(0.04, 0.04, 0.12, 0.98))
	p.custom_minimum_size = Vector2(760, 0)
	var edge := p.get_theme_stylebox("panel")   # (its own: some room under the buttons)
	edge.content_margin_top = 14
	edge.content_margin_bottom = 20
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 18)
	p.add_child(col)
	var sign_ := signed(heading)
	if sign_[0] != "":
		col.add_child(icon(sign_[0], 84))
		heading = sign_[1]
	col.add_child(panel_title(heading, 38, accent, 420.0))
	if text != "":
		var t := label(text, 22, Color(0.85, 0.85, 0.95))
		t.autowrap_mode = TextServer.AUTOWRAP_WORD
		t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		t.custom_minimum_size = Vector2(700, 0)
		col.add_child(t)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 20)
	col.add_child(row)
	for spec in buttons:
		var cb: Callable = spec[1]
		var press := func():
			if not is_instance_valid(veil) or veil.is_queued_for_deletion() or veil.has_meta("closing"):
				return
			pop_close(veil, p)
			cb.call()
		row.add_child(button(spec[0], press, Vector2(220, 56), spec[2] if spec.size() > 2 else BLUE))
		# Esc presses its Cancel / Close button (or the only one); the screen behind never sees it
		if str(spec[0]).to_upper() in DIALOG_CANCELS or buttons.size() == 1:
			veil.set_meta("cancel", press)
	veil.set_meta("ui_dialog", true)
	veil.focus_mode = Control.FOCUS_ALL
	veil.gui_input.connect(func(e):
		if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE:
			veil.accept_event()
			if veil.has_meta("cancel"):
				(veil.get_meta("cancel") as Callable).call())
	veil.grab_focus.call_deferred()
	veil.add_child(p)
	p.reset_size()
	var sz := p.get_combined_minimum_size()
	p.position = (frame() - sz) / 2
	pop_open(p, veil)
	Sfx.play("phase", 0.8, -8.0)
	return veil


## The one way panels come and go, on every screen (dialogs, Settings, How to Play, the card zoom, the duel's
## prompts): the veil behind fades in while the panel grows from a touch small with a little give; closing is
## the same in reverse, quicker, and lets clicks through at once.
const OPEN_SECS := 0.24
const CLOSE_SECS := 0.14


static func pop_open(panel: Control, veil: CanvasItem = null) -> void:
	if veil:
		veil.modulate.a = 0.0
		veil.create_tween().tween_property(veil, "modulate:a", 1.0, OPEN_SECS * 0.7)
	if panel == null:
		return
	var sz := panel.size if panel.size != Vector2.ZERO else panel.get_combined_minimum_size()
	var fit := 1.0
	if cut() > 0.0 and panel.position.y + sz.y > frame().y - 6.0:   # (a phone's lower frame: in its middle, and smaller if it's still too tall)
		panel.position.y = roundf((frame().y - sz.y) / 2.0)
		fit = minf(1.0, (frame().y - 16.0) / sz.y)
	panel.pivot_offset = sz / 2.0
	panel.scale = Vector2.ONE * 0.92 * fit
	if veil == null:
		panel.modulate.a = 0.0
		panel.create_tween().tween_property(panel, "modulate:a", 1.0, OPEN_SECS * 0.7)
	panel.create_tween().tween_property(panel, "scale", Vector2.ONE * fit, OPEN_SECS).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## Close what pop_open opened: `node` (the veil, or the whole popup) fades and is freed, `panel` shrinks a little.
static func pop_close(node: CanvasItem, panel: Control = null) -> void:
	if node == null or not is_instance_valid(node) or node.is_queued_for_deletion() or node.has_meta("closing"):
		return
	node.set_meta("closing", true)
	if node is Control:
		node.mouse_filter = Control.MOUSE_FILTER_IGNORE
		for c in node.find_children("*", "Control", true, false):
			c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var t := node.create_tween().set_parallel()
	t.tween_property(node, "modulate:a", 0.0, CLOSE_SECS)
	if panel and is_instance_valid(panel):
		panel.pivot_offset = panel.size / 2.0
		t.tween_property(panel, "scale", Vector2.ONE * 0.95, CLOSE_SECS).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.chain().tween_callback(node.queue_free)


## Wait for an animation: `await UI.ended(tween)`. Never `await tween.finished`: that waits for ever, and a match with it, if
## the tween is over already (two of them ending in the same slow frame) or stops short (another move replaced it, or what
## it moved is gone).
static func ended(t: Tween) -> void:
	if t == null or not t.is_valid() or not t.is_running():
		return
	var w := Ended.new(t)
	await w.over


## Something to do to `node` in so many seconds, unless it's gone by then (a timer would still come, with nothing to do it to).
static func later(node: Node, seconds: float, what: Callable) -> void:
	node.create_tween().tween_callback(what).set_delay(seconds)


class Ended extends RefCounted:
	signal over
	var _t: Tween

	func _init(t: Tween) -> void:
		_t = t
		t.finished.connect(_end)
		Engine.get_main_loop().process_frame.connect(_look)

	func _look() -> void:   # (stopped, not finished: nothing says so)
		if not _t.is_valid():
			_end()

	func _end() -> void:
		var tree := Engine.get_main_loop()
		if tree.process_frame.is_connected(_look):
			tree.process_frame.disconnect(_look)
			over.emit()


## "LOADING…" text that pulses until freed.
static func spinner(parent: Control, pos: Vector2, text := "LOADING…") -> Label:
	var l := label(text, 28, BLUE, true)
	l.size = Vector2(600, 40)
	l.position = pos - l.size / 2
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(l)
	var t := l.create_tween().set_loops()
	t.tween_property(l, "modulate:a", 0.3, 0.5)
	t.tween_property(l, "modulate:a", 1.0, 0.5)
	return l


## The title under a player's name: one they unlocked and chose (achievements), else their level's.
static func shown_title(p: Dictionary) -> String:
	var t = p.get("title")
	return str(t) if t is String and t != "" else player_title(int(p.get("level", 1)))


## A player's avatar (players.avatar_url): always card art. Everyone has each clan's leader and
## commonest characters (shared/clans.js freeAvatars); achievements unlock a clan's rarest card
## ("clan:<clan>") and any owned card ("card:<id>"); every 5 levels unlocks "level:<n>".
## What a profile picture shows: its card's id (or a level picture's own key). Two unlocks can show the
## same card (a clan Loyalist picture and a level picture can both be the clan's rarest card).
static func avatar_source(key) -> String:
	var k := str(key) if key != null else ""
	if k.begins_with("card:"):
		return k.substr(5)
	if k.begins_with("clan:"):
		return _avatar_card(func(c): return c.get("clan") == k.substr(5) and c.get("cardType") == "gang_member")
	if k.begins_with("level:"):
		var n := int(k.substr(6))
		if tex("avatars/level_%02d.png" % n):
			return k
		var rare := _avatar_cards(func(c): return c.get("cardType") == "gang_member" and int(c.get("rarity", 1)) >= 4)
		return k if rare.is_empty() else str(rare[(maxi(1, n / 5) - 1) % rare.size()])
	return k


static func avatar(key) -> Texture2D:
	# Every profile picture is a crop of card art:
	#   card:<id>   that card · clan:<clan> the clan's rarest character (Loyalist reward) ·
	#   level:<n>   a picture from assets/avatars, else an Epic / Legendary card (every 5 levels) ·
	#   cpu         the CPU opponent · anything else (none yet, retired pictures) the default
	var k := str(key) if key != null else ""
	var id := ""
	if k.begins_with("card:"):
		id = k.substr(5)
	elif k.begins_with("clan:"):
		id = _avatar_card(func(c): return c.get("clan") == k.substr(5) and c.get("cardType") == "gang_member")
	elif k.begins_with("level:"):
		var n := int(k.substr(6))
		var pic := tex("avatars/level_%02d.png" % n)
		if pic:
			return pic
		var rare := _avatar_cards(func(c): return c.get("cardType") == "gang_member" and int(c.get("rarity", 1)) >= 4)
		if rare.is_empty():
			return level_icon(n)
		id = rare[(maxi(1, n / 5) - 1) % rare.size()]
	elif k == "cpu":
		var leaders := _avatar_cards(func(c): return c.get("cardType") == "leader")
		id = leaders[1] if leaders.size() > 1 else _avatar_card(func(c): return c.get("cardType") == "gang_member")
	var art := card_crop(id) if id != "" else null
	if art:
		return art
	# The default: the first leader's art
	art = card_crop(_avatar_card(func(c): return c.get("cardType") == "leader"))
	return art if art else level_icon(1)


## A card's art window (below the name bar) as a square, or null when the card has no art. The window runs the card's width and is
## about 0.64 of it tall: the square is its full height, centred on the card's face where that's known (data/comic.json), else on the card.
static func card_crop(id: String) -> Texture2D:
	var src: Texture2D = CardDB.art(id) if id != "" else null
	if src == null:
		return null
	var s := src.get_size()
	var at := AtlasTexture.new()
	at.atlas = src
	var face: Vector3 = load("res://scripts/ui/cover_look.gd").face({"id": id})
	var left := 0.18 if face == Vector3.ZERO else clampf(0.062 + 0.876 * face.x - 0.32, 0.062, 0.298)
	at.region = Rect2(s.x * left, s.y * 0.122, s.x * 0.64, s.x * 0.64)
	return at


## Cards (not tokens) that pass `ok`, rarest first, then by id: the order pictures are picked in.
static func _avatar_cards(ok: Callable) -> Array:
	var out: Array = []
	for cid in CardDB.all():
		var c: Dictionary = CardDB.get_card(cid)
		if not c.get("token", false) and ok.call(c):
			out.append(cid)
	out.sort_custom(func(a, b):
		var ra := int(CardDB.get_card(a).get("rarity", 1))
		var rb := int(CardDB.get_card(b).get("rarity", 1))
		return ra > rb or (ra == rb and str(a) < str(b)))
	return out


static func _avatar_card(ok: Callable) -> String:
	var list := _avatar_cards(ok)
	return list[0] if not list.is_empty() else ""


## What an achievement gives, in a few words: "300 Karat · Title: Untouchable".
static func reward_text(r: Dictionary) -> String:
	var parts: Array = []
	if int(r.get("karat", 0)) > 0:
		parts.append("%d Karat" % int(r.karat))
	if int(r.get("dust", 0)) > 0:
		parts.append("%d Dust" % int(r.dust))
	if int(r.get("free_packs", 0)) > 0:
		parts.append("%d free pack%s" % [int(r.free_packs), "" if int(r.free_packs) == 1 else "s"])
	if r.get("title") is String:
		parts.append("Title: %s" % r.title)
	if r.get("avatar") is String:
		parts.append("Avatar")
	if r.get("back") is String:
		parts.append("Card back")
	if r.get("cover") is String:   # (a free variant cover, for a card of the player's choosing: cover_picker.gd)
		parts.append("%s cover" % CoverLook.title(r.cover))
	return "  ·  ".join(parts)


## The emblem for a level (assets/levels, drawn by tools/make_badges.gd); past 50 keeps the top one.
static func level_icon(level: int) -> Texture2D:
	return tex("levels/level_%02d.png" % clampi(level, 1, 50))


static func player_title(level: int) -> String:
	var out: String = TITLES[0][1]
	for entry in TITLES:
		if level >= entry[0]:
			out = entry[1]
	return out


## XP within the current level, on the backend's curve: {current, needed, pct}
static func xp_progress(p: Dictionary) -> Dictionary:
	var lvl := mini(int(p.get("level", 1)), 50)
	var at_level := 0
	for i in range(1, lvl):
		at_level += int(floor(100.0 * pow(i, 1.5)))
	var needed := int(floor(100.0 * pow(lvl, 1.5)))
	if lvl >= 50:
		return {"current": needed, "needed": needed, "pct": 1.0}
	var current := clampi(int(p.get("xp", 0)) - at_level, 0, needed)
	return {"current": current, "needed": needed, "pct": float(current) / needed if needed > 0 else 1.0}


## How long ago a server time was ("2026-10-18T09:30:00.000Z"): "just now", "5 minutes ago",
## "yesterday", "3 weeks ago", or the date once it's months back; "never" for none.
static func ago(iso) -> String:
	if not (iso is String) or iso.length() < 19:
		return "never"
	var at := Time.get_unix_time_from_datetime_string(iso.left(19))
	var secs := maxi(0, int(Time.get_unix_time_from_system() - at))
	var units := [[60, "minute"], [3600, "hour"], [86400, "day"], [604800, "week"]]
	if secs < 60:
		return "just now"
	if secs >= 86400 and secs < 172800:
		return "yesterday"
	if secs >= 60 * 86400:
		return iso.left(10)
	var n := 0
	var unit := ""
	for u in units:
		if secs >= int(u[0]):
			n = secs / int(u[0])
			unit = u[1]
	return "%d %s%s ago" % [n, unit, "" if n == 1 else "s"]


## A Striver's level stars, centred on at: gold for each level reached, dim for the ones still to come
## (stage: CardDB.striver_stage). s: a star's radius. A dark pill sits behind them so they read on any art.
static func draw_level_stars(ci: CanvasItem, at: Vector2, stage: Vector2i, s := 7.0) -> void:
	if stage.y <= 1:
		return
	var gap := s * 2.3
	var w := gap * stage.y + s * 0.8
	var pill := Rect2(at - Vector2(w / 2, s * 1.35), Vector2(w, s * 2.7))
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.03, 0.025, 0.07, 0.86)
	sb.border_color = Color(GOLD, 0.55)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(int(s * 1.35))
	ci.draw_style_box(sb, pill)
	for i in stage.y:
		var c := at + Vector2((i - (stage.y - 1) / 2.0) * gap, 0)
		var pts := PackedVector2Array()
		for k in 10:
			pts.append(c + Vector2.from_angle(k * PI / 5.0 - PI / 2) * (s if k % 2 == 0 else s * 0.45))
		if i < stage.x:
			ci.draw_colored_polygon(pts, GOLD)
			pts.append(pts[0])
			ci.draw_polyline(pts, Color("fff3b0"), 1.0, true)
		else:
			ci.draw_colored_polygon(pts, Color(0.35, 0.32, 0.45, 0.7))
			pts.append(pts[0])
			ci.draw_polyline(pts, Color(0.75, 0.72, 0.9, 0.6), 1.0, true)


## Veteran cards (backend/economy/veterans.js): a tier's name and its colour.
const VETERAN_NAMES := ["", "SEASONED", "BATTLE-SCARRED", "STREET LEGEND"]
const VETERAN_COLORS := [Color.WHITE, Color("d0905a"), Color("dfe8f8"), Color("ffd34d")]


## A veteran card's look (ui/veteran_look.gd): a border, its clan's metalwork in bronze (1), steel (2) or gold (3).
static func veteran_fx(m: ShaderMaterial, tier: int, card: Dictionary) -> void:
	VeteranLook.apply(m, tier, card)


## A card's variant cover (backend/economy/variants.js: noir, pencils, newsprint...); "" for its own picture.
static func cover_fx(m: ShaderMaterial, style: String, card: Dictionary) -> void:
	CoverLook.apply(m, style, card)


## Season borders (backend/economy/seasons.js honours): the rank a border is in → how lively it is
## (season_border.gdshader's level). Rookie has none.
const BORDER_LEVEL := {"street_tough": 1, "enforcer": 2, "underboss": 3, "kingpin": 4, "legend": 5}

## Puts a season border round a player's picture (a square Control of side `side`): tier is the rank it's in
## (a profile's border_tier), or nothing for none. Drawn over the picture's edge and just outside it.
static func season_border(pic: Control, tier, side: float) -> void:
	if not tier is String or not BORDER_LEVEL.has(tier) or pic == null:
		return
	var m := maxf(5.0, side * 0.1)
	var r := ColorRect.new()
	r.name = "SeasonBorder"
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.position = Vector2(-m, -m)
	r.size = Vector2.ONE * (side + 2.0 * m)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/season_border.gdshader")
	mat.set_shader_parameter("color", load("res://scripts/ui/seasons.gd").RANK_COLORS.get(tier, GOLD))
	mat.set_shader_parameter("level", float(BORDER_LEVEL[tier]))
	mat.set_shader_parameter("margin", m / (side + 2.0 * m))
	r.material = mat
	pic.add_child(r)


## Card mastery quests (godot/data/veteran_quests.json; backend/economy/veterans.js counts them): which set a
## card has, by what it is. Same as questKind in veterans.js.
static func veteran_kind(c: Dictionary) -> String:
	var t := str(c.get("cardType", c.get("card_type", "")))
	if t == "leader":
		return "leader"
	if t != "gang_member":
		return "card"
	if str(c.get("subtype", "")) == "striver" and str(c.get("promotesTo", "")) != "":
		return "striver"
	if str(c.get("subtype", "")) == "heavy":
		return "heavy"
	return "effects" if c.get("effects") is Array and not (c.effects as Array).is_empty() else "character"


static var _vet_quests := {}

## A card's three quests: [{stat, need, text}], or [] (a card the game doesn't know).
static func veteran_quests(id: String) -> Array:
	if _vet_quests.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/veteran_quests.json"))
		_vet_quests = j.get("kinds", {}) if j is Dictionary else {}
	var c := CardDB.get_card(id)
	if c.is_empty():
		return []
	var q = _vet_quests.get(veteran_kind(c), [])
	return q if q is Array else []


## A card's mastery for the zoom and the library: its three quests in order, each done one earning the next
## veteran frame, with the one being worked on and how far along it is. `theirs`: a card in a duel that isn't
## yours: only its owner's tier (said when it has none, too) and its KOs (their_xp: unused since the quests). kos: its knockouts so far in the duel (-1:
## yours, as the server last said). try_on(tier): buttons to see the card at each rank.
static func veteran_box(id: String, tier: int, theirs := false, width := 560.0, their_xp := -1, try_on := Callable(), kos := -1) -> Control:
	var t := mini(tier, 3)
	if theirs:
		if tier <= 0:
			return label("NOT A VETERAN", 18, MUTED)
		var told := HBoxContainer.new()
		told.add_theme_constant_override("separation", 12)
		told.add_child(label("VETERAN  ·  %s" % VETERAN_NAMES[t], 19, VETERAN_COLORS[t]))
		if kos > 0:
			told.add_child(KoTag.make(t, kos, 24.0))
			told.add_child(label("KO" if kos == 1 else "KOs", 19, VETERAN_COLORS[t]))
		return told
	var quests := veteran_quests(id)
	if quests.size() < 3:
		return null
	var row = Game.veterans.get(id)
	if not row is Dictionary:
		row = {}
	var col: Color = VETERAN_COLORS[t] if tier > 0 else Color("9fb2c8")
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", box(Color(0, 0, 0, 0.45), Color(col, 0.6), 2, 10))
	p.custom_minimum_size = Vector2(width, 0)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	p.add_child(v)
	var top := HBoxContainer.new()
	top.add_child(label("MASTERY", 18, MUTED, true))
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(gap)
	top.add_child(label("VETERAN  ·  %s" % VETERAN_NAMES[t] if tier > 0 else "NOT A VETERAN YET", 18, col, true))
	v.add_child(top)
	# What it's done so far: its KOs (on its tag, once it's a veteran), its matches and wins
	var plays := int(row.get("plays", 0))
	var had := maxi(kos, int(row.get("kos", 0)))
	if plays > 0 or had > 0:
		var did := HBoxContainer.new()
		did.add_theme_constant_override("separation", 8)
		if had > 0 and tier > 0:
			did.add_child(KoTag.make(t, had, 24.0))
		var said: Array = []
		if had > 0:
			said.append(("KO" if had == 1 else "KOs") if tier > 0 else "%d KO%s" % [had, "" if had == 1 else "s"])
		if plays > 0:
			said.append("%d MATCH%s" % [plays, "" if plays == 1 else "ES"])
			said.append("%d WIN%s" % [int(row.get("wins", 0)), "" if int(row.get("wins", 0)) == 1 else "S"])
		var said_l := label("  ·  ".join(said), 17, Color(0.9, 0.92, 0.96), true)
		said_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		did.add_child(said_l)
		v.add_child(did)
	for i in 3:
		var qd: Dictionary = quests[i] if quests[i] is Dictionary else {}
		var need := int(qd.get("need", 1))
		var stat := str(qd.get("stat", ""))
		var n := int(row.get("kos", 0)) + int(row.get("downs", 0)) if stat == "fights" else int(row.get(stat, 0))
		var done := i < tier
		var now := i == tier
		var tc: Color = VETERAN_COLORS[i + 1]
		var line := HBoxContainer.new()
		line.add_theme_constant_override("separation", 10)
		var name_l := label(VETERAN_NAMES[i + 1], 15, tc if done or now else Color(tc, 0.45), true)
		name_l.custom_minimum_size = Vector2(150, 0)
		line.add_child(name_l)
		var what := label(str(qd.get("text", "")), 15, Color(0.9, 0.92, 0.96) if now else Color(1, 1, 1, 0.75 if done else 0.4))
		what.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		what.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(what)
		line.add_child(label("DONE" if done else "%d / %d" % [mini(n, need), need] if now else "", 15, tc if done else Color.WHITE, true))
		v.add_child(line)
		if now:
			var bar := ProgressBar.new()
			bar.show_percentage = false
			bar.custom_minimum_size = Vector2(0, 10)
			bar.max_value = 1.0
			bar.value = clampf(float(n) / maxf(1.0, need), 0.0, 1.0)
			bar.add_theme_stylebox_override("background", box(Color(1, 1, 1, 0.08), Color(0, 0, 0, 0), 0, 5))
			bar.add_theme_stylebox_override("fill", box(tc, Color(0, 0, 0, 0), 0, 5))
			bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
			v.add_child(bar)
	if try_on.is_valid():
		var worn := HBoxContainer.new()
		worn.add_theme_constant_override("separation", 8)
		var said := label("SEE IT IN", 15, MUTED, true)
		said.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		said.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		worn.add_child(said)
		for i in range(0, 4):
			if i == 0 and tier > 0:      # (it's never without its metal again)
				continue
			var b := button(["NOTHING", "BRONZE", "STEEL", "GOLD"][i], func():
				Sfx.play("anvil", 1.0 + 0.05 * i, -9.0) if i > 0 else Sfx.play("click")
				try_on.call(i), Vector2(86 if width < 500.0 else 92, 36), VETERAN_COLORS[i] if i > 0 else MUTED)
			b.add_theme_font_size_override("font_size", 15)
			b.tooltip_text = "Only a look: finish the quest to earn it." if i > tier else ""
			worn.add_child(b)
		v.add_child(worn)
	return p


static func rarity_color(r) -> Color:
	return RARITY_COLOR.get(int(r) if r != null else 1, RARITY_COLOR[1])


## Card art for a server row / catalog card (art_url, cardId or id).
static func card_art(c: Dictionary) -> Texture2D:
	for key in ["art_url", "cardId", "id"]:
		var v = c.get(key)
		if v is String and v != "":
			var t := CardDB.art_for(c, v)
			if t:
				return t
	return null


## Another level of the Striver being looked at, shown as this one is: whose it is, animated or not, and in the same cover.
static func _same_look(c: Dictionary, id: String) -> Dictionary:
	var out := CardDB.get_card(id).duplicate()
	if c.get("owner") is Dictionary:
		var o: Dictionary = c.owner
		out.owner = o
		out.mine = c.get("mine", false)
		out.veteran = int(o.get("vets", {}).get(id, 0))
		out.vet_kos = int(o.get("kos", {}).get(id, 0))
		out.anim = o.get("anims", {}).has(id)
		out.cover = str(o.get("covers", {}).get(id, ""))
		return out
	for k in ["anim", "cover"]:
		if c.has(k):
			out[k] = c[k]
	return out


## A card shown the way its owner chose for their showcase (look: {anim, cover}, from the server); null: left as it is.
static func show_as(c: Dictionary, look) -> void:
	if look is Dictionary:
		c.anim = bool(look.get("anim", false))
		c.cover = str(look.get("cover", ""))


## Large card view over everything: art, name, type line, stats and effect text. c may say how its owner's copy looks: "veteran",
## "anim", "cover", "vet_kos", "mine"; and "owner" ({vets, anims, covers, kos}: the same for their other cards), which a Striver's other
## levels are shown by, so a rival's card stays the rival's from level to level.
static func card_zoom(parent: Control, c: Dictionary, instant := false) -> void:
	var veil := ColorRect.new()
	veil.color = Color(0, 0, 0, 0.88)
	veil.size = frame()
	veil.z_index = 100   # (over a screen's own overlays, and the duel's HUD)
	parent.add_child(veil)
	veil.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed:
			pop_close(veil))
	if not instant:
		pop_open(null, veil)
	var art := texture_rect(card_art(c) if card_art(c) else CardDB.back(), Vector2(520, 736))
	art.position = Vector2(400, 172.0 - cut() / 2.0)
	var rarity_ := int(c.get("rarity", 1)) if c.get("rarity") != null else 1
	var mat := card_material(art.size, rarity_, Game.anim_card(c), not c.is_empty())
	cover_fx(mat, Game.cover_of(c), c)
	art.material = mat
	veil.add_child(art)
	# The big card tilts toward the mouse and catches the light
	var tilt := [Vector2.ZERO]
	veil.gui_input.connect(func(e):
		if e is InputEventMouseMotion:
			var m: Vector2 = ((e.position - art.position - art.size / 2) / (art.size / 2)).clamp(-Vector2.ONE, Vector2.ONE)
			tilt[0] = Vector2(-m.x, m.y) * 14.0
			mat.set_shader_parameter("y_rot", tilt[0].x)
			mat.set_shader_parameter("x_rot", tilt[0].y)
			mat.set_shader_parameter("glare", clampf(tilt[0].length() / 12.0, 0.0, 1.0)))
	art.pivot_offset = art.size / 2
	art.scale = Vector2.ONE * 0.85
	art.create_tween().tween_property(art, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var swing := art.create_tween()
	swing.tween_method(func(d: float): mat.set_shader_parameter("y_rot", d), -35.0, 0.0, 0.4).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	Sfx.play("flip", 0.9, -4.0)
	# A veteran card's marks: from the duel (c.veteran: its owner's), else your own
	var vet_id := str(c.get("id", c.get("cardId", "")))
	if CardDB.get_card(vet_id).is_empty():
		vet_id = str(c.get("art_url", c.get("cardId", vet_id)))
	var vet := int(c.get("veteran", Game.veteran_tier(vet_id)))
	if vet > 0:
		veteran_fx(mat, vet, c)
	var info := VBoxContainer.new()
	info.position = Vector2(980, 230)
	info.custom_minimum_size = Vector2(560, 0)
	info.add_theme_constant_override("separation", 12)
	veil.add_child(info)
	var rarity := int(c.get("rarity", 1)) if c.get("rarity") != null else 1
	info.add_child(label(str(c.get("name", "?")), 48, Color.WHITE, true))
	var kind := str(c.get("cardType", c.get("card_type", "")))
	var line: Array = [TYPE_NAMES.get(kind, "CARD"), str(RARITY_LABEL.get(rarity, "")).to_upper()]
	var sub = c.get("subtype")
	if sub is String:
		line.insert(1, sub.to_upper())
	if c.get("authority") != null:
		line.append("AUTHORITY %d" % int(c.authority))
	var kind_line := label("  ·  ".join(line), 20, rarity_color(rarity))
	kind_line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART   # (a long type line wraps, not off the edge)
	kind_line.custom_minimum_size = Vector2(560, 0)
	info.add_child(kind_line)
	var vet_box := veteran_box(vet_id, vet, c.has("veteran") and not c.get("mine", false), 560.0, int(c.get("vet_xp", -1)), func(i: int): VeteranLook.try_on(art, mat, i, c), int(c.get("vet_kos", -1)))
	if vet_box:
		info.add_child(vet_box)
	if kind in ["gang_member", "leader"] and c.get("attack") != null:
		var q: bool = c.get("varStats", CardDB.get_card(str(c.get("art_url", c.get("id", "")))).get("varStats", false))
		info.add_child(label("ATK ?    DEF ?" if q else "ATK %d    DEF %d" % [int(c.attack), int(c.get("defense", 0))], 32, GOLD, true))
	var body := RichTextLabel.new()
	body.bbcode_enabled = true
	body.fit_content = true
	body.custom_minimum_size = Vector2(560, 0)
	body.add_theme_font_size_override("normal_font_size", text_size(22))
	body.add_theme_font_size_override("italics_font_size", text_size(20))
	var raw := str(c.get("effectText", c.get("effect_text", "")))
	var text := Keywords.markup(raw)   # (keywords in their colours)
	var flavour = c.get("flavourText", c.get("flavour_text"))
	if flavour is String and flavour != "":
		text += "\n\n[i][color=#8a8aa0]%s[/color][/i]" % Keywords._escape(flavour)
	body.text = text
	body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info.add_child(body)
	# What its statuses (in a duel) and keywords mean, under the text
	var seen: Array = []
	for k in c.get("live_status", []):
		var skw := "EQUIP" if str(k) == "equipped" else str(k).to_upper()
		if Keywords.describe(skw) != "" and not seen.has(skw):
			seen.append(skw)
	for k in Keywords.found(raw):
		if not seen.has(k):
			seen.append(k)
	if not seen.is_empty():
		var gl := RichTextLabel.new()
		gl.bbcode_enabled = true
		gl.fit_content = true
		gl.custom_minimum_size = Vector2(560, 0)
		gl.add_theme_font_size_override("normal_font_size", text_size(17))
		gl.add_theme_font_size_override("bold_font_size", text_size(17))
		gl.add_theme_color_override("default_color", Color(0.72, 0.74, 0.86))
		gl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		# (fewer of them with a bigger Text Size, so they stay on the screen)
		gl.text = "\n".join(seen.slice(0, [6, 3, 2][clampi(int(Game.settings.get("text_size", 0)), 0, 2)]).map(func(k): return Keywords.describe(k).replace("[/color][/b]\n", "[/color][/b]  ")))
		info.add_child(gl)
	# A Striver: its evolution, this level lit up; click a level (or press ◀ ▶) to zoom into it
	var my_id := str(c.get("id", c.get("cardId", "")))
	if CardDB.get_card(my_id).is_empty():   # (a collection item: its id is the collection's, the card is its art_url)
		my_id = str(c.get("art_url", c.get("cardId", my_id)))
	var levels := CardDB.striver_line(my_id)
	var at := levels.find(my_id)
	var go_level := func(i: int):
		if i < 0 or i >= levels.size() or i == at:
			return
		Sfx.play("whoosh", 1.3, -10.0)
		veil.queue_free()
		card_zoom(parent, _same_look(c, levels[i]), true)
	if not levels.is_empty():
		info.add_child(label("EVOLUTION", 18, GOLD, true))
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		info.add_child(row)
		for i in levels.size():
			if i > 0:
				var arrow := label("▶", 26, GOLD)
				arrow.size_flags_vertical = Control.SIZE_SHRINK_CENTER
				row.add_child(arrow)
			var here: bool = i == at
			var lc := CardDB.get_card(levels[i])
			var step := VBoxContainer.new()
			step.add_theme_constant_override("separation", 2)
			row.add_child(step)
			var thumb := texture_rect(CardDB.art(levels[i]), Vector2(104, 147))
			thumb.modulate = Color.WHITE if here else Color(0.6, 0.6, 0.7)
			var frame := PanelContainer.new()
			var fb := box(Color(0, 0, 0, 0), GOLD if here else Color(1, 1, 1, 0.15), 3 if here else 1, 6)
			for k in ["content_margin_left", "content_margin_right", "content_margin_top", "content_margin_bottom"]:
				fb.set(k, 2)
			frame.add_theme_stylebox_override("panel", _glow(fb, GOLD, 0.7) if here else fb)
			frame.add_child(thumb)
			frame.pivot_offset = Vector2(54, 75)
			step.add_child(frame)
			var tag := label("LV%d  ·  %d / %d" % [i + 1, int(lc.get("attack", 0)), int(lc.get("defense", 0))], 14,
				GOLD if here else MUTED, true)
			tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			tag.custom_minimum_size = Vector2(108, 0)
			step.add_child(tag)
			if not here:   # the other levels: lift and light up on hover, open on a click
				frame.mouse_filter = Control.MOUSE_FILTER_STOP
				frame.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
				frame.tooltip_text = "See %s (level %d)" % [str(lc.get("name", "")), i + 1]
				frame.mouse_entered.connect(func():
					thumb.modulate = Color.WHITE
					frame.create_tween().tween_property(frame, "scale", Vector2.ONE * 1.07, 0.1).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
				frame.mouse_exited.connect(func():
					thumb.modulate = Color(0.6, 0.6, 0.7)
					frame.create_tween().tween_property(frame, "scale", Vector2.ONE, 0.12))
				frame.gui_input.connect(func(e):
					if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
						go_level.call(i))
		# How each level promotes: its own text's PROMOTE lines (every Striver's is different)
		for i in levels.size() - 1:
			var lines := Array(str(CardDB.get_card(levels[i]).get("effectText", "")).split("\n")).filter(
				func(t): return "PROMOTE this card" in t)
			if lines.is_empty():
				continue
			var how := label("LV%d ▶ LV%d:  %s" % [i + 1, i + 2, "  ".join(lines)], 16, GOLD if i == at else MUTED)
			how.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			how.custom_minimum_size = Vector2(560, 0)
			info.add_child(how)
	# A tall column (long text, a Striver's levels, a bigger Text Size) moves up, then shrinks, to stay above the hint
	var fit := func():
		if not is_instance_valid(info):
			return
		var h := info.get_combined_minimum_size().y
		info.position.y = clampf(995.0 - cut() - h, 30.0, 230.0 - cut() / 2.0)
		info.scale = Vector2.ONE * minf(1.0, (995.0 - cut() - info.position.y) / maxf(1.0, h))
	fit.call_deferred()
	# Keys: ◀ ▶ step through a Striver's levels; Esc (or Space / Enter) closes
	veil.focus_mode = Control.FOCUS_ALL
	veil.gui_input.connect(func(e):
		if e is InputEventKey and e.pressed and not e.echo:
			match e.keycode:
				KEY_LEFT, KEY_A:
					go_level.call(at - 1)
				KEY_RIGHT, KEY_D:
					go_level.call(at + 1)
				KEY_ESCAPE, KEY_SPACE, KEY_ENTER, KEY_KP_ENTER:
					pop_close(veil)
			veil.accept_event())
	veil.grab_focus.call_deferred()
	var hint := label(touch_words("Click anywhere to close" + ("  ·  ◀ ▶ or click a level to see it" if levels.size() > 1 else "")), 18, MUTED)
	hint.size = Vector2(1920, 26)
	hint.position = Vector2(0, frame().y - (70.0 if cut() == 0.0 else 44.0))
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	veil.add_child(hint)
	if not instant:
		veil.modulate.a = 0.0
		veil.create_tween().tween_property(veil, "modulate:a", 1.0, 0.12)
