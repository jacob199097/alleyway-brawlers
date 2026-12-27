extends Node
## Game sounds. Each sound is a set of recordings in assets/sfx: <name>_1.ogg, <name>_2.ogg, ...
## (or just <name>.ogg / .mp3 / .wav), and each play picks one at random so repeats don't sound the same.
## Music and ambience are sounds too (music_*, amb_*), played by Game.sound (scripts/audio/soundscape.gd).
## The server also hands them out (backend/routes/content.js), so new or changed sounds reach
## players without a new build (scripts/content_sync.gd keeps them in user://content/sfx).
## A sound with no recording yet is synthesised (the _r_<name> recipes below).
## assets/sfx/README.md lists every sound and what each is for.
##   Sfx.play("slam")   Sfx.play("draw", 1.1)   Sfx.play("hit", 1.0, -3.0)

const RATE := 22050
const VOICES := 12
const DOWNLOADED := "user://content/sfx"
## New sounds fall back to an older one until they have recordings of their own
const FALLBACK := {"laser": "whoosh", "laser_beam": "riser", "pack_open": "ko", "shuffle": "draw",
	"phase_deployment": "phase", "phase_brawl": "phase", "phase_regroup": "phase",
	"turn_yours": "turn", "turn_theirs": "turn", "hover": "click", "error": "click", "karat": "click",
	# (named moments that use a near sound until they have their own recording: assets/sfx/README.md)
	"coin_flip": "flip", "coin_land": "karat", "dice_roll": "click", "dice_land": "slam", "cleanse": "promote",
	"legendary": "boom", "friend_online": "karat", "level_up": "promote", "achievement": "promote",
	"ignite": "flip", "glass_smash": "slam", "fire_roar": "riser", "chat_message": "karat",
	"cannon": "boom", "splash": "whoosh", "creak": "flip"}

var volume_db := -3.0
var _streams := {}
var _players: Array[AudioStreamPlayer] = []
var _next := 0
var _to_warm: Array = []
var _warming := -1   # the thread's task


func _ready() -> void:
	for i in VOICES:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_players.append(p)


## Gets sounds ready ahead of time, one after another on a thread of its own (reading one takes up to a tenth of a
## second), so the first play of each is on time and nothing stutters. The shop warms the pack-opening sounds, a match its own.
func warm(sounds: Array) -> void:
	for s in sounds:
		if not _streams.has(s) and not s in _to_warm:
			_to_warm.append(s)
	_warm_next()


func _warm_next() -> void:
	while _warming < 0 and not _to_warm.is_empty():
		var sound := str(_to_warm.pop_front())
		if _streams.has(sound):   # (played meanwhile)
			continue
		_warming = WorkerThreadPool.add_task(func(): _warmed.call_deferred(sound, _find(sound)))


func _warmed(sound: String, got: Array) -> void:
	if _warming < 0:   # (the game is closing)
		return
	WorkerThreadPool.wait_for_task_completion(_warming)
	_warming = -1
	if not _streams.has(sound):
		_streams[sound] = got
	_warm_next()


## The game closes: not before the thread is done with the sound it's on (it would be reading from what's gone).
func _exit_tree() -> void:
	_to_warm.clear()
	if _warming >= 0:
		WorkerThreadPool.wait_for_task_completion(_warming)
		_warming = -1


func play(sound: String, pitch := 1.0, gain_db := 0.0) -> void:
	var options: Array = _stream(sound)
	if options.is_empty():
		return
	var stream: AudioStream = options[randi() % options.size()]
	var p := _players[_next]
	_next = (_next + 1) % VOICES
	p.stream = stream
	p.pitch_scale = pitch
	p.volume_db = volume_db + gain_db
	p.play()


