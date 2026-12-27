class_name CompanionTank
extends CharacterBody3D
## Co-op Zombies Companion Mini-Tank with 4-tier progression and branching Tier 4:
##   T1  M5 Stuart        ($200 buy)     — 140 HP, 37mm + Coaxial MG
##   T2  M60 Patton       ($300 upgrade) — 240 HP, 105mm splash + Cupola .50 cal
##   T3  1984 M1 Abrams   ($450 upgrade) — 360 HP, 105mm AP piercing + Roof MG + lead targeting
##   T4A AbramsX          ($700 branch)  — 520 HP, 120mm Heavy Splash/AP + Roof RWS + Rear 2-Missile Pod
##   T4B Ultimate Bradley ($700 branch)  — 440 HP, 25mm Bushmaster + Left 2x TOW + Right 4x Stinger
##
## Friendly fire from players/turrets is strictly disabled; only zombies & zombie projectiles
## can damage companion tanks. Tagged in "companions" and "zombies_mode" for clean arena resets.

const ZOMBIE_DMG_SCALE := 0.06  # Converts spec damage (18-120) cleanly onto ZombieUnit HP scale (2.5-12)
const REPAIR_COOLDOWN := 12.0
const FOLLOW_MIN_DIST := 3.0
const FOLLOW_MAX_DIST := 4.4

const TIERS := {
	"t1": {
		"name": "M5 STUART",
		"short": "T1",
		"glb": "res://assets/companions/companion_t1_m5_stuart.glb",
		"max_hp": 140.0,
		"speed": 6.0,
		"range": 12.0,
		"main_dmg": 18.0,
		"main_cd": 1.1,
		"main_splash": 0.0,
		"main_pierce": 0,
		"mg_dmg": 4.0,
		"mg_burst": 3,
		"mg_cd": 2.5,
		"upgrade_to": "t2",
		"upgrade_cost": 300,
	},
	"t2": {
		"name": "M60 PATTON",
		"short": "T2",
		"glb": "res://assets/companions/companion_t2_m60_patton.glb",
		"max_hp": 240.0,
		"speed": 5.0,
		"range": 15.0,
		"main_dmg": 38.0,
		"main_cd": 1.6,
		"main_splash": 2.0,
		"main_pierce": 0,
		"mg_dmg": 6.0,
		"mg_burst": 5,
		"mg_cd": 3.0,
		"upgrade_to": "t3",
		"upgrade_cost": 450,
	},
	"t3": {
		"name": "M1 ABRAMS",
		"short": "T3",
		"glb": "res://assets/companions/companion_t3_m1_abrams_1984.glb",
		"max_hp": 360.0,
		"speed": 5.5,
		"range": 18.0,
		"main_dmg": 65.0,
		"main_cd": 1.35,
		"main_splash": 0.0,
		"main_pierce": 2,
		"mg_dmg": 7.0,
		"mg_burst": 6,
		"mg_cd": 2.8,
		"upgrade_to": "branch",
		"upgrade_cost": 700,
	},
	"t4a": {
		"name": "ABRAMSX",
		"short": "T4A",
		"glb": "res://assets/companions/companion_t4a_abramsx.glb",
		"max_hp": 520.0,
		"speed": 5.5,
		"range": 22.0,
		"main_dmg": 120.0,
		"main_cd": 1.8,
		"main_splash": 3.5,
		"main_pierce": 1,
		"mg_dmg": 9.0,
		"mg_burst": 5,
		"mg_cd": 2.0,
		"pod_dmg": 95.0,
		"pod_splash": 3.2,
		"pod_cd": 7.5,
		"upgrade_to": "",
		"upgrade_cost": -1,
	},
	"t4b": {
		"name": "ULT. BRADLEY",
		"short": "T4B",
		"glb": "res://assets/companions/companion_t4b_ultimate_bradley.glb",
		"max_hp": 440.0,
		"speed": 5.8,
		"range": 17.0,
		"main_dmg": 16.0,
		"main_cd": 0.18,
		"main_splash": 0.0,
		"main_pierce": 0,
		"tow_dmg": 110.0,
		"tow_splash": 1.8,
		"tow_cd": 8.0,
		"stinger_dmg": 42.0,
		"stinger_splash": 2.0,
		"stinger_cd": 6.5,
		"upgrade_to": "",
		"upgrade_cost": -1,
	},
}

