class_name ZombieUnit
extends CharacterBody3D
## Co-op Zombies Wave Defense enemy (Shambler, Runner, Brute, Spitter).
## Built from crisp 70/30 stylized-realistic beveled meshes with overhead HP bar.
## Tagged in groups "zombies" and "zombies_mode" for clean combat & arena resets.

signal zombie_died(unit: ZombieUnit, killer_id: int)

var kind := "shambler"
var max_hp := 2.5
var hp := 2.5
var move_speed := 3.1
var attack_damage := 1.0
var scrap_reward := 20

var _alive := true
var _atk_cd := 0.0
var _spit_cd := 1.6
var _bob_t := 0.0
var _knock_vel := Vector3.ZERO
var _steer_bias := 0.0
var _steer_lock_timer := 0.0
var _last_check_pos := Vector3.ZERO
var _stuck_accum := 0.0
var _unstuck_timer := 0.0
var _unstuck_dir := Vector3.FORWARD
var _body_root: Node3D
var _hp_fill: MeshInstance3D
var _hp_bar_root: Node3D


func is_alive() -> bool:
	return _alive


func setup(p_kind: String, spawn_pos: Vector3, wave: int) -> void:
	kind = p_kind
	position = Vector3(spawn_pos.x, 0.0, spawn_pos.z)
	match kind:
		"runner":
			max_hp = 1.6 + wave * 0.25
			move_speed = 5.4
			attack_damage = 0.75
			scrap_reward = 25
		"brute":
			max_hp = 7.5 + wave * 1.15
			move_speed = 2.35
			attack_damage = 1.65
			scrap_reward = 65
		"spitter":
			max_hp = 2.9 + wave * 0.35
			move_speed = 2.9
			attack_damage = 0.9
			scrap_reward = 40
		_: # shambler
			max_hp = 2.5 + wave * 0.40
			move_speed = 3.15
			attack_damage = 1.0
			scrap_reward = 20
	hp = max_hp


func _ready() -> void:
	add_to_group("zombies")
	add_to_group("zombies_mode")
	collision_layer = 2
	collision_mask = 1 | 2 | 8

	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	if kind == "brute":
		cap.radius = 0.68
		cap.height = 1.95
		cs.position = Vector3(0.0, 0.98, 0.0)
	elif kind == "runner":
		cap.radius = 0.40
		cap.height = 1.35
		cs.position = Vector3(0.0, 0.68, 0.0)
	else:
		cap.radius = 0.48
		cap.height = 1.55
		cs.position = Vector3(0.0, 0.78, 0.0)
	cs.shape = cap
	add_child(cs)

	_build_visual()
	_build_hp_bar()


func _build_visual() -> void:
	_body_root = Node3D.new()
	add_child(_body_root)

	var skin_col := Color("#558b4e")
	var cloth_col := Color("#3e4842")
	var eye_col := Color("#facc15")
	var scale_mult := 1.0
	match kind:
		"runner":
			skin_col = Color("#7ea644")
			cloth_col = Color("#613535")
			eye_col = Color("#ef4444")
			scale_mult = 0.88
		"brute":
			skin_col = Color("#4a425e")
			cloth_col = Color("#282433")
			eye_col = Color("#f97316")
			scale_mult = 1.48
		"spitter":
			skin_col = Color("#4ade80")
			cloth_col = Color("#1e3d28")
			eye_col = Color("#84cc16")
			scale_mult = 1.02

	_body_root.scale = Vector3.ONE * scale_mult
	var skin := StandardMaterial3D.new()
	skin.albedo_color = skin_col
	skin.roughness = 0.72
	var cloth := StandardMaterial3D.new()
	cloth.albedo_color = cloth_col
	cloth.roughness = 0.86
	var eye := StandardMaterial3D.new()
	eye.albedo_color = eye_col
	eye.emission_enabled = true
	eye.emission = eye_col
	eye.emission_energy_multiplier = 3.2
	eye.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	var torso := MeshInstance3D.new()
	var tm := BoxMesh.new()
	tm.size = Vector3(0.68, 0.72, 0.42)
	torso.mesh = tm
	torso.position = Vector3(0.0, 0.72, 0.0)
	torso.material_override = cloth
	_body_root.add_child(torso)

	var head := MeshInstance3D.new()
	var hm := BoxMesh.new()
	hm.size = Vector3(0.50, 0.48, 0.48)
	head.mesh = hm
	head.position = Vector3(0.0, 1.32, 0.02)
	head.material_override = skin
	_body_root.add_child(head)

	for sx in [-0.12, 0.12]:
		var e := MeshInstance3D.new()
		var em := BoxMesh.new()
		em.size = Vector3(0.11, 0.08, 0.06)
		e.mesh = em
		e.position = Vector3(sx, 1.34, -0.24)
		e.material_override = eye
		_body_root.add_child(e)

	for sx in [-0.46, 0.46]:
		var arm := MeshInstance3D.new()
		var am := BoxMesh.new()
		am.size = Vector3(0.20, 0.22, 0.56)
		arm.mesh = am
		arm.position = Vector3(sx, 0.90, -0.28)
		arm.material_override = skin
		_body_root.add_child(arm)


