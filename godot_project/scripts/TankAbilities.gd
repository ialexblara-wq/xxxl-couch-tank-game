class_name TankAbilities
extends RefCounted
## High-Action Super & Ultra Rework dispatcher for all 10 tanks.
## Keeps custom Ninja (Shuriken Dance 10s + Samurai Slash w/ katana_arc_mesh.glb!).
## Every spawned VFX/vortex/orb/sawblade/laser/casing lives in FXRoot or "projectiles" group
## so reset_arena_entities() wipes 100% of them cleanly between rounds.

const PROJ_SCENE := preload("res://scenes/Projectile.tscn")


static func _scene_root(tank: TankController) -> Node:
	var r := tank.get_tree().current_scene
	return r if r != null else tank.get_parent()


static func _muzzle_pos(tank: TankController, aim: Vector3) -> Vector3:
	if tank._muzzle_node != null:
		var p := tank._muzzle_node.global_position
		p.y = maxf(0.65, p.y)
		return p
	return tank.global_position + Vector3(0, 0.85, 0) + aim * 1.45


static func trigger_super(tank: TankController, aim: Vector3) -> void:
	var root := _scene_root(tank)
	var fx_root := ExplosionFactory._ensure_fx_root()
	var pid := tank.player_id

	match tank.tank_id:
		"cowboy":
			# Fan the Hammer (8s): 6-shot ricocheting brass slug fan + spinning ejected casings
			for i in range(6):
				var tw := tank.create_tween()
				tw.tween_interval(i * 0.08)
				tw.tween_callback(func():
					if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
						return
					var d := tank._aim_dir.rotated(Vector3.UP, deg_to_rad((i - 2.5) * 4.5))
					var p := PROJ_SCENE.instantiate() as Projectile
					root.add_child(p)
					p.setup(_muzzle_pos(tank, d), d, 29.0, 0.92, pid, Color("#facc15"), "fan_slug")
					_eject_brass_casing(fx_root, tank.global_position + Vector3(0.0, 1.05, 0.0), d)
					ExplosionFactory.spawn_muzzle_ring(_muzzle_pos(tank, d), d, Color("#fde68a"))
					tank.play_caster_sfx("revolver_fan", -2.0, randf_range(0.94, 1.12))
					tank.kick_recoil(0.9)
				)

		"pyro":
			# Flame Jet (9s): LONG-RANGE sweeping flamethrower stream for 2.5s + sets enemy phones on fire!
			tank.play_caster_sfx("flamethrower_roar", -0.2, 0.94)
			for i in range(20):
				var tw := tank.create_tween()
				tw.tween_interval(i * 0.125)
				tw.tween_callback(func():
					if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
						return
					var d := tank._aim_dir
					if i % 4 == 0:
						tank.play_caster_sfx("flamethrower_roar", -2.2, randf_range(0.88, 1.08))
					var mp := _muzzle_pos(tank, d)
					ExplosionFactory.spawn_trail_puff(mp + d * 1.4, Color("#fff7ed"), 0.42, 0.20, true)
					ExplosionFactory.spawn_trail_puff(mp + d * 4.5, Color("#fb923c"), 0.65, 0.26, true)
					ExplosionFactory.spawn_trail_puff(mp + d * 7.8, Color("#ef4444"), 0.85, 0.28, true)
					# Long-range overlapping fiery cone (reaches ~11.5m!)
					for dist_m in [4.2, 8.2]:
						var hit_p := mp + d * float(dist_m)
						ExplosionFactory.explode(hit_p, 2.05, 0.34, 4.2, pid, Color("#f97316"), 1.35, 0.18, i % 5 == 0 and dist_m > 6.0)
					for n in tank.get_tree().get_nodes_in_group("tanks"):
						if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive() and not GameManager.is_friendly(pid, (n as TankController).player_id):
							var en := n as TankController
							var rel := en.global_position - mp
							rel.y = 0.0
							var proj := rel.dot(d)
							if proj >= 0.0 and proj <= 11.8:
								var perp := (rel - d * proj).length()
								if perp <= 2.35:
									NetworkManager.send_phone_fx(en.player_id, "fire", 1300)
					if i % 4 == 0:
						ExplosionFactory.spawn_hazard_zone(mp + d * 7.5, 1.8, 2.4, 0.78, 0.90, Color("#ff6b1a"), pid, "fire")
					tank.kick_recoil(0.42)
				)

		"slugger":
			# Wrecking Ram (9s): attaches glowing ram_shock_plow.glb, smashes cover, launches enemies
			tank.trigger_ram_boost(aim, 0.62)

		"ninja":
			# KEEP Custom Option A: Shuriken Dance (10s CD)
			_ninja_shuriken_dance(tank, aim, root)

		"spectre":
			# Rail Pierce (9s): wall-banging cyan railgun laser piercing cover & walls!
			_spectre_wallbang_laser(tank, aim, fx_root)

		"boomer":
			# Ricochet Blitz (8s): 2 wide-curving discs that yank enemies slightly toward you on return
			tank.play_caster_sfx("sawblade_whirr", -1.5, 1.15)
			for sgn in [-1.0, 1.0]:
				var d := aim.rotated(Vector3.UP, deg_to_rad(sgn * 18.0))
				var p := PROJ_SCENE.instantiate() as Projectile
				root.add_child(p)
				p.setup_boomerang(_muzzle_pos(tank, d), d, 17.5, 1.35, pid, tank, Color("#facc15"), sgn, 1.45, 1.65, true)
			tank.kick_recoil(1.0)

		"artillery":
			# Cluster Mortar (10s): high-arc shell splitting into 5 bouncing micro_grenade_frag bomblets
			var tgt := tank.global_position + aim * 11.0
			ExplosionFactory.spawn_warning_ring(tgt, 3.2, 0.92, Color("#f59e0b"))
			var p := PROJ_SCENE.instantiate() as Projectile
			root.add_child(p)
			p.setup_arc(_muzzle_pos(tank, aim), tgt, 6.2, 0.92, 1.6, 2.4, pid, Color("#f59e0b"), "cluster_mortar")
			tank.kick_recoil(1.2)

		"atomic":
			# Uranium Core (10s): launches a glowing green core that sucks enemies in, turns phones green w/ radiation noise, then blows up for 2 HP bars!
			_atomic_uranium_core(tank, aim, fx_root)

		"toxic":
			# Sludge Cannon (9s): pressurized bouncing acid hose wave pushing enemies sideways + DoT
			tank.play_caster_sfx("acid_hose", -1.0, 1.0)
			for i in range(4):
				var tw := tank.create_tween()
				tw.tween_interval(i * 0.11)
				tw.tween_callback(func():
					if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
						return
					var d := tank._aim_dir.rotated(Vector3.UP, deg_to_rad((i - 1.5) * 6.0))
					var p := PROJ_SCENE.instantiate() as Projectile
					root.add_child(p)
					p.setup(_muzzle_pos(tank, d), d, 21.0, 0.72, pid, Color("#4ade80"), "sludge")
					tank.kick_recoil(0.7)
				)

		"burster":
			# Micro-Swarm (9s): 5 punchy curving homing missiles w/ bright exhaust flashes
			tank.play_caster_sfx("swarm_launch", 0.0, 1.0)
			ExplosionFactory.spawn_muzzle_ring(_muzzle_pos(tank, aim), aim, Color("#facc15"))
			for i in range(5):
				var tw := tank.create_tween()
				tw.tween_interval(i * 0.085)
				tw.tween_callback(func():
					if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
						return
					var d := tank._aim_dir.rotated(Vector3.UP, deg_to_rad((i - 2) * 11.0))
					var mp := _muzzle_pos(tank, d)
					ExplosionFactory.spawn_muzzle_ring(mp, d, Color("#fb923c"))
					ExplosionFactory.spawn_trail_puff(mp - d * 0.35, Color("#fef08a"), 0.38, 0.24, true)
					var p := PROJ_SCENE.instantiate() as Projectile
					root.add_child(p)
					p.setup(mp, d, 24.0, 0.92, pid, Color("#ef4444"), "micro_missile")
					tank.kick_recoil(0.75)
				)


