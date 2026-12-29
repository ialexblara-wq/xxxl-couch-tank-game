class_name MainGame
extends Node3D
## Phase 3 Entry Coordinator:
## - Mounts Arena_IndustrialDepot, DynamicCamera, QR LobbyUI (3D turntables), and ScoreboardUI
## - Drives full state machine: LOBBY -> COUNTDOWN -> PLAYING -> ROUND_OVER -> MATCH_OVER
## - Handles slow-mo final KO, full destructible & projectile reset between rounds,
##   safe Deathmatch/KOTH respawns, and King of the Hill rotating glowing control zones.

const TANK_BASE_SCENE := preload("res://scenes/TankBase.tscn")
const ARENA_SCENE := preload("res://scenes/Arena_IndustrialDepot.tscn")
const KOTH_ROTATE_INTERVAL := 30.0
const KOTH_RADIUS := 3.4
const SLOW_MO_DURATION := 1.2

var _arena: ArenaBuilder
var _camera: DynamicCamera
var _lobby: LobbyUI
var _home: HomeScreenUI
var _scoreboard: ScoreboardUI
var _zombie_mgr: ZombieManager
var _hud_layer: CanvasLayer
var _edge_container: Control
var _tanks_root: Node3D
var _active_tanks: Array[TankController] = []
var _pickup_timer: Timer
var _supply_cycle := 0

# Slow-mo tracking (unscaled wall clock)
var _slow_mo_left := 0.0

# King of the Hill zone
var _koth_points: Array[Vector3] = [Vector3(0.0, 0.0, 0.0), Vector3(-12.0, 0.0, 0.0), Vector3(12.0, 0.0, 0.0)]
var _koth_idx := 0
var _koth_rotate_timer := KOTH_ROTATE_INTERVAL
var _koth_tick_accum := 0.0
var _koth_zone: Node3D
var _koth_ring: MeshInstance3D
var _koth_disc: MeshInstance3D
var _conquest_zone: Node3D
var _conquest_ring: MeshInstance3D
var _conquest_disc: MeshInstance3D
var _conquest_hud_accum := 0.0


func _ready() -> void:
	_arena = ARENA_SCENE.instantiate() as ArenaBuilder
	_arena.name = "ArenaBuilder"
	add_child(_arena)

	_tanks_root = Node3D.new()
	_tanks_root.name = "Tanks"
	add_child(_tanks_root)

	_camera = DynamicCamera.new()
	_camera.name = "ProjectorCamera"
	_camera.current = true
	add_child(_camera)

	_build_koth_zone()
	_build_conquest_zone()
	_build_match_hud()

	_zombie_mgr = ZombieManager.new()
	_zombie_mgr.name = "ZombieManager"
	_zombie_mgr.wave_cleared.connect(func(_w: int):
		revive_downed_players()
		_zombie_mgr.revive_companions()
	)
	add_child(_zombie_mgr)

	_scoreboard = ScoreboardUI.new()
	_scoreboard.name = "ScoreboardUI"
	_scoreboard.rematch_requested.connect(func(): GameManager.rematch_same_tanks())
	_scoreboard.lobby_requested.connect(func(): GameManager.return_to_lobby())
	add_child(_scoreboard)

	_lobby = LobbyUI.new()
	_lobby.name = "LobbyUI"
	_lobby.start_match_requested.connect(func(): GameManager.start_match())
	_lobby.add_pc_player_requested.connect(func(): GameManager.add_local_player("cowboy"))
	_lobby.add_ai_player_requested.connect(func(): GameManager.add_ai_player())
	_lobby.remove_ai_player_requested.connect(func(): GameManager.remove_last_ai_player())
	_lobby.home_requested.connect(func():
		_lobby.set_lobby_active(false)
		_home.set_home_active(true)
	)
	_lobby.set_lobby_active(false)
	add_child(_lobby)

	_home = HomeScreenUI.new()
	_home.name = "HomeScreenUI"
	_home.play_requested.connect(func():
		_home.set_home_active(false)
		_lobby.set_lobby_active(true)
	)
	_home.quick_play_requested.connect(func():
		_home.set_home_active(false)
		if GameManager.players.is_empty():
			GameManager.add_local_player("titan")
			GameManager.add_ai_player()
			GameManager.add_ai_player()
			GameManager.add_ai_player()
		_lobby.set_lobby_active(true)
		GameManager.start_match()
	)
	_home.set_home_active(true)
	add_child(_home)

	GameManager.match_phase_changed.connect(_on_phase_changed)
	GameManager.match_config_changed.connect(_on_config_changed)
	GameManager.player_joined.connect(_on_late_join)

	_pickup_timer = Timer.new()
	_pickup_timer.wait_time = 9.0
	_pickup_timer.autostart = false
	_pickup_timer.timeout.connect(_spawn_arena_pickups)
	add_child(_pickup_timer)


