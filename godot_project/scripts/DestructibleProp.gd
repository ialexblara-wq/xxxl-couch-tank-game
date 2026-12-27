class_name DestructibleProp
extends Node3D
## Modular arena prop wrapper with automatic collision generation and
## intact -> cracked -> rubble visual state swapping.

@export var prop_id := "wall_concrete_straight"
@export var intact_glb := ""
@export var cracked_glb := ""
@export var rubble_glb := ""
@export var max_hp := 3.0
@export var is_destructible := true
@export var is_floor_pad := false
@export var collider_size := Vector3(1.0, 1.0, 1.0)
@export var collider_offset := Vector3(0.0, 0.5, 0.0)
## Optional custom box colliders: Array of { "size": Vector3, "offset": Vector3 }
var custom_colliders: Array[Dictionary] = []
## Live prop regeneration: arena cover regrows intact after regen_delay seconds once destroyed
@export var enable_regen := true
@export var regen_delay := 22.0

var hp := 3.0
var state := 0  # 0=intact, 1=cracked, 2=rubble
var _regen_timer := 0.0

var _body: StaticBody3D
var _intact_node: Node3D
var _cracked_node: Node3D
var _rubble_node: Node3D
var _col_shapes: Array[CollisionShape3D] = []


func _ready() -> void:
	hp = max_hp
	if is_destructible:
		add_to_group("destructibles")
	elif not is_floor_pad:
		add_to_group("solid_cover")
	_spawn_variant_meshes()
	_build_collision()
	_apply_state_visibility()


const PROP_BASE := "res://assets/props/"


func _resolve_glb(explicit_path: String, candidates: Array[String]) -> String:
	if explicit_path != "" and ResourceLoader.exists(explicit_path):
		return explicit_path
	for cand in candidates:
		if ResourceLoader.exists(cand):
			return cand
	return ""


func _spawn_variant_meshes() -> void:
	var intact_cands: Array[String] = []
	if prop_id != "":
		intact_cands.append(PROP_BASE + prop_id + "_intact.glb")
		intact_cands.append(PROP_BASE + prop_id + ".glb")
	var intact_path := _resolve_glb(intact_glb, intact_cands)
	if intact_path != "":
		intact_glb = intact_path
		var sc: PackedScene = load(intact_path)
		if sc != null:
			_intact_node = sc.instantiate()
			_intact_node.name = "MeshIntact"
			add_child(_intact_node)

	if is_destructible:
		var cracked_cands: Array[String] = []
		if prop_id != "":
			cracked_cands.append(PROP_BASE + prop_id + "_cracked.glb")
		var cracked_path := _resolve_glb(cracked_glb, cracked_cands)
		if cracked_path != "":
			cracked_glb = cracked_path
			var sc2: PackedScene = load(cracked_path)
			if sc2 != null:
				_cracked_node = sc2.instantiate()
				_cracked_node.name = "MeshCracked"
				add_child(_cracked_node)

		var rubble_cands: Array[String] = []
		if prop_id != "":
			rubble_cands.append(PROP_BASE + prop_id + "_rubble.glb")
		var rubble_path := _resolve_glb(rubble_glb, rubble_cands)
		if rubble_path != "":
			rubble_glb = rubble_path
			var sc3: PackedScene = load(rubble_path)
			if sc3 != null:
				_rubble_node = sc3.instantiate()
				_rubble_node.name = "MeshRubble"
				add_child(_rubble_node)


func _build_collision() -> void:
	if is_floor_pad:
		# Non-blocking flat floor/decal props: Layer 5 (FloorPads), tanks drive smoothly over!
		return

	_body = StaticBody3D.new()
	_body.name = "ColliderBody"
	_body.collision_layer = 8 if is_destructible else 1  # Layer 4 Destructibles | Layer 1 WorldSolid
	_body.collision_mask = 0
	add_child(_body)

	if not custom_colliders.is_empty():
		for cd in custom_colliders:
			var cs := CollisionShape3D.new()
			var box := BoxShape3D.new()
			box.size = cd.size
			cs.shape = box
			cs.position = cd.offset
			_body.add_child(cs)
			_col_shapes.append(cs)
	else:
		var cs := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = collider_size
		cs.shape = box
		cs.position = collider_offset
		_body.add_child(cs)
		_col_shapes.append(cs)