static func trigger_ultra(tank: TankController, aim: Vector3) -> bool:
	var root := _scene_root(tank)
	var fx_root := ExplosionFactory._ensure_fx_root()
	var mpos := _muzzle_pos(tank, aim)
	var pid := tank.player_id

	match tank.tank_id:
		"cowboy":
			# High Noon Duel: 0.6x slow-mo beat, golden reticles on nearest 2-3 enemies, simultaneous piercing golden slugs
			_cowboy_high_noon_duel(tank, aim, root, fx_root)

		"pyro":
			# Fire Tornado: swirling fire_tornado_core.glb vortex pulling enemies & leaving scorched fire trails
			_pyro_fire_tornado(tank, aim, fx_root)

		"slugger":
			# Earthshaker Leap: leaps upward & body-slams down with massive 7m radial shockwave
			_slugger_earthshaker_leap(tank, aim)

		"ninja":
			# KEEP Custom Option A: Samurai Slash (now enhanced with katana_arc_mesh.glb!)
			_ninja_samurai_slash(tank, aim, root)

		"spectre":
			# Lightning Orb: slow-drifting lightning_orb_core.glb zapping nearby targets then EMP blast
			_spectre_lightning_orb(tank, aim, fx_root)

		"boomer":
			# Sawblade Cyclone: 4 giant spinning sawblade_cyclone_disc.glb orbiting shield (5s) -> blast outward
			_boomer_sawblade_cyclone(tank, root, fx_root)

		"artillery":
			# Orbital Laser Sweep: vertical sky beam dragging a burning scorch line toward aim
			_artillery_orbital_sweep(tank, aim, fx_root)

		"atomic":
			# Meltdown: massive area, huge blast, high HP damage + loud siren + white flash + mushroom cloud
			AudioManager.play("nuke_siren", 1.0, 0.96)
			var tgt := tank.global_position + aim * 9.5
			ExplosionFactory.spawn_warning_ring(tgt, 9.6, 1.45, Color("#84cc16"))
			var p := PROJ_SCENE.instantiate() as Projectile
			root.add_child(p)
			p.setup_arc(mpos, tgt, 9.8, 1.45, 6.2, 9.6, pid, Color("#84cc16"), "mini_nuke")
			tank.kick_recoil(1.8)

		"toxic":
			# Bio-Mortar Volley: 6 acid_canister_bio.glb canisters raining down in a tightening spiral
			AudioManager.play("acid_hose", 0.0, 0.85)
			var center := tank.global_position + aim * 8.0
			for i in range(6):
				var frac := float(i) / 5.0
				var ang := i * 1.25
				var rad := lerpf(5.2, 0.8, frac)
				var drop := center + Vector3(cos(ang) * rad, 0.0, sin(ang) * rad)
				ExplosionFactory.spawn_warning_ring(drop, 2.2, 0.65 + i * 0.16, Color("#4ade80"))
				var tw := tank.create_tween()
				tw.tween_interval(i * 0.14)
				tw.tween_callback(func():
					if not is_instance_valid(tank) or GameManager.phase != GameManager.Phase.PLAYING:
						return
					var p := PROJ_SCENE.instantiate() as Projectile
					root.add_child(p)
					p.setup_arc(_muzzle_pos(tank, aim) + Vector3(0.0, 0.6, 0.0), drop, 6.2, 0.72, 1.6, 2.8, pid, Color("#4ade80"), "acid_canister")
				)
			tank.kick_recoil(1.1)

		"burster":
			# Air Volley (KEEP EXACT CURRENT CLI radar modal + 12-missile strike)
			if tank.is_local_pc:
				execute_air_volley(tank, tank.global_position + aim * 9.5, 4.5)
				return true
			NetworkManager.open_air_volley(pid)
			return false
	return true


# ---------------------------------------------------------------------------
# Reworked Ability Helpers
# ---------------------------------------------------------------------------

static func _eject_brass_casing(fx_root: Node, pos: Vector3, dir: Vector3) -> void:
	if not ResourceLoader.exists("res://assets/projectiles/brass_shell_casing.glb"):
		return
	var sc := load("res://assets/projectiles/brass_shell_casing.glb") as PackedScene
	if sc == null:
		return
	var c := sc.instantiate() as Node3D
	c.position = pos
	c.scale = Vector3.ONE * 0.85
	fx_root.add_child(c)
	var side := dir.cross(Vector3.UP).normalized()
	var tw := c.create_tween()
	tw.set_parallel(true)
	tw.tween_property(c, "position", pos + side * randf_range(1.2, 2.0) + Vector3(0, -0.95, 0), 0.42)
	tw.tween_property(c, "rotation", Vector3(randf_range(4, 8), randf_range(4, 9), 0), 0.42)
	tw.chain().tween_interval(0.35)
	tw.chain().tween_callback(c.queue_free)


