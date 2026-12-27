class_name Screen
extends Control
## Base for menu screens: a full 1920×1080 control (on a phone, lower: _low) with the shared theme.
## Esc returns to `back_to` (when set and no dialog is open).

var back_to := ""
var _settled := false


## Whether it can be laid out lower than 1080 (a phone: everything on it bigger, widescreen.gd): what's at its
## bottom has to go by UI.frame() / UI.cut().
func _low() -> bool:
	return false


func _enter_tree() -> void:
	if Game.wide and get_parent() == get_tree().root:
		Game.wide.use(_low())
	theme = UI.theme()
	position = Vector2.ZERO
	size = UI.frame()
	_intro.call_deferred()


## Entrance: the screen settles in from a slight zoom while its pieces fade up one after
## another (the full-screen background is already there).
## Screens that build their content after a server request call it again once it's built.
func _intro() -> void:
	if not _settled:
		_settled = true
		pivot_offset = size / 2
		scale = Vector2.ONE * 1.025
		create_tween().tween_property(self, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var delay := 0.0
	for c in get_children():
		# Skip the background, and anything already fading in on its own (alpha below 1)
		if not c is CanvasItem or not c.visible or c.modulate.a < 0.99 or (c is Control and c.size.x >= 1900.0):
			continue
		c.modulate.a = 0.0
		c.create_tween().tween_property(c, "modulate:a", 1.0, 0.3).set_delay(delay)
		delay = minf(delay + 0.04, 0.4)


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_ESCAPE and back_to != "":
		get_viewport().set_input_as_handled()
		var open := UI.dialog_open(self)   # (a dialog is up: Esc answers it, e.g. CANCEL, and stays here)
		if open:
			if open.has_meta("cancel"):
				(open.get_meta("cancel") as Callable).call()
			return
		Game.go(back_to)


## What this screen needs from the server didn't come: says so, with TRY AGAIN (`again`: what asks for it; the screen opened anew,
## unless it's given) and the way back. An empty room, or "no cards yet", would be the wrong thing to show.
func couldnt_load(r: Dictionary, again := Callable(), back := Callable()) -> void:
	if not is_inside_tree() or Api.token == "":   # (gone already, or their login has run out: the login screen is on its way)
		return
	var retry := again if again.is_valid() else func(): Game.go(Game.SCREENS.find_key(scene_file_path))
	var why := str(r.get("error", ""))
	var buttons: Array = [["TRY AGAIN", retry, UI.GREEN]]
	if back.is_valid() or back_to != "":
		buttons.append(["BACK", back if back.is_valid() else func(): Game.go(back_to)])
	UI.dialog(self, "COULDN'T LOAD THIS", why if why != "" else "The server's answer made no sense. The game may need updating.", buttons, UI.RED)


## Requires a signed-in player: in offline mode, shows a notice and returns false.
func needs_server(what: String) -> bool:
	if not Game.offline:
		return true
	var p := UI.panel(UI.RED)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	p.add_child(col)
	var h := UI.label("OFFLINE", 40, UI.RED, true)
	h.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(h)
	var t := UI.label("%s needs the game server: your cards, currency and decks live there.\nSign in when you're connected to play online." % what, 22)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(t)
	add_child(p)
	var sz := p.get_combined_minimum_size()
	p.position = (UI.frame() - sz) / 2
	return false
