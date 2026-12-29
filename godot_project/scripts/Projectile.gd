class_name Projectile
extends Area3D
## Phase 2 versatile projectile: loads real .glb models from res://assets/projectiles/
## Supports Standard + 5 Special Ammo types (AP-Slugs, Shrapnel, Thermite, Breacher, Ricochet)
## plus Super/Ultra projectiles (dynamite, slug, shuriken, rail, mortar, nuke, boomerang, acid, missile).

const PROJ_ASSET_MAP := {
	"standard":  "res://assets/projectiles/proj_standard_shell.glb",
	"ap":        "res://assets/projectiles/proj_ap_slug.glb",
	"shrapnel":  "res://assets/projectiles/proj_shrapnel_cluster.glb",
	"thermite":  "res://assets/projectiles/proj_thermite_canister.glb",
	"breacher":  "res://assets/projectiles/proj_breacher_heavy.glb",
	"ricochet":        "res://assets/projectiles/proj_ricochet_disc.glb",
	"golden_ricochet": "res://assets/projectiles/golden_revolver_slug.glb",
	"bunker_buster":   "res://assets/projectiles/proj_breacher_heavy.glb",
	"shadow_kunai":    "res://assets/projectiles/prop_shuriken_giant.glb",
	"skim_disc":       "res://assets/projectiles/proj_ricochet_disc.glb",
	"flak_airburst":   "res://assets/projectiles/proj_shrapnel_cluster.glb",
	"isotope_shell":   "res://assets/projectiles/proj_thermite_canister.glb",
	"acid_glob":       "res://assets/projectiles/prop_acid_glob_pod.glb",
	"micro_rocket":    "res://assets/projectiles/proj_air_volley_missile.glb",
	"dynamite":  "res://assets/projectiles/prop_dynamite_bundle.glb",
	"slug":      "res://assets/projectiles/prop_revolver_cylinder_slug.glb",
	"shuriken":  "res://assets/projectiles/prop_shuriken_giant.glb",
	"rail":      "res://assets/projectiles/prop_rail_lance.glb",
	"mortar":    "res://assets/projectiles/prop_mortar_shell.glb",
	"nuke":      "res://assets/projectiles/prop_nuke_warhead.glb",
	"boomerang": "res://assets/projectiles/prop_boomerang_disc.glb",
	"acid":           "res://assets/projectiles/prop_acid_glob_pod.glb",
	"missile":        "res://assets/projectiles/proj_air_volley_missile.glb",
	"micro_missile":  "res://assets/projectiles/proj_air_volley_missile.glb",
	"fan_slug":       "res://assets/projectiles/brass_shell_casing.glb",
	"golden_slug":    "res://assets/projectiles/golden_revolver_slug.glb",
	"sawblade":       "res://assets/projectiles/sawblade_cyclone_disc.glb",
	"cluster_mortar": "res://assets/projectiles/cluster_mortar_shell.glb",
	"micro_grenade":  "res://assets/projectiles/micro_grenade_frag.glb",
	"mini_nuke":      "res://assets/projectiles/mini_nuke_warhead.glb",
	"acid_canister":  "res://assets/projectiles/acid_canister_bio.glb",
	"sludge":         "res://assets/projectiles/acid_canister_bio.glb",
	"sabot_ap":       "res://assets/projectiles/proj_ap_slug.glb",
	"twin_flak":      "res://assets/projectiles/proj_shrapnel_cluster.glb",
	"titan_he":       "res://assets/projectiles/proj_breacher_heavy.glb",
}

var kind := "standard"
var direction := Vector3.FORWARD
var speed := 24.0
var damage := 1.0
var owner_player_id := -1
var tint := Color("#ffd23f")
var life := 2.6
var max_life := 2.6

# Special behavior parameters
var pierce_cover_left := 0
var pierce_tanks := false
var bounces_left := 0
var bounce_mult := 1.22
var blast_radius := 0.0
var cover_mult := 1.0
var knockback := 4.5
var spin_speed := 0.0
var visual_scale := 1.0

# Arc / lob motion (dynamite, mortar, nuke, air volley missile)
var use_arc := false
var start_pos := Vector3.ZERO
var target_pos := Vector3.ZERO
var arc_height := 4.0
var flight_time := 0.8
var _elapsed := 0.0

