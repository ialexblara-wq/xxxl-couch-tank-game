class_name TankController
extends CharacterBody3D
## Reusable modular tank controller for TankBase.tscn (Phase 2).
## Auto-normalizes every tank GLB to ~1.45m wide to fit the 1m prop grid cleanly.
## Drives Chassis, Turret yaw, Barrel recoil, underglow ring, diegetic HP bar,
## 5 Special Ammo types, all 10 tank Supers/Ultras, knockback, slow, and EMP stun.

signal tank_killed(victim_id: int, killer_id: int)

const PROJECTILE_SCENE := preload("res://scenes/Projectile.tscn")
const TARGET_TANK_WIDTH := 1.45
const RECOIL_DISTANCE := 0.24
const RESPAWN_TIME := 3.0
const SPAWN_SHIELD_TIME := 2.0

const AMMO_NAME_TO_KIND := {
	# 10 Unique Signature Special Ammo Types
	"Golden Ricochet": "golden_ricochet",
	"Dragon's Breath": "dragons_breath",
	"Bunker Buster":   "bunker_buster",
	"Shadow Kunai":    "shadow_kunai",
	"Pulse Beams":     "pulse_beam",
	"Skim Discs":      "skim_disc",
	"Flak Airburst":   "flak_airburst",
	"Isotope Shells":  "isotope_shell",
	"Acid Globs":      "acid_glob",
	"Micro-Rockets":   "micro_rocket",
	"Sabot APFSDS":    "sabot_ap",
	"Twin Flak":       "twin_flak",
	# Legacy aliases
	"AP-Slugs": "ap",
	"Shrapnel": "shrapnel",
	"Flak": "shrapnel",
	"Thermite": "thermite",
	"Breacher": "breacher",
	"Ricochet": "ricochet",
}

var player_id := 1
var tank_id := "cowboy"
var player_color := Color("#ff4d4d")
var is_local_pc := false
var is_ai_bot := false
var _ai_strafe_dir := 1.0
var _ai_path: PackedVector3Array = PackedVector3Array()
var _ai_path_timer := 0.0
var _ai_path_idx := 0
var _water_fx_timer := 0.0
var _water_sfx_timer := 0.0
var _in_water := false
var _ai_strafe_timer := 1.6
var _ai_super_think := 2.0
var _ai_last_pos := Vector3.ZERO
var _ai_stuck_timer := 0.0
var _ai_unstuck_left := 0.0
var _ai_unstuck_dir := Vector3.BACK

var max_hp := 10.0
var hp := 10.0
var move_speed := 7.6
var turn_speed := 4.2
var fire_cd_max := 0.42
var proj_speed := 26.0
var proj_dmg := 1.0

var _fire_cd := 0.0
var _recoil := 0.0
var _aim_dir := Vector3.FORWARD
var _alive := true
var _respawn_timer := 0.0
var _spawn_pos := Vector3.ZERO
var _spawn_yaw := 0.0

# Phase 2 status effects
var _knock_vel := Vector3.ZERO
var _stun_timer := 0.0
var _slow_factor := 1.0
var _slow_timer := 0.0
var _shield_timer := 0.0
var _boost_mult := 1.0
var _boost_timer := 0.0
var _prev_super_ready := true
var _ram_timer := 0.0
var _ram_dir := Vector3.FORWARD
var _ram_plow: Node3D = null
var _aps_timer := 0.0
var _aps_dome: MeshInstance3D = null
var _radar_dish_node: Node3D = null
var _muzzle_l: Node3D = null
var _muzzle_r: Node3D = null
var _alt_barrel := false
var _pc_ammo_mode := "standard"
var _pc_ammo_idx := 0

var _model_root: Node3D
var _contact_shadow: MeshInstance3D
var _tread_dust: GPUParticles3D
var _turret_node: Node3D
var _barrel_node: Node3D
var _muzzle_node: Node3D
var _barrel_rest_pos := Vector3.ZERO
var _underglow_mesh: MeshInstance3D
var _hp_bar_root: Node3D
var _hp_pips: Array[MeshInstance3D] = []
var _aim_line_mesh: MeshInstance3D
var _aim_ring_mesh: MeshInstance3D
var _shop_ghost_mesh: MeshInstance3D
var _shop_preview_item := ""
var _is_ability_aiming := false


func is_alive() -> bool:
	return _alive


func setup(p_id: int, p_tank_id: String, p_color: Color, spawn_transform: Transform3D, local_pc: bool = false, ai_bot: bool = false) -> void:
	player_id = p_id
	tank_id = p_tank_id
	player_color = p_color
	is_local_pc = local_pc
	is_ai_bot = ai_bot
	_ai_strafe_dir = 1.0 if (p_id % 2 == 0) else -1.0
	global_transform = spawn_transform
	_spawn_pos = spawn_transform.origin
	_spawn_yaw = spawn_transform.basis.get_euler().y

	var info := GameManager.get_tank_info(tank_id)
	max_hp = float(info.max_hp)
	hp = max_hp
	move_speed = float(info.speed)
	turn_speed = float(info.turn_speed)
	fire_cd_max = float(info.fire_cd)
	proj_speed = float(info.proj_speed)
	proj_dmg = float(info.proj_dmg)

	_mount_and_normalize_tank_glb(info.glb)
	_apply_underglow_color()
	_build_diegetic_hp_bar()


func _ready() -> void:
	add_to_group("tanks")
	collision_layer = 2
	collision_mask = 1 | 2 | 8
	_underglow_mesh = get_node_or_null("UnderglowRing")
	_hp_bar_root = get_node_or_null("HpBarAnchor")
	_build_contact_shadow_and_dust()
	_build_ability_reticles()


func _build_contact_shadow_and_dust() -> void:
	# Tight contact AO shadow directly underneath treads (never an oversized dark oval!)
	var cs_tex := ExplosionFactory.get_contact_shadow_texture()
	if cs_tex != null:
		_contact_shadow = MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(1.55, 1.82)
		_contact_shadow.mesh = pm
		_contact_shadow.position = Vector3(0.0, 0.022, 0.0)
		_contact_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var cmat := StandardMaterial3D.new()
		cmat.albedo_texture = cs_tex
		cmat.albedo_color = Color(1.0, 1.0, 1.0, 0.22 if GraphicsSettings.current_tier == GraphicsSettings.Tier.PC_KILLER else 0.44)
		cmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		cmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_contact_shadow.material_override = cmat
		add_child(_contact_shadow)
		GraphicsSettings.tier_changed.connect(_on_lighting_tier_changed)

	# Realistic tread dust plume kicking up behind moving tanks
	_tread_dust = GPUParticles3D.new()
	_tread_dust.position = Vector3(0.0, 0.22, 0.95)
	_tread_dust.amount = 14
	_tread_dust.lifetime = 0.72
	_tread_dust.emitting = false
	var pm2 := ParticleProcessMaterial.new()
	pm2.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm2.emission_box_extents = Vector3(0.65, 0.1, 0.25)
	pm2.direction = Vector3(0, 0.45, 1)
	pm2.spread = 32.0
	pm2.initial_velocity_min = 0.8
	pm2.initial_velocity_max = 1.9
	pm2.gravity = Vector3(0, 0.55, 0)
	pm2.scale_min = 0.45
	pm2.scale_max = 1.15
	var dusty_map: bool = (GameManager.map_id == GameManager.MapId.FOREST_SAWMILL or GameManager.map_id == GameManager.MapId.RAIL_YARD or GameManager.map_id == GameManager.MapId.OUTPOST_BASTION or GameManager.map_id == GameManager.MapId.BAYOU_SWAMP)
	if GameManager.map_id == GameManager.MapId.ALPINE_SNOW:
		pm2.color = Color(0.88, 0.94, 1.0, 0.42)
	elif GameManager.map_id == GameManager.MapId.BAYOU_SWAMP:
		pm2.color = Color(0.32, 0.34, 0.22, 0.40)
	else:
		pm2.color = Color(0.56, 0.46, 0.36, 0.36) if dusty_map else Color(0.46, 0.46, 0.44, 0.28)
	_tread_dust.process_material = pm2
	var qm := QuadMesh.new()
	qm.size = Vector2(0.85, 0.85)
	var dmat := StandardMaterial3D.new()
	dmat.albedo_texture = ExplosionFactory.get_smoke_texture()
	dmat.vertex_color_use_as_albedo = true
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dmat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	dmat.billboard_keep_scale = true
	dmat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	qm.material = dmat
	_tread_dust.draw_pass_1 = qm
	add_child(_tread_dust)