func _build_koth_zone() -> void:
	_koth_zone = Node3D.new()
	_koth_zone.name = "KothZone"
	_koth_zone.visible = false
	add_child(_koth_zone)

	_koth_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = KOTH_RADIUS - 0.25
	tm.outer_radius = KOTH_RADIUS
	tm.rings = 40
	tm.ring_segments = 10
	_koth_ring.mesh = tm
	_koth_ring.position = Vector3(0.0, 0.08, 0.0)
	_koth_ring.scale = Vector3(1.0, 0.28, 1.0)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color("#facc15")
	rmat.emission_enabled = true
	rmat.emission = Color("#facc15")
	rmat.emission_energy_multiplier = 3.0
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_koth_ring.material_override = rmat
	_koth_zone.add_child(_koth_ring)

	_koth_disc = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = KOTH_RADIUS - 0.25
	cm.bottom_radius = KOTH_RADIUS - 0.25
	cm.height = 0.04
	cm.radial_segments = 32
	_koth_disc.mesh = cm
	_koth_disc.position = Vector3(0.0, 0.04, 0.0)
	var dmat := StandardMaterial3D.new()
	dmat.albedo_color = Color(0.98, 0.80, 0.08, 0.22)
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_koth_disc.material_override = dmat
	_koth_zone.add_child(_koth_disc)


func _build_conquest_zone() -> void:
	_conquest_zone = Node3D.new()
	_conquest_zone.name = "ConquestZone"
	_conquest_zone.visible = false
	add_child(_conquest_zone)

	var rad := GameManager.conquest_ring_radius
	_conquest_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = rad - 0.35
	tm.outer_radius = rad
	tm.rings = 48
	tm.ring_segments = 10
	_conquest_ring.mesh = tm
	_conquest_ring.position = Vector3(0.0, 0.12, 0.0)
	_conquest_ring.scale = Vector3(1.0, 0.28, 1.0)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color("#3b82f6")
	rmat.emission_enabled = true
	rmat.emission = Color("#3b82f6")
	rmat.emission_energy_multiplier = 3.2
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_conquest_ring.material_override = rmat
	_conquest_zone.add_child(_conquest_ring)

	_conquest_disc = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = rad - 0.35
	cm.bottom_radius = rad - 0.35
	cm.height = 0.05
	cm.radial_segments = 36
	_conquest_disc.mesh = cm
	_conquest_disc.position = Vector3(0.0, 0.05, 0.0)
	var dmat := StandardMaterial3D.new()
	dmat.albedo_color = Color(0.23, 0.51, 0.96, 0.20)
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_conquest_disc.material_override = dmat
	_conquest_zone.add_child(_conquest_disc)


func _build_match_hud() -> void:
	_hud_layer = CanvasLayer.new()
	_hud_layer.layer = 5
	_hud_layer.visible = false
	add_child(_hud_layer)

	_edge_container = Control.new()
	_edge_container.set_anchors_preset(Control.PRESET_FULL_RECT)
	_edge_container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud_layer.add_child(_edge_container)

	var lobby_btn := Button.new()
	lobby_btn.text = "LOBBY (ESC)"
	lobby_btn.position = Vector2(20, 18)
	lobby_btn.custom_minimum_size = Vector2(146, 46)
	lobby_btn.pressed.connect(func(): GameManager.return_to_lobby())
	_hud_layer.add_child(lobby_btn)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.physical_keycode == KEY_ESCAPE and GameManager.phase != GameManager.Phase.LOBBY:
			GameManager.return_to_lobby()
		elif event.physical_keycode >= KEY_F1 and event.physical_keycode <= KEY_F6:
			GraphicsSettings.set_tier(int(event.physical_keycode - KEY_F1))