# Boomerang curve/return state + rework flags
var is_boomerang := false
var curve_sign := 1.0
var yank_on_return := false
var homing_enabled := false
var _returning := false
var _owner_node: Node3D = null
var _hit_ids: Dictionary = {}

var _visual: Node3D
var _light: OmniLight3D
var _trail_accum := 0.0


func setup(pos: Vector3, dir: Vector3, spd: float, dmg: float, p_id: int, col: Color, p_kind: String = "standard") -> void:
	global_position = pos
	direction = Vector3(dir.x, 0.0, dir.z).normalized()
	if direction.length_squared() < 0.01:
		direction = Vector3.FORWARD
	speed = spd
	damage = dmg
	owner_player_id = p_id
	tint = col
	kind = p_kind
	look_at(pos + direction, Vector3.UP)
	_configure_kind()


func setup_arc(from_pos: Vector3, to_pos: Vector3, height: float, dur: float, dmg: float, rad: float, p_id: int, col: Color, p_kind: String) -> void:
	start_pos = from_pos
	target_pos = Vector3(to_pos.x, 0.15, to_pos.z)
	arc_height = height
	flight_time = maxf(0.15, dur)
	use_arc = true
	damage = dmg
	blast_radius = rad
	owner_player_id = p_id
	tint = col
	kind = p_kind
	life = flight_time + 1.0
	max_life = life
	global_position = from_pos
	_configure_kind()


func setup_boomerang(from_pos: Vector3, dir: Vector3, spd: float, dmg: float, p_id: int, owner_ref: Node3D, col: Color, curve: float = 1.0, p_scale: float = 1.25, dur: float = 1.45, p_yank: bool = false) -> void:
	global_position = from_pos
	direction = Vector3(dir.x, 0.0, dir.z).normalized()
	speed = spd
	damage = dmg
	owner_player_id = p_id
	_owner_node = owner_ref
	tint = col
	kind = "boomerang"
	is_boomerang = true
	curve_sign = curve
	yank_on_return = p_yank
	visual_scale = p_scale
	pierce_tanks = true
	spin_speed = 18.0
	life = dur
	max_life = dur
	_configure_kind()


func _configure_kind() -> void:
	match kind:
		"ap":
			speed *= 1.38
			damage *= 1.32
			pierce_cover_left = 1
			visual_scale = 1.15
		"shrapnel":
			blast_radius = 1.4
			visual_scale = 1.10
		"pellet":
			life = 0.45
			visual_scale = 0.52
		"thermite":
			speed *= 0.85
			blast_radius = 1.2
			visual_scale = 1.12
		"breacher":
			speed *= 0.80
			blast_radius = 3.2
			cover_mult = 2.4
			knockback = 12.0
			visual_scale = 1.25
		"ricochet":
			bounces_left = 3
			spin_speed = 14.0
			visual_scale = 1.25
		"golden_ricochet":
			speed *= 1.28
			bounces_left = 1
			bounce_mult = 1.25
			knockback = 5.0
			visual_scale = 1.18
		"bunker_buster":
			speed *= 0.84
			blast_radius = 2.8
			cover_mult = 2.5
			knockback = 7.0
			visual_scale = 1.32
		"shadow_kunai":
			speed *= 1.38
			pierce_cover_left = 1
			spin_speed = 26.0
			visual_scale = 0.82
		"skim_disc":
			bounces_left = 2
			bounce_mult = 1.20
			spin_speed = 18.0
			visual_scale = 1.28
		"flak_airburst":
			blast_radius = 1.6
			visual_scale = 1.16
		"isotope_shell":
			speed *= 0.92
			blast_radius = 1.5
			visual_scale = 1.14
		"acid_glob":
			speed *= 0.90
			blast_radius = 2.1
			visual_scale = 1.18
		"micro_rocket":
			homing_enabled = true
			blast_radius = 1.6
			cover_mult = 1.2
			knockback = 4.5
			life = 2.0
			visual_scale = 0.78
		"shuriken":
			pierce_tanks = true
			pierce_cover_left = 2
			spin_speed = 22.0
			visual_scale = 1.35
		"slug":
			speed *= 1.32
			damage *= 1.35
			knockback = 9.0
			visual_scale = 1.30
		"rail":
			pierce_tanks = true
			pierce_cover_left = 8
			life = 0.65
			visual_scale = 1.65
		"nuke":
			cover_mult = 2.8
			knockback = 18.0
			visual_scale = 1.60
		"mortar":
			cover_mult = 1.8
			knockback = 9.5
			visual_scale = 1.30
		"missile":
			cover_mult = 1.8
			knockback = 8.5
			visual_scale = 1.18
		"acid":
			blast_radius = 2.6
			visual_scale = 1.22
		"dynamite":
			cover_mult = 2.0
			knockback = 10.5
			spin_speed = 10.0
			visual_scale = 1.22
		"fan_slug":
			bounces_left = 2
			knockback = 6.0
			visual_scale = 1.35
		"golden_slug":
			pierce_tanks = true
			pierce_cover_left = 4
			knockback = 13.5
			visual_scale = 3.68
		"sawblade":
			pierce_tanks = true
			pierce_cover_left = 3
			spin_speed = 24.0
			knockback = 12.0
			life = 1.8
			visual_scale = 1.35
		"cluster_mortar":
			cover_mult = 1.8
			knockback = 8.0
			visual_scale = 1.35
		"micro_grenade":
			cover_mult = 1.5
			knockback = 7.5
			spin_speed = 12.0
			visual_scale = 0.95
		"mini_nuke":
			cover_mult = 4.2
			knockback = 28.0
			visual_scale = 2.15
		"acid_canister":
			cover_mult = 0.8
			knockback = 5.0
			spin_speed = 9.0
			visual_scale = 1.05
		"sludge":
			bounces_left = 2
			knockback = 11.5
			spin_speed = 10.0
			visual_scale = 0.92
		"micro_missile":
			homing_enabled = true
			cover_mult = 1.4
			knockback = 7.5
			life = 2.4
			visual_scale = 0.92
		"sabot_ap":
			pierce_cover_left = 2
			cover_mult = 1.85
			knockback = 8.0
			life = 1.8
			visual_scale = 1.32
		"twin_flak":
			blast_radius = 2.2
			cover_mult = 1.15
			knockback = 5.0
			life = 1.6
			visual_scale = 0.95
		"titan_he":
			blast_radius = 5.6
			cover_mult = 3.4
			knockback = 22.0
			life = 2.2
			visual_scale = 2.05