var owner_player_id := 1
var tier_key := "t1"
var max_hp := 140.0
var hp := 140.0
var move_speed := 6.0
var repair_timer := 0.0

var _alive := true
var _orbit_angle := 0.0
var _nav_agent: NavigationAgent3D
var _model_holder: Node3D
var _model_root: Node3D
var _turret_node: Node3D
var _barrel_node: Node3D
var _muzzle_node: Node3D
var _barrel_rest_pos := Vector3.ZERO
var _ring_mesh: MeshInstance3D
var _hp_bar_root: Node3D
var _hp_fill: MeshInstance3D
var _tier_lbl: Label3D
var _smoke_timer := 0.0

# Weapon timers
var _main_cd := 0.3
var _mg_cd := 1.2
var _pod_cd := 3.0
var _tow_cd := 2.8
var _stinger_cd := 2.2
var _stinger_queue := 0
var _stinger_step_cd := 0.0
var _pod_queue := 0
var _pod_step_cd := 0.0


func is_alive() -> bool:
	return _alive


func get_tier_info() -> Dictionary:
	return TIERS.get(tier_key, TIERS["t1"])


func setup(p_owner_id: int, spawn_pos: Vector3, start_tier: String = "t1") -> void:
	owner_player_id = p_owner_id
	tier_key = start_tier if TIERS.has(start_tier) else "t1"
	_orbit_angle = float(p_owner_id) * 1.35 + 0.6
	position = Vector3(spawn_pos.x, 0.0, spawn_pos.z)


func _ready() -> void:
	add_to_group("companions")
	add_to_group("zombies_mode")
	collision_layer = 2
	collision_mask = 1 | 2 | 8

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.95, 0.85, 1.28)
	cs.shape = box
	cs.position = Vector3(0.0, 0.44, 0.0)
	add_child(cs)

	# NavigationAgent3D child (for spec compliance; paired with obstacle whisker steering)
	_nav_agent = NavigationAgent3D.new()
	_nav_agent.path_desired_distance = 0.8
	_nav_agent.target_desired_distance = 1.6
	_nav_agent.avoidance_enabled = false
	add_child(_nav_agent)

	_build_underglow_ring()
	_model_holder = Node3D.new()
	_model_holder.name = "ModelHolder"
	add_child(_model_holder)
	_build_overhead_ui()
	_apply_tier(tier_key, false)


func _build_underglow_ring() -> void:
	_ring_mesh = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.72
	tm.outer_radius = 0.88
	tm.rings = 28
	tm.ring_segments = 8
	_ring_mesh.mesh = tm
	_ring_mesh.position = Vector3(0.0, 0.04, 0.0)
	_ring_mesh.scale = Vector3(1.0, 0.28, 1.12)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.22, 0.94, 0.46, 0.72)
	mat.emission_enabled = true
	mat.emission = Color("#22c55e")
	mat.emission_energy_multiplier = 2.1
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mesh.material_override = mat
	add_child(_ring_mesh)