func _on_phase_changed(new_phase: String) -> void:
	NetworkManager.broadcast_phase_change()
	match new_phase:
		"lobby":
			_pickup_timer.stop()
			_zombie_mgr.stop_mode()
			_slow_mo_left = 0.0
			Engine.time_scale = 1.0
			_koth_zone.visible = false
			_conquest_zone.visible = false
			reset_arena_entities()
			_clear_tanks()
			_hud_layer.visible = false
			_lobby.set_lobby_active(true)
			_camera.set_lobby_overview()

		"countdown":
			_pickup_timer.stop()
			_slow_mo_left = 0.0
			Engine.time_scale = 1.0
			_lobby.set_lobby_active(false)
			if _home != null:
				_home.set_home_active(false)
			_hud_layer.visible = true
			if _arena.current_map_id != GameManager.map_id:
				_arena.rebuild_map(GameManager.map_id)
			_sync_arena_bounds()
			reset_arena_entities()
			if _active_tanks.size() != GameManager.players.size():
				_spawn_all_tanks()
			else:
				_reset_all_tanks_positions()
			_koth_idx = 0
			_koth_rotate_timer = KOTH_ROTATE_INTERVAL
			_koth_tick_accum = 0.0
			_koth_zone.visible = (GameManager.match_mode == GameManager.MatchMode.KING_OF_THE_HILL)
			_koth_zone.position = _koth_points[_koth_idx]
			_conquest_zone.visible = (GameManager.match_mode == GameManager.MatchMode.CONQUEST)
			GameManager.conquest_ring_pos = Vector3(_arena.arena_half_w * 0.52, 0.0, 0.0)
			_conquest_zone.position = GameManager.conquest_ring_pos
			_scoreboard.update_objective_readout("GET READY")

		"playing":
			_spawn_arena_pickups()
			_pickup_timer.start()
			if GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
				_zombie_mgr.start_mode()

		"round_over":
			_pickup_timer.stop()
			NetworkManager.clear_radar_watchers()

		"match_over":
			_pickup_timer.stop()
			_zombie_mgr.stop_mode()
			_slow_mo_left = 0.0
			Engine.time_scale = 1.0
			_koth_zone.visible = false
			_conquest_zone.visible = false
			NetworkManager.clear_radar_watchers()


func reset_arena_entities() -> void:
	for pk in get_tree().get_nodes_in_group("pickups"):
		if is_instance_valid(pk):
			pk.queue_free()
	for pr in get_tree().get_nodes_in_group("projectiles"):
		if is_instance_valid(pr):
			pr.queue_free()
	ExplosionFactory.reset_fx()
	NetworkManager.clear_radar_watchers()
	if _zombie_mgr != null:
		_zombie_mgr.clear_all()
	_arena.reset_destructibles()


func _sync_arena_bounds() -> void:
	if _arena == null:
		return
	var half := Vector2(_arena.arena_half_w, _arena.arena_half_d)
	if _camera != null:
		_camera.arena_half_extents = half
		_camera.max_distance = clampf(maxf(half.x * 2.25, half.y * 2.85), 58.0, 102.0)
	if _scoreboard != null:
		_scoreboard.set_minimap_bounds(half)


func _on_config_changed() -> void:
	if _arena != null and _arena.current_map_id != GameManager.map_id:
		_arena.rebuild_map(GameManager.map_id)
		_sync_arena_bounds()
		if GameManager.phase != GameManager.Phase.LOBBY:
			_reset_all_tanks_positions()


func _on_late_join(pid: int) -> void:
	if GameManager.phase == GameManager.Phase.PLAYING or GameManager.phase == GameManager.Phase.COUNTDOWN:
		_spawn_tank_for_player(pid)
		_camera.set_tracked_tanks(_active_tanks)


