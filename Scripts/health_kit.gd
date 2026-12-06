extends Area2D

@onready var anim: AnimatedSprite2D = $AnimatedSprite2D

enum HealthState{
	heal
}

var status: HealthState

func _ready() -> void:
	pass


func _process(delta: float) -> void:
	match status:
		HealthState.heal:
			heal_state(delta)
			
func go_to_heal_state():
	status = HealthState.heal
	anim.play("Heal")
	return
	
func heal_state(delta):
	if anim.frame == 2:
		queue_free()	
	
func _on_area_entered(area: Area2D) -> void:
	if area.is_in_group("Player"):
		go_to_heal_state()
