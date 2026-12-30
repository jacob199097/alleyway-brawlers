## Living card art: an animated card's picture as a relief you can look round, with parts of it moving and Blender's
## effects burning in it (shaders/card_live.gdshader). What happens where on each card is a line in
## data/live_art.json (its _about explains the words); its layers are in assets/live (tools/live_art).
## A card with no layers (new from the server, say) keeps its artFx (UI.art_anim_fx).
extends RefCounted

const DIR := "res://assets/live/"
const SHEETS: Array[String] = [DIR + "fx.webp", DIR + "props.webp"]
const LIVE := preload("res://shaders/card_live.gdshader")
const FLAT := preload("res://shaders/card.gdshader")

const SPRITES := {"fire": 0.0, "smoke": 1.0, "burst": 2.0, "splash": 3.0, "bolt": 4.0, "sparks": 5.0, "lamp": 6.0, "glint": 7.0,
	"orb": 8.0, "muzzle": 9.0, "ring": 10.0, "flame": 11.0}
const ZONES := {"flow": 1.0, "spin": 2.0, "scroll": 3.0, "sway": 4.0, "ripple": 5.0, "swirl": 6.0, "hum": 7.0, "burn": 8.0}
const MASKS := {"all": 0.0, "hot": 1.0, "glow": 2.0, "smoky": 3.0, "key": 4.0, "pale": 5.0}
const AIR := {"embers": 1.0, "ash": 2.0, "rain": 3.0, "bubbles": 4.0, "motes": 5.0, "snow": 6.0, "stars": 7.0}
const PROPS := ["card", "spade", "chip", "coin", "die", "casing", "tag", "crystal", "rock", "bone", "leaf", "glass", "plank", "note",
	"feather", "skull", "page", "ice"]   # (ice: the crystal, in ice blue: card_core.gdshaderinc)
const WAYS := {"down": Vector2(0.12, 1.0), "up": Vector2(0.1, -1.0), "left": Vector2(-1.0, 0.25), "right": Vector2(1.0, 0.25)}
## Outline, low, mid, high, core
const PALETTES := {
	"fire": ["#1a0508", "#db330d", "#ff8017", "#ffd44d", "#fffadb"],
	"ghost": ["#03201c", "#0a7a5c", "#1fd49a", "#8dffd2", "#f0fff8"],
	"violet": ["#14041f", "#5a16b0", "#a63cff", "#d9a0ff", "#fdf2ff"],
	"pink": ["#23040f", "#c4123f", "#ff2f63", "#ff8fa6", "#fff0f2"],
	"magenta": ["#1f0418", "#a8128f", "#ff38d0", "#ff9aec", "#fff0fd"],
	"blue": ["#040a24", "#0f3fd0", "#2f8dff", "#8fd8ff", "#f2fcff"],
	"ice": ["#06172a", "#2a7fb8", "#6fd0f5", "#c2f2ff", "#ffffff"],
	"toxic": ["#0c1604", "#4c8a06", "#96dc14", "#d6ff6a", "#fbffe4"],
	"gold": ["#221204", "#b86a08", "#ffb52a", "#ffe08a", "#fffbe6"],
	"red": ["#1c0305", "#a10c12", "#f0261f", "#ff7a5c", "#fff0e6"],
	"white": ["#15171c", "#7f8896", "#c9d2de", "#eef3f8", "#ffffff"],
	"grey": ["#0e0d12", "#3b3843", "#6d6976", "#a9a5b0", "#d8d5dc"],
	"soot": ["#080608", "#1f1a1e", "#3f363a", "#6a5c5c", "#94827c"],
	"teal": ["#041a20", "#0b6f7d", "#22c5cf", "#8ef4ee", "#f2fffe"],
	"sea": ["#04202a", "#17667a", "#3fb4c4", "#a5eef0", "#f6ffff"],
	"mauve": ["#120a1c", "#3a2354", "#6b4391", "#a57fc9", "#dcc6ee"],
	"haze": ["#0d1204", "#3f4a10", "#78881c", "#b5c43a", "#e6f08c"],
}

