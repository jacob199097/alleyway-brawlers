extends RefCounted
## How heavy a card is, and what it throws up when it lands. The heavier it is, the harder it comes down: the more
## the screen shakes, the more dust, the more the cards next to it jump (duel.gd _impact).
## What the ground is made of is the arena's: "ground" {kind, color} in data/arenas.json, one of GROUND here.
## (No class_name: a patch can't add one. Use preload.)

## Each ground's layers: [picture, how many, speed, gravity, seconds, size, add light, how strongly, how much it grows]
const GROUND := {
	"dust": [["puff", 26, 260.0, -20.0, 0.95, 0.75, false, 0.42, 2.2], ["grit", 16, 420.0, 900.0, 0.55, 0.5, false, 0.9, 1.0]],
	"sand": [["puff", 34, 330.0, -10.0, 1.2, 0.8, false, 0.5, 2.6], ["grit", 26, 380.0, 700.0, 0.6, 0.35, false, 0.9, 1.0]],
	"dirt": [["puff", 18, 220.0, 0.0, 0.8, 0.7, false, 0.45, 2.0], ["grit", 26, 470.0, 1200.0, 0.65, 0.8, false, 1.0, 1.0]],
	"wet": [["drop", 34, 430.0, 1000.0, 0.6, 0.5, false, 0.85, 0.7], ["puff", 14, 260.0, -30.0, 0.7, 0.6, false, 0.22, 2.2]],
	"water": [["drop", 48, 520.0, 1050.0, 0.75, 0.62, false, 0.9, 0.7], ["ring", 9, 60.0, 0.0, 0.9, 0.4, true, 0.5, 3.4], ["puff", 14, 240.0, -20.0, 0.8, 0.6, false, 0.25, 2.2]],
	"snow": [["puff", 32, 300.0, -10.0, 1.2, 0.75, false, 0.6, 2.2], ["sliver", 18, 480.0, 900.0, 0.7, 0.55, false, 0.95, 1.0]],
	"glass": [["sliver", 34, 560.0, 900.0, 0.8, 0.7, true, 0.9, 1.0], ["dot", 18, 300.0, 0.0, 0.7, 0.2, true, 0.8, 0.5]],
	"sparks": [["dot", 40, 640.0, 900.0, 0.65, 0.16, true, 1.0, 0.3], ["puff", 14, 230.0, -20.0, 0.8, 0.65, false, 0.35, 2.2], ["grit", 10, 400.0, 1100.0, 0.6, 0.7, false, 1.0, 1.0]],
	"embers": [["dot", 40, 420.0, -160.0, 1.2, 0.2, true, 1.0, 0.3], ["puff", 24, 250.0, -60.0, 1.1, 0.8, false, 0.5, 2.4], ["grit", 14, 420.0, 1000.0, 0.6, 0.6, false, 1.0, 1.0]],
	"motes": [["dot", 36, 330.0, -50.0, 1.4, 0.2, true, 0.9, 0.4], ["puff", 14, 220.0, -10.0, 1.0, 0.7, true, 0.12, 2.4]],
	"spores": [["dot", 30, 260.0, -70.0, 1.6, 0.22, true, 0.9, 0.5], ["leaf", 14, 360.0, 420.0, 1.1, 0.7, false, 0.95, 1.0]],
	"glitter": [["leaf", 26, 420.0, 700.0, 0.9, 0.5, true, 0.9, 1.0], ["dot", 26, 380.0, 200.0, 0.8, 0.14, true, 1.0, 0.4]],
	"bone": [["puff", 26, 240.0, -20.0, 1.1, 0.75, false, 0.4, 2.3], ["sliver", 14, 440.0, 1100.0, 0.7, 0.7, false, 1.0, 1.0]],
}
static var _tex := {}


## 0 (a token) to 1 (the biggest there is): what it costs, how hard it hits, and a Legendary's or a leader's name.
static func of(c: Dictionary) -> float:
	if c.is_empty():
		return 0.3
	var w := 0.12 + 0.052 * float(int(c.get("authority", 1))) + clampf(float(int(c.get("atk", c.get("attack", 0)))) / 3500.0, 0.0, 1.0) * 0.28
	if int(c.get("rarity", 1)) >= 5:
		w += 0.14
	if str(c.get("cardType", "")) == "leader":
		w = maxf(w, 0.85)
	if str(c.get("cardType", "")) in ["hustle", "ambush"]:
		w = 0.2
	return clampf(w * (0.75 if c.get("token", false) else 1.0), 0.1, 1.0)