func _clear_tanks() -> void:
	for t in _active_tanks:
		if is_instance_valid(t):
			t.queue_free()
	_active_tanks.clear()


func _spawn_all_tanks() -> void:
	_clear_tanks()
	var ids := GameManager.players.keys()
	ids.sort()
	for pid in ids:
		_spawn_tank_for_player(pid)
	_camera.set_tracked_tanks(_active_tanks)


func _is_spawn_clear(pos: Vector3, ignore_pid: int, min_tank_dist: float) -> bool:
	for t in _active_tanks:
		if is_instance_valid(t) and t.player_id != ignore_pid and t.is_alive():
			if Vector2(t.global_position.x - pos.x, t.global_position.z - pos.z).length() < min_tank_dist:
				return false
	if _arena != null and _arena._astar != null:
		var c := _arena._pos_to_cell(pos)
		if _arena._astar.is_point_solid(c):
			return false
	return true


func _get_spawn_for_player(pid: int, avoid_enemies: bool = false, claimed: Array[Vector3] = []) -> Transform3D:
	var pool: Array[Transform3D] = _arena.spawn_points
	if GameManager.is_team_mode() and GameManager.players.has(pid):
		var tid: int = int(GameManager.players[pid].get("team_id", 0))
		var tpool := _arena.get_team_spawn_points(tid)
		if not tpool.is_empty():
			pool = tpool
	if pool.is_empty():
		return Transform3D.IDENTITY

	var is_claimed := func(p: Vector3) -> bool:
		for cp in claimed:
			if Vector2(cp.x - p.x, cp.z - p.z).length() < 3.6:
				return true
		return false

	# 1. Pick a guaranteed non-overlapping pad (prefers farthest from enemies if respawning)
	var best_xf: Transform3D = pool[(pid - 1) % pool.size()]
	var best_score := -1.0
	for xf in pool:
		if is_claimed.call(xf.origin):
			continue
		if not _is_spawn_clear(xf.origin, pid, 3.4):
			continue
		var score := 100.0
		if avoid_enemies:
			var min_ed := 999.0
			for t in _active_tanks:
				if is_instance_valid(t) and t.player_id != pid and t.is_alive() and not GameManager.is_friendly(pid, t.player_id):
					min_ed = minf(min_ed, Vector2(t.global_position.x - xf.origin.x, t.global_position.z - xf.origin.z).length())
			score = min_ed
		if score > best_score:
			best_score = score
			best_xf = xf
	if best_score >= 0.0:
		return best_xf

	# 2. Fallback: spiral search around base pad so NOBODY ever spawns inside another player or wall!
	var base_xf: Transform3D = pool[(pid - 1) % pool.size()]
	for ring in [4.0, 6.8, 9.5, 13.0]:
		for step in range(12):
			var ang := float(step) * (TAU / 12.0)
			var cand := Vector3(
				clampf(base_xf.origin.x + cos(ang) * float(ring), -_arena.arena_half_w + 3.0, _arena.arena_half_w - 3.0),
				0.0,
				clampf(base_xf.origin.z + sin(ang) * float(ring), -_arena.arena_half_d + 3.0, _arena.arena_half_d - 3.0)
			)
			if not is_claimed.call(cand) and _is_spawn_clear(cand, pid, 3.4):
				return Transform3D(base_xf.basis, cand)
	return base_xf


func _reset_all_tanks_positions() -> void:
	var claimed: Array[Vector3] = []
	for t in _active_tanks:
		if is_instance_valid(t):
			var xf := _get_spawn_for_player(t.player_id, false, claimed)
			claimed.append(xf.origin)
			t.reset_for_round(xf)
	_camera.set_tracked_tanks(_active_tanks)