static var _lines := {}      # card id -> its line, from the data file
static var _parsed := {}     # card id -> the shader's numbers
static var _loaded := false
static var _kept := {}       # card id -> its layers, the ones used last
static var _faces := {}      # card id -> where its face is (data/comic.json)
static var _sheets: Array = []   # the effects' and the tumbling things' pictures
static var _asked := {}      # files being read in the background


static func line_of(id: String) -> String:
	if not _loaded:
		_loaded = true
		var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/live_art.json"))
		if d is Dictionary and d.get("cards") is Dictionary:
			_lines = d.cards
		d = JSON.parse_string(FileAccess.get_file_as_string("res://data/comic.json"))
		if d is Dictionary and d.get("faces") is Dictionary:
			_faces = d.faces
	return str(_lines.get(id, ""))


static func has(id: String) -> bool:
	return id != "" and ResourceLoader.exists(DIR + id + ".webp") and ResourceLoader.exists(DIR + id + "_b.webp")


## Makes m a living card's material, or puts it back to a plain one. True: it's alive, or will be in a moment
## (its layers are read in the background the first time: until then the card is a still picture).
static func apply(m: ShaderMaterial, card: Dictionary) -> bool:
	var id := ""
	if not card.is_empty():
		for k in ["art_url", "cardId", "id"]:
			if card.has(k) and has(str(card[k])):
				id = str(card[k])
				break
	m.set_meta("live", id)
	var got := _layers(id) if id != "" else []
	if got.is_empty():
		if m.shader == LIVE:
			m.shader = FLAT
		if id != "":
			_when_ready(weakref(m), id, card)
		return id != ""
	_dress(m, id, card, got)
	return true


static func _dress(m: ShaderMaterial, id: String, card: Dictionary, got: Array) -> void:
	if m.shader != LIVE:
		m.shader = LIVE
	var p := _numbers(id, card)
	for k in p:
		m.set_shader_parameter(k, p[k])
	m.set_shader_parameter("live_depth", got[0])
	m.set_shader_parameter("live_behind", got[1])
	m.set_shader_parameter("live_own", 1.0 if got.size() < 3 else 0.0)
	if got.size() > 2:
		m.set_shader_parameter("live_art", got[2])
	m.set_shader_parameter("live_fx", _sheets[0])
	m.set_shader_parameter("live_props", _sheets[1])
	# How finely the relief is looked through: by how big the card is drawn
	var w: float = (m.get_shader_parameter("quad_size") as Vector2).x if m.get_shader_parameter("quad_size") is Vector2 else 0.0
	var steps := 56 if w > 520.0 else 36 if w > 260.0 else 22
	if Game.mobile() or Game.battery_saver():
		steps = mini(steps, 24 if w > 520.0 else 14)
	m.set_shader_parameter("live_steps", steps)


static func _paths(id: String) -> Array[String]:
	var out: Array[String] = [DIR + id + ".webp", DIR + id + "_b.webp"]
	if line_of(id).contains("clean ") and ResourceLoader.exists(DIR + id + "_p.webp"):   # (an update can't take an old one away)
		out.append(DIR + id + "_p.webp")
	return out


## A card's layers ([depth, what's behind, its cleaned picture if it has one]) if they're in memory; else [], and
## they start loading. The last ones used stay.
static func _layers(id: String) -> Array:
	if _kept.has(id) and _sheets.size() == 2:
		var got: Array = _kept[id]
		_kept.erase(id)   # (to the end: the most recently used)
		_kept[id] = got
		return got
	for p in _paths(id) + SHEETS:
		if not _asked.has(p):
			_asked[p] = true
			ResourceLoader.load_threaded_request(p)
	return []


static func _when_ready(m: WeakRef, id: String, card: Dictionary) -> void:
	var tree := Engine.get_main_loop() as SceneTree
	while true:
		await tree.process_frame
		var mat := m.get_ref() as ShaderMaterial
		if _take(id):
			if mat != null and mat.get_meta("live", "") == id:
				_dress(mat, id, card, _layers(id))
			return