func _ready() -> void:
	add_to_group("projectiles")
	collision_layer = 4
	collision_mask = 0 if use_arc else (1 | 2 | 8)
	body_entered.connect(_on_body_entered)

	# Hide placeholder mesh if a real Blender .glb model exists!
	var placeholder := get_node_or_null("ShellMesh") as MeshInstance3D
	var model_path := str(PROJ_ASSET_MAP.get(kind, PROJ_ASSET_MAP["standard"]))
	if ResourceLoader.exists(model_path):
		if placeholder != null:
			placeholder.visible = false
		var sc := load(model_path) as PackedScene
		if sc != null:
			_visual = sc.instantiate() as Node3D
			_visual.scale = Vector3.ONE * visual_scale
			add_child(_visual)
	elif placeholder != null:
		var mat := StandardMaterial3D.new()
		mat.albedo_color = tint.lightened(0.25)
		mat.emission_enabled = true
		mat.emission = tint
		mat.emission_energy_multiplier = 3.2
		placeholder.material_override = mat
		placeholder.scale = Vector3.ONE * visual_scale

	_light = get_node_or_null("ShellLight")
	if _light != null:
		_light.light_color = tint
		_light.light_energy = 2.6 if kind in ["rail", "nuke", "thermite", "acid", "ricochet"] else 1.8


static var _proj_scene_cache: PackedScene = null

static func _get_proj_scene() -> PackedScene:
	if _proj_scene_cache == null:
		_proj_scene_cache = load("res://scenes/Projectile.tscn") as PackedScene
	return _proj_scene_cache


