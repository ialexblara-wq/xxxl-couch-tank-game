class_name DynamicCamera
extends Camera3D
## High-angle 2.5D projector camera (~57 deg pitch, tight 28 deg FOV).
## Smoothly tracks & zooms to frame all active tanks with trauma-based directional
## camera shake and crisp FOV zoom punches on Ultra activations.

@export var pitch_deg := 57.0
@export var base_fov := 28.0
@export var min_distance := 22.0
@export var max_distance := 54.0
@export var arena_half_extents := Vector2(40.0, 30.0)
@export var pad_margin := 9.2
@export var follow_lerp := 5.0

var _target_focus := Vector3.ZERO
var _target_dist := 44.0
var _trauma := 0.0
var _shake_dir := Vector3.ZERO
var _fov_punch := 0.0
var _last_shake_ms := 0
var _tracked_tanks: Array[TankController] = []
var _sweep_t := 0.0


func _ready() -> void:
	fov = base_fov
	near = 0.5
	far = 180.0
	rotation_degrees = Vector3(-pitch_deg, 0.0, 0.0)
	_apply_transform(1.0)


func set_tracked_tanks(tanks: Array[TankController]) -> void:
	_tracked_tanks = tanks


func set_lobby_overview() -> void:
	_target_focus = Vector3(0.0, 0.0, 0.0)
	_target_dist = clampf(maxf(arena_half_extents.x * 1.95, arena_half_extents.y * 2.55), 52.0, 88.0)


func add_shake(amount: float, dir: Vector3 = Vector3.ZERO) -> void:
	if amount <= 0.01:
		return
	var now := Time.get_ticks_msec()
	if now - _last_shake_ms < 110 and amount < _trauma:
		return
	_last_shake_ms = now
	# Restrained trauma reserved for Supers & Ultras!
	_trauma = minf(0.34, _trauma + amount * 0.45)
	if dir.length_squared() > 0.01:
		var flat := Vector3(dir.x, 0.0, dir.z).normalized()
		_shake_dir = (_shake_dir * 0.4 + flat * 0.6).normalized()
	else:
		_shake_dir = Vector3.ZERO


func add_fov_punch(delta_deg: float = -1.6) -> void:
	_fov_punch = clampf(_fov_punch + delta_deg * 0.55, -2.2, 1.8)