## A sound from a place on the screen (panned left or right with it), under parent.
func play_at(sound: String, at: Vector2, parent: Node, gain_db := 0.0, pitch := 1.0) -> void:
	var options: Array = _stream(sound)
	if options.is_empty() or not is_instance_valid(parent):
		return
	var p := AudioStreamPlayer2D.new()
	p.bus = "SFX"
	p.stream = options[randi() % options.size()]
	p.position = at
	p.max_distance = 6000.0
	p.attenuation = 0.0
	p.panning_strength = 0.8
	p.pitch_scale = pitch
	p.volume_db = volume_db + gain_db
	p.finished.connect(p.queue_free)
	parent.add_child(p)
	p.play()


## Every recording of a sound (for music and ambience, which play on their own players).
func streams(sound: String) -> Array:
	return _stream(sound)


## Forget loaded sounds (after new ones are downloaded).
func reload() -> void:
	_streams.clear()


## Every recording of a sound: downloaded ones first, then built in, then a synthesised one.
func _stream(sound: String) -> Array:
	if _streams.has(sound):
		return _streams[sound]
	var out := _find(sound)
	_streams[sound] = out
	return out


## A sound's recordings, or the one made up for it, or the older one it stands in for. (Runs on warm's thread too)
func _find(sound: String) -> Array:
	var out := _recordings(sound)
	if out.is_empty() and has_method("_r_" + sound):
		out = [call("_r_" + sound)]
	if out.is_empty() and FALLBACK.has(sound):
		out = _find(FALLBACK[sound])
	return out


func _recordings(sound: String) -> Array:
	var names: Array = ["%s.ogg" % sound, "%s.mp3" % sound, "%s.wav" % sound]
	for i in range(1, 13):
		names.append("%s_%d.ogg" % [sound, i])
		names.append("%s_%d.mp3" % [sound, i])
		names.append("%s_%d.wav" % [sound, i])
	var out: Array = []
	for n in names:
		var s: AudioStream = null
		var file := "%s/%s" % [DOWNLOADED, n]
		if FileAccess.file_exists(file):
			if n.ends_with(".ogg"):
				s = AudioStreamOggVorbis.load_from_file(file)
			elif n.ends_with(".mp3"):
				var mp3 := AudioStreamMP3.new()
				mp3.data = FileAccess.get_file_as_bytes(file)
				s = mp3
			else:
				s = AudioStreamWAV.load_from_file(file)
		if s == null and ResourceLoader.exists("res://assets/sfx/" + n):
			s = load("res://assets/sfx/" + n)
		if s:
			out.append(s)
	return out


# ── Synthesis ────────────────────────────────────────────────────────────────
# Each recipe renders one sound: fn(t, st) -> sample, where st carries filter/phase state.