func _physics_process(delta: float) -> void:
	_elapsed += delta
	life -= delta
	_trail_accum += delta

	if _visual != null and spin_speed != 0.0:
		_visual.rotate_y(spin_speed * delta)

	# Smooth motion/smoke/neon ribbon trails scaled cleanly to GraphicsSettings tier
	var t_step := 0.045 if GraphicsSettings.current_tier >= GraphicsSettings.Tier.HIGH else 0.08
	if _trail_accum >= t_step:
		_trail_accum = 0.0
		match kind:
			"golden_slug", "fan_slug", "golden_ricochet":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#facc15"), 0.18, 0.24, true)
			"boomerang", "sawblade", "skim_disc":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#f97316"), 0.26, 0.22, true)
			"shadow_kunai":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#c084fc"), 0.20, 0.20, true)
			"micro_missile", "missile", "micro_rocket":
				ExplosionFactory.spawn_trail_puff(global_position, Color(0.92, 0.94, 0.96, 0.68), 0.20, 0.36, false)
			"cluster_mortar", "mortar":
				ExplosionFactory.spawn_trail_puff(global_position, Color(0.86, 0.72, 0.45, 0.62), 0.24, 0.34, false)
			"mini_nuke", "nuke", "isotope_shell":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#84cc16"), 0.26, 0.36, true)
			"acid_canister", "sludge", "acid_glob":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#4ade80"), 0.20, 0.30, true)
			"rail":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#22d3ee"), 0.28, 0.28, true)
			"sabot_ap":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#38bdf8"), 0.16, 0.26, true)
			"twin_flak":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#fbbf24"), 0.18, 0.20, true)
			"titan_he":
				ExplosionFactory.spawn_trail_puff(global_position, Color("#ef4444"), 0.28, 0.36, true)

	# Trophy APS Shield interception (Titan Super): intercepts incoming enemy projectiles mid-air!
	if not use_arc and owner_player_id > 0 and kind != "aps_counter":
		for tn in get_tree().get_nodes_in_group("tanks"):
			if tn is TankController:
				var def_t := tn as TankController
				if def_t.player_id != owner_player_id and def_t.is_alive() and def_t.aps_active() and not GameManager.is_friendly(owner_player_id, def_t.player_id):
					if def_t.global_position.distance_to(global_position) <= 3.35:
						ExplosionFactory.explode(global_position, 1.4, 0.0, 0.0, def_t.player_id, Color("#22d3ee"), 0.0, 0.45, false)
						AudioManager.play("weapon_ricochet", -0.5, randf_range(1.18, 1.38))
						# Reverse a tiny counter-shard back along incoming path!
						var back_dir := -direction
						var p_sc := _get_proj_scene()
						if p_sc != null and get_tree().current_scene != null:
							var cp := p_sc.instantiate() as Projectile
							get_tree().current_scene.add_child(cp)
							cp.setup(global_position, back_dir, 34.0, 0.65, def_t.player_id, Color("#22d3ee"), "aps_counter")
						queue_free()
						return

	if use_arc:
		var t := clampf(_elapsed / flight_time, 0.0, 1.0)
		var pos := start_pos.lerp(target_pos, t)
		pos.y += sin(t * PI) * arc_height
		if (pos - global_position).length_squared() > 0.0004:
			look_at(pos + (pos - global_position).normalized(), Vector3.UP)
		global_position = pos
		if t >= 1.0:
			_detonate_arc()
			queue_free()
		return

	if is_boomerang:
		if not _returning and _elapsed >= max_life * 0.44:
			_returning = true
			_hit_ids.clear()  # allow hitting once on outbound AND once on return!
		if _returning and _owner_node != null and is_instance_valid(_owner_node):
			var to_owner := _owner_node.global_position + Vector3(0, 0.9, 0) - global_position
			to_owner.y = 0.0
			if to_owner.length() < 1.2:
				queue_free()
				return
			direction = direction.lerp(to_owner.normalized(), clampf(7.5 * delta, 0.0, 1.0)).normalized()
		else:
			direction = direction.rotated(Vector3.UP, curve_sign * 1.15 * delta)
		global_position += direction * speed * delta
		if life <= 0.0:
			queue_free()
		return

	if life <= 0.0:
		if kind == "shrapnel" or kind == "flak_airburst":
			_spawn_shrapnel_cone(direction)
		queue_free()
		return

	if homing_enabled:
		var best_dir := Vector3.ZERO
		var best_d := 16.0
		for node in get_tree().get_nodes_in_group("tanks"):
			if node is TankController and (node as TankController).player_id != owner_player_id and (node as TankController).is_alive():
				var to_t := (node as TankController).global_position - global_position
				to_t.y = 0.0
				var dist := to_t.length()
				if dist < best_d and dist > 0.5:
					var td := to_t.normalized()
					if td.dot(direction) > 0.55:
						best_d = dist
						best_dir = td
		if best_dir.length_squared() > 0.01:
			direction = direction.lerp(best_dir, clampf(3.2 * delta, 0.0, 1.0)).normalized()
			look_at(global_position + direction, Vector3.UP)

	# Use raycast-assisted bounce for Ricochet / Fan Slug / Sludge so they reflect cleanly off walls!
	var step := direction * speed * delta
	if bounces_left > 0:
		var space := get_world_3d().direct_space_state
		var q := PhysicsRayQueryParameters3D.create(global_position, global_position + step + direction * 0.28, 1 | 8)
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			var n: Vector3 = hit.normal
			n.y = 0.0
			if n.length_squared() > 0.001:
				n = n.normalized()
				direction = direction.bounce(n).normalized()
				bounces_left -= 1
				damage *= bounce_mult
				look_at(global_position + direction, Vector3.UP)
				global_position = hit.position + n * 0.25
				AudioManager.play("weapon_ricochet", -2.0, randf_range(0.95, 1.25))
				ExplosionFactory.explode(hit.position, 0.9, 0.0, 0.0, owner_player_id, Color("#facc15"), 0.0, 0.2, false)
				return

	global_position += step


