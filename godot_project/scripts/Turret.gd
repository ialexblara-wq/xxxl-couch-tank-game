class_name Turret
extends Node3D
## Upgradeable 4-Tier Defensive Turret (Gatling, Flame Sentry, Laser Sentry).
## - Modular snap-on 3D parts visibly evolve across Tiers 1 -> 4 (olive-slate 70/30 style,
##   reinforced shrouds/drums, armor collars + radar dish, quad-barrel/twin-nozzle/tri-coil gold trim!)
## - Gatling starts with 500 bullets + world-space ammo bar, stops firing at 0 until refilled (+500).
## - Tagged in groups "turrets" and "zombies_mode" for clean combat & arena resets.

const MAX_TIER := 4
const UPGRADE_COSTS := [0, 120, 200, 320] # index = current_tier (1->2: $120, 2->3: $200, 3->4: $320)
const REFILL_COST := 40
const GATLING_START_AMMO := 500

var turret_kind := "gatling" # "gatling" | "flame" | "laser"
var owner_player_id := 1
var tier := 1
var max_hp := 8.0
var hp := 8.0
var ammo := 500
var max_ammo := 500

var _fire_cd := 0.0
var _head_pivot: Node3D
var _radar_dish: Node3D
var _tier_groups: Array[Node3D] = []
var _muzzle_pt := Vector3(0.0, 0.92, -0.95)
var _hp_bar_root: Node3D
var _hp_fill: MeshInstance3D
var _ammo_fill: MeshInstance3D
var _body: StaticBody3D


func setup(p_kind: String, pos: Vector3, owner_id: int) -> void:
	turret_kind = p_kind
	owner_player_id = owner_id
	position = Vector3(pos.x, 0.0, pos.z)
	if turret_kind == "gatling":
		ammo = GATLING_START_AMMO
		max_ammo = GATLING_START_AMMO
	else:
		ammo = 9999
		max_ammo = 9999


func get_upgrade_cost() -> int:
	if tier >= MAX_TIER:
		return -1
	return int(UPGRADE_COSTS[tier])


func _ready() -> void:
	add_to_group("turrets")
	add_to_group("zombies_mode")
	_build_collider()
	_build_modular_model()
	_build_bars()
	_apply_tier_visuals()


func _build_collider() -> void:
	_body = StaticBody3D.new()
	_body.collision_layer = 8 # Destructibles/Cover layer
	_body.collision_mask = 0
	add_child(_body)
	var cs := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 0.68
	cyl.height = 1.4
	cs.shape = cyl
	cs.position = Vector3(0.0, 0.7, 0.0)
	_body.add_child(cs)