func _process(delta: float) -> void:
	var unscaled_dt := delta / maxf(0.15, Engine.time_scale)
	_trauma = maxf(0.0, _trauma - unscaled_dt * 4.2)
	_fov_punch = lerpf(_fov_punch, 0.0, clampf(unscaled_dt * 7.5, 0.0, 1.0))
	fov = base_fov + _fov_punch
	_sweep_t += unscaled_dt

	if GameManager.phase == GameManager.Phase.COUNTDOWN:
		var u := clampf(1.0 - GameManager.phase_timer / maxf(0.1, GameManager.COUNTDOWN_DURATION), 0.0, 1.0)
		var ease_u := 1.0 - pow(1.0 - u, 2.2)
		_target_focus = Vector3(sin(u * PI) * 5.0 * (1.0 - ease_u), 0.0, cos(u * PI) * 2.5 * (1.0 - ease_u))
		_target_dist = lerpf(56.0, 39.0, ease_u)
	elif GameManager.phase == GameManager.Phase.ROUND_OVER and GameManager.round_winner_id > 0:
		var found := false
		for t in _tracked_tanks:
			if t != null and is_instance_valid(t) and t.player_id == GameManager.round_winner_id:
				_target_focus = Vector3(t.global_position.x * 0.7, 0.0, t.global_position.z * 0.7)
				_target_dist = 27.0
				found = true
				break
		if not found:
			set_lobby_overview()
	elif GameManager.phase == GameManager.Phase.PLAYING and not _tracked_tanks.is_empty():
		# Prioritize HUMAN players (+ nearby active combat threats within 22m) so large
		# bot matches stay tightly zoomed on your actual fight instead of zooming out to Mars!
		var focus_pool: Array[TankController] = []
		var humans: Array[TankController] = []
		var alive_all: Array[TankController] = []
		for t in _tracked_tanks:
			if t == null or not is_instance_valid(t) or not t.visible or not t.is_alive():
				continue
			alive_all.append(t)
			if not t.is_ai_bot:
				humans.append(t)
		if GraphicsSettings.frame_bots_in_camera or humans.is_empty():
			# Switch ON (or pure AI demo): frame ALL active tanks including distant bots!
			focus_pool = alive_all
		else:
			for h in humans:
				focus_pool.append(h)
			# Include enemies near humans so duels frame cleanly without zooming out wide
			var h_center := Vector3.ZERO
			for h in humans:
				h_center += h.global_position
			h_center /= float(humans.size())
			for a in alive_all:
				if a.is_ai_bot and a.global_position.distance_to(h_center) <= 21.0:
					focus_pool.append(a)
		var min_x := 1e9
		var max_x := -1e9
		var min_z := 1e9
		var max_z := -1e9
		var count := 0
		for t in focus_pool:
			var p := t.global_position
			min_x = minf(min_x, p.x)
			max_x = maxf(max_x, p.x)
			min_z = minf(min_z, p.z)
			max_z = maxf(max_z, p.z)
			count += 1
		if count > 0:
			var cx := clampf((min_x + max_x) * 0.5, -arena_half_extents.x * 0.72, arena_half_extents.x * 0.72)
			var cz := clampf((min_z + max_z) * 0.5, -arena_half_extents.y * 0.72, arena_half_extents.y * 0.72)
			_target_focus = Vector3(cx, 0.0, cz)

			var span_x := (max_x - min_x) + pad_margin * 2.0
			var span_z := (max_z - min_z) + pad_margin * 1.65
			var vfov := deg_to_rad(base_fov)
			var aspect := maxf(1.0, float(get_viewport().get_visible_rect().size.x) / maxf(1.0, float(get_viewport().get_visible_rect().size.y)))
			var hfov := 2.0 * atan(tan(vfov * 0.5) * aspect)

			var dist_x := (span_x * 0.5) / maxf(0.01, tan(hfov * 0.5))
			var dist_z := (span_z * 0.5 * sin(deg_to_rad(pitch_deg))) / maxf(0.01, tan(vfov * 0.5))
			var combat_cap := 88.0 if GraphicsSettings.frame_bots_in_camera else (54.0 if humans.size() <= 2 else 62.0)
			_target_dist = clampf(maxf(dist_x, dist_z), min_distance, combat_cap)
	else:
		set_lobby_overview()

	_apply_transform(clampf(follow_lerp * unscaled_dt, 0.0, 1.0))


func _apply_transform(weight: float) -> void:
	var pitch_rad := deg_to_rad(pitch_deg)
	var offset := Vector3(0.0, sin(pitch_rad) * _target_dist, cos(pitch_rad) * _target_dist)
	var desired_pos := _target_focus + offset
	global_position = global_position.lerp(desired_pos, weight)
	if _trauma > 0.005:
		var shake_pow := _trauma * _trauma
		var kick := Vector3(
			randf_range(-1.0, 1.0) * shake_pow * 0.22,
			randf_range(-1.0, 1.0) * shake_pow * 0.09,
			randf_range(-1.0, 1.0) * shake_pow * 0.22
		)
		if _shake_dir.length_squared() > 0.01:
			kick += _shake_dir * shake_pow * 0.16
		global_position += kick
	rotation_degrees = Vector3(-pitch_deg, 0.0, 0.0)
	# On PC Killer, tighten directional shadow frustum dynamically to hug camera framing
	if GraphicsSettings.current_tier == GraphicsSettings.Tier.PC_KILLER:
		var tight_dist := clampf(_target_dist + 22.0, 42.0, 96.0)
		for node in get_tree().get_nodes_in_group("graphics_sun"):
			if node is DirectionalLight3D:
				(node as DirectionalLight3D).directional_shadow_max_distance = tight_dist
