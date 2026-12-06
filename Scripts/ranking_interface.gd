extends Control

@onready var moedas_label: Label = $VBoxContainer/MoedasLabel
@onready var nivel_label: Label = $VBoxContainer/NivelLabel
@onready var add_moeda_button: Button = $VBoxContainer/AddMoedaButton
@onready var add_nivel_button: Button = $VBoxContainer/AddNivelButton
@onready var save_button: Button = $VBoxContainer/SaveButton
@onready var feedback_label: Label = $VBoxContainer/FeedbackLabel

var moedas: int = 0
var nivel: int = 1

func _ready():
	SaveSystem.save_succeeded.connect(_on_save_succeeded)
	SaveSystem.save_failed.connect(_on_save_failed)
	
	moedas = Auth.player_data.get("moedas", 0)
	nivel = Auth.player_data.get("nivel", 1)

func _on_add_moeda_button_pressed() -> void:
	moedas += 1
	update_ui()

func _on_add_nivel_button_pressed() -> void:
	nivel += 1
	update_ui()

func _on_save_button_pressed() -> void:
	feedback_label.text = "Salvando progresso..."
	
	var data = {
		"moedas": moedas,
		"nivel": nivel,
		"ultimo_login": Time.get_unix_time_from_system()
	}

	SaveSystem.save_data(data)
	
func _on_logout_button_pressed() -> void:
	get_tree().change_scene_to_file("res://Scene/login_screen.tscn")
	
func _on_save_succeeded():
	feedback_label.text = "Salvamento bem sucedido!"
	
func _on_save_failed():
	feedback_label.text = "Erro ao salvar!"

func update_ui():
	moedas_label.text = "Moedas: " + str(moedas)
	nivel_label.text = "Nivel: " + str(nivel)
