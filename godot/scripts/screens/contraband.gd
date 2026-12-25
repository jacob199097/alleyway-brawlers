extends Screen
## Contraband bundles. The client only names a bundle; the server owns price and amount (GET /api/shop/contraband says them,
## BUNDLES is what's shown until it has) and grants it once per verified payment. The server also says whether Contraband is on
## sale at all (not before the game is released): if not, the bundles are shown but can't be bought.
## Their pictures: tools/blender/render_contraband.py (no words in them: the game writes the amount and the price).

const BUNDLES := [
	{"id": "cb_500", "contraband": 500, "priceCents": 499},
	{"id": "cb_1200", "contraband": 1200, "priceCents": 999},
	{"id": "cb_2500", "contraband": 2500, "priceCents": 1999},
	{"id": "cb_7000", "contraband": 7000, "priceCents": 4999},
	{"id": "cb_15000", "contraband": 15000, "priceCents": 9999},
]
const WIDE := 330.0

var _balance: Label
var _closed := ""   # why nothing can be bought (the server's words), "" while Contraband is on sale


func _low() -> bool:
	return true


func _ready() -> void:
	back_to = "shop"
	UI.background(self, "menu_background.jpg", 0.0)
	UI.title(self, "PURCHASE CONTRABAND", UI.PURPLE)
	_balance = UI.label("", 26, UI.PURPLE, true)
	_balance.size = Vector2(1920, 34)
	_balance.position = Vector2(0, UI.low(100, 82))
	_balance.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(_balance)
	_refresh()
	UI.back_button(self, func(): Game.go("shop"))
	if not needs_server("Purchasing"):
		return
	var slab := UI.glass(UI.panel(UI.PURPLE, Color(0, 0, 0, 0.9)), Color(0.04, 0.01, 0.06, 0.62))
	slab.position = Vector2(60, UI.low(300, 208))
	slab.custom_minimum_size = Vector2(1800, 0)
	add_child(slab)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 26)
	slab.add_child(row)
	for i in BUNDLES.size():
		row.add_child(_bundle(BUNDLES[i], i))
	_price(row, BUNDLES)
	UI.stagger(row.get_children(), 0.1, 0.07)
	var s := await Api.request("GET", "/api/shop/contraband")   # (an older server has no such page: on sale)
	if not is_inside_tree() or not s.ok or not s.data is Dictionary:
		return
	if s.data.get("bundles") is Array:
		_price(row, s.data.bundles)
	if s.data.get("open", true) == false:
		_close(row, str(s.data.get("message", "")))


## One bundle: its picture, how much is in it, what it's worth beside the smallest one, and its price to buy it by.
func _bundle(b: Dictionary, i: int) -> Control:
	var col := VBoxContainer.new()
	col.name = b.id
	col.add_theme_constant_override("separation", 6)
	col.add_child(_bundle_art(b, i))
	var words := [["amount", 58, Color.WHITE], ["what", 24, UI.PURPLE.lightened(0.35)], ["value", 24, UI.GOLD]]
	for w in words:
		var l := UI.label("CONTRABAND" if w[0] == "what" else " ", w[1], w[2], true)
		l.name = w[0]
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		col.add_child(l)
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 4)
	col.add_child(gap)
	var buy := UI.button("PURCHASE", _purchase.bind(b), Vector2(WIDE, 68), UI.PURPLE)
	buy.name = "buy"
	buy.add_theme_font_size_override("font_size", 30)
	col.add_child(buy)
	return col


## The amounts and prices. Each bundle says how much more Contraband it gives for the money than the smallest one; the one that
## gives the most says so.
func _price(row: Control, bundles: Array) -> void:
	var each := {}
	for b in bundles:
		each[str(b.id)] = float(b.contraband) / maxf(1.0, float(b.priceCents))
	var least: float = each.values().min()
	var most: float = each.values().max()
	for b in bundles:
		var col := row.get_node_or_null(str(b.id))
		if col == null:
			continue
		var more := roundi((each[str(b.id)] / least - 1.0) * 100.0)
		var best: bool = more > 0 and is_equal_approx(each[str(b.id)], most)
		(col.get_node("amount") as Label).text = _thousands(int(b.contraband))
		(col.get_node("value") as Label).text = " " if more <= 0 else ("BEST VALUE  +%d%%" if best else "+%d%% MORE FOR THE MONEY") % more
		(col.get_node("buy") as Button).text = "$%d.%02d" % [int(b.priceCents) / 100, int(b.priceCents) % 100]


func _thousands(n: int) -> String:
	return "%d,%03d" % [n / 1000, n % 1000] if n >= 1000 else str(n)


## Not on sale (before the game is released): the bundles dimmed, every PURCHASE crossed out, and a
## sign that says so.
func _close(row: Control, why: String) -> void:
	_closed = why if why != "" else "Contraband goes on sale when the game is released."
	row.modulate = Color(0.62, 0.62, 0.7)
	for col in row.get_children():
		UI.strike(col.get_node("buy") as Button, _closed)
	var banner := UI.label("ON SALE WHEN THE GAME IS RELEASED", 36, UI.GOLD, true)
	banner.size = Vector2(1920, 48)
	banner.position = Vector2(0, UI.low(176, 122))
	banner.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(banner)
	var note := UI.label("Nothing can be bought yet. The Contraband you have still spends in the Shop.", 22, Color(0.86, 0.88, 0.96))
	note.size = Vector2(1920, 30)
	note.position = Vector2(0, UI.low(230, 172))
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(note)