func _spawn_tank_for_player(pid: int) -> void:
	if not GameManager.players.has(pid):
		return
	var claimed: Array[Vector3] = []
	for ex in _active_tanks:
		if is_instance_valid(ex) and ex.is_alive():
			claimed.append(ex.global_position)
	var s: Dictionary = GameManager.players[pid]
	var xform: Transform3D = _get_spawn_for_player(pid, false, claimed)
	var tank := TANK_BASE_SCENE.instantiate() as TankController
	_tanks_root.add_child(tank)
	tank.setup(pid, s.tank, GameManager.get_player_color(pid), xform, bool(s.get("is_local", false)), bool(s.get("is_ai", false)))
	tank.tank_killed.connect(_on_tank_killed)
	_active_tanks.append(tank)


func get_safe_spawn_transform(player_id: int) -> Transform3D:
	return _get_spawn_for_player(player_id, true)


func _on_tank_killed(_victim_id: int, _killer_id: int) -> void:
	if GameManager.phase != GameManager.Phase.PLAYING:
		return
	if GameManager.match_mode == GameManager.MatchMode.TDM:
		for tid in range(GameManager.active_team_count()):
			if int(GameManager.team_scores[tid]) >= GameManager.target_score:
				_slow_mo_left = SLOW_MO_DURATION
				Engine.time_scale = 0.35
				var mems := GameManager.get_team_member_ids(tid)
				var rep_id := mems[0] if not mems.is_empty() else -1
				GameManager.finish_round(rep_id, "TEAM %s WINS TDM!" % GameManager.get_team_name(tid))
				return
		return
	if GameManager.match_mode == GameManager.MatchMode.CONQUEST:
		_check_conquest_defenders_win()
		return
	if GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
		var alive_cnt := 0
		for t in _active_tanks:
			if is_instance_valid(t) and t.is_alive():
				alive_cnt += 1
		if alive_cnt == 0:
			_slow_mo_left = SLOW_MO_DURATION
			Engine.time_scale = 0.35
			GameManager.finish_round(-1, "OVERRUN — WAVE %d!" % GameManager.zombie_wave)
		return
	if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING:
		var alive_ids: Array[int] = []
		for t in _active_tanks:
			if is_instance_valid(t) and t.is_alive():
				alive_ids.append(t.player_id)
		# Single-player sandbox lets player play freely until killed; multi-player ends when <= 1 left
		if (_active_tanks.size() >= 2 and alive_ids.size() <= 1) or (_active_tanks.size() == 1 and alive_ids.is_empty()):
			var winner := alive_ids[0] if not alive_ids.is_empty() else -1
			_slow_mo_left = SLOW_MO_DURATION
			Engine.time_scale = 0.35
			GameManager.finish_round(winner)


func _process(delta: float) -> void:
	var unscaled_dt := delta / maxf(0.15, Engine.time_scale)

	if _slow_mo_left > 0.0:
		_slow_mo_left = maxf(0.0, _slow_mo_left - unscaled_dt)
		if _slow_mo_left <= 0.0:
			Engine.time_scale = 1.0

	match GameManager.phase:
		GameManager.Phase.COUNTDOWN:
			GameManager.phase_timer -= unscaled_dt
			_scoreboard.update_countdown_visual(GameManager.phase_timer)
			if GameManager.phase_timer <= 0.0:
				GameManager.begin_playing()

		GameManager.Phase.PLAYING:
			_update_edge_indicators()
			if GameManager.match_mode == GameManager.MatchMode.DEATHMATCH:
				GameManager.phase_timer = maxf(0.0, GameManager.phase_timer - delta)
				var mins := int(GameManager.phase_timer) / 60
				var secs := int(GameManager.phase_timer) % 60
				_scoreboard.update_objective_readout("%02d:%02d" % [mins, secs])
				if GameManager.phase_timer <= 0.0:
					GameManager.finish_round(-1, "TIME UP!")
			elif GameManager.match_mode == GameManager.MatchMode.KING_OF_THE_HILL:
				_process_koth(delta)
			elif GameManager.match_mode == GameManager.MatchMode.TDM:
				_scoreboard.update_objective_readout("TO %d KOs" % GameManager.target_score)
			elif GameManager.match_mode == GameManager.MatchMode.CONQUEST:
				_process_conquest(delta)
			elif GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
				if GameManager.zombie_buy_phase:
					_scoreboard.update_objective_readout("BUY %ds" % maxi(1, int(ceilf(GameManager.zombie_buy_timer))))
				else:
					_scoreboard.update_objective_readout("W%d · %d LEFT" % [GameManager.zombie_wave, GameManager.zombies_left])
			else:
				_scoreboard.update_objective_readout("ROUND %d" % GameManager.round_number)

		GameManager.Phase.ROUND_OVER:
			GameManager.phase_timer -= unscaled_dt
			_scoreboard.update_objective_readout("NEXT %d" % maxi(1, int(ceilf(GameManager.phase_timer))))
			if GameManager.phase_timer <= 0.0:
				if GameManager.next_after_round_is_match_over:
					GameManager.enter_match_over()
				else:
					GameManager.start_next_round()