func _make_mat(col: Color, metallic: float = 0.3, rough: float = 0.45, emit: float = 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.metallic = metallic
	m.roughness = rough
	if emit > 0.0:
		m.emission_enabled = true
		m.emission = col
		m.emission_energy_multiplier = emit
	return m


func _add_box(parent: Node3D, sz: Vector3, pos: Vector3, mat: Material, rot_deg: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = sz
	mi.mesh = bm
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _add_cyl(parent: Node3D, rad: float, h: float, pos: Vector3, mat: Material, rot_deg: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = rad
	cm.bottom_radius = rad
	cm.height = h
	cm.radial_segments = 14
	mi.mesh = cm
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _build_modular_model() -> void:
	var olive := _make_mat(Color("#546148"), 0.25, 0.48)
	var slate := _make_mat(Color("#363d46"), 0.68, 0.38)
	var dark := _make_mat(Color("#1f242a"), 0.78, 0.34)
	var gold := _make_mat(Color("#facc15"), 0.85, 0.26, 0.4)
	var accent_col := Color("#38bdf8")
	if turret_kind == "flame":
		accent_col = Color("#f97316")
	elif turret_kind == "laser":
		accent_col = Color("#a855f7")
	var glow := _make_mat(accent_col, 0.1, 0.2, 3.0)

	# Compact tripod base (grounded cleanly at Y = 0)
	_add_cyl(self, 0.56, 0.18, Vector3(0.0, 0.09, 0.0), dark)
	for i in range(3):
		var a := i * TAU / 3.0
		_add_box(self, Vector3(0.16, 0.22, 0.62), Vector3(sin(a) * 0.46, 0.11, cos(a) * 0.46), slate, Vector3(0.0, rad_to_deg(a), 0.0))
	_add_cyl(self, 0.30, 0.48, Vector3(0.0, 0.38, 0.0), olive)

	_head_pivot = Node3D.new()
	_head_pivot.position = Vector3(0.0, 0.78, 0.0)
	add_child(_head_pivot)

	# Tier 1: Base housing + single barrel
	var t1 := Node3D.new()
	_head_pivot.add_child(t1)
	_add_box(t1, Vector3(0.76, 0.46, 0.86), Vector3(0.0, 0.12, 0.06), olive)
	_add_cyl(t1, 0.075, 0.92, Vector3(0.0, 0.12, -0.68), dark, Vector3(90.0, 0.0, 0.0))
	_tier_groups.append(t1)

	# Tier 2: Twin/reinforced barrel shroud + wider ammo drum + glowing power strip
	var t2 := Node3D.new()
	_head_pivot.add_child(t2)
	_add_cyl(t2, 0.075, 0.98, Vector3(0.20, 0.12, -0.70), dark, Vector3(90.0, 0.0, 0.0))
	_add_box(t2, Vector3(0.46, 0.24, 0.56), Vector3(0.08, 0.12, -0.46), slate)
	_add_cyl(t2, 0.24, 0.28, Vector3(-0.46, 0.08, 0.08), slate, Vector3(0.0, 0.0, 90.0))
	_add_box(t2, Vector3(0.80, 0.07, 0.30), Vector3(0.0, 0.36, 0.08), glow)
	_tier_groups.append(t2)

	# Tier 3: Heavy armor collar + angled cheek plates + rotating radar dish + muzzle brake
	var t3 := Node3D.new()
	_head_pivot.add_child(t3)
	_add_box(t3, Vector3(0.96, 0.20, 0.96), Vector3(0.0, -0.08, 0.06), slate)
	for sx in [-0.46, 0.46]:
		_add_box(t3, Vector3(0.14, 0.42, 0.72), Vector3(sx, 0.16, -0.06), olive, Vector3(0.0, 0.0, -14.0 if sx > 0 else 14.0))
	_add_box(t3, Vector3(0.38, 0.22, 0.18), Vector3(0.08, 0.12, -1.16), dark)
	_radar_dish = Node3D.new()
	_radar_dish.position = Vector3(0.0, 0.50, 0.24)
	t3.add_child(_radar_dish)
	_add_cyl(_radar_dish, 0.05, 0.24, Vector3(0.0, 0.0, 0.0), slate)
	_add_box(_radar_dish, Vector3(0.46, 0.20, 0.06), Vector3(0.0, 0.16, 0.0), slate, Vector3(-22.0, 0.0, 0.0))
	_tier_groups.append(t3)

	# Tier 4: Quad-barrel / twin-nozzle / tri-coil + gold hazard trim + pulsing core!
	var t4 := Node3D.new()
	_head_pivot.add_child(t4)
	if turret_kind == "gatling":
		_add_cyl(t4, 0.072, 1.06, Vector3(-0.20, 0.22, -0.74), dark, Vector3(90.0, 0.0, 0.0))
		_add_cyl(t4, 0.072, 1.06, Vector3(0.20, 0.22, -0.74), dark, Vector3(90.0, 0.0, 0.0))
	elif turret_kind == "flame":
		_add_cyl(t4, 0.11, 0.85, Vector3(-0.26, 0.12, -0.78), gold, Vector3(90.0, 0.0, 0.0))
		_add_cyl(t4, 0.11, 0.85, Vector3(0.26, 0.12, -0.78), gold, Vector3(90.0, 0.0, 0.0))
	else: # laser tri-capacitor coils
		for ox in [-0.30, 0.0, 0.30]:
			_add_cyl(t4, 0.10, 0.36, Vector3(ox, 0.42, -0.22), glow, Vector3(0.0, 0.0, 0.0))
	_add_box(t4, Vector3(1.06, 0.10, 1.04), Vector3(0.0, -0.18, 0.06), gold)
	_add_cyl(t4, 0.22, 0.22, Vector3(0.0, 0.38, -0.02), glow)
	_tier_groups.append(t4)


func _build_bars() -> void:
	_hp_bar_root = Node3D.new()
	_hp_bar_root.position = Vector3(0.0, 1.88, 0.0)
	add_child(_hp_bar_root)

	var bg := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(1.06, 0.22 if turret_kind == "gatling" else 0.13, 0.04)
	bg.mesh = bm
	var bgm := StandardMaterial3D.new()
	bgm.albedo_color = Color(0.05, 0.06, 0.08, 0.88)
	bgm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bg.material_override = bgm
	_hp_bar_root.add_child(bg)

	_hp_fill = MeshInstance3D.new()
	var fm := BoxMesh.new()
	fm.size = Vector3(0.96, 0.07, 0.06)
	_hp_fill.mesh = fm
	_hp_fill.position = Vector3(0.0, 0.05 if turret_kind == "gatling" else 0.0, 0.02)
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color("#22c55e")
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hp_fill.material_override = fmat
	_hp_bar_root.add_child(_hp_fill)

	if turret_kind == "gatling":
		_ammo_fill = MeshInstance3D.new()
		var am := BoxMesh.new()
		am.size = Vector3(0.96, 0.065, 0.06)
		_ammo_fill.mesh = am
		_ammo_fill.position = Vector3(0.0, -0.045, 0.02)
		var amat := StandardMaterial3D.new()
		amat.albedo_color = Color("#facc15")
		amat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_ammo_fill.material_override = amat
		_hp_bar_root.add_child(_ammo_fill)


func _apply_tier_visuals() -> void:
	for i in range(_tier_groups.size()):
		_tier_groups[i].visible = (i < tier)
	max_hp = 8.0 + (tier - 1) * 4.0
	hp = max_hp
	_refresh_bars()


func _refresh_bars() -> void:
	if _hp_fill != null:
		var r := clampf(hp / maxf(0.1, max_hp), 0.0, 1.0)
		_hp_fill.scale.x = r
		_hp_fill.position.x = -(1.0 - r) * 0.48
	if _ammo_fill != null:
		var ar := clampf(float(ammo) / float(maxi(1, max_ammo)), 0.0, 1.0)
		_ammo_fill.scale.x = ar
		_ammo_fill.position.x = -(1.0 - ar) * 0.48
		var amat := _ammo_fill.material_override as StandardMaterial3D
		if amat != null:
			amat.albedo_color = Color("#ef4444") if ammo <= 0 else Color("#facc15")


func upgrade() -> bool:
	if tier >= MAX_TIER:
		return false
	tier += 1
	_apply_tier_visuals()
	AudioManager.play("pickup_ultra", -1.0, 1.0 + tier * 0.08)
	ExplosionFactory.explode(global_position + Vector3(0.0, 0.9, 0.0), 1.5, 0.0, 0.0, -1, Color("#facc15"), 0.0, 0.25, false)
	return true


func refill_ammo(amount: int = 500) -> void:
	ammo = mini(1500, ammo + amount)
	max_ammo = maxi(max_ammo, ammo)
	_refresh_bars()
	AudioManager.play("pickup_ammo", -1.5, 1.1)


func take_damage(amount: float, _attacker_id: int = -1) -> void:
	hp = maxf(0.0, hp - amount)
	_refresh_bars()
	if hp <= 0.0:
		ExplosionFactory.explode(global_position + Vector3(0, 0.6, 0), 2.2, 0.0, 0.0, -1, Color("#f97316"), 0.0, 0.55, true)
		queue_free()


func _process(delta: float) -> void:
	if _radar_dish != null and _radar_dish.is_visible_in_tree():
		_radar_dish.rotate_y(delta * 2.4)
	var cam := get_viewport().get_camera_3d()
	if cam != null and _hp_bar_root != null:
		_hp_bar_root.global_basis = cam.global_basis

	if GameManager.phase != GameManager.Phase.PLAYING:
		return
	_fire_cd = maxf(0.0, _fire_cd - delta)
	if turret_kind == "gatling" and ammo <= 0:
		return

	var rng := _get_range()
	var target := _find_nearest_zombie(rng)
	if target == null:
		return
	var to_t := target.global_position - global_position
	to_t.y = 0.0
	if to_t.length_squared() > 0.05:
		var yaw := atan2(-to_t.x, -to_t.z)
		_head_pivot.rotation.y = lerp_angle(_head_pivot.rotation.y, yaw, clampf(12.0 * delta, 0.0, 1.0))

	if _fire_cd <= 0.0:
		_fire_at(target)


func _get_range() -> float:
	if turret_kind == "flame":
		return 6.5 + (tier - 1) * 1.1
	if turret_kind == "laser":
		return 18.0 + (tier - 1) * 2.2
	return 13.0 + (tier - 1) * 1.8


func _fire_at(target: ZombieUnit) -> void:
	var dir := (target.global_position - global_position)
	dir.y = 0.0
	dir = dir.normalized() if dir.length_squared() > 0.01 else Vector3.FORWARD
	var mpos := _head_pivot.global_position + dir * 1.15
	mpos.y = 0.92

	match turret_kind:
		"gatling":
			ammo = maxi(0, ammo - 1)
			_refresh_bars()
			_fire_cd = maxf(0.055, 0.14 - (tier - 1) * 0.025)
			var dmg := 0.55 + (tier - 1) * 0.25
			target.take_damage(dmg, owner_player_id)
			ExplosionFactory.spawn_trail_puff(mpos, Color("#facc15"), 0.16 + tier * 0.03, 0.12, true)
			ExplosionFactory.spawn_lightning_arc(mpos, target.global_position + Vector3(0.0, 0.85, 0.0), Color("#facc15"), 0.07, 2)
			AudioManager.play("revolver_fan", -7.0, 1.25 + tier * 0.06)

		"flame":
			_fire_cd = maxf(0.14, 0.24 - (tier - 1) * 0.03)
			var dmg_f := 0.55 + (tier - 1) * 0.28
			var cone_pos := mpos + dir * 2.8
			ExplosionFactory.explode(cone_pos, 1.9 + tier * 0.3, 0.0, 0.0, -1, Color("#f97316"), 0.0, 0.06, false)
			for n in get_tree().get_nodes_in_group("zombies"):
				if n is ZombieUnit and (n as ZombieUnit).is_alive():
					var z := n as ZombieUnit
					if z.global_position.distance_to(cone_pos) <= 2.4 + tier * 0.3:
						z.take_damage(dmg_f, owner_player_id)
						z.apply_knockback(dir * 7.5)
			AudioManager.play("flamethrower_roar", -6.0, 1.1)

		"laser":
			_fire_cd = maxf(0.45, 0.95 - (tier - 1) * 0.15)
			var dmg_l := 2.4 + (tier - 1) * 1.15
			var end_pt := target.global_position + Vector3(0.0, 0.88, 0.0)
			ExplosionFactory.spawn_lightning_arc(mpos, end_pt, Color("#a855f7"), 0.22, 6)
			ExplosionFactory.spawn_trail_puff(end_pt, Color("#e9d5ff"), 0.32 + tier * 0.06, 0.22, true)
			target.take_damage(dmg_l, owner_player_id)
			AudioManager.play("weapon_ap", -4.5, 0.78 + tier * 0.06)


func _find_nearest_zombie(max_range: float) -> ZombieUnit:
	var best: ZombieUnit = null
	var best_d := max_range
	for n in get_tree().get_nodes_in_group("zombies"):
		if n is ZombieUnit and (n as ZombieUnit).is_alive():
			var d := global_position.distance_to((n as Node3D).global_position)
			if d < best_d:
				best_d = d
				best = n as ZombieUnit
	return best
