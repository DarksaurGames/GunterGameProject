class_name VisionProjectile
extends Area2D

@export var speed: float = 220.0
@export var lifetime: float = 2.0

var direction: Vector2 = Vector2.RIGHT
var _age: float = 0.0


func _ready() -> void:
	collision_layer = 2
	collision_mask = 5 # Terrain (layer 1) + Enemy (layer 3)
	monitoring = true
	monitorable = true

	var col := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 3.5
	col.shape = shape
	add_child(col)

	area_entered.connect(_on_area_entered)
	body_entered.connect(_on_body_entered)


func _physics_process(delta: float) -> void:
	global_position += direction.normalized() * speed * delta
	_age += delta
	if _age >= lifetime:
		queue_free()


func _draw() -> void:
	draw_circle(Vector2.ZERO, 3.5, Color(0.65, 0.92, 1.0, 1.0))
	draw_circle(Vector2(-0.8, -0.8), 1.5, Color(1.0, 1.0, 1.0, 1.0))


func _on_area_entered(area: Area2D) -> void:
	if area.is_in_group("Enemy"):
		var enemy_root: Node = area.get_parent()
		if enemy_root != null and enemy_root.has_method("take_damage"):
			enemy_root.take_damage()
		queue_free()


func _on_body_entered(body: Node2D) -> void:
	if body.is_in_group("Player"):
		return
	if body.has_method("take_damage"):
		body.take_damage()
	queue_free()