## A bundle's picture: it floats gently (each on its own beat), and lifts and brightens under the
## mouse (buying stays on the button under it).
func _bundle_art(b: Dictionary, i: int) -> Control:
	var holder := Control.new()
	var tall := UI.low(WIDE, 262.0)
	holder.custom_minimum_size = Vector2(WIDE, tall)
	holder.mouse_filter = Control.MOUSE_FILTER_PASS
	var art := UI.texture_rect(UI.tex("contraband/%s.png" % str(b.id).trim_prefix("cb_")), Vector2(tall, tall))
	art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	art.position.x = (WIDE - tall) / 2
	art.pivot_offset = Vector2(tall, tall) / 2
	holder.add_child(art)
	if not Game.photosafe():
		var bob := art.create_tween().set_loops()
		bob.tween_interval(i * 0.37)   # (out of step with the others)
		bob.tween_property(art, "position:y", -7.0, 1.6).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		bob.tween_property(art, "position:y", 0.0, 1.6).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	holder.mouse_entered.connect(func():
		Sfx.play("hover", randf_range(0.96, 1.04), -6.0)
		var t := art.create_tween().set_parallel()
		t.tween_property(art, "scale", Vector2.ONE * 1.07, 0.14).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		t.tween_property(art, "modulate", Color(1.25, 1.15, 1.3), 0.14))
	holder.mouse_exited.connect(func():
		var t := art.create_tween().set_parallel()
		t.tween_property(art, "scale", Vector2.ONE, 0.16)
		t.tween_property(art, "modulate", Color.WHITE, 0.2))
	return holder


func _refresh(from := -1) -> void:
	var now := int(Game.player.get("contraband", 0))
	if from >= 0 and from != now:
		UI.count_up(_balance, from, now, 0.8, "BALANCE  %d CB", "click")
		_balance.pivot_offset = _balance.size / 2
		_balance.scale = Vector2.ONE * 1.12
		_balance.create_tween().tween_property(_balance, "scale", Vector2.ONE, 0.4).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	else:
		_balance.text = "BALANCE  %d CB" % now


func _purchase(b: Dictionary) -> void:
	if _closed != "":
		UI.toast(self, _closed, UI.MUTED)
		return
	if Game.steam.active:
		_steam_purchase(b)
		return
	var r := await Api.request("POST", "/api/shop/contraband/purchase", {"bundleId": b.id})
	if not r.ok:
		UI.toast(self, r.error, UI.RED)
		return
	var was := int(Game.player.get("contraband", 0))
	Game.player.contraband = r.data.get("newContraband", Game.player.get("contraband", 0))
	_refresh(was)
	Sfx.play("promote")
	UI.toast(self, "+%d Contraband added!" % int(r.data.get("contrabandGranted", 0)), UI.PURPLE)


## The Steam build: Steam's wallet (backend/routes/steam.js). The server opens the order, Steam shows
## it in its overlay, and once the player approves it there the server completes it and adds the
## Contraband (once).
func _steam_purchase(b: Dictionary) -> void:
	if not Game.player.get("steam_linked", false):
		var why: String = await Game.link_steam()   # (buying through Steam needs the Steam account linked)
		if why != "":
			UI.toast(self, why, UI.RED)
			return
	var spin := UI.spinner(self, Vector2(960, UI.frame().y - 120), "OPENING STEAM…")
	var r := await Api.request("POST", "/api/steam/purchase/init", {"bundleId": b.id, "language": Game.steam.language()})
	if not r.ok:
		spin.queue_free()
		UI.toast(self, r.error, UI.RED)
		return
	var order := str(r.data.get("orderId", ""))
	spin.text = "APPROVE THE PURCHASE IN STEAM…"
	var answer := {"done": false, "ok": false}
	var on := func(order_id: String, authorized: bool):
		if order_id == order:
			answer.done = true
			answer.ok = authorized
	Game.steam.purchase_answered.connect(on)
	var give_up := Time.get_ticks_msec() + 10 * 60 * 1000
	while not answer.done and Time.get_ticks_msec() < give_up and is_inside_tree():
		await get_tree().process_frame
	Game.steam.purchase_answered.disconnect(on)
	if not is_inside_tree():
		return
	if not answer.ok:
		spin.queue_free()
		UI.toast(self, "Purchase cancelled: nothing was charged.", UI.MUTED)
		return
	spin.text = "ADDING YOUR CONTRABAND…"
	var f := await Api.request("POST", "/api/steam/purchase/finalize", {"orderId": order})
	spin.queue_free()
	if not f.ok:
		UI.toast(self, f.error, UI.RED)
		return
	var was := int(Game.player.get("contraband", 0))
	Game.player.contraband = f.data.get("newContraband", Game.player.get("contraband", 0))
	_refresh(was)
	Sfx.play("promote")
	UI.toast(self, "+%d Contraband added!" % int(f.data.get("contrabandGranted", 0)), UI.PURPLE)
