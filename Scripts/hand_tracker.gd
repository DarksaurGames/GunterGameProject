extends Node

signal hand_found
signal hand_lost
signal fire_pressed
signal fire_released
signal connection_changed(connected: bool)
signal data_received(position: Vector2, firing: bool)

@export_group("Rede (UDP)")
@export var listen_port: int = 5005
@export var bind_address: String = "127.0.0.1"
@export var timeout_seconds: float = 0.5

@export_group("Rastreador Automático")
## Deixe vazio para detectar automaticamente (bin/hand-tracker ou .venv/bin/hand-tracker).
@export var tracker_executable: String = ""
@export var vision_mode: String = "webcam"
@export var camera_index: int = 0
@export var mirror_horizontal: bool = true

@export_group("Simulação com Mouse (sem câmera / sem Python)")
## Quando ativo, o mouse controla `hand_position` e o clique esquerdo controla `is_firing`.
@export var use_mouse_input: bool = false:
	set(value):
		if use_mouse_input == value:
			return
		use_mouse_input = value
		if not is_node_ready():
			return
		_reset_connection_state()
		if value:
			stop_vision_process()
		_update_process_state()

var is_tracking: bool = false
var is_connected: bool = false
var hand_detected: bool = false
var hand_position: Vector2 = Vector2(0.5, 0.5)
var is_firing: bool = false
var fist_confidence: float = 0.0
var active_source: String = "none"
var packets_per_second: float = 0.0
var last_error: String = ""

var _udp := PacketPeerUDP.new()
var _listening: bool = false
var _last_packet_time: float = -1.0
var _last_seq: int = -1
var _session_id: String = ""
var _tracker_pid: int = -1
var _pps_counter: int = 0
var _pps_timer: float = 0.0


func _ready() -> void:
	_update_process_state()


func _exit_tree() -> void:
	stop_tracking()


func _update_process_state() -> void:
	var should_run: bool = _listening or use_mouse_input
	set_process(should_run)


## Liga o rastreamento para a fase atual (abre UDP e inicia o processo de visão sem janela).
## Passe `debug_window = true` apenas quando quiser ver a janela OpenCV de calibração.
## Passe `launch_process = false` se preferir rodar o Python manualmente no terminal.
func start_tracking(
	launch_process: bool = true,
	debug_window: bool = false,
	extra_args: PackedStringArray = PackedStringArray()
) -> Error:
	last_error = ""
	var err: Error = start_listening()
	if err != OK:
		return err

	is_tracking = true
	_update_process_state()

	if launch_process and not use_mouse_input:
		var pid: int = start_vision_process(debug_window, extra_args)
		if pid <= 0:
			return ERR_CANT_CREATE

	return OK


func stop_tracking() -> void:
	is_tracking = false
	stop_vision_process()
	stop_listening()
	_update_process_state()


func start_listening(port: int = -1) -> Error:
	if _listening:
		stop_listening()

	var target_port: int = listen_port if port <= 0 else port
	listen_port = target_port

	var err: Error = _udp.bind(target_port, bind_address)
	if err != OK:
		last_error = "Falha ao abrir porta UDP %s:%d (%s)" % [bind_address, target_port, error_string(err)]
		push_error("[HandTracker] " + last_error)
		return err

	_listening = true
	_last_seq = -1
	_session_id = ""
	_update_process_state()
	return OK


func stop_listening() -> void:
	if _listening:
		_udp.close()
		_listening = false
	_reset_connection_state()
	_update_process_state()


func is_vision_process_running() -> bool:
	return _tracker_pid > 0 and OS.is_process_running(_tracker_pid)


func start_vision_process(
	debug_window: bool = false,
	extra_args: PackedStringArray = PackedStringArray()
) -> int:
	if is_vision_process_running():
		return _tracker_pid

	var cmd: Dictionary = _resolve_tracker_command()
	if cmd.is_empty():
		last_error = "Executável do rastreador não encontrado (.venv ou bin/hand-tracker)."
		push_error("[HandTracker] " + last_error)
		return -1

	var exe: String = cmd["executable"]
	var args: PackedStringArray = cmd["prefix_args"].duplicate()
	args.append(vision_mode)
	args.append("--host")
	args.append(bind_address)
	args.append("--port")
	args.append(str(listen_port))
	args.append("--parent-pid")
	args.append(str(OS.get_process_id()))

	if vision_mode == "webcam":
		args.append("--camera")
		args.append(str(camera_index))
		if not mirror_horizontal:
			args.append("--no-mirror")

	if debug_window:
		args.append("--debug")

	for item in extra_args:
		args.append(item)

	_tracker_pid = OS.create_process(exe, args, false)
	if _tracker_pid <= 0:
		last_error = "Não foi possível iniciar o processo: %s" % exe
		push_error("[HandTracker] " + last_error)
	else:
		last_error = ""
	return _tracker_pid


func stop_vision_process() -> void:
	if _tracker_pid > 0:
		if OS.is_process_running(_tracker_pid):
			OS.kill(_tracker_pid)
		_tracker_pid = -1


func get_screen_position(viewport: Viewport = null) -> Vector2:
	var vp: Viewport = viewport if viewport != null else get_viewport()
	if vp == null:
		return Vector2.ZERO
	var size: Vector2 = vp.get_visible_rect().size
	return Vector2(hand_position.x * size.x, hand_position.y * size.y)


