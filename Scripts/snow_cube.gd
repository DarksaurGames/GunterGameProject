extends StaticBody2D

var speed = 150
var direction = 0

# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(delta: float) -> void:

	position.x += speed * delta * direction #O osso se desloca 1 pixel/ 1 posição por segundo,
											#o quê implica em aumentar o valor da velocidade, caso contrário,
											#vai ficar muito lenta a movimentação. Ex: 5 FPS = 5 pixels por segundo
func set_direction(direction):
	self.direction = direction
	#position.x += speed * delta * direction

func _on_snow_cube_dur_timeout() -> void:
	queue_free()

func _on_area_2d_area_entered(area: Area2D) -> void:
	if area.is_in_group("Enemy"):
		queue_free()