func _build_overhead_ui() -> void:
	_hp_bar_root = Node3D.new()
	_hp_bar_root.position = Vector3(0.0, 1.52, 0.0)
	add_child(_hp_bar_root)

	var bg := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(1.04, 0.13, 0.04)
	bg.mesh = bm
	var bgm := StandardMaterial3D.new()
	bgm.albedo_color = Color(0.05, 0.07, 0.06, 0.88)
	bgm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bg.material_override = bgm
	_hp_bar_root.add_child(bg)

	_hp_fill = MeshInstance3D.new()
	var fm := BoxMesh.new()
	fm.size = Vector3(0.94, 0.075, 0.06)
	_hp_fill.mesh = fm
	_hp_fill.position = Vector3(0.0, 0.0, 0.02)
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color("#4ade80")
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hp_fill.material_override = fmat
	_hp_bar_root.add_child(_hp_fill)

	_tier_lbl = Label3D.new()
	_tier_lbl.text = "T1"
	_tier_lbl.font_size = 24
	_tier_lbl.pixel_size = 0.008
	_tier_lbl.position = Vector3(0.0, 0.22, 0.0)
	_tier_lbl.modulate = Color("#86efac")
	_tier_lbl.outline_size = 6
	_tier_lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_hp_bar_root.add_child(_tier_lbl)


func _refresh_ui() -> void:
	if _hp_fill != null:
		var r := clampf(hp / maxf(1.0, max_hp), 0.0, 1.0)
		_hp_fill.scale.x = r
		_hp_fill.position.x = -(1.0 - r) * 0.47
		var fm := _hp_fill.material_override as StandardMaterial3D
		if fm != null:
			if not _alive:
				fm.albedo_color = Color("#64748b")
			elif r < 0.35:
				fm.albedo_color = Color("#ef4444")
			else:
				fm.albedo_color = Color("#4ade80")
	if _tier_lbl != null:
		var info := get_tier_info()
		if _alive:
			_tier_lbl.text = "%s" % str(info.short)
			_tier_lbl.modulate = Color("#38bdf8") if tier_key == "t4a" else (Color("#facc15") if tier_key == "t4b" else Color("#86efac"))
		else:
			_tier_lbl.text = "REPAIR %ds" % maxi(1, int(ceilf(repair_timer)))
			_tier_lbl.modulate = Color("#f87171")
	if _ring_mesh != null:
		var rm := _ring_mesh.material_override as StandardMaterial3D
		if rm != null:
			rm.albedo_color = Color(0.22, 0.94, 0.46, 0.72) if _alive else Color(0.4, 0.4, 0.42, 0.35)