func _detonate_arc() -> void:
	var wp_ab := get_tree().current_scene.get_node_or_null("ArenaBuilder") as ArenaBuilder if get_tree().current_scene != null else null
	if wp_ab != null and wp_ab.is_point_in_water(target_pos):
		ExplosionFactory.spawn_water_splash(target_pos, clampf(blast_radius * 0.45, 0.9, 2.2))
	match kind:
		"nuke", "mini_nuke":
			AudioManager.play("nuke_boom", 3.5, 0.90)
			AudioManager.play("rad_geiger", 1.5, 1.0)
			ExplosionFactory.trigger_screen_flash(Color("#ecfccb"), 0.78, 0.45)
			ExplosionFactory.trigger_hitstop(0.11, 0.08)
			ExplosionFactory.trigger_camera_punch(-4.8, 1.25)
			ExplosionFactory.explode(target_pos, blast_radius, damage, knockback, owner_player_id, Color("#a3e635"), cover_mult, 2.2, true)
			ExplosionFactory.add_scorch_stain(target_pos, 9.8, Color(0.08, 0.14, 0.04, 0.85))
			ExplosionFactory.spawn_hazard_zone(target_pos, 7.8, 8.5, 2.4, 0.60, Color("#84cc16"), owner_player_id, "rad")
			ExplosionFactory.spawn_fallout_motes(target_pos, 12.2, Color("#84cc16"))
			for n in get_tree().get_nodes_in_group("tanks"):
				if n is TankController and (n as TankController).player_id != owner_player_id and (n as TankController).is_alive() and not GameManager.is_friendly(owner_player_id, (n as TankController).player_id):
					if (n as TankController).global_position.distance_to(target_pos) <= blast_radius + 1.0:
						NetworkManager.send_phone_fx((n as TankController).player_id, "rad", 2200, "MELTDOWN!")
			_spawn_mushroom_cloud(target_pos)
		"cluster_mortar":
			ExplosionFactory.explode(target_pos, blast_radius, damage * 0.7, knockback, owner_player_id, Color("#f59e0b"), cover_mult, 0.9, true)
			_spawn_cluster_bomblets(target_pos)
		"micro_grenade":
			ExplosionFactory.explode(target_pos, maxf(1.9, blast_radius), damage, knockback, owner_player_id, Color("#facc15"), cover_mult, 0.65, true)
		"acid_canister":
			ExplosionFactory.explode(target_pos, 2.0, damage * 0.75, 4.5, owner_player_id, Color("#4ade80"), 0.8, 0.5, false)
			ExplosionFactory.add_scorch_stain(target_pos, 2.8, Color(0.18, 0.72, 0.24, 0.48))
			ExplosionFactory.spawn_hazard_zone(target_pos, maxf(2.6, blast_radius), 4.2, 1.35, 0.55, Color("#22c55e"), owner_player_id, "acid")
			ExplosionFactory.spawn_fallout_motes(target_pos, 2.4, Color("#4ade80"))
		"mortar":
			ExplosionFactory.explode(target_pos, blast_radius, damage, knockback, owner_player_id, Color("#ff7b1a"), cover_mult, 1.0, true)
		"missile":
			ExplosionFactory.explode(target_pos, blast_radius * 1.15, damage, knockback, owner_player_id, Color("#ff4d2e"), cover_mult, 1.12, true)
			ExplosionFactory.spawn_muzzle_ring(target_pos + Vector3(0.0, 0.2, 0.0), Vector3.UP, Color("#fde047"))
		"dynamite":
			ExplosionFactory.explode(target_pos, blast_radius, damage, knockback, owner_player_id, Color("#ff5722"), cover_mult, 0.95, true)
		"acid":
			ExplosionFactory.explode(target_pos, 1.6, damage * 0.5, 2.0, owner_player_id, Color("#4ade80"), 0.5, 0.4, false)
			ExplosionFactory.spawn_hazard_zone(target_pos, blast_radius, 4.0, 1.2, 0.55, Color("#22c55e"), owner_player_id, "acid")
		_:
			ExplosionFactory.explode(target_pos, maxf(1.8, blast_radius), damage, knockback, owner_player_id, tint, cover_mult, 0.8, true)