func _on_lighting_tier_changed(tier: int) -> void:
	if _contact_shadow != null and is_instance_valid(_contact_shadow) and _contact_shadow.material_override is StandardMaterial3D:
		var sm := _contact_shadow.material_override as StandardMaterial3D
		sm.albedo_color = Color(1.0, 1.0, 1.0, 0.22 if tier == GraphicsSettings.Tier.PC_KILLER else 0.44)


func _build_ability_reticles() -> void:
	# Directional line indicator for line/dash/stream abilities
	_aim_line_mesh = MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.55, 0.05, 8.0)
	_aim_line_mesh.mesh = bm
	var lmat := StandardMaterial3D.new()
	lmat.albedo_color = Color(0.98, 0.80, 0.08, 0.55)
	lmat.emission_enabled = true
	lmat.emission = Color("#facc15")
	lmat.emission_energy_multiplier = 2.8
	lmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	lmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_aim_line_mesh.material_override = lmat
	_aim_line_mesh.visible = false
	_aim_line_mesh.top_level = true
	add_child(_aim_line_mesh)

	# Ground landing reticle for lobbed / AoE abilities
	_aim_ring_mesh = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 2.2
	tm.outer_radius = 2.55
	tm.rings = 32
	tm.ring_segments = 8
	_aim_ring_mesh.mesh = tm
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(0.98, 0.80, 0.08, 0.72)
	rmat.emission_enabled = true
	rmat.emission = Color("#facc15")
	rmat.emission_energy_multiplier = 3.0
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_aim_ring_mesh.material_override = rmat
	_aim_ring_mesh.visible = false
	_aim_ring_mesh.top_level = true
	add_child(_aim_ring_mesh)

	# Glowing green placement preview footprint for Zombies Phone Shop
	_shop_ghost_mesh = MeshInstance3D.new()
	var gbm := BoxMesh.new()
	gbm.size = Vector3(1.8, 0.35, 1.1)
	_shop_ghost_mesh.mesh = gbm
	var gmat := StandardMaterial3D.new()
	gmat.albedo_color = Color(0.14, 0.92, 0.38, 0.48)
	gmat.emission_enabled = true
	gmat.emission = Color("#22c55e")
	gmat.emission_energy_multiplier = 2.4
	gmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_shop_ghost_mesh.material_override = gmat
	_shop_ghost_mesh.visible = false
	_shop_ghost_mesh.top_level = true
	add_child(_shop_ghost_mesh)


func set_shop_preview(item_id: String) -> void:
	_shop_preview_item = item_id
	if _shop_ghost_mesh == null:
		return
	_shop_ghost_mesh.visible = (item_id != "" and _alive)
	if item_id == "sandbag":
		_shop_ghost_mesh.scale = Vector3(1.1, 1.0, 0.65)
	else:
		_shop_ghost_mesh.scale = Vector3(0.75, 1.0, 1.25)


func get_shop_placement_pos() -> Vector3:
	return global_position + _aim_dir * 2.8


func _uses_ground_reticle(kind: String) -> bool:
	if kind == "super":
		return tank_id == "artillery"
	return tank_id in ["artillery", "atomic", "toxic", "pyro", "spectre", "slugger"] and not (tank_id == "artillery")


func _update_ability_reticle(show: bool, kind: String, dir: Vector3, mag: float) -> void:
	_is_ability_aiming = show
	if not show or not _alive:
		if _aim_line_mesh != null:
			_aim_line_mesh.visible = false
		if _aim_ring_mesh != null:
			_aim_ring_mesh.visible = false
		return
	# Player-colored live preview (Ultra blends vivid purple accent for instant projector readability)
	var col: Color
	if kind == "ultra":
		col = player_color.lerp(Color("#a855f7"), 0.55)
	else:
		col = player_color
	var flat := Vector3(dir.x, 0.0, dir.z).normalized()
	if flat.length_squared() < 0.01:
		flat = _aim_dir
	if _uses_ground_reticle(kind):
		_aim_line_mesh.visible = false
		_aim_ring_mesh.visible = true
		var rmat := _aim_ring_mesh.material_override as StandardMaterial3D
		rmat.albedo_color = Color(col.r, col.g, col.b, 0.78)
		rmat.emission = col
		var max_rng: float = 11.5 if tank_id != "slugger" else 4.5
		var dist := clampf(mag, 0.30, 1.0) * max_rng
		var land := global_position + flat * dist
		var hw := 40.0
		var hd := 30.0
		var ar := get_tree().current_scene.find_child("Arena_IndustrialDepot", true, false)
		if ar == null:
			for ch in get_tree().current_scene.get_children():
				if ch is ArenaBuilder:
					ar = ch
					break
		if ar is ArenaBuilder:
			hw = (ar as ArenaBuilder).arena_half_w
			hd = (ar as ArenaBuilder).arena_half_d
		land.x = clampf(land.x, -hw + 1.5, hw - 1.5)
		land.z = clampf(land.z, -hd + 1.5, hd - 1.5)
		_aim_ring_mesh.global_position = Vector3(land.x, 0.12, land.z)
	else:
		_aim_ring_mesh.visible = false
		_aim_line_mesh.visible = true
		var lmat := _aim_line_mesh.material_override as StandardMaterial3D
		lmat.albedo_color = Color(col.r, col.g, col.b, 0.62)
		lmat.emission = col
		var beam_len := clampf(mag, 0.45, 1.0) * 10.5
		_aim_line_mesh.scale = Vector3(1.0, 1.0, beam_len / 8.0)
		var mid := global_position + flat * (beam_len * 0.5 + 0.5) + Vector3(0.0, 0.12, 0.0)
		_aim_line_mesh.look_at_from_position(mid, global_position + flat * (beam_len + 1.0) + Vector3(0.0, 0.12, 0.0), Vector3.UP)


func find_smart_aim_dir(max_range: float = 22.0) -> Vector3:
	var best_dir := _aim_dir
	var best_d := max_range
	if GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
		for zn in get_tree().get_nodes_in_group("zombies"):
			if zn is ZombieUnit and (zn as ZombieUnit).is_alive():
				var zd := (zn as Node3D).global_position - global_position
				zd.y = 0.0
				var zdist := zd.length()
				if zdist < best_d and zdist > 0.2:
					best_d = zdist
					best_dir = zd.normalized()
		if best_d < max_range:
			return best_dir
	for n in get_tree().get_nodes_in_group("tanks"):
		if n is TankController and (n as TankController).player_id != player_id and (n as TankController).is_alive():
			var d := (n as TankController).global_position - global_position
			d.y = 0.0
			var dist := d.length()
			if dist < best_d and dist > 0.2:
				best_d = dist
				best_dir = d.normalized()
	return best_dir