func _apply_tier(new_key: String, with_fx: bool) -> void:
	tier_key = new_key if TIERS.has(new_key) else "t1"
	var info := get_tier_info()
	max_hp = float(info.max_hp)
	hp = max_hp
	move_speed = float(info.speed)
	_alive = true
	repair_timer = 0.0
	_main_cd = 0.35
	_mg_cd = 1.0
	_pod_cd = 2.6
	_tow_cd = 2.5
	_stinger_cd = 2.0
	_pod_queue = 0
	_stinger_queue = 0

	if _model_root != null and is_instance_valid(_model_root):
		_model_root.queue_free()
		_model_root = null
	_turret_node = null
	_barrel_node = null
	_muzzle_node = null

	var glb_path := str(info.glb)
	if ResourceLoader.exists(glb_path):
		var sc := load(glb_path) as PackedScene
		if sc != null:
			_model_root = sc.instantiate() as Node3D
			ExplosionFactory.apply_85_15_realism_pbr(_model_root)
			_model_holder.add_child(_model_root)
			_turret_node = _find_node_recursive(_model_root, "Turret")
			_barrel_node = _find_node_recursive(_model_root, "Barrel")
			_muzzle_node = _find_node_recursive(_model_root, "Muzzle")
			if _barrel_node != null:
				_barrel_rest_pos = _barrel_node.position
	if _model_root == null:
		# Fallback box visual if glb ever missing
		var fb := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.9, 0.6, 1.2)
		fb.mesh = bm
		fb.position = Vector3(0.0, 0.35, 0.0)
		_model_root = Node3D.new()
		_model_root.add_child(fb)
		_model_holder.add_child(_model_root)

	_set_model_wreck_tint(false)
	_refresh_ui()

	if with_fx:
		AudioManager.play("pickup_ultra", -1.0, 1.08)
		ExplosionFactory.explode(global_position + Vector3(0.0, 0.6, 0.0), 1.6, 0.0, 0.0, -1, Color("#4ade80"), 0.0, 0.25, false)
		_model_holder.scale = Vector3.ONE * 0.68
		var tw := _model_holder.create_tween()
		tw.tween_property(_model_holder, "scale", Vector3.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func upgrade_to(new_key: String) -> bool:
	if not TIERS.has(new_key):
		return false
	_apply_tier(new_key, true)
	return true


func repair_now() -> void:
	_alive = true
	repair_timer = 0.0
	hp = max_hp
	_set_model_wreck_tint(false)
	_refresh_ui()
	AudioManager.play("pickup_repair", -1.0, 1.05)
	ExplosionFactory.explode(global_position + Vector3(0.0, 0.6, 0.0), 1.4, 0.0, 0.0, -1, Color("#22c55e"), 0.0, 0.2, false)


func _find_node_recursive(node: Node, target_name: String) -> Node3D:
	if node.name == target_name and node is Node3D:
		return node as Node3D
	for ch in node.get_children():
		var found := _find_node_recursive(ch, target_name)
		if found != null:
			return found
	return null


func _set_model_wreck_tint(wrecked: bool) -> void:
	if _model_root == null:
		return
	for ch in _collect_meshes(_model_root):
		if wrecked:
			var dark := StandardMaterial3D.new()
			dark.albedo_color = Color(0.14, 0.13, 0.12)
			dark.roughness = 0.92
			ch.material_override = dark
		else:
			ch.material_override = null


func _collect_meshes(node: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for ch in node.get_children():
		var sub := _collect_meshes(ch)
		for m in sub:
			out.append(m)
	return out


func take_damage(amount: float, attacker_id: int = -1) -> void:
	# Strictly zero friendly fire from players / turrets / other companions!
	if attacker_id > 0 or not _alive:
		return
	hp = maxf(0.0, hp - amount)
	_refresh_ui()
	if hp <= 0.0:
		_alive = false
		repair_timer = REPAIR_COOLDOWN
		_set_model_wreck_tint(true)
		_refresh_ui()
		ExplosionFactory.explode(global_position + Vector3(0.0, 0.6, 0.0), 2.3, 0.0, 0.0, -1, Color("#f97316"), 0.0, 0.55, true)


func to_status_json() -> Dictionary:
	var info := get_tier_info()
	return {
		"tier": tier_key,
		"name": str(info.name),
		"short": str(info.short),
		"alive": _alive,
		"hp": int(ceilf(hp)),
		"max_hp": int(max_hp),
		"repair_left": snappedf(repair_timer, 0.1),
		"upgrade_to": str(info.upgrade_to),
		"upgrade_cost": int(info.upgrade_cost),
	}


func _physics_process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam != null and _hp_bar_root != null:
		_hp_bar_root.global_basis = cam.global_basis

	if not _alive:
		_smoke_timer -= delta
		if _smoke_timer <= 0.0:
			_smoke_timer = 0.25
			ExplosionFactory.spawn_trail_puff(global_position + Vector3(0.0, 0.85, 0.0), Color(0.28, 0.28, 0.30, 0.65), 0.35, 0.9, false)
		if GameManager.phase == GameManager.Phase.PLAYING:
			repair_timer = maxf(0.0, repair_timer - delta)
			_refresh_ui()
			if repair_timer <= 0.0:
				repair_now()
		return

	if _barrel_node != null:
		_barrel_node.position = _barrel_node.position.lerp(_barrel_rest_pos, clampf(10.0 * delta, 0.0, 1.0))

	if GameManager.phase != GameManager.Phase.PLAYING:
		return

	_main_cd = maxf(0.0, _main_cd - delta)
	_mg_cd = maxf(0.0, _mg_cd - delta)
	_pod_cd = maxf(0.0, _pod_cd - delta)
	_tow_cd = maxf(0.0, _tow_cd - delta)
	_stinger_cd = maxf(0.0, _stinger_cd - delta)

	_follow_owner(delta)
	_combat_tick(delta)


func _find_owner_tank() -> TankController:
	for n in get_tree().get_nodes_in_group("tanks"):
		if n is TankController and (n as TankController).player_id == owner_player_id:
			return n as TankController
	return null


func _follow_owner(delta: float) -> void:
	var owner_tank := _find_owner_tank()
	if owner_tank == null:
		return
	var owner_pos := owner_tank.global_position
	_orbit_angle += delta * 0.22
	var desired_offset := Vector3(cos(_orbit_angle) * 3.6, 0.0, sin(_orbit_angle) * 3.6)
	var target_pos := owner_pos + desired_offset
	target_pos.x = clampf(target_pos.x, -ArenaBuilder.HALF_W + 2.0, ArenaBuilder.HALF_W - 2.0)
	target_pos.z = clampf(target_pos.z, -ArenaBuilder.HALF_D + 2.0, ArenaBuilder.HALF_D - 2.0)
	target_pos.y = 0.0
	if _nav_agent != null:
		_nav_agent.target_position = target_pos

	var to_owner := owner_pos - global_position
	to_owner.y = 0.0
	var dist_owner := to_owner.length()
	var to_goal := target_pos - global_position
	to_goal.y = 0.0
	var dist_goal := to_goal.length()

	var move_dir := Vector3.ZERO
	if dist_owner > FOLLOW_MAX_DIST:
		move_dir = to_goal.normalized() if dist_goal > 0.2 else to_owner.normalized()
	elif dist_owner < FOLLOW_MIN_DIST - 0.5 and dist_owner > 0.1:
		move_dir = (-to_owner.normalized() * 0.65 + to_goal.normalized() * 0.35).normalized()
	elif dist_goal > 1.25:
		move_dir = to_goal.normalized() * 0.55

	if move_dir.length_squared() > 0.01:
		var steer := _avoid_obstacles(move_dir)
		var spd_mult := 1.15 if dist_owner > 7.5 else 1.0
		velocity = steer * move_speed * spd_mult
		var desired_yaw := atan2(-steer.x, -steer.z)
		rotation.y = lerp_angle(rotation.y, desired_yaw, clampf(7.5 * delta, 0.0, 1.0))
	else:
		velocity = velocity.move_toward(Vector3.ZERO, 16.0 * delta)
	move_and_slide()
	global_position.y = 0.0


func _avoid_obstacles(desired_dir: Vector3) -> Vector3:
	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.5, 0.0)
	var exclude: Array[RID] = [get_rid()]
	var q_fwd := PhysicsRayQueryParameters3D.create(origin, origin + desired_dir * 2.1, 1 | 8, exclude)
	if space.intersect_ray(q_fwd).is_empty():
		return desired_dir
	for deg in [35.0, -35.0, 70.0, -70.0]:
		var cand := desired_dir.rotated(Vector3.UP, deg_to_rad(deg)).normalized()
		var qc := PhysicsRayQueryParameters3D.create(origin, origin + cand * 2.1, 1 | 8, exclude)
		if space.intersect_ray(qc).is_empty():
			return cand
	return desired_dir


func _get_muzzle_pos() -> Vector3:
	if _muzzle_node != null and is_instance_valid(_muzzle_node):
		return _muzzle_node.global_position
	var fwd := -global_transform.basis.z
	if _turret_node != null:
		fwd = -_turret_node.global_transform.basis.z
	return global_position + Vector3(0.0, 0.72, 0.0) + fwd * 0.95


func _aim_turret_at(world_pt: Vector3, delta: float) -> void:
	var to_t := world_pt - global_position
	to_t.y = 0.0
	if to_t.length_squared() < 0.04:
		return
	var world_yaw := atan2(-to_t.x, -to_t.z)
	if _turret_node != null:
		_turret_node.rotation.y = lerp_angle(_turret_node.rotation.y, wrapf(world_yaw - rotation.y, -PI, PI), clampf(12.0 * delta, 0.0, 1.0))


func _combat_tick(delta: float) -> void:
	var info := get_tier_info()
	var rng := float(info.range)
	var zombies := _get_alive_zombies(rng)

	# Process staggered missile salvos even if target moved
	if _stinger_queue > 0:
		_stinger_step_cd -= delta
		if _stinger_step_cd <= 0.0:
			_stinger_step_cd = 0.14
			_fire_one_stinger(4 - _stinger_queue)
			_stinger_queue -= 1
	if _pod_queue > 0:
		_pod_step_cd -= delta
		if _pod_step_cd <= 0.0:
			_pod_step_cd = 0.18
			_fire_one_abramsx_missile(_pod_queue)
			_pod_queue -= 1

	if zombies.is_empty():
		return

	var main_target: ZombieUnit = _pick_main_target(zombies)
	if main_target == null:
		return

	var aim_pt := main_target.global_position
	# T3 M1 Abrams applies lead targeting on moving Runners
	if tier_key == "t3" and main_target.kind == "runner":
		var lead_t := clampf(global_position.distance_to(aim_pt) / 28.0, 0.05, 0.4)
		aim_pt += main_target.velocity * lead_t
	_aim_turret_at(aim_pt, delta)

	if _main_cd <= 0.0:
		_main_cd = float(info.main_cd)
		_fire_main_gun(main_target, aim_pt, info)

	match tier_key:
		"t1", "t2", "t3":
			if _mg_cd <= 0.0:
				_mg_cd = float(info.mg_cd)
				var mg_target := _pick_nearest_soft(zombies)
				if mg_target != null:
					_fire_mg_burst(mg_target, float(info.mg_dmg), int(info.mg_burst))
		"t4a":
			if _mg_cd <= 0.0:
				_mg_cd = float(info.mg_cd)
				var rws_target := _pick_nearest_soft(zombies)
				if rws_target != null:
					_fire_mg_burst(rws_target, float(info.mg_dmg), int(info.mg_burst))
			if _pod_cd <= 0.0:
				_pod_cd = float(info.pod_cd)
				_pod_queue = 2
				_pod_step_cd = 0.0
		"t4b":
			if _tow_cd <= 0.0:
				var heavy := _pick_highest_hp(zombies)
				if heavy != null:
					_tow_cd = float(info.tow_cd)
					_fire_bradley_tow_pair(heavy, float(info.tow_dmg), float(info.tow_splash))
			if _stinger_cd <= 0.0:
				var st_z := _get_alive_zombies(20.0)
				if not st_z.is_empty():
					_stinger_cd = float(info.stinger_cd)
					_stinger_queue = 4
					_stinger_step_cd = 0.0


func _fire_main_gun(target: ZombieUnit, aim_pt: Vector3, info: Dictionary) -> void:
	var mpos := _get_muzzle_pos()
	var dir := aim_pt - global_position
	dir.y = 0.0
	dir = dir.normalized() if dir.length_squared() > 0.01 else -global_transform.basis.z
	if _barrel_node != null:
		_barrel_node.position = _barrel_rest_pos + Vector3(0.0, 0.0, 0.14 if tier_key == "t4b" else 0.22)

	var dmg_scaled := float(info.main_dmg) * ZOMBIE_DMG_SCALE
	var splash := float(info.main_splash)
	var pierce := int(info.main_pierce)

	if tier_key == "t4b":
		# 25mm Bushmaster rapid-fire autocannon with micro-spread tracer
		var spread := randf_range(-0.045, 0.045)
		var bdir := dir.rotated(Vector3.UP, spread)
		var end_pt := target.global_position + Vector3(randf_range(-0.18, 0.18), 0.78, randf_range(-0.18, 0.18))
		ExplosionFactory.spawn_lightning_arc(mpos, end_pt, Color("#fbbf24"), 0.06, 2)
		ExplosionFactory.spawn_trail_puff(mpos, Color("#fde047"), 0.16, 0.12, true)
		target.take_damage(dmg_scaled, owner_player_id)
		AudioManager.play("revolver_fan", -8.0, randf_range(1.18, 1.32))
		return

	if pierce > 0:
		# High-velocity AP piercing trace (hits target + up to pierce zombies behind it)
		var end_pt := mpos + dir * float(info.range)
		ExplosionFactory.spawn_lightning_arc(mpos, end_pt, Color("#fef08a"), 0.12, 3)
		ExplosionFactory.spawn_muzzle_ring(mpos, dir, Color("#facc15"))
		var hit_cnt := 0
		for z in _get_alive_zombies(float(info.range) + 1.0):
			var rel := z.global_position - mpos
			rel.y = 0.0
			var proj := rel.dot(dir)
			if proj < 0.0 or proj > float(info.range):
				continue
			var perp := (rel - dir * proj).length()
			if perp <= 1.05:
				z.take_damage(dmg_scaled, owner_player_id)
				z.apply_knockback(dir * (10.5 if tier_key == "t4a" else 6.0))
				hit_cnt += 1
				if hit_cnt > pierce:
					break
		if splash > 0.0:
			ExplosionFactory.explode(target.global_position + Vector3(0.0, 0.4, 0.0), splash, dmg_scaled * 0.65, 11.0, owner_player_id, Color("#38bdf8"), 0.25, 0.65, true)
		AudioManager.play("weapon_ap" if tier_key == "t3" else "explosion_lg", -4.5, 0.92 if tier_key == "t4a" else 1.1)
		return

	# Standard or Splash shell
	ExplosionFactory.spawn_muzzle_ring(mpos, dir, Color("#facc15"))
	if splash > 0.0:
		ExplosionFactory.explode(target.global_position + Vector3(0.0, 0.4, 0.0), splash, dmg_scaled, 7.0, owner_player_id, Color("#f97316"), 0.0, 0.35, false)
		AudioManager.play("weapon_breacher", -5.5, 1.05)
	else:
		ExplosionFactory.spawn_lightning_arc(mpos, target.global_position + Vector3(0.0, 0.72, 0.0), Color("#fde68a"), 0.08, 2)
		target.take_damage(dmg_scaled, owner_player_id)
		AudioManager.play("cannon_standard", -5.5, 1.25)


func _fire_mg_burst(target: ZombieUnit, raw_dmg: float, burst_cnt: int) -> void:
	var dmg_scaled := raw_dmg * ZOMBIE_DMG_SCALE
	var roof_origin := global_position + Vector3(0.0, 1.05, 0.0)
	for i in range(burst_cnt):
		if not is_instance_valid(target) or not target.is_alive():
			break
		var jitter := Vector3(randf_range(-0.25, 0.25), randf_range(0.5, 0.95), randf_range(-0.25, 0.25))
		ExplosionFactory.spawn_lightning_arc(roof_origin, target.global_position + jitter, Color("#fde047"), 0.06, 2)
		target.take_damage(dmg_scaled, owner_player_id)
	AudioManager.play("revolver_fan", -10.0, 1.45)


func _fire_one_abramsx_missile(idx: int) -> void:
	var targets := _get_alive_zombies(24.0)
	var target := _pick_highest_hp(targets)
	if target == null:
		return
	var side_x := -0.22 if idx % 2 == 0 else 0.22
	var launch_pos := global_position + global_transform.basis.x * side_x + Vector3(0.0, 1.15, 0.0)
	var p_sc := load("res://scenes/Projectile.tscn") as PackedScene
	if p_sc == null:
		return
	var info := get_tier_info()
	var m := p_sc.instantiate() as Projectile
	get_tree().current_scene.add_child(m)
	m.setup_arc(launch_pos, target.global_position, 6.2, 0.68, float(info.pod_dmg) * ZOMBIE_DMG_SCALE, float(info.pod_splash), owner_player_id, Color("#38bdf8"), "missile")
	ExplosionFactory.spawn_trail_puff(launch_pos, Color(0.95, 0.96, 0.98, 0.85), 0.34, 0.45, false)
	AudioManager.play("swarm_launch", -4.0, 0.95)


func _fire_bradley_tow_pair(target: ZombieUnit, raw_dmg: float, splash: float) -> void:
	var dir := target.global_position - global_position
	dir.y = 0.0
	dir = dir.normalized() if dir.length_squared() > 0.01 else -global_transform.basis.z
	var right_v := -global_transform.basis.x # left cheek offset
	var dmg_scaled := raw_dmg * ZOMBIE_DMG_SCALE
	for i in range(2):
		var start_p := global_position + right_v * (0.42 + i * 0.14) + Vector3(0.0, 0.92, 0.0) + dir * 0.4
		var p_sc := load("res://scenes/Projectile.tscn") as PackedScene
		if p_sc != null:
			var tow := p_sc.instantiate() as Projectile
			get_tree().current_scene.add_child(tow)
			tow.setup(start_p, dir.rotated(Vector3.UP, (i - 0.5) * 0.05), 26.0, dmg_scaled, owner_player_id, Color("#f97316"), "missile")
			tow.blast_radius = splash
			tow.pierce_tanks = true
		ExplosionFactory.spawn_trail_puff(start_p, Color("#fb923c"), 0.28, 0.28, true)
	AudioManager.play("swarm_launch", -3.5, 0.84)


func _fire_one_stinger(idx: int) -> void:
	var zombies := _get_alive_zombies(20.0)
	if zombies.is_empty():
		return
	var target: ZombieUnit = zombies[idx % zombies.size()]
	var side_v := global_transform.basis.x * 0.48
	var launch_pos := global_position + side_v + Vector3(0.0, 0.98, 0.0)
	var p_sc := load("res://scenes/Projectile.tscn") as PackedScene
	if p_sc == null:
		return
	var info := get_tier_info()
	var m := p_sc.instantiate() as Projectile
	get_tree().current_scene.add_child(m)
	m.setup_arc(launch_pos, target.global_position, 3.8 + (idx % 2) * 0.8, 0.52, float(info.stinger_dmg) * ZOMBIE_DMG_SCALE, float(info.stinger_splash), owner_player_id, Color("#facc15"), "micro_missile")
	AudioManager.play("swarm_launch", -6.5, 1.28)


func _get_alive_zombies(max_range: float) -> Array[ZombieUnit]:
	var out: Array[ZombieUnit] = []
	for n in get_tree().get_nodes_in_group("zombies"):
		if n is ZombieUnit and (n as ZombieUnit).is_alive():
			if global_position.distance_to((n as Node3D).global_position) <= max_range:
				out.append(n as ZombieUnit)
	return out


func _pick_main_target(zombies: Array[ZombieUnit]) -> ZombieUnit:
	if tier_key == "t2" or tier_key == "t4a":
		return _pick_highest_hp(zombies)
	# T1 prioritizes close Runners within 5m
	if tier_key == "t1":
		for z in zombies:
			if z.kind == "runner" and global_position.distance_to(z.global_position) <= 5.0:
				return z
	return _pick_nearest_soft(zombies)


func _pick_nearest_soft(zombies: Array[ZombieUnit]) -> ZombieUnit:
	var best: ZombieUnit = null
	var best_d := 999.0
	for z in zombies:
		var d := global_position.distance_to(z.global_position)
		if d < best_d:
			best_d = d
			best = z
	return best


func _pick_highest_hp(zombies: Array[ZombieUnit]) -> ZombieUnit:
	var best: ZombieUnit = null
	var best_hp := -1.0
	for z in zombies:
		if z.hp > best_hp:
			best_hp = z.hp
			best = z
	return best