func _on_body_entered(body: Node) -> void:
	if body is CompanionTank:
		var comp := body as CompanionTank
		if owner_player_id > 0:
			return # Strictly zero friendly fire from players, turrets, or companions!
		var ckey := comp.get_instance_id()
		if _hit_ids.has(ckey):
			return
		_hit_ids[ckey] = true
		comp.take_damage(damage * 18.0, owner_player_id)
		_trigger_special_on_impact()
		if not pierce_tanks:
			queue_free()
		return

	if body is ZombieUnit:
		var z := body as ZombieUnit
		if owner_player_id <= 0:
			return # Zombie spit doesn't hurt zombies
		var zkey := z.get_instance_id()
		if _hit_ids.has(zkey):
			return
		_hit_ids[zkey] = true
		z.take_damage(damage, owner_player_id)
		z.apply_knockback(direction * knockback)
		_trigger_special_on_impact()
		if not pierce_tanks:
			queue_free()
		return

	if body is TankController:
		var tank := body as TankController
		if tank.player_id == owner_player_id:
			return
		if owner_player_id > 0 and GameManager.is_friendly(owner_player_id, tank.player_id):
			return # Friendly fire OFF in team modes & Co-op Zombies!
		var key := tank.get_instance_id()
		if _hit_ids.has(key):
			return
		_hit_ids[key] = true
		tank.take_damage(damage, owner_player_id)
		if kind == "shadow_kunai":
			tank.apply_slow(0.68, 1.4)
		elif kind == "acid_glob":
			tank.apply_slow(0.62, 2.0)
		if is_boomerang and _returning and yank_on_return and _owner_node != null and is_instance_valid(_owner_node):
			var pull := _owner_node.global_position - tank.global_position
			pull.y = 0.0
			tank.apply_knockback(pull.normalized() * 11.0)
		elif kind == "sludge":
			var side := direction.cross(Vector3.UP).normalized()
			tank.apply_knockback((direction * 0.6 + side * (1.0 if randf() < 0.5 else -1.0)).normalized() * knockback)
		else:
			tank.apply_knockback(direction * knockback)
		_trigger_special_on_impact()
		if not pierce_tanks:
			queue_free()
		return

	var target: Node = body if body.has_method("apply_damage") else body.get_parent()
	if target != null and target.has_method("apply_damage"):
		var tkey := target.get_instance_id()
		if not _hit_ids.has(tkey):
			_hit_ids[tkey] = true
			target.apply_damage(damage * cover_mult, owner_player_id)
		_trigger_special_on_impact()
		if pierce_cover_left > 0:
			pierce_cover_left -= 1
			return
		queue_free()
		return

	# Solid wall / pillar
	if bounces_left > 0:
		direction = -direction
		bounces_left -= 1
		damage *= 1.22
		return
	_trigger_special_on_impact()
	queue_free()


