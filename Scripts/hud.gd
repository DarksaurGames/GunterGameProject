extends CanvasLayer

@onready var label : Label = $Control/MarginContainer/PanelContainer/MarginContainer/HBoxContainer/Label

func _process(_delta: float) -> void:
	var x2 = Globals.coins_in_scene
	var x1 = Globals.coins_collected
	var text = str(x1) + "/" + str(x2)
	label.text = text