func _compute_ai_input(delta: float) -> Dictionary:
	_ai_strafe_timer -= delta
	if _ai_strafe_timer <= 0.0:
		_ai_strafe_timer = randf_range(1.4, 2.8)
		_ai_strafe_dir = -_ai_strafe_dir
	_ai_super_think = maxf(0.0, _ai_super_think - delta)

	# Stuck detector: if commanded movement moves <0.5m over 1.5s, reverse & turn away for 1.0s
	if _ai_unstuck_left > 0.0:
		_ai_unstuck_left -= delta
		return {
			"move": Vector2(_ai_unstuck_dir.x, _ai_unstuck_dir.z),
			"aim": Vector2(_aim_dir.x, _aim_dir.z),
			"fire": false,
			"ability": false,
			"ab_kind": "super",
		}

	var target: Node3D = null
	var target_vel := Vector3.ZERO
	var best_d := 999.0
	if GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
		for zn in get_tree().get_nodes_in_group("zombies"):
			if zn is ZombieUnit and (zn as ZombieUnit).is_alive():
				var d := global_position.distance_to((zn as Node3D).global_position)
				if d < best_d:
					best_d = d
					target = zn as Node3D
					if zn is CharacterBody3D:
						target_vel = (zn as CharacterBody3D).velocity
	else:
		for tn in get_tree().get_nodes_in_group("tanks"):
			if tn is TankController and (tn as TankController).player_id != player_id and (tn as TankController).is_alive():
				if GameManager.is_friendly(player_id, (tn as TankController).player_id):
					continue
				var d := global_position.distance_to((tn as Node3D).global_position)
				if d < best_d:
					best_d = d
					target = tn as Node3D
					target_vel = (tn as TankController).velocity

	var my_team: int = int(GameManager.players[player_id].get("team_id", 0)) if GameManager.players.has(player_id) else 0
	var is_conquest := (GameManager.match_mode == GameManager.MatchMode.CONQUEST)
	var is_attacker := is_conquest and (my_team == GameManager.conquest_attack_team)
	var is_defender := is_conquest and (my_team == GameManager.conquest_defend_team)
	var ring_pos := GameManager.conquest_ring_pos
	var dist_to_ring := Vector2(global_position.x - ring_pos.x, global_position.z - ring_pos.z).length()

	var move_v := Vector2.ZERO
	var aim_v := Vector2(_aim_dir.x, _aim_dir.z)
	var fire := false
	var use_ability := false
	var ab_kind := "super"
	var want_dir := Vector3.ZERO

	# Objective steering priority (Conquest Attackers rush ring; Defenders patrol/contest ring!)
	var diff_i: int = GameManager.bot_difficulty
	var spread_rad := 0.28 if diff_i == 0 else (0.12 if diff_i == 1 else (0.06 if diff_i == 2 else 0.02))
	var lead_mult := 0.25 if diff_i == 0 else (0.65 if diff_i == 1 else (0.90 if diff_i == 2 else 1.0))
	var fire_prob := 0.45 if diff_i == 0 else (0.78 if diff_i == 1 else (0.95 if diff_i == 2 else 1.0))
	var ab_cd := 4.8 if diff_i == 0 else (2.8 if diff_i == 1 else (1.7 if diff_i == 2 else 1.05))
	var goal_pos := Vector3.ZERO
	var has_goal := false

	if is_attacker and dist_to_ring > GameManager.conquest_ring_radius * 0.72:
		goal_pos = ring_pos
		has_goal = true
	elif is_defender:
		var ring_threat := (GameManager.conquest_ring_status == "CAPTURING" or GameManager.conquest_ring_status == "CONTESTED" or GameManager.conquest_ring_progress > 2.0)
		if ring_threat and dist_to_ring > GameManager.conquest_ring_radius * 0.6:
			goal_pos = ring_pos
			has_goal = true
		elif dist_to_ring > 11.5:
			goal_pos = ring_pos
			has_goal = true
		else:
			var rad_v := global_position - ring_pos
			rad_v.y = 0.0
			if rad_v.length_squared() > 0.1:
				want_dir = rad_v.normalized().cross(Vector3.UP) * _ai_strafe_dir

	if target != null:
		# Difficulty-scaled velocity leading & spread!
		var tpos := target.global_position
		var dist_now := global_position.distance_to(tpos)
		var lead_t := clampf(dist_now / maxf(12.0, proj_speed), 0.0, 0.58)
		var predicted := tpos + Vector3(target_vel.x, 0.0, target_vel.z) * lead_t * lead_mult
		var to_t := predicted - global_position
		to_t.y = 0.0
		var dir := to_t.normalized() if to_t.length_squared() > 0.01 else Vector3.FORWARD
		var spread_dir := dir.rotated(Vector3.UP, randf_range(-spread_rad, spread_rad))
		aim_v = Vector2(spread_dir.x, spread_dir.z)

		# Combat IQ: LOS raycast + don't shoot through friendly teammates + difficulty trigger discipline
		if dist_now <= 25.0 and _ai_has_clean_shot(dir, dist_now) and randf() <= fire_prob:
			fire = true

		# Movement if not overriding with Conquest objective sprint
		if not has_goal and want_dir.length_squared() < 0.04:
			var side := dir.cross(Vector3.UP).normalized() * _ai_strafe_dir
			var low_hp := (hp / maxf(1.0, max_hp)) <= 0.36 and GameManager.match_mode != GameManager.MatchMode.ZOMBIES and diff_i >= 1
			var ideal_min := 5.5 if GameManager.match_mode == GameManager.MatchMode.ZOMBIES else 7.2
			var ideal_max := 10.5 if GameManager.match_mode == GameManager.MatchMode.ZOMBIES else 14.5
			if low_hp and dist_now < 14.0:
				goal_pos = global_position + (-dir * 6.5 + side * 4.5)
				has_goal = true
			elif dist_now < ideal_min:
				want_dir = (-dir * 0.80 + side * 0.60).normalized()
			elif dist_now > ideal_max or not fire:
				# Use real A* pathfinding to flank around sheds/walls/bunkers toward target!
				goal_pos = tpos
				has_goal = true
			else:
				want_dir = side * (0.55 if diff_i == 0 else (0.78 if diff_i == 1 else 0.96))

		if _ai_super_think <= 0.0 and dist_now <= 14.5 and fire and GameManager.players.has(player_id):
			var s: Dictionary = GameManager.players[player_id]
			if bool(s.ultra_ready) and tank_id != "burster":
				use_ability = true
				ab_kind = "ultra"
				_ai_super_think = ab_cd
			elif float(s.super_cd) <= 0.05:
				use_ability = true
				ab_kind = "super"
				_ai_super_think = ab_cd * 0.85
	elif GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
		var buddy: Node3D = null
		var bd := 999.0
		for tn in get_tree().get_nodes_in_group("tanks"):
			if tn is TankController and (tn as TankController).player_id != player_id and not (tn as TankController).is_ai_bot and (tn as TankController).is_alive():
				var d := global_position.distance_to((tn as Node3D).global_position)
				if d < bd:
					bd = d
					buddy = tn as Node3D
		if buddy != null and bd > 4.8:
			goal_pos = buddy.global_position
			has_goal = true

	# Real A* grid pathfinding around walls, buildings, sheds & bunkers!
	_ai_path_timer -= delta
	if has_goal:
		var ab_nav := get_tree().current_scene.get_node_or_null("ArenaBuilder") as ArenaBuilder if get_tree().current_scene != null else null
		if ab_nav != null and (_ai_path_timer <= 0.0 or _ai_path.is_empty()):
			_ai_path_timer = 0.42
			_ai_path = ab_nav.find_path(global_position, goal_pos)
			_ai_path_idx = 0
		if _ai_path.size() > 0:
			while _ai_path_idx < _ai_path.size() - 1:
				var wp := _ai_path[_ai_path_idx]
				if Vector2(wp.x - global_position.x, wp.z - global_position.z).length() < 2.1:
					_ai_path_idx += 1
				else:
					break
			var next_wp := _ai_path[mini(_ai_path_idx, _ai_path.size() - 1)]
			var to_wp := next_wp - global_position
			to_wp.y = 0.0
			if to_wp.length_squared() > 0.04:
				want_dir = to_wp.normalized()
		else:
			var to_g := goal_pos - global_position
			to_g.y = 0.0
			if to_g.length_squared() > 0.04:
				want_dir = to_g.normalized()

	if want_dir.length_squared() > 0.04:
		var steer := _ai_steer_obstacles(want_dir.normalized())
		move_v = Vector2(steer.x, steer.z)
		if target == null:
			aim_v = move_v
		# Faster, sharper 2-stage unstuck recovery so bots NEVER get trapped on corners or props!
		_ai_stuck_timer += delta
		if _ai_stuck_timer >= 0.95:
			var moved := Vector2(global_position.x - _ai_last_pos.x, global_position.z - _ai_last_pos.z).length()
			_ai_last_pos = global_position
			_ai_stuck_timer = 0.0
			if moved < 0.55:
				_ai_strafe_dir = -_ai_strafe_dir
				_ai_unstuck_left = 1.15
				_ai_unstuck_dir = (-steer).rotated(Vector3.UP, deg_to_rad(72.0 * _ai_strafe_dir)).normalized()
				_ai_path.clear()
				_ai_path_timer = 0.0
	else:
		_ai_last_pos = global_position
		_ai_stuck_timer = 0.0

	return {
		"move": move_v,
		"aim": aim_v,
		"fire": fire,
		"ability": use_ability,
		"ab_kind": ab_kind,
	}