## Whether a card's layers have arrived (and puts them by).
static func _take(id: String) -> bool:
	if _kept.has(id) and _sheets.size() == 2:
		return true
	var paths := _paths(id)
	for p in paths + SHEETS:
		if _asked.has(p) and ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return false
	if _sheets.is_empty():
		_sheets = SHEETS.map(_fetch)
	_kept[id] = paths.map(_fetch)
	while _kept.size() > (10 if Game.mobile() else 30):
		_kept.erase(_kept.keys()[0])
	return true


static func _fetch(p: String) -> Texture2D:
	return ResourceLoader.load_threaded_get(p) if _asked.erase(p) else load(p)


## A card's line in the shader's numbers (kept: a card's face is drawn many times over)
static func _numbers(id: String, card: Dictionary) -> Dictionary:
	if _parsed.has(id):
		return _parsed[id]
	var line := line_of(id)
	if line == "":
		line = _from_fx(card.get("artFx", CardDB.get_card(id).get("artFx")))
	var out := read(line)
	var f = _faces.get(id)
	out.live_face = Vector3(f[0], f[1], f[2]) if f is Array and f.size() > 2 else Vector3.ZERO
	_parsed[id] = out
	return out


## An animated card nobody has written a line for: from its artFx
static func _from_fx(fx) -> String:
	if not (fx is Dictionary):
		return ""
	var tint := str(fx.get("tint", "#ffb050"))
	var parts: Array[String] = []
	match str(fx.get("kind", "")):
		"fire": parts.append("flow .5 .5 .9 .9 0 -1 hot")
		"neon", "energy": parts.append("hum .5 .5 .9 .9 .8 glow")
		"storm": parts.append("bolt .2 .45 .6 behind")
		"fog", "wisps": parts.append("flow .5 .5 .9 .9 .5 -.15 smoky far")
		"water": parts.append("ripple .5 .7 .9 .6 1 all far")
		"stars": parts.append("hum .5 .5 .9 .9 .6 glow slow")
		"sway", "drift", "heat": parts.append("sway .5 .5 .8 .8 .7 all far")
	if fx.has("parts"):
		parts.append("%s %.2f %s" % [fx.parts, float(fx.get("partsAmt", 0.5)), str(fx.get("partsColor", tint))])
	elif str(fx.get("kind", "")) == "stars":
		parts.append("stars .6")
	return "; ".join(parts)