func get_world_position_2d(canvas_item: CanvasItem) -> Vector2:
	if canvas_item == null:
		return Vector2.ZERO
	var vp: Viewport = canvas_item.get_viewport()
	var screen_pos: Vector2 = get_screen_position(vp)
	return vp.get_canvas_transform().affine_inverse() * screen_pos


func _resolve_tracker_command() -> Dictionary:
	if not tracker_executable.is_empty():
		return {"executable": tracker_executable, "prefix_args": PackedStringArray()}

	var is_windows: bool = OS.get_name() == "Windows"
	var bin_name: String = "hand-tracker.exe" if is_windows else "hand-tracker"
	var venv_bin_rel: String = ".venv/Scripts/hand-tracker.exe" if is_windows else ".venv/bin/hand-tracker"
	var venv_py_rel: String = ".venv/Scripts/python.exe" if is_windows else ".venv/bin/python"

	var exe_dir: String = OS.get_executable_path().get_base_dir()
	var project_dir: String = ProjectSettings.globalize_path("res://").trim_suffix("/")
	var parent_dir: String = project_dir.get_base_dir()

	var direct_candidates: PackedStringArray = PackedStringArray([
		exe_dir.path_join("bin").path_join(bin_name),
		exe_dir.path_join(bin_name),
		project_dir.path_join("vision/bin").path_join(bin_name),
		project_dir.path_join("vision").path_join(venv_bin_rel),
		project_dir.path_join(venv_bin_rel),
		parent_dir.path_join(venv_bin_rel),
	])
	for path in direct_candidates:
		if FileAccess.file_exists(path):
			return {"executable": path, "prefix_args": PackedStringArray()}

	var python_candidates: PackedStringArray = PackedStringArray([
		project_dir.path_join("vision").path_join(venv_py_rel),
		project_dir.path_join(venv_py_rel),
		parent_dir.path_join(venv_py_rel),
	])
	for py_path in python_candidates:
		if FileAccess.file_exists(py_path):
			return {"executable": py_path, "prefix_args": PackedStringArray(["-m", "vision"])}

	return {}


func _process(delta: float) -> void:
	_pps_timer += delta
	if _pps_timer >= 0.5:
		packets_per_second = float(_pps_counter) / _pps_timer
		_pps_counter = 0
		_pps_timer = 0.0

	if use_mouse_input:
		_update_from_mouse()
		return

	if not _listening:
		return

	var latest_packet: Dictionary = {}
	while _udp.get_available_packet_count() > 0:
		var raw: PackedByteArray = _udp.get_packet()
		var parsed: Variant = JSON.parse_string(raw.get_string_from_utf8())
		if typeof(parsed) != TYPE_DICTIONARY:
			continue

		var pkt: Dictionary = parsed
		var pkt_session: String = str(pkt.get("session_id", ""))
		var pkt_seq: int = int(pkt.get("seq", -1))

		# Reinicia sequência automaticamente se o rastreador foi reiniciado
		if pkt_session != _session_id:
			_session_id = pkt_session
			_last_seq = -1

		if pkt_seq > _last_seq:
			_last_seq = pkt_seq
			latest_packet = pkt
			_pps_counter += 1

	var now: float = Time.get_ticks_msec() / 1000.0
	if not latest_packet.is_empty():
		_last_packet_time = now
		_set_connected(true)

		var detected: bool = bool(latest_packet.get("hand_detected", false))
		var pos := Vector2(
			float(latest_packet.get("x", hand_position.x)),
			float(latest_packet.get("y", hand_position.y))
		)
		var firing: bool = bool(latest_packet.get("is_fist", false))
		var conf: float = float(latest_packet.get("fist_confidence", 0.0))
		var src: String = str(latest_packet.get("source", "udp"))
		_apply_state(detected, pos, firing, conf, src)
	elif is_connected and (now - _last_packet_time) > timeout_seconds:
		_reset_connection_state()


func _update_from_mouse() -> void:
	var vp: Viewport = get_viewport()
	if vp == null:
		return
	var size: Vector2 = vp.get_visible_rect().size
	if size.x <= 0.0 or size.y <= 0.0:
		return

	var mouse_pos: Vector2 = vp.get_mouse_position()
	var norm := Vector2(mouse_pos.x / size.x, mouse_pos.y / size.y).clamp(Vector2.ZERO, Vector2.ONE)
	var firing: bool = Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)

	_set_connected(true)
	_apply_state(true, norm, firing, 1.0 if firing else 0.0, "godot_mouse_mock")


func _apply_state(detected: bool, pos: Vector2, firing: bool, conf: float, source: String) -> void:
	var prev_detected: bool = hand_detected
	var prev_firing: bool = is_firing

	hand_detected = detected
	if detected:
		hand_position = pos.clamp(Vector2.ZERO, Vector2.ONE)

	is_firing = detected and firing
	fist_confidence = clampf(conf, 0.0, 1.0) if detected else 0.0
	active_source = source

	if hand_detected and not prev_detected:
		hand_found.emit()
	elif not hand_detected and prev_detected:
		hand_lost.emit()

	if is_firing and not prev_firing:
		fire_pressed.emit()
	elif not is_firing and prev_firing:
		fire_released.emit()

	data_received.emit(hand_position, is_firing)


func _set_connected(value: bool) -> void:
	if is_connected == value:
		return
	is_connected = value
	connection_changed.emit(is_connected)


func _reset_connection_state() -> void:
	if is_firing:
		is_firing = false
		fire_released.emit()
	if hand_detected:
		hand_detected = false
		hand_lost.emit()
	fist_confidence = 0.0
	active_source = "none"
	packets_per_second = 0.0
	_set_connected(false)