func _ai_has_clean_shot(dir: Vector3, dist: float) -> bool:
	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.65, 0.0)
	var exclude: Array[RID] = [get_rid()]
	# 1. Check solid cover/walls blocking LOS (layer 1 = solid indestructible)
	var q_wall := PhysicsRayQueryParameters3D.create(origin, origin + dir * maxf(0.8, dist - 0.9), 1, exclude)
	if not space.intersect_ray(q_wall).is_empty():
		return false
	# 2. Do not fire if a friendly teammate is directly in the barrel line!
	for tn in get_tree().get_nodes_in_group("tanks"):
		if tn is TankController and (tn as TankController).player_id != player_id and (tn as TankController).is_alive():
			if GameManager.is_friendly(player_id, (tn as TankController).player_id):
				var rel := (tn as Node3D).global_position - global_position
				rel.y = 0.0
				var proj := rel.dot(dir)
				if proj > 0.4 and proj < dist and (rel - dir * proj).length() < 1.25:
					return false
	return true


func _ai_steer_obstacles(desired_dir: Vector3) -> Vector3:
	if desired_dir.length_squared() < 0.01:
		return Vector3.ZERO
	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.55, 0.0)
	var exclude: Array[RID] = [get_rid()]
	# Multi-raycast whisker avoidance (0, +-28, +-58, +-92 deg, 3.2m feelers)
	var q_fwd := PhysicsRayQueryParameters3D.create(origin, origin + desired_dir * 3.2, 1 | 8, exclude)
	if space.intersect_ray(q_fwd).is_empty():
		return desired_dir
	var best_dir := desired_dir
	var best_score := -1.0
	for deg in [28.0, -28.0, 58.0, -58.0, 92.0, -92.0]:
		var cand := desired_dir.rotated(Vector3.UP, deg_to_rad(deg)).normalized()
		var qc := PhysicsRayQueryParameters3D.create(origin, origin + cand * 3.2, 1 | 8, exclude)
		var hit := space.intersect_ray(qc)
		var clearance := 3.2 if hit.is_empty() else origin.distance_to(hit.position)
		var score := clearance + cand.dot(desired_dir) * 0.65
		if score > best_score:
			best_score = score
			best_dir = cand
	return best_dir


func _compute_local_aabb(node: Node, xform: Transform3D) -> AABB:
	var res := AABB()
	var first := true
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var a: AABB = xform * (node as MeshInstance3D).mesh.get_aabb()
		res = a
		first = false
	for ch in node.get_children():
		var cx := xform
		if ch is Node3D:
			cx = xform * (ch as Node3D).transform
		var ca := _compute_local_aabb(ch, cx)
		if ca.size.length_squared() > 0.0:
			res = ca if first else res.merge(ca)
			first = false
	return res


func _mount_and_normalize_tank_glb(glb_path: String) -> void:
	var holder := get_node_or_null("ModelHolder")
	if holder == null:
		return
	for ch in holder.get_children():
		ch.queue_free()
	if not ResourceLoader.exists(glb_path):
		push_warning("Missing tank GLB: %s" % glb_path)
		return
	var sc := load(glb_path) as PackedScene
	if sc == null:
		return
	_model_root = sc.instantiate() as Node3D
	# Normalize every tank uniformly to ~1.45m wide to match the 1m modular prop grid!
	var raw_bb := _compute_local_aabb(_model_root, Transform3D.IDENTITY)
	var scale_f := TARGET_TANK_WIDTH / maxf(0.1, raw_bb.size.x)
	_model_root.scale = Vector3.ONE * scale_f
	ExplosionFactory.apply_85_15_realism_pbr(_model_root)
	holder.add_child(_model_root)

	_turret_node = _model_root.find_child("Turret", true, false) as Node3D
	_barrel_node = _model_root.find_child("Barrel", true, false) as Node3D
	_muzzle_node = _model_root.find_child("Muzzle", true, false) as Node3D
	_muzzle_l = _model_root.find_child("Muzzle_L", true, false) as Node3D
	_muzzle_r = _model_root.find_child("Muzzle_R", true, false) as Node3D
	_radar_dish_node = _model_root.find_child("RadarDish", true, false) as Node3D
	if _barrel_node != null:
		_barrel_rest_pos = _barrel_node.position

	# Fit overhead diegetic HP bar nicely above scaled turret/hat/vat/pod height
	if _hp_bar_root != null:
		_hp_bar_root.position.y = clampf(raw_bb.size.y * scale_f + 0.55, 1.85, 2.55)


func _apply_underglow_color() -> void:
	if _underglow_mesh == null:
		return
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(player_color.r, player_color.g, player_color.b, 0.85)
	mat.emission_enabled = true
	mat.emission = player_color
	mat.emission_energy_multiplier = 2.6
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_underglow_mesh.material_override = mat


func _build_diegetic_hp_bar() -> void:
	if _hp_bar_root == null:
		return
	for ch in _hp_bar_root.get_children():
		ch.queue_free()
	_hp_pips.clear()

	var count := int(max_hp)
	var gap := 0.04
	var total_w := 1.98
	var pip_w := (total_w - float(maxi(0, count - 1)) * gap) / float(maxi(1, count))

	var bg := MeshInstance3D.new()
	var bg_mesh := BoxMesh.new()
	bg_mesh.size = Vector3(total_w + 0.14, 0.20, 0.04)
	bg.mesh = bg_mesh
	var bg_mat := StandardMaterial3D.new()
	bg_mat.albedo_color = Color(0.05, 0.06, 0.08, 0.92)
	bg_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bg.material_override = bg_mat
	_hp_bar_root.add_child(bg)

	for i in range(count):
		var pip := MeshInstance3D.new()
		var pm := BoxMesh.new()
		pm.size = Vector3(pip_w, 0.12, 0.06)
		pip.mesh = pm
		pip.position = Vector3(-total_w * 0.5 + pip_w * 0.5 + i * (pip_w + gap), 0.0, 0.02)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = player_color
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		pip.material_override = mat
		_hp_bar_root.add_child(pip)
		_hp_pips.append(pip)
	_refresh_hp_pips()


func _refresh_hp_pips() -> void:
	for i in range(_hp_pips.size()):
		var mat := _hp_pips[i].material_override as StandardMaterial3D
		if mat != null:
			mat.albedo_color = player_color if i < int(ceilf(hp)) else Color(0.20, 0.22, 0.26)


func kick_recoil(amount: float = 1.0) -> void:
	_recoil = minf(1.5, maxf(_recoil, amount))


const MAX_KNOCKBACK_SPEED := 5.5
const TANK_KNOCKBACK_MULT := 0.22

func apply_knockback(impulse: Vector3) -> void:
	var flat := Vector3(impulse.x, 0.0, impulse.z) * TANK_KNOCKBACK_MULT
	_knock_vel = (_knock_vel + flat).limit_length(MAX_KNOCKBACK_SPEED)


func apply_slow(factor: float, duration: float) -> void:
	_slow_factor = minf(_slow_factor, factor)
	_slow_timer = maxf(_slow_timer, duration)


func apply_speed_boost(mult: float, duration: float) -> void:
	_boost_mult = maxf(_boost_mult, mult)
	_boost_timer = maxf(_boost_timer, duration)


func apply_stun(duration: float) -> void:
	_stun_timer = maxf(_stun_timer, duration)
	_knock_vel = Vector3.ZERO
	velocity = Vector3.ZERO


func heal(amount: float) -> void:
	hp = minf(max_hp, hp + amount)
	_refresh_hp_pips()
	if GameManager.players.has(player_id):
		GameManager.players[player_id].hp = int(ceilf(hp))


var _ram_hit_ids: Dictionary = {}
var _ram_crushed_wall_ids: Dictionary = {}
var _ram_pinned: Array[TankController] = []

func trigger_ram_boost(dir: Vector3, duration: float = 0.72) -> void:
	_ram_dir = Vector3(dir.x, 0.0, dir.z).normalized()
	if _ram_dir.length_squared() < 0.01:
		_ram_dir = Vector3.FORWARD
	_ram_timer = duration
	_ram_hit_ids.clear()
	_ram_crushed_wall_ids.clear()
	_ram_pinned.clear()
	rotation.y = atan2(-_ram_dir.x, -_ram_dir.z)
	_clear_ram_plow()
	if ResourceLoader.exists("res://assets/projectiles/ram_shock_plow.glb"):
		var sc := load("res://assets/projectiles/ram_shock_plow.glb") as PackedScene
		if sc != null:
			_ram_plow = sc.instantiate() as Node3D
			_ram_plow.position = Vector3(0.0, 0.12, -1.05)
			_ram_plow.scale = Vector3.ONE * 0.92
			add_child(_ram_plow)
	AudioManager.play("earthshaker_slam", -1.5, 1.35)
	ExplosionFactory.explode(global_position + _ram_dir * 1.1, 1.4, 0.0, 0.0, player_id, Color("#facc15"), 0.0, 0.4, false)