static func read(line: String) -> Dictionary:
	var sa: Array[Vector4] = []
	var sb: Array[Vector4] = []
	var sc: Array[Vector4] = []
	var za: Array[Vector4] = []
	var zb: Array[Vector4] = []
	var zc: Array[Vector4] = []
	var pals: Array[String] = []
	var out := {"live_deep": 1.0, "live_breath": 1.0, "live_air": Vector4.ZERO, "live_drop": Vector4(-1, -1, 0, 1), "live_drop_dir": WAYS.down}
	for item in line.split(";", false):
		var w := item.strip_edges().split(" ", false)
		if w.is_empty():
			continue
		var n: Array[float] = []
		var words: Array[String] = []
		for i in range(1, w.size()):
			if w[i].is_valid_float():
				n.append(w[i].to_float())
			else:
				words.append(w[i])
		var verb := w[0]
		if SPRITES.has(verb) and n.size() >= 3 and sa.size() < 7:
			var pal := "fire"
			var near := -1.0
			var o := {"turn": 0.0, "out": 0.0, "hid": 0.0, "amt": 1.0, "flip": 0.0}
			match verb:
				"smoke": pal = "grey"
				"bolt": pal = "ice"
				"splash": pal = "sea"
				"sparks", "lamp", "muzzle": pal = "gold"
				"glint", "ring": pal = "white"
				"orb": pal = "violet"
			for x in words:
				if PALETTES.has(x):
					pal = x
				elif x == "behind":
					near = 0.10
					o.hid = 1.0
				elif x == "front":
					near = 0.85
				elif x == "tucked":   # (at its foot's depth, and behind whatever's nearer)
					o.hid = 1.0
				elif x == "out":
					o.out = 1.0
				elif x == "flip":
					o.flip = 1.0
				elif x.begins_with("a"):
					o.turn = deg_to_rad(x.substr(1).to_float())
				elif x.begins_with("x"):
					o.amt = x.substr(1).to_float()
				elif x.begins_with("z"):
					near = x.substr(1).to_float()
			if not pals.has(pal) and pals.size() < 4:
				pals.append(pal)
			sa.append(Vector4(n[0], n[1], n[2], o.turn))
			sb.append(Vector4(SPRITES[verb], near, fposmod(sa.size() * 0.382 + n[0], 1.0), maxi(0, pals.find(pal))))
			sc.append(Vector4(o.out, o.hid, o.amt, o.flip))
		elif verb == "burn":   # (make_layers.py has read it: the shader only needs to know of one that doesn't burn upward)
			for x in words:
				if x.length() > 1 and x[0] == "a" and x.substr(1).is_valid_float() and n.size() >= 4 and za.size() < 6:
					za.append(Vector4(n[0], n[1], maxf(n[2], 0.001), maxf(n[3], 0.001)))
					zb.append(Vector4(ZONES.burn, deg_to_rad(x.substr(1).to_float()), 0.0, 0.0))
					zc.append(Vector4.ZERO)
		elif ZONES.has(verb) and n.size() >= 4 and za.size() < 6:
			var mask := 0.0
			var where := 0.0
			var key := Color.BLACK
			for x in words:
				if MASKS.has(x):
					mask = MASKS[x]
				elif x == "far":
					where = 1.0
				elif x == "near":
					where = 2.0
				elif x.begins_with("#"):
					mask = MASKS.key
					key = Color.html(x)
			var u: float = n[4] if n.size() > 4 else 1.0
			var v: float = n[5] if n.size() > 5 else 0.0
			if verb == "sway":
				v = -1.0 if words.has("top") else 1.0 if words.has("bottom") else 0.0
			elif verb == "hum":
				v = 1.0 if words.has("slow") else 0.0
			za.append(Vector4(n[0], n[1], maxf(n[2], 0.001), maxf(n[3], 0.001)))
			zb.append(Vector4(ZONES[verb], u, v, mask))
			zc.append(Vector4(key.r, key.g, key.b, where))
		elif AIR.has(verb):
			var cols := {"embers": "#ff8a2a", "ash": "#b8b0aa", "rain": "#c8d8f0", "bubbles": "#a5eef0", "motes": "#ffe0a0", "snow": "#eef6ff", "stars": "#e8e4ff"}
			var c := Color.html(cols[verb])
			for x in words:
				if x.begins_with("#"):
					c = Color.html(x)
			out.live_air = Vector4(AIR[verb], n[0] if n.size() > 0 else 0.5, n[1] if n.size() > 1 else 0.0, 0.0)
			out.live_air_col = Vector3(c.r, c.g, c.b)
		elif verb == "drop" and words.size() > 0:
			var two := words[0].split(",")
			var a := float(PROPS.find(two[0]))
			out.live_drop = Vector4(a, float(PROPS.find(two[1])) if two.size() > 1 else a, n[0] if n.size() > 0 else 0.3, n[1] if n.size() > 1 else 1.0)
			for x in words:
				if WAYS.has(x):
					out.live_drop_dir = WAYS[x]
		elif verb == "deep" and n.size() > 0:
			out.live_deep = n[0]
		elif verb == "still":
			out.live_breath = 0.0
	var pal_cols := PackedVector3Array()
	for i in 4:
		for h in PALETTES[pals[i] if i < pals.size() else "fire"]:
			var c := Color.html(h)
			pal_cols.append(Vector3(c.r, c.g, c.b))
	out.live_pal = pal_cols
	out.live_n = sa.size()
	out.live_zn = za.size()
	for k in [["live_sa", sa, 7], ["live_sb", sb, 7], ["live_sc", sc, 7], ["live_za", za, 6], ["live_zb", zb, 6], ["live_zc", zc, 6]]:
		var a := PackedVector4Array(k[1])
		a.resize(k[2])
		out[k[0]] = a
	return out