func _render(duration: float, fn: Callable) -> AudioStreamWAV:
	var n := int(duration * RATE)
	var bytes := PackedByteArray()
	bytes.resize(n * 2)
	var st := {"lp": 0.0, "ph": 0.0, "ph2": 0.0}
	for i in n:
		var t := float(i) / RATE
		var v: float = fn.call(t, st)
		# short fade-out so nothing clicks at the end
		v *= clampf((duration - t) * 60.0, 0.0, 1.0)
		bytes.encode_s16(i * 2, int(clampf(v, -1.0, 1.0) * 30000.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = RATE
	w.stereo = false
	w.data = bytes
	return w


static func _noise(st: Dictionary, smooth: float) -> float:
	st.lp += ((randf() * 2.0 - 1.0) - st.lp) * smooth
	return st.lp


static func _sweep(st: Dictionary, freq: float) -> float:
	st.ph += TAU * freq / RATE
	return sin(st.ph)


func _r_draw() -> AudioStream:
	return _render(0.16, func(t, st): return _noise(st, lerpf(0.04, 0.5, t / 0.16)) * sin(PI * t / 0.16) * 0.55)


func _r_flip() -> AudioStream:
	return _render(0.08, func(t, st): return _noise(st, 0.35) * exp(-t * 50.0) * 0.6)


func _r_set() -> AudioStream:
	return _render(0.18, func(t, st): return _noise(st, 0.15) * exp(-t * 30.0) * 0.7 + _sweep(st, 180.0) * exp(-t * 40.0) * 0.4)


func _r_slam() -> AudioStream:
	return _render(0.4, func(t, st):
		return _sweep(st, lerpf(150.0, 45.0, minf(t / 0.25, 1.0))) * exp(-t * 9.0) * 0.9 \
			+ _noise(st, 0.3) * exp(-t * 28.0) * 0.6)


## A hammer on an anvil (a veteran card's metal being forged, ui/veteran_forge.gd): the blow, and the steel ringing after it.
func _r_anvil() -> AudioStream:
	return _render(1.3, func(t, st):
		var ring := 0.0
		for p in [[587.0, 0.34, 3.2], [1218.0, 0.30, 4.0], [1933.0, 0.22, 5.5], [2847.0, 0.20, 7.5], [4410.0, 0.12, 12.0]]:
			ring += sin(TAU * p[0] * t) * p[1] * exp(-t * p[2])
		return ring * 0.75 + _noise(st, 0.85) * exp(-t * 90.0) * 0.8 + _sweep(st, lerpf(220.0, 70.0, minf(t / 0.08, 1.0))) * exp(-t * 26.0) * 0.6)


func _r_heavy() -> AudioStream:
	return _render(0.9, func(t, st):
		return _sweep(st, lerpf(110.0, 28.0, minf(t / 0.5, 1.0))) * exp(-t * 4.0) * 1.0 \
			+ _noise(st, 0.12) * exp(-t * 6.0) * 0.6)


## Militia airdrop: two quick radar beeps as the reticle locks on.
func _r_lockon() -> AudioStream:
	return _render(0.24, func(t, st):
		var on := 1.0 if t < 0.07 or (t > 0.13 and t < 0.2) else 0.0
		return _sweep(st, 1760.0 if t < 0.1 else 2350.0) * on * 0.35)


## Militia airdrop: a jet roaring past overhead (rumbling noise that swells and fades, with a
## falling engine whine: the Doppler drop). The landing is the usual slam.
func _r_airdrop() -> AudioStream:
	return _render(0.55, func(t, st):
		var pass_ := exp(-pow((t - 0.22) / 0.14, 2.0))
		var jet := _noise(st, lerpf(0.08, 0.3, pass_)) * pass_ * 0.75
		st.ph2 += TAU * lerpf(900.0, 380.0, clampf(t / 0.4, 0.0, 1.0)) / RATE
		return jet + sin(st.ph2) * pass_ * 0.12)


## A ghost (screens/matchmaking.gd, the match's opening): a breath drawn in, two notes sliding against each other in it, and gone.
func _r_ghost() -> AudioStream:
	return _render(1.25, func(t, st):
		var swell := pow(sin(PI * minf(t / 1.25, 1.0)), 1.6)
		var bend := lerpf(392.0, 523.0, smoothstep(0.0, 0.7, t)) - 90.0 * smoothstep(0.75, 1.25, t) + 7.0 * sin(TAU * 5.2 * t)
		st.ph2 += TAU * bend * 1.012 / RATE
		return (_sweep(st, bend) + sin(st.ph2) * 0.8 + sin(st.ph2 * 2.0) * 0.16) * swell * 0.17 + _noise(st, 0.10 + 0.16 * swell) * swell * 0.55)


func _r_whoosh() -> AudioStream:
	return _render(0.26, func(t, st): return _noise(st, lerpf(0.02, 0.45, t / 0.26)) * sin(PI * t / 0.26) * 0.8)


func _r_gunshot() -> AudioStream:
	return _render(0.32, func(t, st):
		var crack := _noise(st, 0.92) * exp(-t * 60.0) * 0.95
		var thump := _sweep(st, lerpf(130.0, 48.0, minf(t / 0.12, 1.0))) * exp(-t * 26.0) * 0.6
		return crack + thump + _noise(st, 0.08) * exp(-t * 10.0) * 0.22)


func _r_hit() -> AudioStream:
	return _render(0.3, func(t, st):
		return _noise(st, 0.6) * exp(-t * 22.0) * 0.8 + _sweep(st, lerpf(160.0, 60.0, t / 0.3)) * exp(-t * 12.0) * 0.7)


func _r_down() -> AudioStream:
	return _render(0.4, func(t, st):
		return _sweep(st, lerpf(240.0, 90.0, t / 0.4)) * exp(-t * 7.0) * 0.6 + _noise(st, 0.2) * exp(-t * 18.0) * 0.4)


func _r_ko() -> AudioStream:
	return _render(0.7, func(t, st):
		var crunch := _noise(st, 0.55) * exp(-t * 7.0) * 0.75
		st.ph2 += TAU * lerpf(320.0, 50.0, t / 0.7) / RATE
		return crunch + signf(sin(st.ph2)) * exp(-t * 5.0) * 0.18)


func _r_damage() -> AudioStream:
	return _render(0.55, func(t, st):
		return _sweep(st, 70.0) * exp(-t * 5.0) * 0.9 + _noise(st, 0.1) * exp(-t * 8.0) * 0.5)


func _r_effect() -> AudioStream:
	return _render(0.6, func(t, st):
		return (sin(TAU * 880.0 * t) + sin(TAU * 1320.0 * t) * 0.6) * exp(-t * 6.0) * 0.28 \
			+ sin(TAU * 1760.0 * t) * exp(-t * 12.0) * 0.12)


func _r_ambush() -> AudioStream:
	return _render(0.7, func(t, st):
		var saw := fmod(t * 220.0, 1.0) * 2.0 - 1.0 + fmod(t * 233.0, 1.0) * 2.0 - 1.0
		return saw * minf(t * 50.0, 1.0) * exp(-t * 4.0) * 0.22 + _noise(st, 0.4) * exp(-t * 20.0) * 0.4)


func _r_promote() -> AudioStream:
	var notes := [523.25, 659.25, 783.99, 1046.5]
	return _render(1.1, func(t, st):
		var v := 0.0
		for i in notes.size():
			var t0: float = t - i * 0.08
			if t0 > 0.0:
				v += sin(TAU * notes[i] * t0) * exp(-t0 * 3.5) * 0.18
		return v + sin(TAU * 2093.0 * t) * (0.5 + 0.5 * sin(t * 40.0)) * exp(-t * 3.0) * 0.06)


func _r_phase() -> AudioStream:
	return _render(0.08, func(t, st): return sin(TAU * 1400.0 * t) * exp(-t * 55.0) * 0.4)


func _r_turn() -> AudioStream:
	return _render(0.55, func(t, st):
		var f: float = 392.0 if t < 0.16 else 523.25
		var tt: float = t if t < 0.16 else t - 0.16
		return (sin(TAU * f * t) + sin(TAU * f * 2.0 * t) * 0.3) * minf(tt * 80.0, 1.0) * exp(-tt * 6.0) * 0.3)


func _r_click() -> AudioStream:
	return _render(0.04, func(t, st): return sin(TAU * 1800.0 * t) * exp(-t * 90.0) * 0.4)


func _r_victory() -> AudioStream:
	var notes := [523.25, 659.25, 783.99, 1046.5, 1318.5]
	return _render(1.8, func(t, st):
		var v := 0.0
		for i in notes.size():
			var t0: float = t - i * 0.12
			if t0 > 0.0:
				v += sin(TAU * notes[i] * t0) * exp(-t0 * 1.6) * 0.14
		return v)


func _r_defeat() -> AudioStream:
	var notes := [392.0, 311.13, 261.63, 196.0]
	return _render(1.8, func(t, st):
		var v := 0.0
		for i in notes.size():
			var t0: float = t - i * 0.22
			if t0 > 0.0:
				v += sin(TAU * notes[i] * t0) * exp(-t0 * 1.8) * 0.18
		return v)


## Sub-bass thump layered under big hits: a falling sine with soft clipping, felt more than heard.
func _r_boom() -> AudioStream:
	return _render(0.9, func(t, st):
		var body := _sweep(st, lerpf(95.0, 32.0, minf(t / 0.35, 1.0))) * exp(-t * 4.5)
		var crack := _noise(st, 0.7) * exp(-t * 60.0) * 0.5
		return tanh((body * 1.6 + crack) * 1.4) * 0.85)


## Rising rush of air before a strike.
func _r_riser() -> AudioStream:
	return _render(0.32, func(t, st):
		var k: float = t / 0.32
		return _noise(st, lerpf(0.03, 0.6, k)) * k * k * 0.75 + sin(TAU * lerpf(200.0, 520.0, k) * t) * k * 0.08)


## A bell: a sine with two quieter inharmonic partials, struck at t0 = 0.
static func _bell(f: float, t0: float) -> float:
	if t0 <= 0.0:
		return 0.0
	return (sin(TAU * f * t0) + sin(TAU * f * 2.01 * t0) * 0.35 * exp(-t0 * 4.0) \
		+ sin(TAU * f * 3.98 * t0) * 0.15 * exp(-t0 * 7.0)) * exp(-t0 * 3.2)


# ── Pack opening (scripts/ui/pack_opening.gd) ─────────────────────────────────

## Foil ripping: a short crackle, played over and over as the pack tears.
func _r_tear() -> AudioStream:
	return _render(0.12, func(t, st):
		var crackle := (randf() * 2.0 - 1.0) * (1.0 if randf() < lerpf(0.55, 0.15, t / 0.12) else 0.2)
		return (crackle * 0.5 + _noise(st, 0.3) * 0.35) * exp(-t * 22.0))


## Foil taken hold of: a handful of little creases, one after another.
func _r_crinkle() -> AudioStream:
	var ticks: Array = []
	for i in 14:
		ticks.append([randf() * randf() * 0.26, randf_range(0.35, 1.0)])
	return _render(0.34, func(t, st):
		var v := 0.0
		for k in ticks:
			var t0: float = t - k[0]
			if t0 >= 0.0 and t0 < 0.03:
				v += exp(-t0 * 260.0) * k[1]
		return _noise(st, 0.75) * v * 0.7)


## Something flat sliding over felt, slower and slower.
func _r_slide() -> AudioStream:
	return _render(0.75, func(t, st):
		var k: float = 1.0 - t / 0.75
		return _noise(st, lerpf(0.05, 0.34, k)) * k * k * minf(t * 40.0, 1.0) * 0.85)


## The pack bursting open: a blast of air over a falling thump, with glitter ringing out.
func _r_burst() -> AudioStream:
	var glints := [2093.0, 2637.0, 3136.0, 4186.0]
	return _render(1.2, func(t, st):
		var air := _noise(st, lerpf(0.6, 0.05, minf(t / 0.6, 1.0))) * exp(-t * 4.0) * 0.7
		var body := _sweep(st, lerpf(120.0, 40.0, minf(t / 0.3, 1.0))) * exp(-t * 6.0) * 0.6
		var glitter := 0.0
		for f in glints:
			glitter += sin(TAU * f * t) * (0.5 + 0.5 * sin(t * (17.0 + f / 300.0)))
		return tanh((air + body) * 1.2) * 0.8 + glitter * exp(-t * 2.8) * minf(t * 20.0, 1.0) * 0.045)


## A build-up before a reveal: a tone and a hiss rising together, wobbling faster as they climb.
## Play it at a higher pitch for a shorter build-up (1.2 s at pitch 1).
func _r_charge() -> AudioStream:
	return _render(1.2, func(t, st):
		var k: float = t / 1.2
		var tone := _sweep(st, lerpf(180.0, 980.0, k * k)) * (0.6 + 0.4 * sin(TAU * lerpf(6.0, 26.0, k) * t))
		st.ph2 += TAU * lerpf(90.0, 490.0, k * k) / RATE
		var hiss := _noise(st, lerpf(0.05, 0.7, k)) * k * k * 0.5
		return (tone * 0.22 + sin(st.ph2) * 0.09 + hiss) * minf(k * 4.0, 1.0))


## Sparkles: a scatter of high pings.
func _r_shimmer() -> AudioStream:
	var pings: Array = []
	for i in 9:
		pings.append([randf() * 0.45, randf_range(2200.0, 5200.0)])
	return _render(0.75, func(t, st):
		var v := 0.0
		for p in pings:
			var t0: float = t - p[0]
			if t0 > 0.0:
				v += sin(TAU * p[1] * t0) * exp(-t0 * 14.0)
		return v * 0.09)


## A Rare turns over: a bright rising arpeggio of bells.
func _r_reveal_rare() -> AudioStream:
	var notes := [659.25, 830.61, 987.77, 1318.5]
	return _render(1.2, func(t, st):
		var v := 0.0
		for i in notes.size():
			v += _bell(notes[i], t - i * 0.06)
		return v * 0.12)


## An Epic turns over: a big chord swelling over a deep hit, with bells cascading on top.
func _r_reveal_epic() -> AudioStream:
	var chord := [261.63, 329.63, 392.0, 587.33]
	var bells := [1046.5, 1318.5, 1568.0, 2093.0]
	return _render(1.8, func(t, st):
		var pad := 0.0
		for f in chord:
			pad += sin(TAU * f * t) + sin(TAU * f * 1.004 * t) * 0.7
		pad *= minf(t * 30.0, 1.0) * exp(-t * 1.4) * 0.05
		var b := 0.0
		for i in bells.size():
			b += _bell(bells[i], t - 0.05 - i * 0.07)
		var hit := _sweep(st, lerpf(110.0, 38.0, minf(t / 0.3, 1.0))) * exp(-t * 7.0) * 0.55
		return tanh(pad + b * 0.07 + hit) * 0.9)


## A Legendary turns over: a fanfare climbing over a held chord.
func _r_reveal_legendary() -> AudioStream:
	var chord := [196.0, 293.66, 392.0, 493.88]
	var fanfare := [783.99, 987.77, 1174.66, 1567.98, 1975.53, 2349.32]
	return _render(2.4, func(t, st):
		var pad := 0.0
		for f in chord:
			pad += sin(TAU * f * t) + sin(TAU * f * 1.005 * t) * 0.7
		pad *= minf(t * 20.0, 1.0) * exp(-t * 0.9) * 0.05
		var b := 0.0
		for i in fanfare.size():
			b += _bell(fanfare[i], t - 0.04 - i * 0.09)
		var hit := _sweep(st, lerpf(100.0, 30.0, minf(t / 0.4, 1.0))) * exp(-t * 5.0) * 0.6
		return tanh(pad + b * 0.08 + hit) * 0.9)


## A card you didn't have: two quick sparkly dings.
func _r_new_card() -> AudioStream:
	return _render(0.6, func(t, st): return (_bell(1567.98, t) + _bell(2093.0, t - 0.09)) * 0.12)


## A big hit's low layer: a tight sub drop, felt more than heard (shorter and lower than boom).
func _r_thump() -> AudioStream:
	return _render(0.45, func(t, st):
		return tanh(_sweep(st, lerpf(68.0, 30.0, minf(t / 0.2, 1.0))) * exp(-t * 9.0) * 2.2) * 0.9)


## A big hit's last layer: grit and small pieces pattering down for half a second after it.
func _r_debris() -> AudioStream:
	var bits: Array = []   # [when, how loud]
	for i in 18:
		bits.append([randf() * randf() * 0.55, randf_range(0.3, 1.0)])
	return _render(0.7, func(t, st):
		var v := _noise(st, 0.18) * exp(-t * 6.0) * 0.22   # (a hiss of grit)
		for b in bits:
			var dt: float = t - b[0]
			if dt > 0.0 and dt < 0.03:
				v += (randf() * 2.0 - 1.0) * b[1] * exp(-dt * 240.0) * 0.6
		return v)


## Two low thuds (lub-dub) for when the player's Morale is low.
func _r_heartbeat() -> AudioStream:
	return _render(0.6, func(t, st):
		var v := 0.0
		for t0 in [t, t - 0.2]:
			if t0 > 0.0:
				v += sin(TAU * 55.0 * t0) * exp(-t0 * 18.0)
		return tanh(v * 1.5) * 0.8)