func aps_active() -> bool:
	return _aps_timer > 0.0


func activate_aps_shield(duration: float = 3.4) -> void:
	_aps_timer = maxf(_aps_timer, duration)
	if _aps_dome == null:
		_aps_dome = MeshInstance3D.new()
		var sm := SphereMesh.new()
		sm.radius = 2.65
		sm.height = 2.65
		sm.is_hemisphere = true
		_aps_dome.mesh = sm
		_aps_dome.position = Vector3(0.0, 0.08, 0.0)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.14, 0.85, 1.0, 0.22)
		mat.emission_enabled = true
		mat.emission = Color("#38bdf8")
		mat.emission_energy_multiplier = 2.2
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		_aps_dome.material_override = mat
		add_child(_aps_dome)
	_aps_dome.visible = true


func _clear_ram_plow() -> void:
	for pv in _ram_pinned:
		if is_instance_valid(pv) and pv.is_alive():
			pv.apply_knockback(_ram_dir * 20.0)
	_ram_pinned.clear()
	_ram_hit_ids.clear()
	_ram_crushed_wall_ids.clear()
	if _ram_plow != null and is_instance_valid(_ram_plow):
		_ram_plow.queue_free()
	_ram_plow = null


func _unhandled_input(event: InputEvent) -> void:
	if not is_local_pc or not _alive:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_Q:
				_pc_ammo_mode = "special" if _pc_ammo_mode == "standard" else "standard"
			KEY_E:
				_pc_ammo_idx = (_pc_ammo_idx + 1) % PickupItem.SPECIAL_TYPES.size()
				if GameManager.players.has(player_id):
					GameManager.players[player_id].special_ammo_type = PickupItem.SPECIAL_TYPES[_pc_ammo_idx]
					GameManager.players[player_id].special_ammo_count = 10
					_pc_ammo_mode = "special"
			KEY_U:
				if GameManager.players.has(player_id):
					GameManager.players[player_id].ultra_ready = true
					GameManager.players[player_id].ultra_kills_left = 0