func _process_koth(delta: float) -> void:
	_koth_rotate_timer -= delta
	if _koth_rotate_timer <= 0.0:
		_koth_rotate_timer = KOTH_ROTATE_INTERVAL
		_koth_idx = (_koth_idx + 1) % _koth_points.size()
		_koth_zone.position = _koth_points[_koth_idx]
		AudioManager.play("radar_lock", -2.0, 1.05)

	var inside_ids: Array[int] = []
	for t in _active_tanks:
		if not is_instance_valid(t) or not t.is_alive():
			continue
		var d2 := Vector2(t.global_position.x - _koth_zone.position.x, t.global_position.z - _koth_zone.position.z).length()
		if d2 <= KOTH_RADIUS:
			inside_ids.append(t.player_id)

	var rmat := _koth_ring.material_override as StandardMaterial3D
	var dmat := _koth_disc.material_override as StandardMaterial3D
	if inside_ids.size() == 1:
		var holder_id := inside_ids[0]
		var col := GameManager.get_player_color(holder_id)
		rmat.albedo_color = col
		rmat.emission = col
		dmat.albedo_color = Color(col.r, col.g, col.b, 0.28)
		_koth_tick_accum += delta
		if _koth_tick_accum >= 1.0:
			_koth_tick_accum -= 1.0
			GameManager.add_koth_score(holder_id, 1)
			AudioManager.play("koth_tick", -4.0, 1.0 + 0.02 * float(GameManager.players[holder_id].score))
			if int(GameManager.players[holder_id].score) >= GameManager.koth_target_score:
				GameManager.finish_round(holder_id)
	elif inside_ids.size() >= 2:
		var flash := Color.WHITE if (int(Time.get_ticks_msec() / 160) % 2 == 0) else Color("#ef4444")
		rmat.albedo_color = flash
		rmat.emission = flash
		dmat.albedo_color = Color(flash.r, flash.g, flash.b, 0.22)
		_koth_tick_accum = 0.0
	else:
		rmat.albedo_color = Color("#facc15")
		rmat.emission = Color("#facc15")
		dmat.albedo_color = Color(0.98, 0.80, 0.08, 0.18)
		_koth_tick_accum = 0.0

	_scoreboard.update_objective_readout("ZONE %ds" % maxi(1, int(ceilf(_koth_rotate_timer))))


func _check_conquest_defenders_win() -> void:
	if GameManager.conquest_tickets > 0:
		return
	var atk_alive := 0
	for t in _active_tanks:
		if is_instance_valid(t) and t.is_alive() and GameManager.players.has(t.player_id):
			if int(GameManager.players[t.player_id].get("team_id", 0)) == GameManager.conquest_attack_team:
				atk_alive += 1
	if atk_alive == 0:
		var def_mems := GameManager.get_team_member_ids(GameManager.conquest_defend_team)
		var rep := def_mems[0] if not def_mems.is_empty() else -1
		_slow_mo_left = SLOW_MO_DURATION
		Engine.time_scale = 0.35
		GameManager.finish_round(rep, "DEFENDERS (%s) HOLD THE RING!" % GameManager.get_team_name(GameManager.conquest_defend_team))


