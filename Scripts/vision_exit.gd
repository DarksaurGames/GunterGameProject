extends Area2D

signal stage_completed

@export var next_level: String = ""

const SPARKLE_TEX: Texture2D = preload("res://Sprites/Mini FX, Items & UI/Mini FX, Items & UI/Effects/Bright_Sparkle (16 x 16).png")

var _triggered: bool = false
var _time: float = 0.0
var _bubbles: Array[Dictionary] = []


func _ready() -> void:
	collision_layer = 8
	collision_mask = 2
	body_entered.connect(_on_body_entered)

	for i in range(10):
		_bubbles.append({
			"x": randf_range(-18.0, 18.0),
			"y": randf_range(-28.0, 40.0),
			"speed": randf_range(26.0, 48.0),
			"r": randf_range(1.2, 2.4),
		})

	_setup_sparkles()


func _process(delta: float) -> void:
	_time += delta
	for b in _bubbles:
		b["y"] -= b["speed"] * delta
		if b["y"] < -30.0:
			b["y"] = 42.0
			b["x"] = randf_range(-18.0, 18.0)
	queue_redraw()


func _draw() -> void:
	var pulse: float = 0.16 + 0.06 * sin(_time * 3.2)
	var beam := PackedVector2Array([
		Vector2(-24.0, -34.0),
		Vector2(24.0, -34.0),
		Vector2(34.0, 44.0),
		Vector2(-34.0, 44.0),
	])
	draw_colored_polygon(beam, Color(0.65, 0.96, 1.0, pulse))

	for b in _bubbles:
		var pos := Vector2(b["x"] + sin(_time * 3.0 + b["y"] * 0.1) * 2.0, b["y"])
		draw_arc(pos, b["r"], 0.0, TAU, 10, Color(0.85, 0.98, 1.0, 0.75), 1.0)

	var ay: float = -12.0 + sin(_time * 4.5) * 3.0
	var arrow := PackedVector2Array([
		Vector2(0.0, ay - 6.0),
		Vector2(6.0, ay),
		Vector2(2.5, ay),
		Vector2(2.5, ay + 6.0),
		Vector2(-2.5, ay + 6.0),
		Vector2(-2.5, ay),
		Vector2(-6.0, ay),
	])
	draw_colored_polygon(arrow, Color(0.95, 1.0, 1.0, 0.85))


func _setup_sparkles() -> void:
	var frames := SpriteFrames.new()
	frames.add_animation("shine")
	frames.set_animation_loop("shine", true)
	frames.set_animation_speed("shine", 7.0)
	for i in range(5):
		var atlas := AtlasTexture.new()
		atlas.atlas = SPARKLE_TEX
		atlas.region = Rect2(i * 16, 0, 16, 16)
		atlas.filter_clip = true
		frames.add_frame("shine", atlas)

	for offset in [Vector2(-12, -18), Vector2(14, -14)]:
		var sp := AnimatedSprite2D.new()
		sp.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		sp.position = offset
		sp.sprite_frames = frames
		add_child(sp)
		sp.play("shine")


func _on_body_entered(body: Node2D) -> void:
	if _triggered or not body.is_in_group("Player"):
		return
	_triggered = true
	stage_completed.emit()