func _physics_process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam != null and _hp_bar_root != null:
		_hp_bar_root.global_basis = cam.global_basis

	if GameManager.phase != GameManager.Phase.PLAYING:
		velocity = Vector3.ZERO
		_update_ability_reticle(false, "super", Vector3.FORWARD, 0.0)
		if _barrel_node != null:
			_recoil = maxf(0.0, _recoil - delta * 3.0)
			_barrel_node.position = _barrel_rest_pos + Vector3(0.0, 0.0, _recoil * RECOIL_DISTANCE)
		return

	if GameManager.players.has(player_id):
		var s: Dictionary = GameManager.players[player_id]
		var prev_cd: float = float(s.super_cd)
		s.super_cd = maxf(0.0, prev_cd - delta)
		if prev_cd > 0.0 and float(s.super_cd) <= 0.0 and not _prev_super_ready:
			_prev_super_ready = true
			AudioManager.play("super_ready", -2.5)
		elif float(s.super_cd) > 0.0:
			_prev_super_ready = false
		s.hp = int(ceilf(hp))
		s.alive = _alive
		if _alive:
			s.respawn_left = 0.0
		elif GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING or GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
			s.respawn_left = -1.0
		else:
			s.respawn_left = maxf(0.0, _respawn_timer)

	if not _alive:
		if GameManager.match_mode != GameManager.MatchMode.LAST_TANK_STANDING and GameManager.match_mode != GameManager.MatchMode.ZOMBIES:
			_respawn_timer -= delta
			if _respawn_timer <= 0.0:
				var main := get_tree().current_scene
				if main != null and main.has_method("get_safe_spawn_transform"):
					respawn(main.get_safe_spawn_transform(player_id))
				else:
					respawn()
		return

	_fire_cd = maxf(0.0, _fire_cd - delta)
	_recoil = maxf(0.0, _recoil - delta * 2.5)
	_knock_vel = _knock_vel.move_toward(Vector3.ZERO, 48.0 * delta)
	if _shield_timer > 0.0:
		_shield_timer = maxf(0.0, _shield_timer - delta)
		# Phase cleanly through other tanks while spawn-shielded so spawns NEVER wedge/clip!
		collision_mask = 1 | 8
		_update_shield_visual()
	else:
		collision_mask = 1 | 2 | 8
	if _aps_timer > 0.0:
		_aps_timer = maxf(0.0, _aps_timer - delta)
		if _aps_dome != null:
			_aps_dome.visible = true
			_aps_dome.rotate_y(2.8 * delta)
	elif _aps_dome != null and _aps_dome.visible:
		_aps_dome.visible = false
	if _radar_dish_node != null:
		_radar_dish_node.rotate_y(4.2 * delta)
	if _slow_timer > 0.0:
		_slow_timer -= delta
		if _slow_timer <= 0.0:
			_slow_factor = 1.0
	if _boost_timer > 0.0:
		_boost_timer -= delta
		if _boost_timer <= 0.0:
			_boost_mult = 1.0
	if _stun_timer > 0.0:
		_stun_timer -= delta

	var move_vec := Vector2.ZERO
	var aim_vec := Vector2.ZERO
	var want_fire := false
	var want_super := false
	var want_ability_fire := false
	var ability_fire_kind := "super"
	var ability_smart := false
	var ability_aim_dir := _aim_dir
	var ammo_mode := "standard"
	var simple_mode := false

	if is_ai_bot:
		var bot_inp := _compute_ai_input(delta)
		move_vec = bot_inp.move
		aim_vec = bot_inp.aim
		want_fire = bool(bot_inp.fire)
		ammo_mode = "special" if (GameManager.players.has(player_id) and int(GameManager.players[player_id].special_ammo_count) > 0) else "standard"
		if bool(bot_inp.ability):
			want_ability_fire = true
			ability_fire_kind = str(bot_inp.ab_kind)
			ability_smart = true
	elif is_local_pc:
		move_vec = _read_pc_move()
		aim_vec = _read_pc_aim(cam)
		want_fire = Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
		want_super = Input.is_physical_key_pressed(KEY_SPACE)
		ammo_mode = _pc_ammo_mode
	elif GameManager.players.has(player_id):
		var inp: Dictionary = GameManager.players[player_id].input
		move_vec = Vector2(float(inp.move_x), float(inp.move_y))
		aim_vec = Vector2(float(inp.aim_x), float(inp.aim_y))
		simple_mode = bool(inp.get("simple_mode", false))
		ammo_mode = str(inp.ammo_mode)
		if simple_mode:
			# SIMPLE mode: auto-use Special Ammo when available, fallback to Standard; always auto-fire!
			ammo_mode = "special" if int(GameManager.players[player_id].special_ammo_count) > 0 else "standard"
			if aim_vec.length() <= 0.18:
				var smart := find_smart_aim_dir(20.0)
				aim_vec = Vector2(smart.x, smart.z)
			want_fire = move_vec.length() > 0.12 or Vector2(float(inp.aim_x), float(inp.aim_y)).length() > 0.18
		elif str(inp.fire_mode) == "auto":
			want_fire = bool(inp.fire_down) and aim_vec.length() > 0.25
		else:
			want_fire = bool(inp.fire_release)
		inp.fire_release = false

		# Live PRO hold-drag ability aiming reticle (auto-hides on cancel)
		if bool(inp.get("ability_aiming", false)) and not bool(inp.get("ability_cancel", false)):
			var av := Vector2(float(inp.get("ability_aim_x", 0.0)), float(inp.get("ability_aim_y", 0.0)))
			var mag: float = float(inp.get("ability_aim_mag", av.length()))
			var adir := Vector3(av.x, 0.0, av.y).normalized() if av.length() > 0.15 else _aim_dir
			_update_ability_reticle(true, str(inp.get("ability_aim_kind", "super")), adir, mag)
		else:
			_update_ability_reticle(false, "super", Vector3.FORWARD, 0.0)

		if bool(inp.get("ability_fire", false)):
			if not bool(inp.get("ability_cancel", false)):
				want_ability_fire = true
				ability_fire_kind = str(inp.get("ability_fire_kind", "super"))
				ability_smart = bool(inp.get("ability_smart_aim", false))
				var fv := Vector2(float(inp.get("ability_aim_x", 0.0)), float(inp.get("ability_aim_y", 0.0)))
				if fv.length() > 0.15:
					ability_aim_dir = Vector3(fv.x, 0.0, fv.y).normalized()
			inp.ability_fire = false
			inp.ability_cancel = false
		if bool(inp.super_pressed):
			want_super = true
			inp.super_pressed = false

	# Slugger Pinball Ram overrides movement, pins enemies & smashes destructibles
	if _ram_timer > 0.0:
		_ram_timer -= delta
		velocity = _ram_dir * (move_speed * 3.0)
		move_and_slide()
		global_position.y = 0.0
		if int(Time.get_ticks_msec() / 45) % 2 == 0:
			ExplosionFactory.spawn_trail_puff(global_position - _ram_dir * 0.9 + Vector3(randf_range(-0.4, 0.4), 0.25, randf_range(-0.4, 0.4)), Color(0.68, 0.60, 0.46, 0.55), 0.34, 0.35, false)
		_check_ram_impacts()
		if _ram_timer <= 0.0:
			_clear_ram_plow()
	else:
		# Interactive shallow-water physics (Forest Sawmill creeks!)
		var ab_w := get_tree().current_scene.get_node_or_null("ArenaBuilder") as ArenaBuilder if get_tree().current_scene != null else null
		_in_water = (ab_w != null and ab_w.is_point_in_water(global_position))
		var water_drag := 0.80 if _in_water else 1.0
		var eff_speed := move_speed * _slow_factor * _boost_mult * water_drag
		var target_vel := Vector3.ZERO
		if _stun_timer <= 0.0 and move_vec.length() > 0.12:
			var m := move_vec.limit_length(1.0)
			target_vel = Vector3(m.x, 0.0, m.y) * eff_speed
			var target_yaw := atan2(-m.x, -m.y)
			rotation.y = lerp_angle(rotation.y, target_yaw, clampf(turn_speed * delta * 2.2, 0.0, 1.0))

		# Anti-stuck soft radial push if two tanks ever crowd/overlap in open ground
		var sep_push := Vector3.ZERO
		if _shield_timer <= 0.0:
			for other in get_tree().get_nodes_in_group("tanks"):
				if other is TankController and other != self and (other as TankController).is_alive() and (other as TankController)._shield_timer <= 0.0:
					var dv := global_position - (other as Node3D).global_position
					dv.y = 0.0
					var dlen := dv.length()
					if dlen > 0.001 and dlen < 1.95:
						sep_push += dv.normalized() * (1.95 - dlen) * 9.5
					elif dlen <= 0.001:
						sep_push += Vector3(1.0, 0.0, 0.0) * 6.0

		velocity.x = move_toward(velocity.x, target_vel.x, 38.0 * delta) + _knock_vel.x + sep_push.x
		velocity.z = move_toward(velocity.z, target_vel.z, 38.0 * delta) + _knock_vel.z + sep_push.z
		velocity.y = 0.0
		move_and_slide()
		global_position.y = 0.0
		var spd2 := Vector2(velocity.x, velocity.z).length()
		if _in_water and spd2 > 1.0 and _alive:
			_water_fx_timer -= delta
			_water_sfx_timer -= delta
			if _water_fx_timer <= 0.0:
				_water_fx_timer = 0.16
				ExplosionFactory.spawn_water_splash(global_position, clampf(spd2 / 8.0, 0.65, 1.25))
			if _water_sfx_timer <= 0.0:
				_water_sfx_timer = 0.42
				AudioManager.play("water_splash", -9.5, randf_range(0.88, 1.18))
		if _tread_dust != null:
			_tread_dust.emitting = (spd2 > 1.6 and _alive and not _in_water)

	if aim_vec.length() > 0.18:
		var a := aim_vec.normalized()
		_aim_dir = Vector3(a.x, 0.0, a.y)
	if _turret_node != null:
		var desired_world_yaw := atan2(-_aim_dir.x, -_aim_dir.z)
		var local_target := wrapf(desired_world_yaw - rotation.y, -PI, PI)
		_turret_node.rotation.y = lerp_angle(_turret_node.rotation.y, local_target, clampf(16.0 * delta, 0.0, 1.0))

	if _barrel_node != null:
		_barrel_node.position = _barrel_rest_pos + Vector3(0.0, 0.0, _recoil * RECOIL_DISTANCE)

	# Short directional ground aim bar whenever aiming normal shots (human players only, hidden during Super/Ultra reticle!)
	if not is_ai_bot and not _is_ability_aiming and _alive and _aim_line_mesh != null:
		var show_normal_aim := (aim_vec.length() > 0.18 or want_fire) if not is_local_pc else (aim_vec.length() > 0.18)
		if show_normal_aim:
			_aim_ring_mesh.visible = false
			_aim_line_mesh.visible = true
			var nmat := _aim_line_mesh.material_override as StandardMaterial3D
			if nmat != null:
				nmat.albedo_color = Color(player_color.r, player_color.g, player_color.b, 0.38)
				nmat.emission = player_color
			var nlen := 4.8
			_aim_line_mesh.scale = Vector3(0.55, 1.0, nlen / 8.0)
			var nmid := global_position + _aim_dir * (nlen * 0.5 + 0.95) + Vector3(0.0, 0.09, 0.0)
			_aim_line_mesh.look_at_from_position(nmid, global_position + _aim_dir * (nlen + 1.5) + Vector3(0.0, 0.09, 0.0), Vector3.UP)
		else:
			_aim_line_mesh.visible = false

	if _shop_ghost_mesh != null and _shop_ghost_mesh.visible:
		var gp := get_shop_placement_pos()
		_shop_ghost_mesh.global_position = Vector3(gp.x, 0.20, gp.z)
		_shop_ghost_mesh.rotation.y = atan2(-_aim_dir.x, -_aim_dir.z)

	if _stun_timer <= 0.0:
		if want_fire and _fire_cd <= 0.0:
			_fire_weapon(ammo_mode)
		if want_ability_fire:
			var final_dir := find_smart_aim_dir() if ability_smart else ability_aim_dir
			try_trigger_specific_ability(ability_fire_kind, final_dir)
		elif want_super:
			try_trigger_ability()


func _check_ram_impacts() -> void:
	# Carry/drag pinned enemies right in front of the glowing plow until hitting a wall!
	for pv in _ram_pinned:
		if is_instance_valid(pv) and pv.is_alive():
			pv.global_position = global_position + _ram_dir * 1.85
			pv.global_position.y = 0.0
	for i in range(get_slide_collision_count()):
		var col := get_slide_collision(i).get_collider()
		if col is TankController and col.player_id != player_id:
			var en := col as TankController
			if GameManager.is_friendly(player_id, en.player_id):
				continue
			if not _ram_hit_ids.has(en.player_id):
				_ram_hit_ids[en.player_id] = true
				en.take_damage(2.4, player_id)
				en.apply_stun(0.35)
				_ram_pinned.append(en)
				ExplosionFactory.explode(en.global_position, 2.2, 0.0, 0.0, player_id, Color("#facc15"), 0.0, 0.7, false)
			continue
		var par: Node = col.get_parent() if col != null else null
		if par != null and par.has_method("apply_damage"):
			# Pinball Ram smashes destructible walls WITHOUT stopping & crushes pinned foes once per wall!
			var wid := par.get_instance_id()
			par.apply_damage(12.0, player_id)
			if not _ram_crushed_wall_ids.has(wid):
				_ram_crushed_wall_ids[wid] = true
				for pv in _ram_pinned:
					if is_instance_valid(pv) and pv.is_alive():
						pv.take_damage(2.2, player_id)
				ExplosionFactory.explode(global_position + _ram_dir * 1.2, 2.4, 0.0, 0.0, player_id, Color("#facc15"), 0.0, 0.75, false)
		elif not _ram_pinned.is_empty():
			# Slammed pinned enemies into a solid indestructible wall — HUGE crush bonus!
			for pv in _ram_pinned:
				if is_instance_valid(pv) and pv.is_alive():
					pv.take_damage(2.6, player_id)
			ExplosionFactory.explode(global_position + _ram_dir * 1.5, 3.0, 0.0, 0.0, player_id, Color("#facc15"), 0.0, 1.0, false)
			_ram_timer = 0.0
			_clear_ram_plow()
			return


