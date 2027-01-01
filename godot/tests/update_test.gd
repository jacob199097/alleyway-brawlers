extends Node
## An update coming down in pieces (scripts/update_fetch.gd): lost pieces asked for again, one that was stopped gone on with,
## a server that only sends files whole, the wrong file, and no server at all. With a little server of its own.
##   godot --headless --path godot res://tests/update_test.tscn

const Fetch := preload("res://scripts/update_fetch.gd")
const PORT := 4178
const DIR := "user://update_test"
var _tcp := TCPServer.new()
var _open: Array = []       # [connection, what it has asked so far]
var _file := PackedByteArray()
var _sha := ""
var _parts := true          # the server sends parts
var _bad_ones := 0          # this many answers are no good first
var _down_after := -1       # it stops answering after this many
var _asked: Array = []      # the ranges asked for
var _bad := 0


func _ok(what: String, right: bool) -> void:
	print("ok   " if right else "FAIL ", what)
	if not right:
		_bad += 1


func _process(_delta: float) -> void:
	while _tcp.is_listening() and _tcp.is_connection_available():
		_open.append([_tcp.take_connection(), ""])
	for o in _open.duplicate():
		var c: StreamPeerTCP = o[0]
		c.poll()
		if c.get_status() != StreamPeerTCP.STATUS_CONNECTED:
			_open.erase(o)
			continue
		if c.get_available_bytes() > 0:
			o[1] += c.get_utf8_string(c.get_available_bytes())
		if "\r\n\r\n" in o[1]:
			_open.erase(o)
			_answer(c, o[1])


func _answer(c: StreamPeerTCP, said: String) -> void:
	var range_ := RegEx.create_from_string("(?i)range: bytes=(\\d+)-(\\d+)").search(said)
	_asked.append("%s-%s" % [range_.get_string(1), range_.get_string(2)] if range_ else "all")
	if _bad_ones > 0 or _down_after == 0:
		_bad_ones -= 1
		c.put_data("HTTP/1.1 503 Busy\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".to_utf8_buffer())
		return
	_down_after -= 1
	var body := _file
	var head := "HTTP/1.1 200 OK"
	if range_ and _parts:
		var a := int(range_.get_string(1))
		var b := mini(int(range_.get_string(2)), _file.size() - 1)
		body = _file.slice(a, b + 1)
		head = "HTTP/1.1 206 Partial Content\r\nContent-Range: bytes %d-%d/%d" % [a, b, _file.size()]
	c.put_data(("%s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % [head, body.size()]).to_utf8_buffer())
	c.put_data(body)


func _fetch(sha := "") -> String:
	_asked.clear()
	var f := Fetch.new()
	f.piece = 100000
	f.tries = 3
	f.wait = 0.05
	f.stall = 2.0   # (Windows takes half a minute to say nobody's there)
	add_child(f)
	var said: String = await f.run("http://127.0.0.1:%d/p.pck" % PORT, _file.size(), _sha if sha == "" else sha, DIR + "/game-9.9.9.pck")
	f.queue_free()
	return said


## The finished file is there and right; then it's taken away for the next one.
func _whole() -> bool:
	var path := DIR + "/game-9.9.9.pck"
	var right := FileAccess.file_exists(path) and FileAccess.get_file_as_bytes(path) == _file and not FileAccess.file_exists(Fetch.part_path(DIR, _sha))
	DirAccess.remove_absolute(path)
	return right


func _clear() -> void:
	var d := DirAccess.open(DIR)
	for f in d.get_files() if d else PackedStringArray():
		d.remove(f)


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(DIR)
	_clear()
	var r := RandomNumberGenerator.new()
	r.seed = 7
	_file.resize(350000)
	for i in range(0, _file.size(), 4):
		_file.encode_u32(i, r.randi()) if i + 4 <= _file.size() else null
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(_file)
	_sha = hash.finish().hex_encode()
	_tcp.listen(PORT, "127.0.0.1")

	var said := await _fetch()
	_ok("four pieces make the whole file", said == "" and _whole() and _asked == ["0-99999", "100000-199999", "200000-299999", "300000-349999"])

	_bad_ones = 2
	said = await _fetch()
	_ok("a piece that fails twice is asked for again", said == "" and _whole() and _asked.size() == 6)
	_bad_ones = 0

	_down_after = 2
	said = await _fetch()
	_ok("the server goes away: it says so, and keeps what came", said.contains("goes on from there") and not _whole() and FileAccess.get_file_as_bytes(Fetch.part_path(DIR, _sha)) == _file.slice(0, 200000))
	_down_after = -1
	FileAccess.open(DIR + "/update-0123456789abcdef.part", FileAccess.WRITE).store_string("another one's")
	said = await _fetch()
	_ok("the next time it goes on from there", said == "" and _whole() and _asked == ["200000-299999", "300000-349999"])
	_ok("pieces of another update are cleared away", not FileAccess.file_exists(DIR + "/update-0123456789abcdef.part"))

	_parts = false
	said = await _fetch()
	_ok("a server that only sends files whole", said == "" and _whole() and _asked.size() == 1)
	_parts = true

	said = await _fetch("f".repeat(64))
	_ok("a file that isn't the right one is thrown away", said.contains("in one piece") and not _whole() and DirAccess.open(DIR).get_files().is_empty())

	_tcp.stop()
	said = await _fetch()
	_ok("no server: it gives up by itself", said.contains("couldn't be downloaded") and not _whole())
	_clear()
	DirAccess.remove_absolute(DIR)
	print("all good" if _bad == 0 else "%d wrong" % _bad)
	get_tree().quit(1 if _bad else 0)
