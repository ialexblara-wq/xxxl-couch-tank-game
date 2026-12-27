class_name PickupItem
extends Area3D
## Floating interactive arena pickup spawning on supply_drop_pad, repair_bay_pad, and center.
## Auto-loads matching .glb from res://assets/projectiles/ with clean primitive fallback.

const SPECIAL_TYPES := ["AP-Slugs", "Shrapnel", "Thermite", "Breacher", "Ricochet"]

enum Kind { SPECIAL_AMMO, REPAIR_KIT, ULTRA_CELL }

var kind: Kind = Kind.SPECIAL_AMMO
var ammo_index := 0
var _visual: Node3D
var _ring: MeshInstance3D
var _bob_t := 0.0


func setup(p_kind: Kind, pos: Vector3, p_ammo_idx: int = 0) -> void:
	kind = p_kind
	ammo_index = p_ammo_idx % SPECIAL_TYPES.size()
	position = Vector3(pos.x, 0.55, pos.z)


func _ready() -> void:
	add_to_group("pickups")
	collision_layer = 0
	collision_mask = 2  # Tanks
	var cs := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.85
	cs.shape = sph
	add_child(cs)

	var model_path := "res://assets/projectiles/pickup_special_ammo.glb"
	var tint := Color("#facc15")
	match kind:
		Kind.REPAIR_KIT:
			model_path = "res://assets/projectiles/pickup_repair_kit.glb"
			tint = Color("#14b8a6")
		Kind.ULTRA_CELL:
			model_path = "res://assets/projectiles/pickup_ultra_cell.glb"
			tint = Color("#a855f7")

	_visual = Node3D.new()
	add_child(_visual)
	if ResourceLoader.exists(model_path):
		var sc := load(model_path) as PackedScene
		if sc != null:
			var inst := sc.instantiate() as Node3D
			inst.scale = Vector3.ONE * 1.15
			_visual.add_child(inst)
	else:
		var fb := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.65, 0.45, 0.65)
		fb.mesh = bm
		_visual.add_child(fb)

	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.62
	tm.outer_radius = 0.74
	_ring.mesh = tm
	_ring.position = Vector3(0, -0.45, 0)
	_ring.scale = Vector3(1, 0.25, 1)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = tint
	rmat.emission_enabled = true
	rmat.emission = tint
	rmat.emission_energy_multiplier = 2.4
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring.material_override = rmat
	add_child(_ring)

	body_entered.connect(_on_body_entered)


func _process(delta: float) -> void:
	_bob_t += delta
	if _visual != null:
		_visual.position.y = sin(_bob_t * 3.0) * 0.14
		_visual.rotation.y += delta * 1.3


func _on_body_entered(body: Node) -> void:
	if not (body is TankController):
		return
	var tank := body as TankController
	if not tank.is_alive():
		return
	if not GameManager.players.has(tank.player_id):
		return
	var s: Dictionary = GameManager.players[tank.player_id]
	match kind:
		Kind.SPECIAL_AMMO:
			# Refill this tank's own signature Special Ammo (keep unique identity!)
			var info := GameManager.get_tank_info(str(s.tank))
			s.special_ammo_type = str(info.special_ammo)
			var cap := int(info.get("special_max", 10)) + 4
			s.special_ammo_count = mini(cap, int(s.special_ammo_count) + 6)
			AudioManager.play("pickup_ammo", -1.5)
			NetworkManager.queue_haptic(tank.player_id, "fire")
		Kind.REPAIR_KIT:
			tank.heal(2.0)
			AudioManager.play("pickup_repair", -1.5)
			NetworkManager.queue_haptic(tank.player_id, "fire")
		Kind.ULTRA_CELL:
			if not bool(s.ultra_ready):
				var req_k: int = int(s.get("ultra_req_kills", 1))
				var req_h: int = int(s.get("ultra_req_hits", 0))
				s.ultra_kills = mini(req_k, int(s.get("ultra_kills", 0)) + 1)
				s.ultra_hits = req_h
				GameManager._check_ultra_unlock(s)
			AudioManager.play("pickup_ultra", -1.0)
			NetworkManager.queue_haptic(tank.player_id, "ultra")
	queue_free()