static func _cowboy_high_noon_duel(tank: TankController, aim: Vector3, root: Node, fx_root: Node) -> void:
	var pid := tank.player_id
	AudioManager.play("ninja_sheathe", 0.0, 0.85)
	Engine.time_scale = 0.6
	tank.get_tree().create_timer(0.62, true, false, true).timeout.connect(func():
		if Engine.time_scale > 0.4 and Engine.time_scale < 0.9:
			Engine.time_scale = 1.0
	)
	var enemies: Array[TankController] = []
	for n in tank.get_tree().get_nodes_in_group("tanks"):
		if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive():
			enemies.append(n as TankController)
	enemies.sort_custom(func(a: TankController, b: TankController) -> bool:
		return a.global_position.distance_squared_to(tank.global_position) < b.global_position.distance_squared_to(tank.global_position)
	)
	var targets := enemies.slice(0, mini(3, enemies.size()))
	var reticles: Array[Node3D] = []
	for e in targets:
		# Crisp target-circle reticle around each locked enemy for 1.0s + phone alert!
		var holder := Node3D.new()
		fx_root.add_child(holder)
		holder.global_position = e.global_position + Vector3(0.0, 0.22, 0.0)
		var ring := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = 1.25
		tm.outer_radius = 1.48
		ring.mesh = tm
		var rm := StandardMaterial3D.new()
		rm.albedo_color = Color("#facc15")
		rm.emission_enabled = true
		rm.emission = Color("#ef4444")
		rm.emission_energy_multiplier = 4.2
		rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		ring.material_override = rm
		holder.add_child(ring)
		for tick_i in range(4):
			var tick := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.16, 0.06, 0.55)
			tick.mesh = bm
			tick.material_override = rm
			var ang := float(tick_i) * PI * 0.5
			tick.position = Vector3(sin(ang) * 1.48, 0.0, cos(ang) * 1.48)
			tick.rotation.y = ang
			holder.add_child(tick)
		var rtw := holder.create_tween()
		rtw.set_ignore_time_scale(true)
		rtw.tween_property(holder, "rotation:y", TAU, 1.0)
		reticles.append(holder)
		# Keep tracking target during the 1.0s lock!
		var track_tm := Timer.new()
		track_tm.wait_time = 0.04
		track_tm.autostart = true
		holder.add_child(track_tm)
		track_tm.timeout.connect(func():
			if is_instance_valid(e) and is_instance_valid(holder):
				holder.global_position = e.global_position + Vector3(0.0, 0.22, 0.0)
		)
		NetworkManager.send_phone_fx(e.player_id, "marked", 1050, "YOU'VE BEEN MARKED...")

	# Fire visibly bigger golden revolver bullets at 1.5x normal speed (26.0 * 1.5 = 39.0!) after 1.0s
	tank.get_tree().create_timer(1.0, true, false, true).timeout.connect(func():
		for r in reticles:
			if is_instance_valid(r):
				r.queue_free()
		if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
			return
		AudioManager.play("revolver_fan", 2.0, 0.72)
		ExplosionFactory.trigger_hitstop(0.06, 0.20)
		ExplosionFactory.trigger_screen_flash(Color("#facc15"), 0.30, 0.22)
		ExplosionFactory.trigger_camera_punch(-2.8, 0.65)
		if targets.is_empty():
			var p := PROJ_SCENE.instantiate() as Projectile
			root.add_child(p)
			p.setup(_muzzle_pos(tank, aim), aim, 39.0, 2.8, pid, Color("#facc15"), "golden_slug")
		else:
			for e in targets:
				if not is_instance_valid(e) or not e.is_alive():
					continue
				var d: Vector3 = e.global_position - tank.global_position
				d.y = 0.0
				d = d.normalized() if d.length_squared() > 0.01 else aim
				var p := PROJ_SCENE.instantiate() as Projectile
				root.add_child(p)
				p.setup(_muzzle_pos(tank, d), d, 39.0, 2.8, pid, Color("#facc15"), "golden_slug")
				ExplosionFactory.spawn_muzzle_ring(_muzzle_pos(tank, d), d, Color("#fde047"))
		tank.kick_recoil(1.4)
	)