func _build_hp_bar() -> void:
	_hp_bar_root = Node3D.new()
	_hp_bar_root.position = Vector3(0.0, 2.5 if kind == "brute" else 1.85, 0.0)
	add_child(_hp_bar_root)

	var bg := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.86, 0.12, 0.04)
	bg.mesh = bm
	var bgm := StandardMaterial3D.new()
	bgm.albedo_color = Color(0.06, 0.06, 0.08, 0.85)
	bgm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bg.material_override = bgm
	_hp_bar_root.add_child(bg)

	_hp_fill = MeshInstance3D.new()
	var fm := BoxMesh.new()
	fm.size = Vector3(0.78, 0.07, 0.06)
	_hp_fill.mesh = fm
	_hp_fill.position = Vector3(0.0, 0.0, 0.02)
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color("#4ade80") if kind == "spitter" else Color("#ef4444")
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hp_fill.material_override = fmat
	_hp_bar_root.add_child(_hp_fill)


func _refresh_hp_bar() -> void:
	if _hp_fill != null:
		var ratio := clampf(hp / maxf(0.01, max_hp), 0.0, 1.0)
		_hp_fill.scale.x = ratio
		_hp_fill.position.x = -(1.0 - ratio) * 0.39


func apply_knockback(impulse: Vector3) -> void:
	var scale_k := 0.45 if kind == "brute" else 1.0
	_knock_vel += Vector3(impulse.x, 0.0, impulse.z) * scale_k


func take_damage(amount: float, attacker_id: int = -1) -> void:
	if not _alive:
		return
	hp = maxf(0.0, hp - amount)
	_refresh_hp_bar()
	if attacker_id > 0:
		GameManager.record_damage(attacker_id, -99, amount)
		GameManager.record_shell_hit(attacker_id, -99)
	if hp <= 0.0:
		_alive = false
		var splat_col := Color("#4ade80") if kind == "spitter" else Color("#7f1d1d")
		ExplosionFactory.explode(global_position + Vector3(0, 0.7, 0), 1.4 if kind != "brute" else 2.4, 0.0, 0.0, -1, splat_col, 0.0, 0.25 if kind != "brute" else 0.65, false)
		GameManager.record_zombie_kill(attacker_id, scrap_reward)
		zombie_died.emit(self, attacker_id)
		queue_free()


func _physics_process(delta: float) -> void:
	if not _alive or GameManager.phase != GameManager.Phase.PLAYING:
		return
	_atk_cd = maxf(0.0, _atk_cd - delta)
	_spit_cd = maxf(0.0, _spit_cd - delta)
	_bob_t += delta * (12.0 if kind == "runner" else 6.8)
	_knock_vel = _knock_vel.move_toward(Vector3.ZERO, 28.0 * delta)

	var cam := get_viewport().get_camera_3d()
	if cam != null and _hp_bar_root != null:
		_hp_bar_root.global_basis = cam.global_basis

	if _body_root != null:
		_body_root.rotation.z = sin(_bob_t) * 0.09

	var target := _find_best_target()
	if target == null:
		return
	var to_t := target.global_position - global_position
	to_t.y = 0.0
	var dist := to_t.length()
	var dir := to_t.normalized() if dist > 0.05 else Vector3.FORWARD
	rotation.y = atan2(-dir.x, -dir.z)

	# Spitter stops at range & hurls green acid blobs
	if kind == "spitter" and dist <= 12.0 and dist >= 4.0 and _spit_cd <= 0.0:
		_spit_cd = 2.6
		var p_sc := load("res://scenes/Projectile.tscn") as PackedScene
		if p_sc != null:
			var blob := p_sc.instantiate() as Projectile
			get_tree().current_scene.add_child(blob)
			blob.setup(global_position + Vector3(0.0, 0.9, 0.0) + dir * 0.8, dir, 15.0, 0.75, -1, Color("#4ade80"), "acid")

	var stop_dist := 1.65 if kind == "brute" else 1.35
	if dist > stop_dist:
		var nav_dir := _compute_nav_dir(dir, delta)
		velocity = nav_dir * move_speed + _knock_vel
		move_and_slide()
		global_position.y = 0.0
		rotation.y = atan2(-nav_dir.x, -nav_dir.z)
		_update_stuck_and_bash(delta, nav_dir)
	else:
		_stuck_accum = 0.0
		velocity = _knock_vel
		move_and_slide()
		if _atk_cd <= 0.0:
			_atk_cd = 1.05 if kind != "runner" else 0.75
			if target is CompanionTank:
				# Scale zombie attack damage up to match 140-520 HP companion scale
				(target as CompanionTank).take_damage(attack_damage * 18.0, -1)
			elif target.has_method("take_damage"):
				target.take_damage(attack_damage, -1)
			elif target.has_method("apply_damage"):
				target.apply_damage(attack_damage, -1)