func play_caster_sfx(sfx_name: String, vol_db: float = -1.5, pitch: float = 1.0) -> void:
	## Split Audio: phone players hear their own firing/casting SFX on their phone speaker,
	## while all bullet landings, hits, and explosions boom on the host PC / projector speakers!
	if not is_local_pc and GraphicsSettings.split_phone_sfx:
		NetworkManager.send_sfx(player_id, sfx_name)
	else:
		AudioManager.play(sfx_name, vol_db, pitch)


func _fire_weapon(ammo_mode: String) -> void:
	var kind := "standard"
	var p_col := player_color
	var cd_mult := 1.0

	if ammo_mode == "special" and GameManager.players.has(player_id):
		var s: Dictionary = GameManager.players[player_id]
		if int(s.special_ammo_count) > 0:
			var t_name := str(s.special_ammo_type)
			kind = str(AMMO_NAME_TO_KIND.get(t_name, "standard"))
			s.special_ammo_count = int(s.special_ammo_count) - 1
			if kind == "breacher":
				cd_mult = 1.2
			match kind:
				"golden_ricochet": p_col = Color("#facc15")
				"dragons_breath":  p_col = Color("#f97316")
				"bunker_buster":   p_col = Color("#eab308"); cd_mult = 1.18
				"shadow_kunai":    p_col = Color("#c084fc"); cd_mult = 0.72
				"pulse_beam":      p_col = Color("#22d3ee"); cd_mult = 0.92
				"skim_disc":       p_col = Color("#fde047")
				"flak_airburst":   p_col = Color("#ef4444")
				"isotope_shell":   p_col = Color("#84cc16")
				"acid_glob":       p_col = Color("#4ade80")
				"micro_rocket":    p_col = Color("#fb923c")
				"sabot_ap":        p_col = Color("#38bdf8"); cd_mult = 0.92
				"twin_flak":       p_col = Color("#fbbf24"); cd_mult = 0.85
				"ap":              p_col = Color("#38bdf8")
				"shrapnel":        p_col = Color("#ef4444")
				"thermite":        p_col = Color("#f97316")
				"breacher":        p_col = Color("#eab308"); cd_mult = 1.2
				"ricochet":        p_col = Color("#fde047")

	_fire_cd = fire_cd_max * cd_mult
	_recoil = 1.0
	var spawn_pos := global_position + Vector3(0.0, 0.85, 0.0) + _aim_dir * 1.4
	if _muzzle_l != null and _muzzle_r != null:
		var mpick := _muzzle_l if _alt_barrel else _muzzle_r
		_alt_barrel = not _alt_barrel
		spawn_pos = mpick.global_position
		spawn_pos.y = maxf(0.60, spawn_pos.y)
	elif _muzzle_node != null:
		spawn_pos = _muzzle_node.global_position
		spawn_pos.y = maxf(0.60, spawn_pos.y)

	# 3 bespoke instant/cone/salvo signature weapons
	if kind == "pulse_beam":
		_fire_pulse_beam(spawn_pos, _aim_dir, p_col)
		play_caster_sfx("weapon_ap", -1.5, 1.28)
		NetworkManager.queue_haptic(player_id, "fire")
		return
	elif kind == "dragons_breath":
		_fire_dragons_breath(spawn_pos, _aim_dir)
		play_caster_sfx("flamethrower_roar", -2.0, 1.15)
		NetworkManager.queue_haptic(player_id, "fire")
		return
	elif kind == "micro_rocket":
		for ang_deg in [-10.0, 10.0]:
			var rdir: Vector3 = _aim_dir.rotated(Vector3.UP, deg_to_rad(float(ang_deg)))
			var rk := PROJECTILE_SCENE.instantiate() as Projectile
			get_tree().current_scene.add_child(rk)
			rk.setup(spawn_pos + rdir * 0.25, rdir, proj_speed * 0.92, proj_dmg * 0.65, player_id, p_col, "micro_rocket")
		play_caster_sfx("swarm_launch", -2.0, 1.22)
		NetworkManager.queue_haptic(player_id, "fire")
		return

	var proj := PROJECTILE_SCENE.instantiate() as Projectile
	get_tree().current_scene.add_child(proj)
	proj.setup(spawn_pos, _aim_dir, proj_speed, proj_dmg, player_id, p_col, kind)
	if not is_local_pc and GraphicsSettings.split_phone_sfx:
		NetworkManager.send_sfx(player_id, "fire_" + kind)
	else:
		AudioManager.play_weapon(kind)
	NetworkManager.queue_haptic(player_id, "fire")


func _fire_pulse_beam(origin: Vector3, dir: Vector3, col: Color) -> void:
	## Spectre signature: crisp instant cyan rail-beam piercing 1 thin cover edge!
	var beam_len := 16.0
	var space := get_world_3d().direct_space_state
	var end_pt := origin + dir * beam_len
	var q_wall := PhysicsRayQueryParameters3D.create(origin, end_pt, 1)
	var wall_hit := space.intersect_ray(q_wall)
	if not wall_hit.is_empty():
		end_pt = wall_hit.position
	ExplosionFactory.spawn_lightning_arc(origin, end_pt, col, 0.16, 4)
	ExplosionFactory.spawn_muzzle_ring(origin, dir, col)
	ExplosionFactory.spawn_trail_puff(end_pt, col, 0.42, 0.22, true)
	var max_dist := origin.distance_to(end_pt)
	var is_coop := (GameManager.match_mode == GameManager.MatchMode.ZOMBIES)
	for tn in get_tree().get_nodes_in_group("tanks"):
		if tn is TankController and (tn as TankController).player_id != player_id and (tn as TankController).is_alive() and not is_coop:
			var rel := (tn as Node3D).global_position - origin
			rel.y = 0.0
			var proj := rel.dot(dir)
			if proj >= 0.0 and proj <= max_dist and (rel - dir * proj).length() <= 0.95:
				(tn as TankController).take_damage(proj_dmg * 1.15, player_id)
	for zn in get_tree().get_nodes_in_group("zombies"):
		if zn is ZombieUnit and (zn as ZombieUnit).is_alive():
			var zrel := (zn as Node3D).global_position - origin
			zrel.y = 0.0
			var zproj := zrel.dot(dir)
			if zproj >= 0.0 and zproj <= max_dist and (zrel - dir * zproj).length() <= 0.95:
				(zn as ZombieUnit).take_damage(proj_dmg * 1.25, player_id)
	var pierced := 0
	for dn in get_tree().get_nodes_in_group("destructibles"):
		if dn is DestructibleProp and (dn as DestructibleProp).is_destructible and (dn as DestructibleProp).state != 2:
			var drel := (dn as Node3D).global_position - origin
			drel.y = 0.0
			var dproj := drel.dot(dir)
			if dproj >= 0.0 and dproj <= max_dist and (drel - dir * dproj).length() <= 1.1:
				(dn as DestructibleProp).apply_damage(proj_dmg * 1.2, player_id)
				pierced += 1
				if pierced >= 2:
					break


func _fire_dragons_breath(origin: Vector3, dir: Vector3) -> void:
	## Pyro signature: close-range roaring flame cone + brief burning ember patches!
	var center := origin + dir * 2.8
	ExplosionFactory.explode(center, 2.2, proj_dmg * 0.95, 5.0, player_id, Color("#f97316"), 1.5, 0.35, false)
	for d_off in [2.1, 4.0]:
		var dist_off: float = float(d_off)
		var patch: Vector3 = Vector3(origin.x, 0.0, origin.z) + dir * dist_off
		ExplosionFactory.spawn_hazard_zone(patch, 1.35, 2.4, 0.72, 1.0, Color("#f97316"), player_id, "fire")
	for ang_deg in [-18.0, 0.0, 18.0]:
		var fd: Vector3 = dir.rotated(Vector3.UP, deg_to_rad(float(ang_deg)))
		ExplosionFactory.spawn_trail_puff(origin + fd * 1.6, Color("#fb923c"), 0.55, 0.28, true)