## What flies up from under a card that lands: out from its edges, flat along the ground, then up.
## w: how heavy (of). half: half the card's size on the board. amount: 0 to 1, how much of it to draw.
static func land(parent: Node, at: Vector2, half: Vector2, w: float, ground: Dictionary, amount := 1.0) -> void:
	if amount <= 0.0:
		return
	var col := Color(str(ground.get("color", "#b8ab9a")))
	for layer in GROUND.get(str(ground.get("kind", "dust")), GROUND.dust):
		var p := CPUParticles2D.new()
		p.position = at
		p.one_shot = true
		p.explosiveness = 0.96
		p.amount = maxi(3, roundi(int(layer[1]) * lerpf(0.45, 1.5, w) * (1.7 if str(layer[0]) == "puff" else 1.0) * amount))
		p.lifetime = float(layer[4]) * lerpf(0.75, 1.2, w)
		p.texture = picture(str(layer[0]))
		# From the card's edges, each its own way out (seen from above at a slant: less up and down than across)
		var points := PackedVector2Array()
		var ways := PackedVector2Array()
		for i in 28:
			var a := TAU * i / 28.0
			var d := Vector2.from_angle(a)
			var edge := d * minf(half.x / maxf(absf(d.x), 0.001), half.y / maxf(absf(d.y), 0.001))
			points.append(edge * 0.94)
			ways.append((d * Vector2(1.0, 0.72) + (Vector2(0, -0.35) if float(layer[3]) > 0.0 else Vector2.ZERO)).normalized())
		p.emission_shape = CPUParticles2D.EMISSION_SHAPE_DIRECTED_POINTS
		p.emission_points = points
		p.emission_normals = ways
		p.direction = Vector2.RIGHT
		p.spread = 16.0
		var speed := float(layer[2]) * lerpf(0.55, 1.35, w)
		p.initial_velocity_min = speed * 0.35
		p.initial_velocity_max = speed
		p.gravity = Vector2(0, float(layer[3]))
		var puff := str(layer[0]) == "puff"
		p.damping_min = speed * (1.0 if puff else 0.2)
		p.damping_max = speed * (1.5 if puff else 0.5)
		var size := float(layer[5]) * lerpf(0.7, 1.25, w)
		p.scale_amount_min = size * 0.5
		p.scale_amount_max = size
		var grow := Curve.new()
		grow.max_value = maxf(1.0, float(layer[8]))
		grow.add_point(Vector2(0, 1.0 if float(layer[8]) < 1.0 else 0.55))
		grow.add_point(Vector2(1, float(layer[8])))
		p.scale_amount_curve = grow
		p.angle_max = 360.0
		if str(layer[0]) in ["sliver", "leaf", "grit"]:
			p.angular_velocity_min = -540.0
			p.angular_velocity_max = 540.0
		var hue := col if str(layer[0]) != "drop" else col.lerp(Color.WHITE, 0.45)
		if str(layer[0]) == "grit":
			hue = col.darkened(0.35)
		var g := Gradient.new()
		g.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
		g.colors = PackedColorArray([Color(hue.lightened(0.25), minf(1.0, float(layer[7]) * 1.35)), Color(hue, float(layer[7]) * 0.85), Color(hue, 0.0)])
		p.color_ramp = g
		if layer[6]:
			var m := CanvasItemMaterial.new()
			m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
			p.material = m
		p.z_index = 9 if puff else 30   # (dust rolls out from under the cards; what's thrown goes over them)
		parent.add_child(p)
		p.emitting = true
		p.finished.connect(p.queue_free)


## A soft cloud, a drop, a chip of stone, a sliver of glass... drawn once each.
static func picture(what: String) -> Texture2D:
	if _tex.has(what):
		return _tex[what]
	var img := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	var noise := FastNoiseLite.new()
	noise.seed = 7
	noise.frequency = 0.055
	for y in 64:
		for x in 64:
			var p := Vector2(x - 31.5, y - 31.5) / 31.5
			var r := p.length()
			var a := 0.0
			var lum := 1.0
			match what:
				"puff":
					a = clampf((1.0 - r) * 1.5 + noise.get_noise_2d(x, y) * 0.9, 0.0, 1.0) * smoothstep(1.0, 0.55, r)
					lum = 0.82 + 0.18 * clampf(-p.y + noise.get_noise_2d(x + 90, y), -1.0, 1.0)
				"drop":
					a = smoothstep(0.42, 0.3, r)
					lum = 0.75 + 0.25 * smoothstep(0.3, 0.0, p.distance_to(Vector2(-0.12, -0.14)))
				"ring":
					a = smoothstep(0.1, 0.0, absf(r - 0.85))
				"grit":
					var q := absf(p.x) * 1.1 + absf(p.y) * 1.5 + 0.25 * absf(p.x - p.y)
					a = smoothstep(0.46, 0.38, q)
					lum = 1.0 if p.y < p.x * 0.4 else 0.62
				"sliver":
					var s := absf(p.y) * 4.6 + absf(p.x + p.y * 0.8) * 1.25
					a = smoothstep(0.9, 0.78, s)
					lum = 1.0 if p.y < 0.0 else 0.6
				"leaf":
					var l := absf(p.y) * 2.4 + p.x * p.x * 1.4
					a = smoothstep(0.8, 0.7, l)
					lum = 0.8 if absf(p.y) < 0.03 else 1.0
				_:
					a = pow(clampf(1.0 - r, 0.0, 1.0), 1.4)
			img.set_pixel(x, y, Color(lum, lum, lum, a))
	img.generate_mipmaps()
	_tex[what] = ImageTexture.create_from_image(img)
	return _tex[what]