func _process_conquest(delta: float) -> void:
	var atk_in := 0
	var def_in := 0
	var rp := GameManager.conquest_ring_pos
	for t in _active_tanks:
		if not is_instance_valid(t) or not t.is_alive() or not GameManager.players.has(t.player_id):
			continue
		var d2 := Vector2(t.global_position.x - rp.x, t.global_position.z - rp.z).length()
		if d2 <= GameManager.conquest_ring_radius:
			var tid: int = int(GameManager.players[t.player_id].get("team_id", 0))
			if tid == GameManager.conquest_attack_team:
				atk_in += 1
			elif tid == GameManager.conquest_defend_team:
				def_in += 1

	var rmat := _conquest_ring.material_override as StandardMaterial3D
	var dmat := _conquest_disc.material_override as StandardMaterial3D
	if atk_in > 0 and def_in == 0:
		GameManager.conquest_ring_status = "CAPTURING"
		var rate := 10.5 + float(atk_in - 1) * 3.5
		GameManager.conquest_ring_progress = minf(100.0, GameManager.conquest_ring_progress + rate * delta)
		if GameManager.conquest_ring_progress >= 66.0:
			GameManager.conquest_ring_checkpoint = 66.0
		elif GameManager.conquest_ring_progress >= 33.0:
			GameManager.conquest_ring_checkpoint = maxf(GameManager.conquest_ring_checkpoint, 33.0)
		var acol := GameManager.get_team_color(GameManager.conquest_attack_team)
		rmat.albedo_color = acol
		rmat.emission = acol
		dmat.albedo_color = Color(acol.r, acol.g, acol.b, 0.28)
		if GameManager.conquest_ring_progress >= 100.0:
			var atk_mems := GameManager.get_team_member_ids(GameManager.conquest_attack_team)
			var rep := atk_mems[0] if not atk_mems.is_empty() else -1
			_slow_mo_left = SLOW_MO_DURATION
			Engine.time_scale = 0.35
			GameManager.finish_round(rep, "ATTACKERS (%s) CAPTURE THE RING!" % GameManager.get_team_name(GameManager.conquest_attack_team))
			return
	elif atk_in > 0 and def_in > 0:
		GameManager.conquest_ring_status = "CONTESTED"
		var flash := Color.WHITE if (int(Time.get_ticks_msec() / 160) % 2 == 0) else Color("#ef4444")
		rmat.albedo_color = flash
		rmat.emission = flash
		dmat.albedo_color = Color(flash.r, flash.g, flash.b, 0.24)
	else:
		if GameManager.conquest_ring_progress > GameManager.conquest_ring_checkpoint:
			GameManager.conquest_ring_status = "DECAYING"
			GameManager.conquest_ring_progress = maxf(GameManager.conquest_ring_checkpoint, GameManager.conquest_ring_progress - 5.0 * delta)
		else:
			GameManager.conquest_ring_status = "DEFENDING"
		var dcol := GameManager.get_team_color(GameManager.conquest_defend_team)
		rmat.albedo_color = dcol
		rmat.emission = dcol
		dmat.albedo_color = Color(dcol.r, dcol.g, dcol.b, 0.20)

	_check_conquest_defenders_win()
	_conquest_hud_accum += delta
	if _conquest_hud_accum >= 0.15:
		_conquest_hud_accum = 0.0
		GameManager.stats_updated.emit()
	_scoreboard.update_objective_readout("RING %d%%" % int(roundf(GameManager.conquest_ring_progress)))


func _spawn_arena_pickups() -> void:
	if GameManager.phase != GameManager.Phase.PLAYING:
		return
	var existing := get_tree().get_nodes_in_group("pickups")
	var has_at := func(p: Vector3) -> bool:
		for n in existing:
			if is_instance_valid(n) and Vector2(n.global_position.x - p.x, n.global_position.z - p.z).length() < 1.6:
				return true
		return false

	for sp in _arena.supply_pad_positions:
		if not has_at.call(sp):
			var pk := PickupItem.new()
			pk.setup(PickupItem.Kind.SPECIAL_AMMO, sp, _supply_cycle)
			_supply_cycle += 1
			add_child(pk)

	for rp in _arena.repair_pad_positions:
		if not has_at.call(rp):
			var pk := PickupItem.new()
			pk.setup(PickupItem.Kind.REPAIR_KIT, rp)
			add_child(pk)

	var bonus_pos := Vector3(0.0, 0.0, -9.0 if randf() < 0.5 else 9.0)
	if not has_at.call(bonus_pos):
		var upk := PickupItem.new()
		upk.setup(PickupItem.Kind.ULTRA_CELL, bonus_pos)
		add_child(upk)


