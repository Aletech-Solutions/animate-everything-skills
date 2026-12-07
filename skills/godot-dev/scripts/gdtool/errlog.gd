## Counts engine/script errors while the runner is active (Godot 4.5+ Logger API).
## Loaded only when ClassDB.class_exists("Logger"), so older engines still run the runner.
extends Logger

var errors := 0
var last := ""


func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
		_editor_notify: bool, error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
	if error_type == ERROR_TYPE_WARNING:
		return
	errors += 1
	last = "%s:%d: %s" % [file, line, rationale if rationale != "" else code]


func _log_message(_message: String, _error: bool) -> void:
	pass