func try_trigger_ability() -> void:
	if not GameManager.players.has(player_id):
		return
	var s: Dictionary = GameManager.players[player_id]
	if bool(s.ultra_ready):
		try_trigger_specific_ability("ultra", _aim_dir)
		return
	try_trigger_specific_ability("super", _aim_dir)


func try_trigger_specific_ability(kind: String, aim_dir: Vector3) -> void:
	if not GameManager.players.has(player_id):
		return
	var dir := Vector3(aim_dir.x, 0.0, aim_dir.z).normalized()
	if dir.length_squared() < 0.01:
		dir = _aim_dir
	_aim_dir = dir
	# Snap turret immediately so hull orientation NEVER skews muzzle/ability shot direction on frame 0!
	if _turret_node != null:
		var snap_yaw := atan2(-dir.x, -dir.z)
		_turret_node.rotation.y = wrapf(snap_yaw - rotation.y, -PI, PI)
	var s: Dictionary = GameManager.players[player_id]
	var t_info := GameManager.get_tank_info(tank_id)
	if kind == "ultra":
		if bool(s.ultra_ready):
			var fired := TankAbilities.trigger_ultra(self, dir)
			if fired:
				GameManager.consume_ultra_charge(player_id)
				NetworkManager.queue_haptic(player_id, "ultra")
				ExplosionFactory.spawn_ability_icon(global_position, tank_id, true)
				ExplosionFactory.trigger_camera_punch(-2.0, 0.30)
				GameManager.ability_cast_event.emit(player_id, str(t_info.name), str(t_info.ultra_name), true, "#" + player_color.to_html(false))
		return

	if float(s.super_cd) <= 0.05:
		s.super_cd = float(s.super_max_cd)
		TankAbilities.trigger_super(self, dir)
		NetworkManager.queue_haptic(player_id, "super")
		ExplosionFactory.spawn_ability_icon(global_position, tank_id, false)
		ExplosionFactory.trigger_camera_punch(-1.0, 0.16)
		GameManager.ability_cast_event.emit(player_id, str(t_info.name), str(t_info.super_name), false, "#" + player_color.to_html(false))


func take_damage(amount: float, attacker_id: int) -> void:
	if not _alive or _shield_timer > 0.0 or GameManager.phase != GameManager.Phase.PLAYING:
		return
	if attacker_id > 0 and attacker_id != player_id and GameManager.is_friendly(attacker_id, player_id):
		return
	var prev_hp := hp
	hp = maxf(0.0, hp - amount)
	var dealt := prev_hp - hp
	_refresh_hp_pips()
	GameManager.record_damage(attacker_id, player_id, dealt)
	if dealt > 0.0 and attacker_id != player_id:
		GameManager.record_shell_hit(attacker_id, player_id)
	AudioManager.play("tank_hit", -1.5, randf_range(0.92, 1.08))
	NetworkManager.queue_haptic(player_id, "hit")
	if GameManager.players.has(player_id):
		GameManager.players[player_id].hp = int(ceilf(hp))
	if hp <= 0.0:
		_alive = false
		_ram_timer = 0.0
		_clear_ram_plow()
		_aps_timer = 0.0
		if _aps_dome != null:
			_aps_dome.visible = false
		_update_ability_reticle(false, "super", Vector3.FORWARD, 0.0)
		set_shop_preview("")
		if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING or GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
			_respawn_timer = 9999.0
		elif GameManager.match_mode == GameManager.MatchMode.TDM:
			_respawn_timer = 2.5
		elif GameManager.match_mode == GameManager.MatchMode.CONQUEST:
			var my_t: int = int(GameManager.players[player_id].get("team_id", 0)) if GameManager.players.has(player_id) else 0
			if my_t == GameManager.conquest_defend_team:
				_respawn_timer = 4.5
			else:
				# Check remaining tickets BEFORE record_kill decrements 1
				_respawn_timer = 3.0 if GameManager.conquest_tickets > 1 else 9999.0
		else:
			_respawn_timer = RESPAWN_TIME
		visible = false
		set_deferred("collision_layer", 0)
		ExplosionFactory.explode(global_position, 2.8, 0.0, 6.0, attacker_id, player_color, 0.6, 1.0, true)
		GameManager.record_kill(player_id, attacker_id)
		tank_killed.emit(player_id, attacker_id)


func _update_shield_visual() -> void:
	if _underglow_mesh == null:
		return
	var mat := _underglow_mesh.material_override as StandardMaterial3D
	if mat == null:
		return
	if _shield_timer > 0.0:
		var pulse := 0.5 + 0.5 * sin(_shield_timer * 20.0)
		var col := player_color.lerp(Color.WHITE, 0.65 * pulse)
		mat.albedo_color = Color(col.r, col.g, col.b, 0.92)
		mat.emission = col
		mat.emission_energy_multiplier = 3.8
	else:
		mat.albedo_color = Color(player_color.r, player_color.g, player_color.b, 0.85)
		mat.emission = player_color
		mat.emission_energy_multiplier = 2.6


func reset_for_round(spawn_transform: Transform3D) -> void:
	hp = max_hp
	_alive = true
	_respawn_timer = 0.0
	_knock_vel = Vector3.ZERO
	_stun_timer = 0.0
	_slow_factor = 1.0
	_slow_timer = 0.0
	_boost_mult = 1.0
	_boost_timer = 0.0
	_shield_timer = 0.85
	collision_mask = 1 | 8
	_ram_timer = 0.0
	_aps_timer = 0.0
	if _aps_dome != null:
		_aps_dome.visible = false
	_ai_path.clear()
	_clear_ram_plow()
	_update_ability_reticle(false, "super", Vector3.FORWARD, 0.0)
	_fire_cd = 0.0
	_recoil = 0.0
	_prev_super_ready = true
	_spawn_pos = spawn_transform.origin
	_spawn_yaw = spawn_transform.basis.get_euler().y
	global_transform = spawn_transform
	_aim_dir = -spawn_transform.basis.z
	if _turret_node != null:
		_turret_node.rotation = Vector3.ZERO
	if _barrel_node != null:
		_barrel_node.position = _barrel_rest_pos
		_barrel_node.rotation = Vector3.ZERO
	visible = true
	collision_layer = 2
	set_deferred("collision_layer", 2)
	_update_shield_visual()
	_refresh_hp_pips()
	if GameManager.players.has(player_id):
		var s: Dictionary = GameManager.players[player_id]
		s.hp = int(max_hp)
		s.alive = true
		s.respawn_left = 0.0


func respawn(override_xform: Variant = null) -> void:
	var xf: Transform3D
	if override_xform is Transform3D:
		xf = override_xform
	else:
		xf = Transform3D(Basis.from_euler(Vector3(0.0, _spawn_yaw, 0.0)), _spawn_pos)
	hp = max_hp
	_alive = true
	_respawn_timer = 0.0
	_knock_vel = Vector3.ZERO
	_stun_timer = 0.0
	_slow_factor = 1.0
	_slow_timer = 0.0
	_shield_timer = 1.5 if GameManager.match_mode == GameManager.MatchMode.TDM else SPAWN_SHIELD_TIME
	_ram_timer = 0.0
	_clear_ram_plow()
	visible = true
	global_transform = xf
	set_deferred("collision_layer", 2)
	_update_shield_visual()
	_refresh_hp_pips()
	if GameManager.players.has(player_id):
		var s: Dictionary = GameManager.players[player_id]
		s.hp = int(max_hp)
		s.alive = true
		s.respawn_left = 0.0


func _read_pc_move() -> Vector2:
	var v := Vector2.ZERO
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT): v.x -= 1.0
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT): v.x += 1.0
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP): v.y -= 1.0
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN): v.y += 1.0
	return v


func _read_pc_aim(cam: Camera3D) -> Vector2:
	if cam == null:
		return Vector2.ZERO
	var mpos := get_viewport().get_mouse_position()
	var hit = Plane(Vector3.UP, 0.85).intersects_ray(cam.project_ray_origin(mpos), cam.project_ray_normal(mpos))
	if hit == null:
		return Vector2.ZERO
	var d: Vector3 = hit - global_position
	return Vector2(d.x, d.z).normalized() if Vector2(d.x, d.z).length() > 0.25 else Vector2.ZERO