var _hit_tween: Tween


func apply_damage(amount: float, attacker_id: int = -1) -> void:
	if not is_destructible or state == 2:
		return
	hp = maxf(0.0, hp - amount)
	_flash_hit()

	var ratio := hp / maxf(0.01, max_hp)
	if hp <= 0.0:
		state = 2
		_regen_timer = regen_delay
		_apply_state_visibility()
		_disable_collision()
		AudioManager.play("prop_rubble", -1.0, randf_range(0.92, 1.08))
		if attacker_id > 0:
			NetworkManager.queue_haptic(attacker_id, "break")
	elif ratio <= 0.55 and _cracked_node != null and state == 0:
		state = 1
		_apply_state_visibility()
		AudioManager.play("prop_crack", -1.5, randf_range(0.94, 1.08))


func _process(delta: float) -> void:
	if not is_destructible or not enable_regen or state != 2:
		return
	if GameManager.phase != GameManager.Phase.PLAYING:
		return
	_regen_timer -= delta
	if _regen_timer <= 0.0:
		if _is_area_occupied():
			# Wait briefly so we don't pop cover directly inside a tank or zombie
			_regen_timer = 1.5
			return
		regenerate_prop()


func _is_area_occupied() -> bool:
	var clear_r := maxf(collider_size.x, collider_size.z) * 0.55 + 0.6
	for grp in ["tanks", "zombies", "companions"]:
		for n in get_tree().get_nodes_in_group(grp):
			if n is Node3D and is_instance_valid(n):
				var p := (n as Node3D).global_position
				if Vector2(p.x - global_position.x, p.z - global_position.z).length() < clear_r:
					return true
	return false


func regenerate_prop() -> void:
	reset_prop()
	scale = Vector3(0.45, 0.2, 0.45)
	_hit_tween = create_tween()
	_hit_tween.tween_property(self, "scale", Vector3.ONE, 0.34).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	ExplosionFactory.spawn_trail_puff(global_position + Vector3(0.0, 0.45, 0.0), Color(0.84, 0.86, 0.88, 0.55), 0.55, 0.45, false)


func reset_prop() -> void:
	if _hit_tween != null and _hit_tween.is_valid():
		_hit_tween.kill()
	scale = Vector3.ONE
	hp = max_hp
	state = 0
	_regen_timer = 0.0
	_apply_state_visibility()
	if not is_floor_pad and _body != null:
		_body.set_deferred("collision_layer", 8 if is_destructible else 1)
		_body.collision_layer = 8 if is_destructible else 1
		for cs in _col_shapes:
			cs.set_deferred("disabled", false)
			cs.disabled = false


func _apply_state_visibility() -> void:
	if _intact_node != null:
		_intact_node.visible = (state == 0) or (state == 1 and _cracked_node == null)
	if _cracked_node != null:
		_cracked_node.visible = (state == 1)
	if _rubble_node != null:
		_rubble_node.visible = (state == 2)
	elif state == 2 and _intact_node != null:
		# No rubble mesh variant (e.g., crates/barrels): hide destroyed prop cleanly
		_intact_node.visible = false


func _disable_collision() -> void:
	for cs in _col_shapes:
		cs.set_deferred("disabled", true)
	if _body != null:
		_body.set_deferred("collision_layer", 0)


func _flash_hit() -> void:
	if _hit_tween != null and _hit_tween.is_valid():
		_hit_tween.kill()
	_hit_tween = create_tween()
	_hit_tween.tween_property(self, "scale", Vector3(1.04, 0.94, 1.04), 0.05)
	_hit_tween.tween_property(self, "scale", Vector3.ONE, 0.09)
