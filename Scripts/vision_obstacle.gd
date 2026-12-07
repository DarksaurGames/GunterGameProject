class_name VisionObstacle
extends StaticBody2D

enum ObstacleType {
	STONE_BREAKABLE,
	ICE_BREAKABLE,
	ROCK_SOLID,
	METAL_SOLID,
	PILLAR_SOLID,
}

const BLOCKS_TEX: Texture2D = preload("res://Sprites/Seasonal Tilesets/5 - Misc. universal tiles/Blocks (16 x 16).png")
const ROCK_TEX: Texture2D = preload("res://Sprites/Seasonal Tilesets/5 - Misc. universal tiles/Rock_shape (16 x 16).png")
const EXPLOSION_TEX: Texture2D = preload("res://Sprites/Mini FX, Items & UI/Mini FX, Items & UI/Effects/Explosion_Poof (16 x 16).png")

@export var obstacle_type: ObstacleType = ObstacleType.STONE_BREAKABLE

@onready var sprite: Sprite2D = $Sprite2D
@onready var col_shape: CollisionShape2D = $CollisionShape2D

var _hp: int = 1
var _destructible: bool = true
var _flash_timer: float = 0.0
var _shake_timer: float = 0.0
var _base_sprite_pos: Vector2 = Vector2.ZERO


func _ready() -> void:
	collision_layer = 1
	collision_mask = 0
	_base_sprite_pos = sprite.position
	_apply_type()


func _process(delta: float) -> void:
	if _flash_timer > 0.0:
		_flash_timer -= delta
		if _flash_timer <= 0.0:
			sprite.modulate = Color.WHITE

	if _shake_timer > 0.0:
		_shake_timer -= delta
		if _shake_timer <= 0.0:
			sprite.position = _base_sprite_pos
		else:
			sprite.position = _base_sprite_pos + Vector2(randf_range(-1.2, 1.2), randf_range(-1.2, 1.2))


func _apply_type() -> void:
	var rect_shape := RectangleShape2D.new()
	match obstacle_type:
		ObstacleType.STONE_BREAKABLE:
			_destructible = true
			_hp = 2
			sprite.texture = _make_atlas(BLOCKS_TEX, Rect2(48, 16, 16, 16))
			rect_shape.size = Vector2(16, 16)
		ObstacleType.ICE_BREAKABLE:
			_destructible = true
			_hp = 1
			sprite.texture = _make_atlas(BLOCKS_TEX, Rect2(112, 16, 16, 16))
			rect_shape.size = Vector2(16, 16)
		ObstacleType.ROCK_SOLID:
			_destructible = false
			_hp = 0
			sprite.texture = ROCK_TEX
			rect_shape.size = Vector2(14, 12)
			col_shape.position = Vector2(0, 2)
		ObstacleType.METAL_SOLID:
			_destructible = false
			_hp = 0
			sprite.texture = _make_atlas(BLOCKS_TEX, Rect2(96, 64, 32, 16))
			rect_shape.size = Vector2(32, 16)
		ObstacleType.PILLAR_SOLID:
			_destructible = false
			_hp = 0
			sprite.texture = _make_atlas(BLOCKS_TEX, Rect2(144, 64, 16, 16))
			rect_shape.size = Vector2(16, 16)
	col_shape.shape = rect_shape


func take_damage() -> void:
	if not _destructible:
		_shake_timer = 0.12
		return

	_hp -= 1
	if _hp <= 0:
		_spawn_explosion()
		queue_free()
		return

	if obstacle_type == ObstacleType.STONE_BREAKABLE:
		sprite.texture = _make_atlas(BLOCKS_TEX, Rect2(64, 16, 16, 16))
	sprite.modulate = Color(1.6, 1.6, 1.6, 1.0)
	_flash_timer = 0.09
	_shake_timer = 0.1


func _spawn_explosion() -> void:
	var fx := AnimatedSprite2D.new()
	fx.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	fx.global_position = global_position
	fx.z_index = 4

	var frames := SpriteFrames.new()
	frames.add_animation("poof")
	frames.set_animation_loop("poof", false)
	frames.set_animation_speed("poof", 18.0)
	for i in range(8):
		frames.add_frame("poof", _make_atlas(EXPLOSION_TEX, Rect2(i * 16, 0, 16, 16)))

	fx.sprite_frames = frames
	fx.animation_finished.connect(fx.queue_free)
	get_parent().add_child(fx)
	fx.play("poof")


func _make_atlas(tex: Texture2D, region: Rect2) -> AtlasTexture:
	var atlas := AtlasTexture.new()
	atlas.atlas = tex
	atlas.region = region
	atlas.filter_clip = true
	return atlas