func _trigger_special_on_impact() -> void:
	var wp_ab := get_tree().current_scene.get_node_or_null("ArenaBuilder") as ArenaBuilder if get_tree().current_scene != null else null
	if wp_ab != null and wp_ab.is_point_in_water(global_position):
		ExplosionFactory.spawn_water_splash(global_position, 1.0)
	match kind:
		"shrapnel", "flak_airburst":
			_spawn_shrapnel_cone(-direction)
			ExplosionFactory.explode(global_position, 1.4, 0.35, 3.0, owner_player_id, Color("#f87171"), 0.8, 0.45, false)
		"thermite":
			ExplosionFactory.explode(global_position, 1.2, 0.25, 2.0, owner_player_id, Color("#f97316"), 0.8, 0.35, true)
			ExplosionFactory.spawn_hazard_zone(global_position, 1.9, 2.8, 1.15, 0.90, Color("#f97316"), owner_player_id, "fire")
		"isotope_shell":
			ExplosionFactory.explode(global_position, 1.5, 0.35, 2.5, owner_player_id, Color("#84cc16"), 1.0, 0.45, true)
			ExplosionFactory.spawn_hazard_zone(global_position, 2.1, 3.0, 0.80, 0.68, Color("#84cc16"), owner_player_id, "rad")
		"breacher", "bunker_buster":
			ExplosionFactory.explode(global_position, blast_radius, damage * 0.9, knockback, owner_player_id, Color("#eab308"), cover_mult, 1.1, true)
		"acid", "sludge", "acid_glob":
			ExplosionFactory.spawn_hazard_zone(global_position, 2.1, 3.0, 0.95, 0.62, Color("#4ade80"), owner_player_id, "acid")
		"micro_rocket":
			ExplosionFactory.explode(global_position, blast_radius, damage * 0.55, knockback, owner_player_id, Color("#fb923c"), cover_mult, 0.55, false)
		"twin_flak":
			ExplosionFactory.explode(global_position, maxf(1.8, blast_radius), damage * 0.45, knockback, owner_player_id, Color("#fbbf24"), cover_mult, 0.45, false)
		"titan_he":
			ExplosionFactory.explode(global_position, maxf(5.2, blast_radius), damage * 0.85, knockback, owner_player_id, Color("#ef4444"), cover_mult, 1.45, true)
			ExplosionFactory.add_scorch_stain(global_position, 4.6, Color(0.10, 0.08, 0.07, 0.82))
			ExplosionFactory.trigger_camera_punch(-2.2, 0.65)
		"slug", "golden_slug":
			ExplosionFactory.explode(global_position, 1.8, 0.5, 8.0, owner_player_id, Color("#facc15"), 1.3, 0.6, true)
		"sawblade":
			ExplosionFactory.explode(global_position, 1.5, 0.0, 0.0, owner_player_id, Color("#f97316"), 1.6, 0.45, false)
		"rail":
			ExplosionFactory.explode(global_position, 1.0, 0.0, 0.0, owner_player_id, Color("#22d3ee"), 0.0, 0.35, false)
		"missile":
			if blast_radius > 0.0:
				ExplosionFactory.explode(global_position, blast_radius, damage * 0.55, knockback, owner_player_id, tint, cover_mult, 0.55, false)
			else:
				ExplosionFactory.explode(global_position, 0.9, 0.0, 0.0, owner_player_id, tint, 0.0, 0.2, false)
		_:
			ExplosionFactory.explode(global_position, 0.85, 0.0, 0.0, owner_player_id, tint, 0.0, 0.16, false)


func _spawn_shrapnel_cone(base_dir: Vector3) -> void:
	var p_scene := _get_proj_scene()
	if p_scene == null:
		return
	var cur := get_tree().current_scene
	for deg in [-30.0, -15.0, 0.0, 15.0, 30.0]:
		var d := base_dir.rotated(Vector3.UP, deg_to_rad(deg))
		var pel := p_scene.instantiate() as Projectile
		cur.add_child(pel)
		pel.setup(global_position + d * 0.4, d, 24.0, 0.55, owner_player_id, Color("#ef4444"), "pellet")


func _spawn_cluster_bomblets(center: Vector3) -> void:
	var p_scene := _get_proj_scene()
	if p_scene == null:
		return
	var cur := get_tree().current_scene
	for i in range(5):
		var ang := i * TAU / 5.0 + randf_range(-0.2, 0.2)
		var drop := center + Vector3(cos(ang) * 2.7, 0.0, sin(ang) * 2.7)
		var b := p_scene.instantiate() as Projectile
		cur.add_child(b)
		b.setup_arc(center + Vector3(0.0, 0.6, 0.0), drop, 2.6, 0.48 + i * 0.05, 1.15, 2.1, owner_player_id, Color("#facc15"), "micro_grenade")


func _spawn_mushroom_cloud(pos: Vector3) -> void:
	ExplosionFactory.spawn_nuke_mushroom_cloud(pos)
