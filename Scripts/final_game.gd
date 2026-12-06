extends Area2D

@export var next_level = ""

func _on_body_entered(_body: Node2D) -> void:
	call_deferred("load_next_scene")

func load_next_scene():
		Globals.coins_collected = 0
		Globals.coins_in_scene = 0
		get_tree().change_scene_to_file("res://Scene/ranking_interface.tscn")
		#get_tree().change_scene_to_file("res://Scene/" + next_level + ".tscn")
