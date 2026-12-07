extends Node2D

@export var auto_launch_tracker: bool = true
@export var show_debug_hud: bool = false

@export_group("Câmera e Mapa")
@export var level_width: float = 2136.0
@export var edge_scroll_speed: float = 105.0
@export var right_scroll_start: float = 0.56
@export var right_scroll_full: float = 0.76
@export var left_scroll_start: float = 0.24
@export var left_scroll_full: float = 0.10
@export var auto_scroll_speed: float = 0.0

@onready var player: CharacterBody2D = $VisionPlayer
@onready var camera: Camera2D = $Camera2D
@onready var water_exit: Area2D = $WaterExit
@onready var status_label: Label = $DebugHUD/StatusLabel

var _debug_camera_window: bool = false
var _stage_finished: bool = false


func _ready() -> void:
	status_label.visible = show_debug_hud
	water_exit.stage_completed.connect(_on_stage_completed)
	HandTracker.start_tracking(auto_launch_tracker, false)


func _exit_tree() -> void:
	HandTracker.stop_tracking()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F3:
			show_debug_hud = not show_debug_hud
			status_label.visible = show_debug_hud
		elif event.keycode == KEY_M:
			HandTracker.use_mouse_input = not HandTracker.use_mouse_input
			if not HandTracker.use_mouse_input and auto_launch_tracker:
				HandTracker.start_tracking(true, _debug_camera_window)
		elif event.keycode == KEY_T:
			player.auto_fire = not player.auto_fire
		elif event.keycode == KEY_D and not HandTracker.use_mouse_input:
			_debug_camera_window = not _debug_camera_window
			HandTracker.stop_vision_process()
			HandTracker.start_vision_process(_debug_camera_window)


func _process(delta: float) -> void:
	if not _stage_finished:
		_update_camera_scroll(delta)

	if not show_debug_hud:
		return

	var conn: String
	if HandTracker.is_connected:
		conn = HandTracker.active_source
	elif not HandTracker.last_error.is_empty():
		conn = "ERRO: " + HandTracker.last_error
	elif HandTracker.is_vision_process_running():
		conn = "iniciando..."
	else:
		conn = "offline"

	status_label.text = "%s | mao:%s | tiro:%s | camX:%.0f | %.0f pps" % [
		conn,
		"sim" if HandTracker.hand_detected else "nao",
		"SIM" if HandTracker.is_firing else "nao",
		camera.position.x,
		HandTracker.packets_per_second,
	]


func _update_camera_scroll(delta: float) -> void:
	var vp_w: float = get_viewport_rect().size.x
	var max_cam_x: float = maxf(0.0, level_width - vp_w)
	var next_x: float = camera.position.x

	if auto_scroll_speed > 0.0:
		next_x += auto_scroll_speed * delta
	elif HandTracker.hand_detected and edge_scroll_speed > 0.0:
		var hx: float = HandTracker.hand_position.x
		if hx > right_scroll_start:
			var span_r: float = maxf(0.01, right_scroll_full - right_scroll_start)
			var factor: float = clampf((hx - right_scroll_start) / span_r, 0.0, 1.0)
			next_x += edge_scroll_speed * factor * delta
		elif hx < left_scroll_start:
			var span_l: float = maxf(0.01, left_scroll_start - left_scroll_full)
			var factor: float = clampf((left_scroll_start - hx) / span_l, 0.0, 1.0)
			next_x -= edge_scroll_speed * factor * delta

	# Impede a câmera de abandonar o Gunter fora da tela caso ele fique preso atrás de um obstáculo
	var min_by_player: float = maxf(0.0, player.global_position.x - vp_w + 24.0)
	var max_by_player: float = minf(max_cam_x, maxf(0.0, player.global_position.x - 24.0))
	camera.position.x = clampf(next_x, min_by_player, maxf(min_by_player, max_by_player))


func _on_stage_completed() -> void:
	if _stage_finished:
		return
	_stage_finished = true
	player.jump_out_of_water(water_exit.global_position.x)
	HandTracker.stop_tracking()

	await get_tree().create_timer(0.85).timeout
	if not is_inside_tree():
		return

	if not water_exit.next_level.is_empty():
		get_tree().change_scene_to_file("res://Scene/" + water_exit.next_level + ".tscn")