static func _pyro_fire_tornado(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	# Twin Tornadoes: faster drift (7.8 m/s) + 2 smaller fire vortices orbiting each other!
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var pair_root := Node3D.new()
	pair_root.position = tank.global_position + dir * 2.5
	fx_root.add_child(pair_root)
	var vortices: Array[Node3D] = []
	var tsc := load("res://assets/projectiles/fire_tornado_core.glb") as PackedScene if ResourceLoader.exists("res://assets/projectiles/fire_tornado_core.glb") else null
	for i in range(2):
		var v := Node3D.new()
		if tsc != null:
			var m := tsc.instantiate() as Node3D
			m.scale = Vector3.ONE * 0.92
			v.add_child(m)
		pair_root.add_child(v)
		vortices.append(v)
	AudioManager.play("flamethrower_roar", 1.5, 0.85)

	var st := {"t": 0.0, "tick": 0.0, "orb": 0.0}
	var timer := Timer.new()
	timer.wait_time = 0.04
	timer.autostart = true
	pair_root.add_child(timer)
	timer.timeout.connect(func():
		if not is_instance_valid(pair_root) or GameManager.phase != GameManager.Phase.PLAYING:
			if is_instance_valid(pair_root):
				pair_root.queue_free()
			return
		st.t += 0.04
		st.tick += 0.04
		st.orb += 0.24
		pair_root.position += dir * (7.8 * 0.04)
		for i in range(2):
			var a: float = float(st.orb) + float(i) * PI
			vortices[i].position = Vector3(cos(a) * 1.95, 0.0, sin(a) * 1.95)
			vortices[i].rotate_y(0.45)
		if st.tick >= 0.26:
			st.tick = 0.0
			for v in vortices:
				var vp := v.global_position
				ExplosionFactory.spawn_hazard_zone(vp, 1.45, 2.2, 0.72, 0.88, Color("#f97316"), pid, "fire")
				ExplosionFactory.spawn_fallout_motes(vp, 2.1, Color("#ff8c1a"))
				for n in pair_root.get_tree().get_nodes_in_group("tanks"):
					if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive() and not GameManager.is_friendly(pid, (n as TankController).player_id):
						var en := n as TankController
						var delta_v := vp - en.global_position
						delta_v.y = 0.0
						if delta_v.length() <= 3.6:
							en.take_damage(0.55, pid)
							en.apply_knockback(delta_v.normalized() * 8.0)
							NetworkManager.send_phone_fx(en.player_id, "fire", 1400)
		if st.t >= 4.4:
			timer.stop()
			var tw := pair_root.create_tween()
			tw.tween_property(pair_root, "scale", Vector3.ONE * 0.05, 0.25)
			tw.tween_callback(pair_root.queue_free)
	)


static func _slugger_earthshaker_leap(tank: TankController, aim: Vector3) -> void:
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var target_pos := _ninja_raycast_dash_end(tank, tank.global_position, dir, 4.2)
	var tw := tank.create_tween()
	tw.set_parallel(true)
	tw.tween_property(tank, "global_position", target_pos, 0.44)
	if tank._model_root != null:
		tw.tween_property(tank._model_root, "position:y", 3.6, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
		tw.chain().tween_property(tank._model_root, "position:y", 0.0, 0.22).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	tw.chain().tween_callback(func():
		if not is_instance_valid(tank) or GameManager.phase != GameManager.Phase.PLAYING:
			return
		AudioManager.play("earthshaker_slam", 2.0, 0.85)
		ExplosionFactory.trigger_hitstop(0.075, 0.14)
		ExplosionFactory.trigger_camera_punch(-3.2, 0.95)
		ExplosionFactory.add_scorch_stain(tank.global_position, 4.6, Color(0.14, 0.11, 0.09, 0.72))
		ExplosionFactory.explode(tank.global_position, 7.0, 2.6, 26.0, pid, Color("#facc15"), 2.8, 1.65, true)
		tank.kick_recoil(1.5)
	)


static func _atomic_uranium_core(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var core := Node3D.new()
	core.position = _muzzle_pos(tank, dir)
	fx_root.add_child(core)

	var orb := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.58
	sm.height = 1.16
	orb.mesh = sm
	var omat := StandardMaterial3D.new()
	omat.albedo_color = Color("#a3e635")
	omat.emission_enabled = true
	omat.emission = Color("#84cc16")
	omat.emission_energy_multiplier = 4.6
	omat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	orb.material_override = omat
	core.add_child(orb)

	var pull_ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 5.4
	tm.outer_radius = 5.65
	pull_ring.mesh = tm
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(0.52, 0.92, 0.14, 0.72)
	rmat.emission_enabled = true
	rmat.emission = Color("#84cc16")
	rmat.emission_energy_multiplier = 2.8
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	pull_ring.material_override = rmat
	pull_ring.visible = false
	core.add_child(pull_ring)

	AudioManager.play("rad_geiger", 0.5, 1.0)
	var dest := tank.global_position + dir * 10.5
	var st := {"phase": 0, "t": 0.0, "fx_tick": 0.0}
	var timer := Timer.new()
	timer.wait_time = 0.04
	timer.autostart = true
	core.add_child(timer)
	timer.timeout.connect(func():
		if not is_instance_valid(core) or GameManager.phase != GameManager.Phase.PLAYING:
			if is_instance_valid(core):
				core.queue_free()
			return
		st.t += 0.04
		if st.phase == 0:
			core.position = core.position.move_toward(Vector3(dest.x, 0.85, dest.z), 20.0 * 0.04)
			if core.position.distance_to(Vector3(dest.x, 0.85, dest.z)) < 0.25 or st.t >= 0.65:
				st.phase = 1
				st.t = 0.0
				pull_ring.visible = true
				AudioManager.play("rad_geiger", 2.0, 1.05)
				ExplosionFactory.spawn_fallout_motes(core.position, 5.8, Color("#84cc16"))
		else:
			pull_ring.rotation.y += 0.16
			pull_ring.scale = Vector3.ONE * lerpf(1.0, 0.25, clampf(st.t / 1.65, 0.0, 1.0))
			orb.scale = Vector3.ONE * (1.0 + sin(st.t * 28.0) * 0.16)
			st.fx_tick = float(st.fx_tick) + 0.04
			var send_phone: bool = float(st.fx_tick) >= 0.35
			if send_phone:
				st.fx_tick = 0.0
			for n in core.get_tree().get_nodes_in_group("tanks"):
				if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive() and not GameManager.is_friendly(pid, (n as TankController).player_id):
					var en := n as TankController
					var dv := core.position - en.global_position
					dv.y = 0.0
					if dv.length() <= 6.2:
						# Pull enemies firmly toward the glowing uranium core!
						en.apply_knockback(dv.normalized() * 14.0 * 0.04)
						if send_phone:
							NetworkManager.send_phone_fx(en.player_id, "rad", 900, "RADIATION!")
			if st.t >= 1.65:
				timer.stop()
				AudioManager.play("nuke_boom", 1.2, 1.35)
				ExplosionFactory.trigger_screen_flash(Color("#a3e635"), 0.34, 0.20)
				ExplosionFactory.trigger_camera_punch(-2.4, 0.65)
				# Modest 2.0 damage (= 2 HP bars!) + green radiation burst!
				ExplosionFactory.explode(core.position, 5.6, 2.0, 14.0, pid, Color("#84cc16"), 2.2, 0.95, true)
				ExplosionFactory.spawn_fallout_motes(core.position, 5.8, Color("#84cc16"))
				core.queue_free()
	)
	tank.kick_recoil(1.1)


static func _spectre_wallbang_laser(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	# Wall-piercing railgun laser: blasts straight through destructibles & solid walls to hit enemies behind cover!
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var start_p := _muzzle_pos(tank, dir)
	var beam_len := 24.0
	var end_p := start_p + dir * beam_len

	AudioManager.play("rail_wallbang", 2.0, 1.0)
	ExplosionFactory.trigger_screen_flash(Color("#67e8f9"), 0.36, 0.18)
	ExplosionFactory.trigger_camera_punch(-2.6, 0.62, dir)
	ExplosionFactory.spawn_muzzle_ring(start_p, dir, Color("#22d3ee"))
	# Double-core glowing cyan rail beam
	_spawn_slash_ribbon(fx_root, start_p, end_p, 0.85, 0.42, Color("#22d3ee"))
	_spawn_slash_ribbon(fx_root, start_p, end_p, 0.34, 0.52, Color("#ecfeff"))
	ExplosionFactory.spawn_lightning_arc(start_p, end_p, Color("#67e8f9"), 0.38, 12)

	# Damage EVERY enemy tank along the piercing line (even behind walls!)
	for n in tank.get_tree().get_nodes_in_group("tanks"):
		if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive() and not GameManager.is_friendly(pid, (n as TankController).player_id):
			var en := n as TankController
			var rel := en.global_position - start_p
			rel.y = 0.0
			var proj := clampf(rel.dot(dir), 0.0, beam_len)
			var perp := (rel - dir * proj).length()
			if perp <= 1.55:
				en.take_damage(1.85, pid)
				en.apply_stun(0.55)
				ExplosionFactory.explode(en.global_position + Vector3(0, 0.8, 0), 1.6, 0.0, 7.0, pid, Color("#22d3ee"), 0.0, 0.35, false)

	# Punch through destructible cover along the beam with cyan spark bursts
	for p in tank.get_tree().get_nodes_in_group("destructibles"):
		if p is DestructibleProp and (p as DestructibleProp).is_destructible and (p as DestructibleProp).state < 2:
			var dp := p as DestructibleProp
			var rel_p := dp.global_position - start_p
			rel_p.y = 0.0
			var proj_p := clampf(rel_p.dot(dir), 0.0, beam_len)
			var perp_p := (rel_p - dir * proj_p).length()
			if perp_p <= 1.45:
				dp.apply_damage(3.5, pid)
				ExplosionFactory.spawn_muzzle_ring(dp.global_position + Vector3(0, 0.8, 0), dir, Color("#67e8f9"))
	tank.kick_recoil(1.35)


static func _spectre_arc_tether(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	var pid := tank.player_id
	AudioManager.play("chain_lightning", 0.5, 1.0)
	var hit_ids: Dictionary = {}
	var origin := _muzzle_pos(tank, aim)
	for _bounce in range(3):
		var best_node: Node3D = null
		var best_d := 11.5
		for n in tank.get_tree().get_nodes_in_group("tanks"):
			if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive():
				var k := n.get_instance_id()
				if hit_ids.has(k):
					continue
				var d := (n as Node3D).global_position.distance_to(origin)
				if d < best_d:
					best_d = d
					best_node = n as Node3D
		if best_node == null:
			for p in tank.get_tree().get_nodes_in_group("destructibles"):
				if p is DestructibleProp and (p as DestructibleProp).is_destructible and (p as DestructibleProp).state < 2:
					var kp := p.get_instance_id()
					if hit_ids.has(kp):
						continue
					var dp := (p as Node3D).global_position.distance_to(origin)
					if dp < best_d:
						best_d = dp
						best_node = p as Node3D
		if best_node == null:
			if _bounce == 0:
				ExplosionFactory.spawn_lightning_arc(origin, origin + aim * 9.0, Color("#22d3ee"), 0.28, 8)
			break
		hit_ids[best_node.get_instance_id()] = true
		var end_p := best_node.global_position + Vector3(0.0, 0.8, 0.0)
		ExplosionFactory.spawn_lightning_arc(origin, end_p, Color("#22d3ee"), 0.30, 8)
		if best_node is TankController:
			(best_node as TankController).take_damage(1.4, pid)
			(best_node as TankController).apply_stun(0.45)
		elif best_node is DestructibleProp:
			(best_node as DestructibleProp).apply_damage(1.8, pid)
		origin = end_p


static func _spectre_lightning_orb(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var orb := Node3D.new()
	orb.position = _muzzle_pos(tank, dir) + Vector3(0, 0.25, 0)
	fx_root.add_child(orb)
	if ResourceLoader.exists("res://assets/projectiles/lightning_orb_core.glb"):
		var sc := load("res://assets/projectiles/lightning_orb_core.glb") as PackedScene
		if sc != null:
			var vis := sc.instantiate() as Node3D
			vis.scale = Vector3.ONE * 1.35
			orb.add_child(vis)
	AudioManager.play("chain_lightning", 0.5, 0.8)

	var st := {"t": 0.0, "zap": 0.0}
	var timer := Timer.new()
	timer.wait_time = 0.05
	timer.autostart = true
	orb.add_child(timer)
	timer.timeout.connect(func():
		if not is_instance_valid(orb) or GameManager.phase != GameManager.Phase.PLAYING:
			if is_instance_valid(orb):
				orb.queue_free()
			return
		st.t += 0.05
		st.zap += 0.05
		orb.rotate_y(0.18)
		orb.rotate_x(0.08)
		orb.position += dir * (4.2 * 0.05)
		if st.zap >= 0.45:
			st.zap = 0.0
			for n in orb.get_tree().get_nodes_in_group("tanks"):
				if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive():
					var en := n as TankController
					if en.global_position.distance_to(orb.position) <= 5.0:
						ExplosionFactory.spawn_lightning_arc(orb.position, en.global_position + Vector3(0, 0.8, 0), Color("#22d3ee"), 0.22, 7)
						en.take_damage(0.65, pid)
						AudioManager.play("chain_lightning", -2.5, randf_range(0.95, 1.2))
		if st.t >= 3.8:
			timer.stop()
			ExplosionFactory.trigger_screen_flash(Color("#67e8f9"), 0.38, 0.24)
			ExplosionFactory.trigger_camera_punch(-2.2, 0.72)
			ExplosionFactory.explode(orb.position, 4.6, 2.0, 12.0, pid, Color("#22d3ee"), 1.2, 1.1, false)
			for n2 in orb.get_tree().get_nodes_in_group("tanks"):
				if n2 is TankController and (n2 as TankController).player_id != pid and (n2 as TankController).is_alive():
					if (n2 as TankController).global_position.distance_to(orb.position) <= 5.2:
						(n2 as TankController).apply_stun(1.4)
			orb.queue_free()
	)


static func _boomer_sawblade_cyclone(tank: TankController, root: Node, fx_root: Node) -> void:
	var pid := tank.player_id
	AudioManager.play("sawblade_whirr", 0.5, 0.9)
	var ring_holder := Node3D.new()
	fx_root.add_child(ring_holder)
	ring_holder.global_position = tank.global_position + Vector3(0, 0.82, 0)
	var blades: Array[Node3D] = []
	var bsc := load("res://assets/projectiles/sawblade_cyclone_disc.glb") as PackedScene if ResourceLoader.exists("res://assets/projectiles/sawblade_cyclone_disc.glb") else null
	for i in range(4):
		var b := bsc.instantiate() as Node3D if bsc != null else Node3D.new()
		b.scale = Vector3.ONE * 1.15
		ring_holder.add_child(b)
		blades.append(b)

	var st := {"t": 0.0, "ang": 0.0, "hit": 0.0}
	var timer := Timer.new()
	timer.wait_time = 0.04
	timer.autostart = true
	ring_holder.add_child(timer)
	timer.timeout.connect(func():
		if not is_instance_valid(tank) or not tank.is_alive() or GameManager.phase != GameManager.Phase.PLAYING:
			if is_instance_valid(ring_holder):
				ring_holder.queue_free()
			return
		st.t += 0.04
		st.ang += 0.22
		st.hit += 0.04
		ring_holder.global_position = tank.global_position + Vector3(0, 0.82, 0)
		for i in range(blades.size()):
			var a: float = float(st.ang) + float(i) * TAU * 0.25
			blades[i].position = Vector3(cos(a) * 2.55, 0.0, sin(a) * 2.55)
			blades[i].rotate_y(0.65)
			if int(st.t * 25.0) % 2 == 0:
				ExplosionFactory.spawn_trail_puff(blades[i].global_position, Color("#f97316"), 0.22, 0.16, true)
		if st.hit >= 0.30:
			st.hit = 0.0
			for n in tank.get_tree().get_nodes_in_group("tanks"):
				if n is TankController and (n as TankController).player_id != pid and (n as TankController).is_alive():
					var en := n as TankController
					var d := en.global_position.distance_to(tank.global_position)
					if d <= 3.3:
						en.take_damage(0.65, pid)
						var push := (en.global_position - tank.global_position)
						push.y = 0.0
						en.apply_knockback(push.normalized() * 10.0)
		if st.t >= 4.2:
			timer.stop()
			AudioManager.play("sawblade_whirr", 1.0, 1.35)
			for i in range(blades.size()):
				var a: float = float(st.ang) + float(i) * TAU * 0.25
				var out_d := Vector3(cos(a), 0.0, sin(a)).normalized()
				var p := PROJ_SCENE.instantiate() as Projectile
				root.add_child(p)
				p.setup(tank.global_position + Vector3(0, 0.82, 0) + out_d * 2.4, out_d, 26.0, 1.8, pid, Color("#f97316"), "sawblade")
			ring_holder.queue_free()
	)


static func _artillery_orbital_sweep(tank: TankController, aim: Vector3, fx_root: Node) -> void:
	var pid := tank.player_id
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var beam := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 1.05
	cm.bottom_radius = 1.35
	cm.height = 36.0
	beam.mesh = cm
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Color(0.66, 0.34, 1.0, 0.88)
	bmat.emission_enabled = true
	bmat.emission = Color("#a855f7")
	bmat.emission_energy_multiplier = 4.2
	bmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	beam.material_override = bmat
	beam.position = tank.global_position + dir * 4.5 + Vector3(0.0, 18.0, 0.0)
	fx_root.add_child(beam)
	ExplosionFactory.trigger_screen_flash(Color("#c084fc"), 0.34, 0.24)
	ExplosionFactory.trigger_camera_punch(-2.6, 0.65, dir)
	AudioManager.play("orbital_laser", 1.5, 1.0)

	var st := {"t": 0.0, "tick": 0.0}
	var timer := Timer.new()
	timer.wait_time = 0.05
	timer.autostart = true
	beam.add_child(timer)
	timer.timeout.connect(func():
		if not is_instance_valid(beam) or GameManager.phase != GameManager.Phase.PLAYING:
			if is_instance_valid(beam):
				beam.queue_free()
			return
		st.t += 0.05
		st.tick += 0.05
		beam.position += dir * (7.5 * 0.05)
		if st.tick >= 0.25:
			st.tick = 0.0
			var ground := Vector3(beam.position.x, 0.05, beam.position.z)
			ExplosionFactory.add_scorch_stain(ground, 1.85, Color(0.18, 0.09, 0.24, 0.72))
			ExplosionFactory.explode(ground, 2.2, 1.15, 7.0, pid, Color("#a855f7"), 2.2, 0.55, true)
			ExplosionFactory.spawn_hazard_zone(ground, 1.9, 2.5, 0.9, 0.88, Color("#f97316"), pid, "fire")
		if st.t >= 2.2:
			timer.stop()
			beam.queue_free()
	)


# ---------------------------------------------------------------------------
# Kept Custom Ninja Option A (Shuriken Dance + Samurai Slash w/ katana_arc_mesh.glb)
# ---------------------------------------------------------------------------

static func _ninja_raycast_dash_end(tank: TankController, start_pos: Vector3, dir: Vector3, max_dist: float) -> Vector3:
	var flat_dir := Vector3(dir.x, 0.0, dir.z).normalized()
	if flat_dir.length_squared() < 0.01:
		flat_dir = Vector3.FORWARD
	var dest := start_pos + flat_dir * max_dist
	var world := tank.get_world_3d()
	if world != null:
		var q := PhysicsRayQueryParameters3D.create(
			Vector3(start_pos.x, 0.8, start_pos.z),
			Vector3(dest.x, 0.8, dest.z),
			1
		)
		var hit := world.direct_space_state.intersect_ray(q)
		if not hit.is_empty():
			var hp: Vector3 = hit.position
			dest = Vector3(hp.x, 0.0, hp.z) - flat_dir * 0.95
	dest.x = clampf(dest.x, -ArenaBuilder.HALF_W + 1.5, ArenaBuilder.HALF_W - 1.5)
	dest.z = clampf(dest.z, -ArenaBuilder.HALF_D + 1.5, ArenaBuilder.HALF_D - 1.5)
	dest.y = 0.0
	return dest


static func _ninja_shuriken_dance(tank: TankController, aim: Vector3, root: Node) -> void:
	var start_pos := tank.global_position
	var end_pos := _ninja_raycast_dash_end(tank, start_pos, aim, 5.0)
	var pid := tank.player_id

	ExplosionFactory.spawn_smoke_cloud(start_pos, 1.75, 2.1)
	tank.play_caster_sfx("ninja_blink", -1.5, randf_range(0.96, 1.08))
	var fx_r := ExplosionFactory._ensure_fx_root()
	_spawn_slash_ribbon(fx_r, start_pos, end_pos, 0.36, 0.28, Color("#c084fc"))
	# Ink/cyan motion afterimages along teleport dash
	for k in range(3):
		var ap := start_pos.lerp(end_pos, float(k) / 3.0) + Vector3(0.0, 0.55, 0.0)
		ExplosionFactory.spawn_trail_puff(ap, Color(0.28, 0.85, 0.96, 0.58) if k == 2 else Color(0.58, 0.20, 0.92, 0.55), 0.52, 0.32, true)
	tank.global_position = end_pos
	tank.velocity = Vector3.ZERO
	tank.kick_recoil(0.9)

	const SHURIKEN_COUNT := 8
	for i in range(SHURIKEN_COUNT):
		var d := Vector3.FORWARD.rotated(Vector3.UP, i * TAU / float(SHURIKEN_COUNT))
		var p := PROJ_SCENE.instantiate() as Projectile
		root.add_child(p)
		p.setup(end_pos + Vector3(0.0, 0.82, 0.0) + d * 0.95, d, 25.0, 0.95, pid, Color("#a855f7"), "shuriken")


static func _ninja_samurai_slash(tank: TankController, aim: Vector3, _root: Node) -> void:
	var pid := tank.player_id
	var start_pos := tank.global_position
	var dir := Vector3(aim.x, 0.0, aim.z).normalized()
	if dir.length_squared() < 0.01:
		dir = Vector3.FORWARD
	var end_pos := _ninja_raycast_dash_end(tank, start_pos, dir, 7.5)
	var seg := end_pos - start_pos
	var seg_len := maxf(0.1, Vector2(seg.x, seg.z).length())
	var seg_dir := Vector3(seg.x, 0.0, seg.z).normalized()

	tank.play_caster_sfx("ninja_unsheathe", 0.5, 1.0)
	AudioManager.play("katana_slash", 0.0, 1.05)
	ExplosionFactory.trigger_screen_flash(Color("#e9d5ff"), 0.28, 0.26)
	ExplosionFactory.trigger_camera_punch(-3.0, 0.65)
	ExplosionFactory.trigger_hitstop(0.22, 0.14)

	var fx_root := ExplosionFactory._ensure_fx_root()
	_spawn_slash_ribbon(fx_root, start_pos, end_pos, 1.05, 0.92, Color("#e9d5ff"))
	_spawn_slash_ribbon(fx_root, start_pos, end_pos, 1.65, 0.65, Color("#9333ea"))

	# Spawn new Blender katana_arc_mesh.glb crescent slash wave!
	if ResourceLoader.exists("res://assets/projectiles/katana_arc_mesh.glb"):
		var ksc := load("res://assets/projectiles/katana_arc_mesh.glb") as PackedScene
		if ksc != null:
			var arc := ksc.instantiate() as Node3D
			fx_root.add_child(arc)
			var mid := (start_pos + end_pos) * 0.5 + Vector3(0.0, 0.85, 0.0)
			arc.look_at_from_position(mid, Vector3(end_pos.x, 0.85, end_pos.z), Vector3.UP)
			arc.scale = Vector3(0.6, 0.6, 0.6)
			var atw := arc.create_tween()
			atw.set_ignore_time_scale(true)
			atw.tween_property(arc, "scale", Vector3(2.2, 1.2, 2.2), 0.34).set_ease(Tween.EASE_OUT)
			atw.tween_callback(arc.queue_free)

	tank.global_position = end_pos
	tank.velocity = Vector3.ZERO
	tank.kick_recoil(1.3)

	var cam := tank.get_viewport().get_camera_3d()
	if cam != null and cam.has_method("add_shake"):
		cam.add_shake(0.55)

	var marked: Array[TankController] = []
	var cut_lines: Array[Node3D] = []
	for node in tank.get_tree().get_nodes_in_group("tanks"):
		if not (node is TankController):
			continue
		var enemy := node as TankController
		if not enemy.is_alive() or enemy.player_id == pid:
			continue
		var rel := enemy.global_position - start_pos
		var proj := clampf(Vector2(rel.x, rel.z).dot(Vector2(seg_dir.x, seg_dir.z)), -0.6, seg_len + 0.6)
		var closest := start_pos + seg_dir * proj
		var perp := Vector2(enemy.global_position.x - closest.x, enemy.global_position.z - closest.z).length()
		if perp <= 1.65:
			enemy.apply_stun(1.45)
			marked.append(enemy)
			cut_lines.append(_spawn_cut_line_marker(fx_root, enemy.global_position + Vector3(0.0, 0.68, 0.0)))

	for prop in tank.get_tree().get_nodes_in_group("destructibles"):
		if not (prop is DestructibleProp):
			continue
		var dp := prop as DestructibleProp
		if not dp.is_destructible or dp.state == 2:
			continue
		var rel_p := dp.global_position - start_pos
		var proj_p := clampf(Vector2(rel_p.x, rel_p.z).dot(Vector2(seg_dir.x, seg_dir.z)), -0.5, seg_len + 0.5)
		var closest_p := start_pos + seg_dir * proj_p
		var perp_p := Vector2(dp.global_position.x - closest_p.x, dp.global_position.z - closest_p.z).length()
		if perp_p <= 1.55:
			dp.apply_damage(3.0, pid)

	var sheathe_timer := tank.get_tree().create_timer(1.05, true, false, true)
	sheathe_timer.timeout.connect(func():
		if GameManager.phase != GameManager.Phase.PLAYING:
			return
		tank.play_caster_sfx("ninja_sheathe", 0.5, 1.0)
		if is_instance_valid(tank) and tank.is_alive():
			_spawn_sheathe_glint(fx_root, tank.global_position + Vector3(0.0, 1.0, 0.0))

		var pop_timer := tank.get_tree().create_timer(0.18, true, false, true)
		pop_timer.timeout.connect(func():
			for cl in cut_lines:
				if is_instance_valid(cl):
					cl.queue_free()
			if GameManager.phase != GameManager.Phase.PLAYING:
				return
			if not marked.is_empty():
				AudioManager.play("ninja_split", 1.5, 1.0)
				ExplosionFactory.trigger_hitstop(0.08, 0.12)
				ExplosionFactory.trigger_screen_flash(Color.WHITE, 0.22, 0.18)
			for victim in marked:
				if not is_instance_valid(victim) or not victim.is_alive():
					continue
				_spawn_pancake_split(fx_root, victim.global_position, victim.player_color, seg_dir)
				victim.take_damage(3.5, pid)
				if victim.is_alive():
					victim.apply_knockback(seg_dir.cross(Vector3.UP).normalized() * 9.0)
				if is_instance_valid(tank):
					var c2 := tank.get_viewport().get_camera_3d()
					if c2 != null and c2.has_method("add_shake"):
						c2.add_shake(0.65)
		)
	)


static func _spawn_slash_ribbon(root: Node, from_p: Vector3, to_p: Vector3, width: float, duration: float, col: Color) -> void:
	var diff := to_p - from_p
	diff.y = 0.0
	var ln := diff.length()
	if ln < 0.05:
		return
	var mesh_i := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(width, 0.08, ln)
	mesh_i.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(col.r, col.g, col.b, 0.90)
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 3.8
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh_i.material_override = mat
	root.add_child(mesh_i)
	var mid := (from_p + to_p) * 0.5
	mid.y = 0.72
	mesh_i.look_at_from_position(mid, Vector3(to_p.x, 0.72, to_p.z), Vector3.UP)

	var tw := mesh_i.create_tween()
	tw.set_ignore_time_scale(true)
	tw.set_parallel(true)
	tw.tween_property(mesh_i, "scale", Vector3(0.08, 1.0, 1.0), duration).set_ease(Tween.EASE_IN)
	tw.tween_property(mat, "albedo_color:a", 0.0, duration)
	tw.chain().tween_callback(mesh_i.queue_free)


static func _spawn_cut_line_marker(root: Node, pos: Vector3) -> Node3D:
	var line := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(2.8, 0.07, 0.09)
	line.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#f3e8ff")
	mat.emission_enabled = true
	mat.emission = Color("#c084fc")
	mat.emission_energy_multiplier = 4.6
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	line.material_override = mat
	root.add_child(line)
	line.global_position = pos
	line.rotation.y = randf_range(-0.18, 0.18)
	return line


static func _spawn_sheathe_glint(root: Node, pos: Vector3) -> void:
	var glint := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(2.2, 0.06, 0.06)
	glint.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.WHITE
	mat.emission_enabled = true
	mat.emission = Color("#e9d5ff")
	mat.emission_energy_multiplier = 5.0
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glint.material_override = mat
	root.add_child(glint)
	glint.global_position = pos
	glint.rotation.z = deg_to_rad(32.0)

	var tw := glint.create_tween()
	tw.set_ignore_time_scale(true)
	tw.set_parallel(true)
	tw.tween_property(glint, "scale", Vector3(1.6, 0.1, 0.1), 0.22)
	tw.tween_property(mat, "albedo_color:a", 0.0, 0.22)
	tw.chain().tween_callback(glint.queue_free)


static func _spawn_pancake_split(root: Node, pos: Vector3, col: Color, slash_dir: Vector3) -> void:
	var side := slash_dir.cross(Vector3.UP).normalized()
	if side.length_squared() < 0.01:
		side = Vector3.RIGHT
	var holder := Node3D.new()
	root.add_child(holder)
	holder.global_position = Vector3(pos.x, 0.05, pos.z)

	var bot := MeshInstance3D.new()
	var bm_bot := CylinderMesh.new()
	bm_bot.top_radius = 0.82
	bm_bot.bottom_radius = 0.88
	bm_bot.height = 0.34
	bm_bot.radial_segments = 20
	bot.mesh = bm_bot
	bot.position = Vector3(0.0, 0.17, 0.0)
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = col.darkened(0.28)
	bmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bot.material_override = bmat
	holder.add_child(bot)

	var top := MeshInstance3D.new()
	var bm_top := CylinderMesh.new()
	bm_top.top_radius = 0.72
	bm_top.bottom_radius = 0.82
	bm_top.height = 0.34
	bm_top.radial_segments = 20
	top.mesh = bm_top
	top.position = Vector3(0.0, 0.56, 0.0)
	var tmat := StandardMaterial3D.new()
	tmat.albedo_color = col
	tmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	top.material_override = tmat
	holder.add_child(top)

	var seam := MeshInstance3D.new()
	var sm := CylinderMesh.new()
	sm.top_radius = 0.90
	sm.bottom_radius = 0.90
	sm.height = 0.06
	sm.radial_segments = 20
	seam.mesh = sm
	seam.position = Vector3(0.0, 0.38, 0.0)
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color("#f3e8ff")
	smat.emission_enabled = true
	smat.emission = Color("#c084fc")
	smat.emission_energy_multiplier = 4.2
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	seam.material_override = smat
	holder.add_child(seam)

	var tw := holder.create_tween()
	tw.set_ignore_time_scale(true)
	tw.set_parallel(true)
	tw.tween_property(top, "position", side * 1.15 + Vector3(0.0, 0.22, 0.0), 0.42).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	tw.tween_property(top, "rotation:z", -0.35, 0.42)
	tw.tween_property(seam, "scale", Vector3(1.55, 0.4, 1.55), 0.24)
	tw.tween_property(smat, "albedo_color:a", 0.0, 0.28)
	tw.chain().tween_property(top, "position", side * 1.55 + Vector3(0.0, 0.14, 0.0), 0.22)
	tw.chain().tween_interval(0.35)
	tw.chain().tween_property(bmat, "albedo_color:a", 0.0, 0.45)
	tw.parallel().tween_property(tmat, "albedo_color:a", 0.0, 0.45)
	tw.chain().tween_callback(holder.queue_free)


static func execute_air_volley(tank: TankController, target_world: Vector3, radius: float = 4.5) -> void:
	var root := _scene_root(tank)
	var pid := tank.player_id
	var half_w := ArenaBuilder.HALF_W
	var half_d := ArenaBuilder.HALF_D
	if root != null:
		var ab := root.get_node_or_null("ArenaBuilder") as ArenaBuilder
		if ab != null:
			half_w = ab.arena_half_w
			half_d = ab.arena_half_d
	var clamped := Vector3(clampf(target_world.x, -half_w + 3.0, half_w - 3.0), 0.0, clampf(target_world.z, -half_d + 3.0, half_d - 3.0))
	var rad := clampf(radius, 2.2, 7.5)

	if tank._barrel_node != null:
		var tw_pod := tank.create_tween()
		tw_pod.tween_property(tank._barrel_node, "rotation:x", deg_to_rad(50.0), 0.55)
		tw_pod.tween_interval(2.8)
		tw_pod.tween_property(tank._barrel_node, "rotation:x", 0.0, 0.7)

	for v in range(3):
		var v_delay := 0.55 + v * 0.85
		ExplosionFactory.spawn_warning_ring(clamped, rad, v_delay + 1.0, Color("#ef4444"), v == 0)
		for m in range(4):
			var angle := randf() * TAU
			var dist := sqrt(randf()) * rad
			var drop := clamped + Vector3(cos(angle) * dist, 0.0, sin(angle) * dist)
			var start_sky := drop + Vector3(randf_range(-2.0, 2.0), 22.0, randf_range(-2.0, 2.0))
			if v == 0 or m % 2 == 0:
				ExplosionFactory.spawn_warning_ring(drop, 1.1, v_delay + 0.65, Color("#ff2a2a"), false)
			var tw := tank.create_tween()
			tw.tween_interval(v_delay + m * 0.08)
			tw.tween_callback(func():
				if not is_instance_valid(tank) or GameManager.phase != GameManager.Phase.PLAYING:
					return
				var p := PROJ_SCENE.instantiate() as Projectile
				root.add_child(p)
				p.setup_arc(start_sky, drop, 1.5, 0.65, 1.5, 2.4, pid, Color("#ef4444"), "missile")
			)
	NetworkManager.queue_haptic(pid, "ultra")
