extends Control

@export var bubble_count: int = 18

@onready var surface_rect: TextureRect = $"../Surface"
@onready var camera: Camera2D = get_parent().get_parent().get_node_or_null("Camera2D")

var _bubbles: Array[Dictionary] = []
var _time: float = 0.0
var _surface_timer: float = 0.0
var _surface_frame: int = 0


func _ready() -> void:
	var vp_size: Vector2 = get_viewport_rect().size
	for i in range(bubble_count):
		_bubbles.append(_make_bubble(vp_size, true))


func _process(delta: float) -> void:
	_time += delta
	_surface_timer += delta
	if _surface_timer >= 0.35:
		_surface_timer = 0.0
		_surface_frame = 1 - _surface_frame
		if surface_rect != null and surface_rect.texture is AtlasTexture:
			var atlas := surface_rect.texture as AtlasTexture
			atlas.region.position.x = 16.0 * float(_surface_frame)

	var vp_size: Vector2 = get_viewport_rect().size
	for b in _bubbles:
		b["y"] -= b["speed"] * delta
		if b["y"] < 12.0:
			var fresh: Dictionary = _make_bubble(vp_size, false)
			b["x"] = fresh["x"]
			b["y"] = fresh["y"]
			b["speed"] = fresh["speed"]
			b["radius"] = fresh["radius"]
			b["phase"] = fresh["phase"]

	queue_redraw()


func _draw() -> void:
	var vp_size: Vector2 = get_viewport_rect().size

	var cam_x: float = camera.position.x if camera != null else 0.0
	var ray_offset: float = fposmod(cam_x * 0.25, 72.0)
	var ray_count: int = max(5, int(vp_size.x / 72.0) + 2)
	for i in range(ray_count):
		var base_x: float = (float(i) + 0.35) * 72.0 - ray_offset + sin(_time * 0.4 + float(i)) * 8.0
		var poly := PackedVector2Array([
			Vector2(base_x, 8.0),
			Vector2(base_x + 22.0, 8.0),
			Vector2(base_x + 54.0, vp_size.y - 14.0),
			Vector2(base_x + 14.0, vp_size.y - 14.0),
		])
		draw_colored_polygon(poly, Color(0.55, 0.88, 1.0, 0.06))

	for b in _bubbles:
		var bx: float = b["x"] + sin(_time * 2.2 + b["phase"]) * 2.5
		var by: float = b["y"]
		var r: float = b["radius"]
		draw_arc(Vector2(bx, by), r, 0.0, TAU, 12, Color(0.75, 0.95, 1.0, 0.55), 1.0)
		if r >= 2.0:
			draw_rect(Rect2(bx - r * 0.4, by - r * 0.4, 1.0, 1.0), Color(1.0, 1.0, 1.0, 0.75))


func _make_bubble(vp_size: Vector2, random_y: bool) -> Dictionary:
	var w: float = maxf(vp_size.x, 288.0)
	var h: float = maxf(vp_size.y, 198.0)
	return {
		"x": randf_range(8.0, w - 8.0),
		"y": randf_range(16.0, h - 18.0) if random_y else h - randf_range(14.0, 22.0),
		"speed": randf_range(12.0, 28.0),
		"radius": randf_range(1.2, 2.8),
		"phase": randf_range(0.0, TAU),
	}

