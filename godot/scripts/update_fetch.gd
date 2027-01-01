extends Node
## Gets an update (a patch: several hundred MB when many pictures changed) a piece at a time, straight to a file. A piece
## that doesn't arrive is asked for again, and what's already here is kept: a game that's closed, or a line that drops, goes
## on from there the next time. `await run(...)` says "" once the whole file is here and is the right one, or what's wrong.

signal moved(got: int, size: int)   # as it comes in
signal again                        # a piece didn't come: it's asked for once more in a moment
signal checking                     # it's all here: making sure of it

const ROOM := 64 << 20       # and this much of the disk is left alone

var piece := 16 << 20        # how much is asked for at once
var tries := 5               # this many pieces that fail one after the other, and it's given up
var wait := 2.0              # seconds before one is asked for again
var stall := 45.0            # a piece that gets nothing for this many seconds is asked for again


## The file an update is collected in until it's whole: named by what it has to be, so a different one never goes on from it.
static func part_path(dir: String, sha256: String) -> String:
	return "%s/update-%s.part" % [dir, sha256.left(16)]


## `size` and `sha256` are what the server says the file is; `to` is the finished file.
func run(url: String, size: int, sha256: String, to: String) -> String:
	var dir := to.get_base_dir()
	DirAccess.make_dir_recursive_absolute(dir)
	var part := part_path(dir, sha256)
	_tidy(dir, part.get_file())
	var got := _length(part)
	if got > size:
		DirAccess.remove_absolute(part)
		got = 0
	var here := DirAccess.open(dir)
	var left := here.get_space_left() if here else 0
	if left > 0 and left < size - got + ROOM:   # (0: it can't be told here)
		return "There isn't enough free space for the update: it needs %d MB." % ceili((size - got + ROOM) / 1048576.0)
	var failed := 0
	while got < size:
		moved.emit(got, size)
		var bytes := await _piece(url, got, mini(got + piece, size) - 1, size)
		if not is_inside_tree():
			return "It was stopped."
		if bytes.is_empty():
			failed += 1
			if failed >= tries:
				return "The update couldn't be downloaded. What's already here is kept, and it goes on from there next time."
			again.emit()
			await get_tree().create_timer(wait).timeout
			continue
		failed = 0
		if bytes.size() == size:
			got = 0   # (a server that only sends files whole)
		if not _add(part, bytes, got):
			return "The update couldn't be saved. Is the disk full?"
		got += bytes.size()
	moved.emit(size, size)
	checking.emit()
	await get_tree().process_frame
	await get_tree().process_frame
	if await _sha(part) != sha256:
		DirAccess.remove_absolute(part)
		return "The update didn't arrive in one piece. Try again later."
	DirAccess.remove_absolute(to)
	return "" if DirAccess.rename_absolute(part, to) == OK else "The update couldn't be saved."


## Bytes `from` to `last` of the file (or all of it, from a server that doesn't send parts); empty if they didn't come.
func _piece(url: String, from: int, last: int, size: int) -> PackedByteArray:
	var http := HTTPRequest.new()
	http.timeout = 0.0                     # (minutes, on a slow line: it only gives up when it stalls, below)
	http.accept_gzip = false
	http.download_chunk_size = 1 << 20     # (it reads one chunk a frame: the usual 64 KB held every download to 4 MB/s)
	add_child(http)
	var answer: Array = []
	http.request_completed.connect(func(r, code, _h, body): answer.assign([r, code, body]))
	var ok := http.request(url, ["Range: bytes=%d-%d" % [from, last]]) == OK
	var had := -1
	var since := Time.get_ticks_msec()
	while ok and answer.is_empty():
		await get_tree().process_frame
		if not is_inside_tree():
			return PackedByteArray()
		var now := http.get_downloaded_bytes()
		if now != had:
			had = now
			since = Time.get_ticks_msec()
			moved.emit(mini(from + now, size), size)
		elif Time.get_ticks_msec() - since > stall * 1000.0:
			http.cancel_request()
			ok = false
	http.queue_free()
	if not ok or answer[0] != HTTPRequest.RESULT_SUCCESS:
		return PackedByteArray()
	var body: PackedByteArray = answer[2]
	var due: int = last - from + 1 if answer[1] == 206 else (size if answer[1] == 200 else -1)
	return body if body.size() == due else PackedByteArray()


## Put `bytes` in the file at `at` (0: a new file).
static func _add(path: String, bytes: PackedByteArray, at: int) -> bool:
	var f := FileAccess.open(path, FileAccess.WRITE if at == 0 else FileAccess.READ_WRITE)
	if f == null:
		return false
	f.seek(at)
	f.store_buffer(bytes)
	f.flush()
	var ok := f.get_error() == OK and f.get_length() == at + bytes.size()
	f.close()
	return ok


static func _length(path: String) -> int:
	if not FileAccess.file_exists(path):
		return 0
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return 0
	var n := f.get_length()
	f.close()
	return n


## What the file is, worked out a bit a frame (half a GB takes a second or two).
func _sha(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return ""
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	while f.get_position() < f.get_length():
		hash.update(f.get_buffer(8 << 20))
		await get_tree().process_frame
		if not is_inside_tree():
			return ""
	f.close()   # (Windows won't rename a file that's still open)
	return hash.finish().hex_encode()


## Pieces of an update that isn't the one wanted any more go.
static func _tidy(dir: String, keep: String) -> void:
	var d := DirAccess.open(dir)
	for f in d.get_files() if d else PackedStringArray():
		if f.begins_with("update-") and f.ends_with(".part") and f != keep:
			d.remove(f)
