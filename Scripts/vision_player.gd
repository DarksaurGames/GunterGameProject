extends CharacterBody2D

@export var follow_speed: float = 8.0
@export var max_speed: float = 125.0
@export var auto_fire: bool = false
@export var fire_cooldown: float = 0.22
@export var screen_padding: float = 10.0
@export var seabed_padding: float = 24.0

@onready var anim: AnimatedSprite2D = $AnimatedSprite2D

var facing_direction: int = 1
var _cooldown_left: float = 0.0
var _exiting: bool = false


func _ready() -> void:
	add_to_group("Player")
	anim.play("Swimming")
	anim.speed_scale = 0.55
	HandTracker.fire_pressed.connect(_on_fire_pressed)


func _physics_process(delta: float) -> void:
	if _exiting:
		return

	if _cooldown_left > 0.0:
		_cooldown_left -= delta

	if HandTracker.hand_detected:
		var vp: Viewport = get_viewport()
		var inv: Transform2D = vp.get_canvas_transform().affine_inverse()
		var top_left: Vector2 = inv * Vector2.ZERO
		var bottom_right: Vector2 = inv * vp.get_visible_rect().size

		var target: Vector2 = HandTracker.get_world_position_2d(self)
		target.x = clampf(target.x, top_left.x + screen_padding, bottom_right.x - screen_padding)
		target.y = clampf(target.y, top_left.y + screen_padding + 6.0, bottom_right.y - seabed_padding)

		velocity = ((target - global_position) * follow_speed).limit_length(max_speed)
		move_and_slide()

		if velocity.x > 8.0:
			facing_direction = 1
			anim.flip_h = false
		elif velocity.x < -8.0:
			facing_direction = -1
			anim.flip_h = true

		anim.speed_scale = 1.2 if velocity.length() > 14.0 else 0.55
	else:
		velocity = Vector2.ZERO
		anim.speed_scale = 0.45

	if auto_fire and HandTracker.is_firing and _cooldown_left <= 0.0:
		_shoot()


func _on_fire_pressed() -> void:
	if not _exiting and not auto_fire and _cooldown_left <= 0.0:
		_shoot()


func jump_out_of_water(exit_x: float) -> void:
	if _exiting:
		return
	_exiting = true
	velocity = Vector2.ZERO
	anim.speed_scale = 1.0
	anim.play("Jump")

	var tween := create_tween()
	tween.set_parallel(true)
	tween.tween_property(self, "global_position:x", exit_x, 0.35).set_trans(Tween.TRANS_SINE)
	tween.tween_property(self, "global_position:y", -24.0, 0.75).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


func _shoot() -> void:
	_cooldown_left = fire_cooldown
	var proj := VisionProjectile.new()
	proj.direction = Vector2(float(facing_direction), 0.0)
	proj.global_position = global_position + Vector2(10.0 * float(facing_direction), 0.0)
	get_parent().add_child(proj)