func _compute_nav_dir(goal_dir: Vector3, delta: float) -> Vector3:
	if _unstuck_timer > 0.0:
		_unstuck_timer -= delta
		return _unstuck_dir

	_steer_lock_timer = maxf(0.0, _steer_lock_timer - delta)
	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.6, 0.0)
	var exclude: Array[RID] = [get_rid()]
	var probe_len := 2.8 if kind == "brute" else 2.25

	# Fast path: clear straight line toward target!
	var q_fwd := PhysicsRayQueryParameters3D.create(origin, origin + goal_dir * probe_len, 1 | 8, exclude)
	if space.intersect_ray(q_fwd).is_empty():
		_steer_bias = move_toward(_steer_bias, 0.0, delta * 3.0)
		return goal_dir

	# 9-ray whisker fan picks the clearest flank corridor toward the target
	var angles: Array[float] = [20.0, -20.0, 42.0, -42.0, 68.0, -68.0, 95.0, -95.0, 128.0, -128.0]
	var best_dir := goal_dir
	var best_score := -999.0
	for deg in angles:
		var cand := goal_dir.rotated(Vector3.UP, deg_to_rad(deg)).normalized()
		var qc := PhysicsRayQueryParameters3D.create(origin, origin + cand * probe_len, 1 | 8, exclude)
		var hit := space.intersect_ray(qc)
		var clearance := 1.0
		if not hit.is_empty():
			var hp: Vector3 = hit.position
			clearance = clampf(origin.distance_to(hp) / probe_len, 0.0, 1.0) * 0.55
		# Alignment with goal + mild commitment bias so zombies don't ping-pong at corners
		var align := cand.dot(goal_dir)
		var bias_bonus := 0.22 if (_steer_lock_timer > 0.0 and signf(deg) == signf(_steer_bias)) else 0.0
		var score := clearance * 2.1 + align * 0.95 + bias_bonus
		if score > best_score:
			best_score = score
			best_dir = cand
			if _steer_lock_timer <= 0.0:
				_steer_bias = deg

	if _steer_lock_timer <= 0.0:
		_steer_lock_timer = 0.55
	return best_dir


func _update_stuck_and_bash(delta: float, move_dir: Vector3) -> void:
	if _last_check_pos == Vector3.ZERO:
		_last_check_pos = global_position
		return
	var moved := global_position.distance_to(_last_check_pos)
	if moved < move_speed * delta * 0.28:
		_stuck_accum += delta
	else:
		_stuck_accum = maxf(0.0, _stuck_accum - delta * 2.0)
	_last_check_pos = global_position

	if _stuck_accum >= 0.48:
		_stuck_accum = 0.0
		# If a destructible wall/sandbag is right in front, bash through it!
		var space := get_world_3d().direct_space_state
		var origin := global_position + Vector3(0.0, 0.55, 0.0)
		var exclude: Array[RID] = [get_rid()]
		var q_bash := PhysicsRayQueryParameters3D.create(origin, origin + move_dir * 1.65, 8, exclude)
		var hit := space.intersect_ray(q_bash)
		if not hit.is_empty():
			var col_node: Node = hit.collider as Node
			var target: Node = col_node if (col_node != null and col_node.has_method("apply_damage")) else (col_node.get_parent() if col_node != null else null)
			if target != null and target.has_method("apply_damage"):
				target.apply_damage(attack_damage * 1.25, -1)
				return
		# Otherwise commit to a wide perpendicular flank to get around solid bunkers/walls
		var side_sign := 1.0 if randf() < 0.5 else -1.0
		_unstuck_dir = move_dir.rotated(Vector3.UP, side_sign * deg_to_rad(88.0)).normalized()
		_unstuck_timer = 0.65


func _find_best_target() -> Node3D:
	var best: Node3D = null
	var best_d := 999.0
	for n in get_tree().get_nodes_in_group("tanks"):
		if n is TankController and (n as TankController).is_alive():
			var d := global_position.distance_to((n as Node3D).global_position)
			if d < best_d:
				best_d = d
				best = n as Node3D
	for n in get_tree().get_nodes_in_group("companions"):
		if n is CompanionTank and (n as CompanionTank).is_alive():
			var d := global_position.distance_to((n as Node3D).global_position)
			if d < best_d * 0.92:
				best_d = d
				best = n as Node3D
	for n in get_tree().get_nodes_in_group("turrets"):
		if n is Node3D and is_instance_valid(n):
			var d := global_position.distance_to((n as Node3D).global_position)
			if d < best_d * 0.85: # Slightly prioritizes close blocking turrets
				best_d = d
				best = n as Node3D
	return best