func revive_downed_players() -> void:
	for t in _active_tanks:
		if is_instance_valid(t) and not t.is_alive():
			t.respawn(get_safe_spawn_transform(t.player_id))


func _find_tank(pid: int) -> TankController:
	for t in _active_tanks:
		if is_instance_valid(t) and t.player_id == pid:
			return t
	return null


func set_shop_preview(pid: int, item_id: String) -> void:
	var t := _find_tank(pid)
	if t != null:
		t.set_shop_preview(item_id)


func place_shop_item(pid: int, item_id: String) -> bool:
	var t := _find_tank(pid)
	if t == null or _zombie_mgr == null:
		return false
	var ok := _zombie_mgr.buy_and_place(pid, item_id, t.get_shop_placement_pos(), t.rotation_degrees.y)
	t.set_shop_preview("")
	return ok


func upgrade_turret_for_player(pid: int) -> bool:
	var t := _find_tank(pid)
	if t == null or _zombie_mgr == null:
		return false
	return _zombie_mgr.upgrade_nearest_turret(pid, t.global_position)


func refill_turret_for_player(pid: int) -> bool:
	var t := _find_tank(pid)
	if t == null or _zombie_mgr == null:
		return false
	return _zombie_mgr.refill_nearest_turret(pid, t.global_position)


func skip_zombie_buy() -> void:
	if _zombie_mgr != null:
		_zombie_mgr.skip_buy_phase()


func get_near_turret_for_player(pid: int) -> Variant:
	var t := _find_tank(pid)
	if t == null or _zombie_mgr == null:
		return null
	return _zombie_mgr.get_near_turret_json(t.global_position)


func buy_companion_for_player(pid: int) -> bool:
	var t := _find_tank(pid)
	if t == null or _zombie_mgr == null:
		return false
	return _zombie_mgr.buy_companion(pid, t.global_position)


func upgrade_companion_for_player(pid: int, branch: String = "") -> bool:
	if _zombie_mgr == null:
		return false
	return _zombie_mgr.upgrade_companion(pid, branch)


func repair_companion_for_player(pid: int) -> bool:
	if _zombie_mgr == null:
		return false
	return _zombie_mgr.repair_companion(pid)


func get_companion_for_player(pid: int) -> Variant:
	if _zombie_mgr == null:
		return null
	return _zombie_mgr.get_companion_json(pid)


func launch_air_volley(player_id: int, target_pos: Vector3, radius: float = 4.5) -> void:
	for t in _active_tanks:
		if is_instance_valid(t) and t.player_id == player_id:
			TankAbilities.execute_air_volley(t, target_pos, radius)
			GameManager.consume_ultra_charge(player_id)
			break


func _update_edge_indicators() -> void:
	for ch in _edge_container.get_children():
		ch.queue_free()
	var vp := get_viewport().get_visible_rect().size
	var pad := 38.0
	for t in _active_tanks:
		if not is_instance_valid(t) or not t.visible:
			continue
		var screen_pos := _camera.unproject_position(t.global_position + Vector3(0, 1.2, 0))
		var offscreen := (
			_camera.is_position_behind(t.global_position)
			or screen_pos.x < 12.0 or screen_pos.x > vp.x - 12.0
			or screen_pos.y < 12.0 or screen_pos.y > vp.y - 12.0
		)
		if offscreen:
			var badge := Label.new()
			badge.text = "P%d" % t.player_id
			badge.add_theme_font_size_override("font_size", 18)
			badge.add_theme_color_override("font_color", t.player_color)
			badge.position = Vector2(
				clampf(screen_pos.x, pad, vp.x - pad - 28.0),
				clampf(screen_pos.y, pad, vp.y - pad - 20.0)
			)
			_edge_container.add_child(badge)
