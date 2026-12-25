extends Node
## Every script under res://scripts and every shader under res://shaders compiles (run as a scene, so the autoloads exist).
## Run:  godot --headless --path godot res://tests/scripts_compile.tscn

var _bad := 0
var _shaders := 0


func _ready() -> void:
	_walk("res://scripts")
	_walk("res://shaders")
	print("Scripts and shaders (%d) compile: %d failed" % [_shaders, _bad])
	get_tree().quit(1 if _bad > 0 or _shaders == 0 else 0)


func _walk(dir: String) -> void:
	for d in DirAccess.get_directories_at(dir):
		_walk(dir + "/" + d)
	for f in DirAccess.get_files_at(dir):
		if f.ends_with(".gd"):
			var s = load(dir + "/" + f)
			if s == null or not (s as GDScript).can_instantiate():
				_bad += 1
				push_error("does not compile: %s/%s" % [dir, f])
		elif f.ends_with(".gdshader"):
			_shaders += 1
			var s = load(dir + "/" + f) as Shader
			# (one that's broken has no settings at all; one that never had any says so in its code)
			if s == null or (s.get_shader_uniform_list().is_empty() and _asks(s.code)):
				_bad += 1
				push_error("shader does not compile: %s/%s" % [dir, f])


func _asks(code: String) -> bool:
	return code.contains("\nuniform ") or code.contains("#include")
